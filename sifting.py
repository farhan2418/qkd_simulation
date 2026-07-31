import numpy as np

from utils import validate_inputs


def sift(
    alice_bits,
    alice_basis,
    bob_bits,
    bob_basis,
    detection_mask,
):
    """
    Perform basis reconciliation.
    """

    validate_inputs(
        alice_bits,
        alice_basis,
        bob_bits,
        bob_basis,
        detection_mask,
    )

    matching_mask = (
        (alice_basis == bob_basis)
        &
        detection_mask
    )

    matching_indices = np.where(matching_mask)[0]

    discarded_indices = np.where(~matching_mask)[0]

    sifted_alice = alice_bits[matching_mask]

    sifted_bob = bob_bits[matching_mask]

    efficiency = len(sifted_alice) / len(alice_bits)

    return (
        sifted_alice,
        sifted_bob,
        matching_indices,
        efficiency,
    )