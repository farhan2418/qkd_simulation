"""
qber.py
--------

Quantum Bit Error Rate (QBER) estimation for the BB84 protocol.

A random subset of the sifted key is publicly revealed,
compared, and discarded. The remaining key is forwarded
to the next stage of the protocol.

Author: Mihir Patil
"""

import numpy as np

from utils import validate_inputs


def estimate_qber(
    sifted_alice: np.ndarray,
    sifted_bob: np.ndarray,
    seed: int | None = None,
    sample_size: int | None = None,
):
    """
    Estimate the Quantum Bit Error Rate (QBER).

    Parameters
    ----------
    sifted_alice : np.ndarray
        Alice's sifted key.

    sifted_bob : np.ndarray
        Bob's sifted key.

    seed : int or None
        Random seed for reproducibility.

    sample_size : int or None
        Number of bits used for QBER estimation.
        If None, half of the sifted key is used.

    Returns
    -------
    qber : float
        Estimated Quantum Bit Error Rate.

    alice_remaining : np.ndarray
        Alice's remaining key after removing sampled bits.

    bob_remaining : np.ndarray
        Bob's remaining key after removing sampled bits.

    sample_indices : np.ndarray
        Indices chosen for QBER estimation.

    error_count : int
        Number of detected errors.
    """

    validate_inputs(
        sifted_alice,
        sifted_bob,
    )

    key_length = len(sifted_alice)

    if key_length == 0:
        raise ValueError("Sifted key is empty.")

    if sample_size is None:
        sample_size = key_length // 2

    if sample_size <= 0:
        raise ValueError("Sample size must be greater than zero.")

    if sample_size > key_length:
        raise ValueError("Sample size exceeds sifted key length.")

    rng = np.random.default_rng(seed)

    # ----------------------------------------------------
    # Randomly select sample bits
    # ----------------------------------------------------

    sample_indices = np.sort(
        rng.choice(
            key_length,
            size=sample_size,
            replace=False
        )
    )

    alice_sample = sifted_alice[sample_indices]
    bob_sample = sifted_bob[sample_indices]

    # ----------------------------------------------------
    # Compute errors
    # ----------------------------------------------------

    errors = alice_sample != bob_sample

    error_count = np.sum(errors)

    qber = error_count / sample_size

    # ----------------------------------------------------
    # Remove revealed bits
    # ----------------------------------------------------

    keep_mask = np.ones(key_length, dtype=bool)
    keep_mask[sample_indices] = False

    alice_remaining = sifted_alice[keep_mask]
    bob_remaining = sifted_bob[keep_mask]

    return (
        qber,
        alice_remaining,
        bob_remaining,
        sample_indices,
        error_count,
    )
