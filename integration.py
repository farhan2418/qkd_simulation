"""
integration.py
===============
Bridges this E91 simulator to downstream modules (sifting / QBER /
error-correction / privacy-amplification, owned by someone else).

Scope split:

    THIS module's job (E91 simulation)
        entanglement generation -> measurement -> public basis reveal
        -> classification (CHSH pairs / Key pairs / Discarded)
        -> CHSH Bell test
        -> raw (unfiltered) Alice/Bob key bit strings
        -> QBER computation on the raw key

    DOWNSTREAM module's job (sifting / QBER, someone else's code)
        Security decision (using CHSH and QBER), error correction,
        privacy amplification, etc. The final ACCEPT/ABORT of the whole
        protocol needs both the CHSH result and the QBER check, which
        happens downstream.

Everything is returned as plain NumPy arrays (no custom classes, no
pandas) since that is the format the sifting/QBER module expects.
"""

import numpy as np

import config
import e91
import analysis


def run_e91_pipeline(num_pairs=None, seed=None):
    """
    Run entanglement generation, measurement, classification, and the
    CHSH Bell test. Returns a flat dict of NumPy arrays / scalars ready
    to hand to a downstream sifting/QBER module.

    Returned dict keys
    -------------------
    RAW (every generated pair, nothing filtered -- use this if the
    downstream module wants to do its own basis-sifting from scratch):
        raw_pair_id          int64   (N,)
        raw_alice_basis      <U2     (N,)   e.g. 'A1'
        raw_alice_angle_deg  float64 (N,)
        raw_bob_basis        <U2     (N,)   e.g. 'B1'
        raw_bob_angle_deg    float64 (N,)
        raw_alice_outcome    int8    (N,)   +1 / -1
        raw_bob_outcome      int8    (N,)   +1 / -1
        raw_noise_applied    bool    (N,)
        raw_eve_present      bool    (N,)

    KEY (already-sifted matching-basis pairs -- the raw key material):
        key_pair_id          int64   (K,)
        key_alice_basis      <U2     (K,)
        key_bob_basis        <U2     (K,)
        alice_bits            int8    (K,)   0/1, RAW/unfiltered by QBER
        bob_bits               int8    (K,)   0/1, RAW/unfiltered by QBER
        (alice_bits[i] and bob_bits[i] refer to the same pair,
         key_pair_id[i], and are already index-aligned.)

    CHSH (already-sifted non-matching-basis pairs -- the Bell-test
    material):
        chsh_pair_id          int64   (C,)
        chsh_alice_basis      <U2     (C,)
        chsh_bob_basis        <U2     (C,)
        chsh_alice_outcome    int8    (C,)   +1 / -1
        chsh_bob_outcome      int8    (C,)   +1 / -1
        chsh_s_value          float   scalar, the measured CHSH parameter S
        chsh_classical_bound  float   scalar, config.CHSH_CLASSICAL_BOUND
        chsh_margin           float   scalar, config.CHSH_MARGIN
        chsh_pass             bool    scalar, S > (classical_bound + margin)
                                       *** CHSH-only signal. NOT the full
                                       ACCEPT/ABORT decision -- that also
                                       needs the downstream QBER check. ***
        qber                  float   scalar, Quantum Bit Error Rate

    COUNTS (bookkeeping, all Python ints):
        num_generated, num_chsh, num_key, num_discarded

    Parameters
    ----------
    num_pairs, seed : optional overrides of config.NUM_PAIRS /
        config.RANDOM_SEED, passed straight through to e91.generate_pairs.
    """
    # --- Physics: generate + measure every pair. ---------------------
    records = e91.generate_pairs(num_pairs=num_pairs, seed=seed)

    # --- Public basis reveal + classification (sifting into CHSH /
    # Key / Discarded groups, using basis labels only). ---------------
    chsh_pairs, key_pairs, discarded_pairs = analysis.classify_pairs(records)

    # --- CHSH Bell test. ----------------------------------------------
    expectation_values, _grouped = analysis.compute_expectation_values(chsh_pairs)
    s_value, _components = analysis.compute_chsh_s(expectation_values)
    chsh_pass = bool(s_value > (config.CHSH_CLASSICAL_BOUND + config.CHSH_MARGIN))

    # --- Raw key extraction (Alice's/Bob's bit strings, unfiltered --
    # no QBER-based error removal happens here; that's downstream). ---
    alice_bits, bob_bits, key_pair_ids = analysis.extract_raw_keys(key_pairs)

    # --- QBER computation. --------------------------------------------
    qber, _mismatches, _n = analysis.compute_qber(list(alice_bits), list(bob_bits))

    out = {}

    # ---- RAW: every generated pair, nothing filtered. ----------------
    out["raw_pair_id"] = np.array([r["pair_id"] for r in records], dtype=np.int64)
    out["raw_alice_basis"] = np.array([r["alice_basis"] for r in records], dtype="<U2")
    out["raw_alice_angle_deg"] = np.array([r["alice_angle"] for r in records], dtype=np.float64)
    out["raw_bob_basis"] = np.array([r["bob_basis"] for r in records], dtype="<U2")
    out["raw_bob_angle_deg"] = np.array([r["bob_angle"] for r in records], dtype=np.float64)
    out["raw_alice_outcome"] = np.array([r["alice_outcome"] for r in records], dtype=np.int8)
    out["raw_bob_outcome"] = np.array([r["bob_outcome"] for r in records], dtype=np.int8)
    out["raw_noise_applied"] = np.array([r["noise_applied"] for r in records], dtype=bool)
    out["raw_eve_present"] = np.array([r["eve_present"] for r in records], dtype=bool)

    # ---- KEY: sifted matching-basis pairs + raw key bits. -------------
    out["key_pair_id"] = np.array(key_pair_ids, dtype=np.int64)
    out["key_alice_basis"] = np.array([r["alice_basis"] for r in key_pairs], dtype="<U2")
    out["key_bob_basis"] = np.array([r["bob_basis"] for r in key_pairs], dtype="<U2")
    out["alice_bits"] = np.array(alice_bits, dtype=np.int8)
    out["bob_bits"] = np.array(bob_bits, dtype=np.int8)

    # ---- CHSH: sifted non-matching-basis pairs + Bell test result. ----
    out["chsh_pair_id"] = np.array([r["pair_id"] for r in chsh_pairs], dtype=np.int64)
    out["chsh_alice_basis"] = np.array([r["alice_basis"] for r in chsh_pairs], dtype="<U2")
    out["chsh_bob_basis"] = np.array([r["bob_basis"] for r in chsh_pairs], dtype="<U2")
    out["chsh_alice_outcome"] = np.array([r["alice_outcome"] for r in chsh_pairs], dtype=np.int8)
    out["chsh_bob_outcome"] = np.array([r["bob_outcome"] for r in chsh_pairs], dtype=np.int8)
    out["chsh_s_value"] = float(s_value)
    out["chsh_classical_bound"] = float(config.CHSH_CLASSICAL_BOUND)
    out["chsh_margin"] = float(config.CHSH_MARGIN)
    out["chsh_pass"] = chsh_pass
    out["qber"] = qber

    # ---- Counts. --------------------------------------------------
    out["num_generated"] = len(records)
    out["num_chsh"] = len(chsh_pairs)
    out["num_key"] = len(key_pairs)
    out["num_discarded"] = len(discarded_pairs)

    return out


