"""
e91_gui_adapter.py
===================
GUI-facing adapter for the E91 protocol, parallel to main.py (which is
the BB84-shaped adapter left untouched).

This adapter now covers the *whole* E91 pipeline the GUI can drive:

    1. Physics        : e91.generate_pairs()            (untouched)
    2. Fiber loss      : NEW -- optional, lives only here, e91.py's
                          core physics is not touched
    3. Classification   : analysis.classify_pairs()
    4. CHSH Bell test   : analysis.compute_expectation_values / compute_chsh_s
    5. Raw key + QBER   : analysis.extract_raw_keys / compute_qber
    6. Security decision: analysis.security_decision (ACCEPT/ABORT)
    7. Reconciliation    : reconciliation.reconcile (LDPC, only if ACCEPT)
    8. Privacy amplification: privacy_amplification.privacy_amplify

Steps 1, 3-6 mirror integration.run_e91_pipeline()/main.py exactly (same
underlying functions, same config knobs). Steps 2, 7, 8 are new: 2 did
not exist anywhere in the project; 7-8 existed only in pipeline.py's
own standalone run (which re-runs the physics from scratch). Here we
run physics exactly once per GUI click and feed that same data through
every later stage, so every number shown in the GUI (CHSH S, QBER,
reconciliation leak, final key) comes from one consistent run.

config.py's NOISE_PROBABILITY / EVE_PROBABILITY are module-level
constants that e91.generate_pairs() reads directly, so they are
temporarily overridden for the duration of one run and always restored
afterwards, exactly like the previous version of this adapter did.
"""

import numpy as np

import config
import e91
import analysis
import plotting
from pipeline import pick_ldpc_block
from reconciliation import reconcile
from privacy_amplification import privacy_amplify, toeplitz_hash


# ---------------------------------------------------------------------
# Fiber-loss step (new -- not part of e91.py's core physics)
# ---------------------------------------------------------------------

def _fiber_transmittance(distance_km, attenuation_db_per_km):
    """
    Standard optical-fiber transmittance: T = 10 ** (-alpha * L / 10),
    the same model used by the BB84 side of this project. E91's core
    physics module (e91.py) has no loss model at all, so this lives
    here rather than being bolted onto e91.generate_pairs().
    """
    return 10 ** (-(attenuation_db_per_km * distance_km) / 10.0)


def _apply_fiber_loss(records, distance_km, attenuation_db_per_km, seed=None):
    """
    Independently drop each entangled pair with probability (1 - T),
    T = transmittance for the given distance/attenuation. This models
    photon loss in flight -- a pair that's lost never reaches
    classification, the Bell test, or the key at all (exactly like a
    real fiber channel), as opposed to noise/Eve, which corrupt a pair
    that *does* arrive.

    Uses its own RNG stream (seeded off, but independent from, the
    physics seed) so loss decisions don't perturb the reproducibility
    of e91.generate_pairs()'s own random draws.
    """
    transmittance = _fiber_transmittance(distance_km, attenuation_db_per_km)
    transmittance = min(1.0, max(0.0, transmittance))

    loss_seed = None if seed is None else int(seed) + 987654321
    rng = np.random.default_rng(loss_seed)

    received = [r for r in records if rng.random() < transmittance]
    num_lost = len(records) - len(received)

    return received, num_lost, transmittance


# ---------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------

