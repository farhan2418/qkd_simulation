"""
e91.py
======
Core physics of the E91 protocol simulation.

This module is responsible for stages 1-8 of the protocol:

    1. Generate maximally entangled Bell (singlet) pairs.
    2. Randomly choose Alice's measurement basis for each pair.
    3. Randomly choose Bob's measurement basis for each pair.
    4. Measure both photons, respecting the quantum correlation of the
       singlet state.
    5. Optionally apply channel noise.
    6. Optionally simulate an intercept-resend eavesdropper (Eve).
    7. Record every measurement result (nothing is thrown away yet).
    8. Prepare the public basis announcement (values themselves stay
       secret -- that split is enforced structurally: outcomes and
       bases are stored in the same record, but only the *basis* fields
       are used again until the classification stage).

Everything is driven by a single NumPy random generator seeded from
config.RANDOM_SEED, so a run is fully reproducible.
"""

import numpy as np
import config


def singlet_correlation(theta_a_deg, theta_b_deg):
    """
    Quantum mechanical correlation predicted by the singlet state for
    analyser angles theta_a (Alice) and theta_b (Bob), in degrees.

        E(theta_a, theta_b) = -cos(theta_a - theta_b)

    E ranges from -1 (perfect anti-correlation, e.g. same angle) to +1
    (perfect correlation), and is what makes both the CHSH Bell test and
    the key-generation step of E91 work.
    """
    delta = np.radians(theta_a_deg - theta_b_deg)
    return -np.cos(delta)


def _sample_outcome_pair(rng, theta_a_deg, theta_b_deg):
    """
    Sample one pair of measurement outcomes (+1/-1 for Alice, +1/-1 for
    Bob) consistent with the singlet-state joint probability

        P(a, b | theta_a, theta_b) = 1/4 * (1 + a*b*E(theta_a, theta_b))

    Implementation: Alice's outcome is sampled uniformly at random (as
    required by quantum mechanics -- her marginal is always 50/50, no
    matter what Bob does), then Bob's outcome is sampled from the
    conditional distribution P(b | a) = 1/2 * (1 + a*b*E).
    """
    E = singlet_correlation(theta_a_deg, theta_b_deg)
    a = 1 if rng.random() < 0.5 else -1
    p_b_plus = 0.5 * (1 + a * E)  # P(b = +1 | a)
    b = 1 if rng.random() < p_b_plus else -1
    return a, b


def generate_pairs(num_pairs=None, seed=None):
    """
    Run the full generation + measurement stage of E91 for `num_pairs`
    entangled photon pairs, returning a list of per-pair dictionaries
    that record everything that happened to that pair: chosen bases,
    raw outcomes, whether noise or an eavesdropper touched it.

    Nothing is filtered or classified here -- that happens later, once
    bases have been publicly compared (stage 03/04). This function is
    the "laboratory" stage: it is exactly what the detectors saw.
    """
    if num_pairs is None:
        num_pairs = config.NUM_PAIRS
    if seed is None:
        seed = config.RANDOM_SEED

    rng = np.random.default_rng(seed)

    alice_basis_names = list(config.ALICE_BASES.keys())
    bob_basis_names = list(config.BOB_BASES.keys())

    records = []

    for pair_id in range(1, num_pairs + 1):
        # --- Stages 1-3: entangle, then each party independently and
        # randomly picks an analyser angle for this pair.
        a_name = alice_basis_names[rng.integers(0, len(alice_basis_names))]
        b_name = bob_basis_names[rng.integers(0, len(bob_basis_names))]
        theta_a = config.ALICE_BASES[a_name]
        theta_b = config.BOB_BASES[b_name]

        eve_present = rng.random() < config.EVE_PROBABILITY
        eve_basis_name = None

        if eve_present:
            # --- Stage 6: intercept-resend attack. Eve measures the
            # photon travelling toward Bob using a randomly chosen
            # basis of her own (from the same three angles Bob could
            # have used), then prepares a fresh photon in the state she
            # found and sends it on to Bob. This destroys the original
            # entanglement: Alice-Eve outcomes follow the singlet
            # correlation, and Eve-Bob outcomes follow the correlation
            # of the (now product, non-entangled) state Eve resent.
            eve_basis_name = bob_basis_names[rng.integers(0, len(bob_basis_names))]
            theta_e = config.BOB_BASES[eve_basis_name]

            a_outcome, e_outcome = _sample_outcome_pair(rng, theta_a, theta_e)
            # Bob now measures the photon Eve resent (prepared in the
            # eigenstate Eve found, i.e. a definite, non-entangled
            # state along theta_e). Bob's outcome correlates with Eve's
            # preparation basis exactly like a classical polariser:
            # correlation -cos(theta_e - theta_b), same functional form.
            _, b_outcome = _sample_outcome_pair(rng, theta_e, theta_b)
        else:
            a_outcome, b_outcome = _sample_outcome_pair(rng, theta_a, theta_b)

        # --- Stage 5: channel noise, applied after measurement/resend,
        # modelled as a random bit-flip on Bob's detector outcome.
        noise_applied = rng.random() < config.NOISE_PROBABILITY
        if noise_applied:
            b_outcome = -b_outcome

        records.append({
            "pair_id": pair_id,
            "alice_basis": a_name,
            "alice_angle": theta_a,
            "bob_basis": b_name,
            "bob_angle": theta_b,
            "alice_outcome": a_outcome,
            "bob_outcome": b_outcome,
            "noise_applied": noise_applied,
            "eve_present": eve_present,
            "eve_basis": eve_basis_name,
        })

    return records
