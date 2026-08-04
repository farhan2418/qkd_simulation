"""
Mock data generator for testing reconciliation.py in isolation.

Produces several (x_alice, y_bob, qber) test cases at different block
sizes and error rates, saved as .npz files so they can be loaded without
needing to re-run the protocol/sifting stages.

Usage:
    python3 generate_mock_data.py
    # then, separately:
    import numpy as np
    from reconciliation import reconcile
    data = np.load("mock_data/case_qber03_n1200.npz")
    result = reconcile(data["x_alice"], data["y_bob"], qber=float(data["qber"]),
                        d_v=3, d_c=6, verify_bits=20, seed=0)
    print(result["success"], np.array_equal(result["x_hat"], data["x_alice"]))
"""

import os
import numpy as np
from pipeline import simulate_sifted_pair

OUT_DIR = "mock_data"


def make_case(n, qber, seed, name=None):
    x_alice, y_bob = simulate_sifted_pair(n, qber, seed=seed)
    actual_flips = int(np.sum(x_alice != y_bob))
    fname = name or f"case_qber{int(qber*100):02d}_n{n}.npz"
    path = os.path.join(OUT_DIR, fname)
    np.savez(path, x_alice=x_alice, y_bob=y_bob, qber=qber, n=n, seed=seed)
    print(f"  saved {path}  (n={n}, qber={qber}, actual flips={actual_flips})")
    return path


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Generating mock reconciliation test cases...")

    # A spread of block sizes and QBER values, all reproducible via seed
    cases = [
        (30,   0.10, 7),     # tiny, human-inspectable
        (200,  0.05, 1),     # small, fast to debug
        (1200, 0.01, 10),    # low QBER -> high code rate
        (1200, 0.03, 11),    # moderate QBER
        (1200, 0.07, 12),    # high QBER -> low code rate
        (1200, 0.15, 13),    # stress case: above typical secure QBER threshold,
                              # useful for testing your abort/discard logic
        (5000, 0.03, 20),    # larger block, same QBER as a mid-size case
    ]

    for n, qber, seed in cases:
        make_case(n, qber, seed)

    print("\nDone. Load any case with:")
    print('  data = np.load("mock_data/<filename>.npz")')
    print('  x_alice, y_bob, qber = data["x_alice"], data["y_bob"], float(data["qber"])')