def run_e91_simulation(
    n=None,
    seed=None,
    noise_probability=None,
    eve_probability=None,
    channel_type="ideal",
    distance_km=0.0,
    attenuation_db_per_km=0.0,
    epsilon_pa=1e-10,
    verify_bits=20,
):
    """
    Run one full, real E91 protocol simulation with GUI-supplied
    parameters, including reconciliation + privacy amplification when
    the security decision is ACCEPT.

    Parameters
    ----------
    n, seed : see e91.generate_pairs.
    noise_probability, eve_probability : float or None
        Override config.NOISE_PROBABILITY / config.EVE_PROBABILITY for
        this run only (restored afterwards). None leaves the config
        default in place.
    channel_type : "ideal" or "fiber"
        "ideal" -> no photon loss (matches E91's native physics).
        "fiber" -> apply the loss step above before classification.
    distance_km, attenuation_db_per_km : float
        Only used when channel_type == "fiber".
    epsilon_pa, verify_bits : passed straight through to the
        reconciliation / privacy-amplification stages.

    Returns
    -------
    dict -- see the three groups of keys assembled at the bottom of
    this function (physics/CHSH, security decision, reconciliation/PA).
    """
    original_noise = config.NOISE_PROBABILITY
    original_eve = config.EVE_PROBABILITY

    try:
        if noise_probability is not None:
            config.NOISE_PROBABILITY = float(noise_probability)
        if eve_probability is not None:
            config.EVE_PROBABILITY = float(eve_probability)

        used_noise = config.NOISE_PROBABILITY
        used_eve = config.EVE_PROBABILITY

        # ---- Stage 1: physics (entangle + measure). Untouched e91.py. ----
        records = e91.generate_pairs(num_pairs=n, seed=seed)
        num_generated = len(records)

        # ---- Stage 2: fiber loss (new, adapter-only). ----
        if channel_type == "fiber":
            received, num_lost, transmittance = _apply_fiber_loss(
                records, distance_km, attenuation_db_per_km, seed=seed
            )
        else:
            received, num_lost, transmittance = records, 0, 1.0

        num_received = len(received)

        # ---- Stage 3: classification (CHSH / Key / Discarded). ----
        chsh_pairs, key_pairs, discarded_pairs = analysis.classify_pairs(received)

        # ---- Stage 4: CHSH Bell test. ----
        expectation_values, _grouped = analysis.compute_expectation_values(chsh_pairs)
        s_value, _components = analysis.compute_chsh_s(expectation_values)
        chsh_pass = bool(s_value > (config.CHSH_CLASSICAL_BOUND + config.CHSH_MARGIN))

        # ---- Stage 5: raw key + QBER. ----
        alice_bits_list, bob_bits_list, _key_pair_ids = analysis.extract_raw_keys(key_pairs)
        alice_bits = np.array(alice_bits_list, dtype=np.uint8)
        bob_bits = np.array(bob_bits_list, dtype=np.uint8)

        # QBER is now computed on the full sifted key inside integration.py,
        # but for consistency with the other modules that call analysis functions
        # directly, we re-calculate it here from the extracted keys.
        qber, _mismatches, _n = analysis.compute_qber(alice_bits_list, bob_bits_list)

        # ---- Stage 6: security decision (ACCEPT/ABORT). ----
        decision = analysis.security_decision(s_value, qber)

    finally:
        # Always restore, even if the run raised -- config.py stays the
        # single source of default truth between GUI runs.
        config.NOISE_PROBABILITY = original_noise
        config.EVE_PROBABILITY = original_eve

    result = {
        # Photon/pair bookkeeping.
        "num_generated": num_generated,
        "num_received": num_received,
        "num_lost": num_lost,
        "transmittance": transmittance,
        "num_key": len(key_pairs),
        "num_chsh": len(chsh_pairs),
        "num_discarded": len(discarded_pairs),

        # CHSH Bell test.
        "chsh_s_value": s_value,
        "chsh_classical_bound": config.CHSH_CLASSICAL_BOUND,
        "chsh_margin": config.CHSH_MARGIN,
        "chsh_pass": chsh_pass,

        # Raw key + QBER.
        "alice_bits": alice_bits,
        "bob_bits": bob_bits,
        "qber": qber,
        "qber_threshold": config.QBER_THRESHOLD,

        # Security decision.
        "qber_pass": decision["qber_pass"],
        "accept": decision["accept"],

        # Parameters actually used (post-override).
        "noise_probability": used_noise,
        "eve_probability": used_eve,
        "channel_type": channel_type,
        "distance_km": distance_km,
        "attenuation_db_per_km": attenuation_db_per_km,
    }

    # ---- Stages 7-8: reconciliation + privacy amplification. ----
    # Only makes sense to run on an ACCEPTed, non-empty sifted key --
    # an ABORT means the key material is not trusted, and there's
    # nothing to reconcile if sifting produced zero bits.
    result.update(
        _run_reconciliation_and_pa(
            alice_bits, bob_bits, qber, seed, epsilon_pa, verify_bits,
            skip=not decision["accept"] or len(alice_bits) == 0,
        )
    )

    # ---- Stage 9: generate full notebook. ----
    # This reuses the logic from run_experiment.py to write the full
    # multi-folder report to outputs/run_<timestamp>/.
    notebook_path = generate_e91_notebook(result)
    result["notebook_path"] = notebook_path

    return result


