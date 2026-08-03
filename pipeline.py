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

from privacy_amplification import (
    privacy_amplify,
    toeplitz_hash,
)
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


def chunk_key(bits, block_n):

    """
    Split a long key into blocks of size block_n, discarding any leftover
    bits that don't fit into a full block.
    """

    L = len(bits)
    blocks = []
    pad_len = 0

    for start in range(0, L, block_n):
        chunk = bits[start:start + block_n]
        if len(chunk) < block_n:
            pad_len = block_n - len(chunk)

            chunk = np.concatenate([chunk, np.zeros(pad_len, dtype=np.uint8)])\

        blocks.append(chunk)

    return blocks, pad_len


def reconcile_stream(x_alice, y_bob, qber, block_n=1200, verify_bits=20, seed=0, verbose=True):
    """
    Reconcile an arbitrary-length sifted key by splitting it into fixed
    block_n-sized chunks (padding only the last one), reconciling each
    chunk independently, and stitching the successful chunks back
    together
    """

    assert len(x_alice) == len(y_bob)
    L = len(x_alice)

    d_v, d_c = pick_ldpc_degrees(block_n, qber)

    alice_blocks, pad_len = chunk_key(x_alice, block_n)
    bob_blocks, _ = chunk_key(y_bob, block_n)

    n_blocks = len(alice_blocks)
    reconciled_chunks = []
    alice_chunks = []
    total_leak_bits = 0
    block_results = []

    for i in range(n_blocks):
        is_last = (i == n_blocks - 1)
        real_len = block_n - pad_len if is_last else block_n

        r = reconcile(alice_blocks[i], bob_blocks[i], qber,
                      d_v=d_v, d_c=d_c, verify_bits=verify_bits, seed=seed + i)
        block_results.append({"index": i, "success": r["success"],
                              "bp_converged": r["bp_converged"], "verified": r["verified"]})
        if r["success"]:
            x_hat = r["x_hat"][:real_len]  # discard any padding bits
            reconciled_chunks.append(x_hat)
            alice_chunks.append(alice_blocks[i][:real_len])
            total_leak_bits += r["leak_bits"]

        elif verbose:
            print(f"  block {i}: FAILED (bp_converged={r['bp_converged']}, "
                  f"verified={r['verified']}) -> discarded")
    reconciled_key = np.concatenate(reconciled_chunks) if reconciled_chunks else np.zeros(0, dtype=np.uint8)

    alice_reconciled_key = (np.concatenate(alice_chunks) if alice_chunks
                             else np.zeros(0, dtype=np.uint8))

    if verbose:
        n_ok = sum(b["success"] for b in block_results)
        print(f"[Reconciliation/stream] key length={L}, block_n={block_n}, "
              f"blocks={n_blocks} ({n_ok} succeeded, {n_blocks - n_ok} discarded), "
              f"code (d_v={d_v}, d_c={d_c}), reconciled length={len(reconciled_key)}, "
              f"total leak={total_leak_bits} bits")

    return {
        "reconciled_key": reconciled_key,
        "alice_reconciled_key": alice_reconciled_key,
        "leak_bits": total_leak_bits,
        "block_results": block_results,
        "n_blocks": n_blocks,
        "n_blocks_succeeded": sum(b["success"] for b in block_results),
        "d_v": d_v,
        "d_c": d_c,
        "pad_len": pad_len,
    }

def run_pipeline_stream(x_alice, y_bob, qber, block_n = 1200,
                         epsilon_pa = 1e-10, extra_margin_bits = 64, seed = 0, verbose = True):
    """
    Full pipeline for an arbitrary-length sifted key
    """
    recon = reconcile_stream(x_alice, y_bob, qber, block_n=block_n,
                              verify_bits=20, seed=seed, verbose=verbose)
    reconciled_key = recon["reconciled_key"]

    if len(reconciled_key) == 0:
        if verbose:
            print("All blocks failed -> no reconciled key material, aborting.")
        return {"success": False, "stage_failed": "reconciliation", **recon}
    rng = np.random.default_rng(seed + 100)

    final_key_bob, pa_seed = privacy_amplify(
        reconciled_key, recon["leak_bits"],
        epsilon = epsilon_pa, extra_margin_bits = extra_margin_bits, rng = rng
    )

    alice_reconciled_key = recon["alice_reconciled_key"]

    final_key_alice = (toeplitz_hash(alice_reconciled_key, len(final_key_bob), pa_seed)
                    if len(final_key_bob) else np.zeros(0, dtype=np.uint8))

    keys_match = bool(np.array_equal(final_key_alice, final_key_bob))

    if verbose:
        print(f"[Privacy Amplification] input={len(reconciled_key)} bits, "
              f"leak={recon['leak_bits']} bits, epsilon={epsilon_pa:.0e}, "
              f"output={len(final_key_bob)} bits, Alice/Bob final keys match={keys_match}")
 
    return {
        "success": keys_match and len(final_key_bob) > 0,
        "original_length": len(x_alice),
        "qber": qber,
        "block_n": block_n,
        "n_blocks": recon["n_blocks"],
        "n_blocks_succeeded": recon["n_blocks_succeeded"],
        "leak_bits": recon["leak_bits"],
        "final_key_length": len(final_key_bob),
        "keys_match": keys_match,
        "final_key_alice": final_key_alice,
        "final_key_bob": final_key_bob,
    }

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


sweep_test = False  # set True to run a QBER sweep test when executing this file
if __name__ == "__main__":
    print("=== Single run ===")

    # use this to test a single run of the pipeline with a given QBER and arbitrary-length sifted key
    x_alice, y_bob = simulate_sifted_pair(3241, 0.08, seed=42)
    result = run_pipeline_stream(x_alice, y_bob, 0.08, block_n=1200, seed=42)
