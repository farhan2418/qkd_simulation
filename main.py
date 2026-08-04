"""
main.py
=======
Adapter that lets the existing GUI (gui2.py, built against a
fiber-loss BB84-style backend) run against THIS project's real E91
pipeline instead.

gui2.py does:
    from main import run_simulation
    report = run_simulation(
        n=..., alice_seed=..., bob_seed=..., qber_seed=...,
        channel_type=..., distance_km=..., attenuation_db_per_km=...,
        bit_flip_probability=...,
    )

and expects `report` to be a dict with:
    photons_sent, photons_received, photons_lost,
    channel_efficiency, transmission_efficiency,
    basis_agreement, sifting_efficiency,
    sifted_alice, qber

IMPORTANT -- what this adapter does and doesn't do
----------------------------------------------------
This project's E91 model (e91.py/config.py) has no fiber-channel loss
model: no photon loss, no distance-dependent attenuation, and no
free-standing bit-flip-probability noise source. So:

  * `channel_type`, `distance_km`, `attenuation_db_per_km`, and
    `bit_flip_probability` are accepted (so the GUI doesn't crash and
    its input fields keep working) but are NOT physically applied --
    they don't change the simulation. A note is printed to the
    console so this isn't silently misleading.
  * `photons_received` / `photons_lost` / `channel_efficiency` /
    `transmission_efficiency` are reported as "no loss modeled"
    (received == sent, lost == 0, efficiency == 1.0), since there is
    nothing in the E91 physics here that drops photons in flight.
  * Everything else (basis agreement, sifting efficiency, QBER, the
    sifted key itself) comes from the REAL E91 run via integration.py
    and analysis.py -- nothing here is faked.

If/when a real fiber-loss model gets added to e91.py, this adapter is
the only place that needs to change to make those GUI inputs do
something physically meaningful.
"""

import analysis
import integration

_UNMODELED_CHANNEL_WARNING_SHOWN = False


def run_simulation(
    n,
    alice_seed=None,
    bob_seed=None,
    qber_seed=None,
    channel_type="ideal",
    distance_km=0.0,
    attenuation_db_per_km=0.0,
    bit_flip_probability=0.0,
):
    """
    Run a real E91 simulation and return a report dict shaped to match
    what gui2.py expects.

    The GUI always passes alice_seed == bob_seed == qber_seed (one
    "seed" field in the UI), so we just take alice_seed as the single
    seed for the whole run; bob_seed/qber_seed are accepted for
    signature compatibility but unused.
    """
    _warn_about_unmodeled_channel_params(
        channel_type, distance_km, attenuation_db_per_km, bit_flip_probability
    )

    data = integration.run_e91_pipeline(num_pairs=n, seed=alice_seed)

    alice_bits = data["alice_bits"]
    bob_bits = data["bob_bits"]
    qber = data["qber"]

    num_generated = data["num_generated"]
    num_key = data["num_key"]

    # No fiber-loss model here -> nothing is lost in flight.
    photons_sent = num_generated
    photons_received = num_generated
    photons_lost = 0
    channel_efficiency = 1.0
    transmission_efficiency = 1.0

    # E91's "Key pairs" ARE the matching-basis pairs (that's exactly
    # what classify_pairs() sifts them on), so basis agreement and
    # sifting efficiency are the same ratio here: how much of what was
    # generated survived sifting into usable key material.
    sifting_efficiency = (num_key / num_generated) if num_generated else 0.0
    basis_agreement = sifting_efficiency

    return {
        "photons_sent": photons_sent,
        "photons_received": photons_received,
        "photons_lost": photons_lost,
        "channel_efficiency": channel_efficiency,
        "transmission_efficiency": transmission_efficiency,
        "basis_agreement": basis_agreement,
        "sifting_efficiency": sifting_efficiency,
        "sifted_alice": alice_bits,
        "sifted_bob": bob_bits,
        "qber": qber,
        # Extra fields beyond what gui2.py reads today -- harmless to
        # include, and useful if the GUI grows a CHSH readout later.
        "chsh_s_value": data["chsh_s_value"],
        "chsh_pass": data["chsh_pass"],
        "num_chsh": data["num_chsh"],
        "num_discarded": data["num_discarded"],
    }


def _warn_about_unmodeled_channel_params(channel_type, distance_km, attenuation_db_per_km, bit_flip_probability):
    """Print a one-time note (per process) if the GUI's channel-loss
    inputs were set to something other than their no-op defaults, so
    it's clear those values aren't actually affecting the simulation."""
    global _UNMODELED_CHANNEL_WARNING_SHOWN
    if _UNMODELED_CHANNEL_WARNING_SHOWN:
        return
    non_default = (
        channel_type not in (None, "ideal")
        or float(distance_km or 0) != 0.0
        or float(attenuation_db_per_km or 0) != 0.0
        or float(bit_flip_probability or 0) != 0.0
    )
    if non_default:
        print(
            "[main.run_simulation] Note: channel_type/distance_km/"
            "attenuation_db_per_km/bit_flip_probability were provided but "
            "this project's E91 model has no fiber-loss/bit-flip channel "
            "model -- these inputs are accepted for GUI compatibility but "
            "have no physical effect on the simulation."
        )
        _UNMODELED_CHANNEL_WARNING_SHOWN = True


if __name__ == "__main__":
    report = run_simulation(n=2000, alice_seed=1, bob_seed=1, qber_seed=1,
                             channel_type="fiber", distance_km=10, attenuation_db_per_km=0.2)
    print()
    for k, v in report.items():
        if k in ("sifted_alice", "sifted_bob"):
            print(f"{k:22s} length={len(v)}")
        else:
            print(f"{k:22s} {v}")