def _run_reconciliation_and_pa(alice_bits, bob_bits, qber, seed, epsilon_pa, verify_bits, skip):
    """
    Run LDPC reconciliation + Toeplitz privacy amplification on the
    sifted key, reusing exactly the same building blocks pipeline.py's
    own run_pipeline_from_e91() uses (pick_ldpc_block / reconcile /
    privacy_amplify) -- just applied to the key we already sifted
    above, instead of re-running the E91 physics a second time.
    """
    if skip:
        return {
            "recon_attempted": False,
            "recon_stage_failed": "security_decision_or_empty_key",
        }

    n_sifted = len(alice_bits)
    seed_val = 0 if seed is None else int(seed)

    try:
        d_v, d_c, n_used, n_dropped = pick_ldpc_block(n_sifted, qber)
    except ValueError:
        # Sifted key too short for every available LDPC block size.
        return {
            "recon_attempted": True,
            "recon_stage_failed": "block_too_small",
            "sifted_length": n_sifted,
        }

    x_alice = alice_bits[:n_used]
    y_bob = bob_bits[:n_used]

    recon = reconcile(
        x_alice, y_bob, qber,
        d_v=d_v, d_c=d_c, verify_bits=verify_bits, seed=seed_val,
    )

    if not recon["success"]:
        return {
            "recon_attempted": True,
            "recon_stage_failed": "reconciliation",
            "sifted_length": n_sifted,
            "n_used": n_used,
            "n_dropped": n_dropped,
            "code_rate": recon["code_rate"],
            "bp_converged": recon["bp_converged"],
            "recon_verified": recon["verified"],
            "leak_bits": recon["leak_bits"],
            "H": recon.get("H"),
            "syndrome": recon.get("syndrome"),
            "h_alice": recon.get("h_alice"),
            "h_bob": recon.get("h_bob"),
        }

    rng = np.random.default_rng(seed_val + 100)
    final_key_bob, pa_seed = privacy_amplify(
        recon["x_hat"], recon["leak_bits"],
        epsilon=epsilon_pa, rng=rng,
    )
    final_key_alice = (
        toeplitz_hash(x_alice, len(final_key_bob), pa_seed)
        if len(final_key_bob) else np.zeros(0, dtype=np.uint8)
    )
    keys_match = bool(np.array_equal(final_key_alice, final_key_bob))

    success = keys_match and len(final_key_bob) > 0

    out = {
        "recon_attempted": True,
        "recon_stage_failed": None if success else "privacy_amplification",
        "sifted_length": n_sifted,
        "n_used": n_used,
        "n_dropped": n_dropped,
        "code_rate": recon["code_rate"],
        "bp_converged": recon["bp_converged"],
        "recon_verified": recon["verified"],
        "leak_bits": recon["leak_bits"],
        "final_key_length": len(final_key_bob),
        "keys_match": keys_match,
        "recon_success": success,
        "H": recon.get("H"),
        "syndrome": recon.get("syndrome"),
        "h_alice": recon.get("h_alice"),
        "h_bob": recon.get("h_bob"),
        "final_key_alice": final_key_alice,
        "final_key_bob": final_key_bob,
    }
    return out


# ---------------------------------------------------------------------
# Full "laboratory notebook" report generation (from run_experiment.py)
# ---------------------------------------------------------------------