def save_integration_data(path, data=None, **run_kwargs):
    """
    Run the pipeline (unless `data` is already provided) and save every
    array/scalar to a single .npz file at `path`, so the downstream
    module can load it with one line:

        import numpy as np
        d = np.load("e91_integration_data.npz", allow_pickle=True)
        alice_bits = d["alice_bits"]
        bob_bits = d["bob_bits"]
        chsh_pass = bool(d["chsh_pass"])
        ...

    Returns the dict that was saved.
    """
    if data is None:
        data = run_e91_pipeline(**run_kwargs)
    np.savez(path, **data)
    return data


if __name__ == "__main__":
    # Quick manual check: run the pipeline standalone and print a
    # summary of every array so it's easy to sanity-check shapes/dtypes
    # before handing this off.
    data = run_e91_pipeline()

    print("E91 -> integration data")
    print("=" * 70)
    print(f"num_generated : {data['num_generated']}")
    print(f"num_chsh      : {data['num_chsh']}")
    print(f"num_key       : {data['num_key']}")
    print(f"num_discarded : {data['num_discarded']}")
    print()
    print(f"CHSH S value       : {data['chsh_s_value']:.3f}")
    print(f"CHSH classical bnd : {data['chsh_classical_bound']} (+margin {data['chsh_margin']})")
    print(f"CHSH pass          : {data['chsh_pass']}")
    print()
    for key, value in data.items():
        if isinstance(value, np.ndarray):
            print(f"{key:22s} shape={value.shape} dtype={value.dtype}")

    out_path = "e91_integration_data.npz"
    save_integration_data(out_path, data=data)
    print()
    print(f"Saved to {out_path}")
