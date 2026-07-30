"""
End-to-end pipeline: Reconciliation (LDPC) -> Privacy Amplification (Toeplitz).

Assumes sifting and QBER estimation have already happened upstream, so
the inputs here are:
  - x_alice: Alice's sifted key    (numpy uint8 array, shape (n,))
  - y_bob:   Bob's sifted key      (numpy uint8 array, shape (n,), noisy)
  - qber_est: the estimated QBER from the QBER-estimation stage (float)

Storage / representation choice
--------------------------------
Sifted keys are represented as flat numpy uint8 arrays (values 0/1),
one array per block. This is the natural choice in Python because:
  - it plugs directly into vectorized bitwise ops (XOR, matrix mult mod 2)
  - it's what pyldpc / scipy expect for matrix-vector products
  - it serializes trivially (np.save/np.load, or packbits for compact
    storage/transmission -- 8x smaller on disk/wire than one-byte-per-bit)
  - a "block" granularity (e.g. n = 1000-10000 bits) matches how real
    reconciliation/PA operate: one LDPC codeword length at a time, so
    blocks are independent units you can retry/discard without touching
    the rest of the key stream.
"""

import numpy as np

from privacy_amplification import privacy_amplify
from reconciliation import choose_code_rate, reconcile


def simulate_sifted_pair(n, qber, seed=0):
    """
    Stand-in for the upstream sifting/QBER stage: produces a sifted key
    pair with independent bit-flip errors at rate qber (BSC model),
    exactly like what BB84/E91 sifting would hand off.
    """
    rng = np.random.default_rng(seed)
    x_alice = rng.integers(0, 2, size=n, dtype=np.uint8)
    flips = rng.random(n) < qber
    y_bob = x_alice.copy()
    y_bob[flips] ^= 1
    return x_alice, y_bob

def pick_ldpc_degrees(n, qber):
    """
    Translate a target code rate (from the QBER) into a (d_v, d_c) pair
    that (a) satisfies pyldpc's constraint that d_c must divide n, and
    (b) gives real margin below the Shannon-limit-derived target rate.
    A small fixed menu of options keeps this simple and predictable.

    NOTE: regular LDPC codes with very high check-degree (d_c) built by
    pyldpc's simple random construction tend to have poor girth (many
    short cycles) at this block length, which makes min-sum decoding
    fail to converge even when there's enough parity information in
    principle. We cap d_c at 16 to stay in the range that reliably
    converges for a *regular* code; reaching rates above ~0.85 in
    practice needs an irregular degree distribution (density-evolution
    optimized), which is a natural next improvement but out of scope
    for this proof-of-concept.
    """
    target_R = choose_code_rate(qber)
    options = [(3, 16), (3, 15), (3, 12), (3, 9), (3, 6), (3, 4),
               (4, 16), (4, 12), (4, 8),
               (5, 15), (5, 10)]
    feasible = [(dv, dc, 1 - dv / dc) for dv, dc in options if n % dc == 0]
    if not feasible:
        raise ValueError(f"No (d_v, d_c) option divides n={n}; pick a different block size.")

    # Prefer the highest rate that is still <= target_R (real margin below
    # the Shannon limit, never above it). If the target is so low that no
    # option qualifies, fall back to the most conservative (lowest-rate)
    # option available, rather than accidentally picking a high rate.
    below_target = [f for f in feasible if f[2] <= target_R]
    if below_target:
        d_v, d_c, _ = max(below_target, key=lambda f: f[2])
    else:
        d_v, d_c, _ = min(feasible, key=lambda f: f[2])
    return d_v, d_c


def run_recon_amplify_pipeline(n=1200, qber=0.03, epsilon_pa=1e-10, extra_margin_bits=64, seed=0, verbose=True):
    x_alice, y_bob = simulate_sifted_pair(n, qber, seed=seed)

    d_v, d_c = pick_ldpc_degrees(n, qber)
    recon = reconcile(x_alice, y_bob, qber, d_v=d_v, d_c=d_c, verify_bits=20, seed=seed)

    if verbose:
        print(f"[Reconciliation] code (d_v={d_v}, d_c={d_c}), rate={recon['code_rate']:.3f}, "
              f"BP converged={recon['bp_converged']} in {recon['iterations']} iters, "
              f"verified={recon['verified']}, leak={recon['leak_bits']} bits")

    if not recon["success"]:
        if verbose:
            print("Reconciliation FAILED (BP didn't converge or verification mismatch) -> block discarded.")
        return {"success": False, "stage_failed": "reconciliation"}

    rng = np.random.default_rng(seed + 100)
    final_key, pa_seed = privacy_amplify(
        recon["x_hat"], recon["leak_bits"],
        epsilon=epsilon_pa, extra_margin_bits=extra_margin_bits, rng=rng
    )

    # Alice independently hashes HER OWN reconciled key (x_alice) with the
    # same public seed; if reconciliation succeeded, this must match.
    from privacy_amplification import toeplitz_hash
    alice_final_key = toeplitz_hash(x_alice, len(final_key), pa_seed) if len(final_key) else np.zeros(0, dtype=np.uint8)

    keys_match = bool(np.array_equal(final_key, alice_final_key))

    if verbose:
        print(f"[Privacy Amplification] input={n} bits, leak={recon['leak_bits']} bits, "
              f"epsilon={epsilon_pa:.0e}, output={len(final_key)} bits, "
              f"Alice/Bob final keys match={keys_match}")

    return {
        "success": recon["success"] and keys_match and len(final_key) > 0,
        "sifted_length": n,
        "qber": qber,
        "code_rate": recon["code_rate"],
        "leak_bits": recon["leak_bits"],
        "final_key_length": len(final_key),
        "keys_match": keys_match,
        "final_key_alice": alice_final_key,
        "final_key_bob": final_key,
    }

sweep_test = False  # set True to run a QBER sweep test when executing this file
if __name__ == "__main__":
    print("=== Single run ===")
    result = run_recon_amplify_pipeline(n=1200, qber=0.03, seed=1)
    print()
    if sweep_test:
        print("=== QBER sweep ===")
        for qber in [0.01, 0.02, 0.03, 0.05, 0.07, 0.09]:
            r = run_recon_amplify_pipeline(n=1200, qber=qber, seed=42, verbose=False)
            status = "OK " if r["success"] else "FAIL"
            print(f"QBER={qber:.2f} | {status} | rate={r.get('code_rate', float('nan')):.3f} | "
                f"leak={r.get('leak_bits', 'NA')} | final_key_len={r.get('final_key_length', 0)} | "
                f"keys_match={r.get('keys_match', False)}")