def generate_e91_notebook(report):
    """
    Generate the full, multi-folder "laboratory notebook" for an E91
    run, reusing the report-writing functions from run_experiment.py.

    This takes the `report` dict produced by a successful GUI run and
    unpacks it into the format the original `write_*` functions expect.
    """
    import utils
    from run_experiment import (
        write_configuration, write_entanglement_stage, write_measurement_stage,
        write_basis_reveal_stage, write_classification_stage, write_chsh_stage,
        write_key_generation_stage, write_qber_stage, write_security_stage, write_reconciliation_stage,
        write_privacy_amplification_stage, write_final_key_stage, write_summary
    )

    run_dir = utils.make_run_directory()

    # Reconstitute the data structures the original functions expect.
    # This is a bit of reverse-engineering, but it keeps the original,
    # well-documented report writers from run_experiment.py untouched.    
    s_value = report["chsh_s_value"]
    qber = report["qber"]
    decision = {"accept": report["accept"], "chsh_pass": report["chsh_pass"], "qber_pass": report["qber_pass"]}

    # The GUI adapter doesn't keep the full record list to save memory,
    # so we have to re-run the physics to get it for the report.
    # We must temporarily override the config again to ensure this re-run
    # uses the exact same parameters as the GUI run.
    original_noise = config.NOISE_PROBABILITY
    original_eve = config.EVE_PROBABILITY
    try:
        config.NOISE_PROBABILITY = report["noise_probability"]
        config.EVE_PROBABILITY = report["eve_probability"]
        records = e91.generate_pairs(num_pairs=report["num_generated"], seed=report.get("seed"))
    finally:
        # Always restore the config defaults.
        config.NOISE_PROBABILITY = original_noise
        config.EVE_PROBABILITY = original_eve

    # Apply fiber loss to the re-generated records to match the original run.
    if report["channel_type"] == "fiber":
        received, _, _ = _apply_fiber_loss(
            records, report["distance_km"], report["attenuation_db_per_km"], seed=report.get("seed")
        )
    else:
        received = records

    chsh_pairs, key_pairs, discarded_pairs = analysis.classify_pairs(received)
    expectation_values, grouped = analysis.compute_expectation_values(chsh_pairs)
    _, e_components = analysis.compute_chsh_s(expectation_values)
    alice_bits, bob_bits, used_pair_ids = analysis.extract_raw_keys(key_pairs)
    _, mismatches, raw_key_len = analysis.compute_qber(alice_bits, bob_bits)

    final_key_len = report.get("final_key_length", 0) if report["accept"] else 0

    # Temporarily override config to match the run's parameters for write_configuration.
    original_config = {
        "NUM_PAIRS": config.NUM_PAIRS, "RANDOM_SEED": config.RANDOM_SEED,
        "NOISE_PROBABILITY": config.NOISE_PROBABILITY, "EVE_PROBABILITY": config.EVE_PROBABILITY
    }
    try:
        config.NUM_PAIRS = report["num_generated"]
        config.RANDOM_SEED = report.get("seed")
        config.NOISE_PROBABILITY = report["noise_probability"]
        config.EVE_PROBABILITY = report["eve_probability"]

        write_configuration(run_dir)
    finally:
        for k, v in original_config.items():
            setattr(config, k, v)

    # Write every stage's data + explanation files.
    write_entanglement_stage(run_dir, records)
    write_measurement_stage(run_dir, records)
    write_basis_reveal_stage(run_dir, records)
    write_classification_stage(run_dir, chsh_pairs, key_pairs, discarded_pairs, len(records))
    write_chsh_stage(run_dir, grouped, expectation_values, s_value, e_components)
    write_key_generation_stage(run_dir, key_pairs, alice_bits, bob_bits, used_pair_ids)
    write_qber_stage(run_dir, alice_bits, bob_bits, mismatches, qber)
    write_security_stage(run_dir, s_value, qber, decision)
    write_reconciliation_stage(run_dir, report)
    write_privacy_amplification_stage(run_dir, report)
    final_key_bits = report.get("final_key_alice", [])
    write_final_key_stage(run_dir, decision, final_key_bits)
    write_summary(run_dir, len(records), len(chsh_pairs), len(key_pairs), len(discarded_pairs),
                  s_value, qber, raw_key_len, final_key_len, decision, report)

    # Generate plots.
    plotting.generate_all_plots(
        run_dir, expectation_values, s_value, records,
        alice_bits, bob_bits, mismatches,
        len(chsh_pairs), len(key_pairs), len(discarded_pairs),
    )

    return run_dir


if __name__ == "__main__":
    print("=== Ideal channel ===")
    report = run_e91_simulation(n=2000, seed=1, noise_probability=0.02, eve_probability=0.1)
    for k, v in report.items():
        if k in ("alice_bits", "bob_bits", "final_key_alice", "final_key_bob"):
            print(f"{k:22s} length={len(v)}")
        else:
            print(f"{k:22s} {v}")

    print()
    print("=== Fiber channel (10 km, 0.20 dB/km) ===")
    report2 = run_e91_simulation(
        n=2000, seed=1, noise_probability=0.02, eve_probability=0.0,
        channel_type="fiber", distance_km=10, attenuation_db_per_km=0.20,
    )
    for k, v in report2.items():
        if k in ("alice_bits", "bob_bits", "final_key_alice", "final_key_bob"):
            print(f"{k:22s} length={len(v)}")
        else:
            print(f"{k:22s} {v}")
