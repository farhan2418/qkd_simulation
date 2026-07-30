"""
analysis.py
===========
Everything that happens *after* Alice and Bob have publicly announced
their measurement bases (never their outcomes):

    09. Classify every pair as CHSH / Key / Discarded.
    10. Compute the four expectation values needed for CHSH.
    11. Compute the CHSH parameter S.
    12-13. Extract Alice's and Bob's raw keys.
    14. Compute the Quantum Bit Error Rate (QBER).
    15. Make the ACCEPT / ABORT security decision.
    16. Produce the final shared key (if accepted).
"""

import config


def classify_pairs(records):
    """
    Stage 04: classification.

    Every record already carries both bases (this is the "public basis
    announcement" -- outcomes are never touched here). We sort each pair
    into exactly one of three buckets, using only the basis names:

      * CHSH pairs: bases form one of config.CHSH_BASIS_PAIRS -> used
        only for the Bell test, never for the key.
      * Key pairs: bases form one of config.KEY_BASIS_PAIRS -> the
        angles coincide, so the singlet state gives (near) perfect
        anti-correlation, ideal for a secret bit.
      * Discarded: every other basis combination. Because Alice and Bob
        chose independently from 3 angles each, most combinations are
        neither a CHSH pair nor a matching pair, and carry no usable
        information for either the Bell test or the key -- they are
        the price of not coordinating bases in advance.
    """
    chsh_set = set(config.CHSH_BASIS_PAIRS)
    key_set = set(config.KEY_BASIS_PAIRS)

    chsh_pairs, key_pairs, discarded_pairs = [], [], []

    for r in records:
        combo = (r["alice_basis"], r["bob_basis"])
        if combo in chsh_set:
            chsh_pairs.append(r)
        elif combo in key_set:
            key_pairs.append(r)
        else:
            discarded_pairs.append(r)

    return chsh_pairs, key_pairs, discarded_pairs


def compute_expectation_values(chsh_pairs):
    """
    Stage 05a: for each of the four CHSH basis combinations, compute the
    empirical expectation value

        E(a, b) = < alice_outcome * bob_outcome >

    averaged over every pair that used that particular combination of
    bases. This is the experimentally measured analogue of the quantum
    prediction E(theta_a, theta_b) = -cos(theta_a - theta_b).
    """
    grouped = {combo: [] for combo in config.CHSH_BASIS_PAIRS}
    for r in chsh_pairs:
        combo = (r["alice_basis"], r["bob_basis"])
        grouped[combo].append(r)

    expectation_values = {}
    for combo, pairs in grouped.items():
        if len(pairs) == 0:
            expectation_values[combo] = 0.0
            continue
        products = [p["alice_outcome"] * p["bob_outcome"] for p in pairs]
        expectation_values[combo] = sum(products) / len(products)

    return expectation_values, grouped


def compute_chsh_s(expectation_values):
    """
    Stage 05b: combine the four expectation values into the CHSH
    combination:

        S_raw = E(A1,B1) - E(A1,B3) + E(A3,B1) + E(A3,B3)

    For the Ekert 0/45/90/135 degree scheme with the singlet-state
    correlation E(theta_a, theta_b) = -cos(theta_a - theta_b), this
    particular sign arrangement evaluates to approximately -2*sqrt(2)
    rather than +2*sqrt(2) -- i.e. it sits at the *other* end of the
    allowed quantum range. This is simply a labelling/sign-convention
    artifact of which angle we called "0" and which combination we
    summed with a plus vs a minus; it does not change the physics.

    What both local hidden variable theories AND quantum mechanics
    actually bound is the *magnitude* |S_raw|: classically |S_raw| <= 2,
    quantum mechanically |S_raw| <= 2*sqrt(2) ~= 2.828. So we report
    S = |S_raw| throughout, which is the quantity that should be
    compared against those bounds.
    """
    e_a1b1 = expectation_values[("A1", "B1")]
    e_a1b3 = expectation_values[("A1", "B3")]
    e_a3b1 = expectation_values[("A3", "B1")]
    e_a3b3 = expectation_values[("A3", "B3")]

    s_raw = e_a1b1 - e_a1b3 + e_a3b1 + e_a3b3
    s = abs(s_raw)
    return s, {
        "E(A1,B1)": e_a1b1,
        "E(A1,B3)": e_a1b3,
        "E(A3,B1)": e_a3b1,
        "E(A3,B3)": e_a3b3,
        "S_raw": s_raw,
    }


def extract_raw_keys(key_pairs):
    """
    Stage 06: turn the matching-basis pairs into Alice's and Bob's raw
    key bit strings.

    The singlet state is *anti*-correlated at equal angles (E = -1
    ideally), so Alice's outcome and Bob's outcome are (ideally) always
    opposite. We map:

        Alice's bit = 1 if her outcome was +1, else 0
        Bob's bit   = 1 if his outcome was -1, else 0   (i.e. flipped)

    so that, absent noise or eavesdropping, Alice's bit string and Bob's
    bit string come out identical -- that shared string is the raw key.
    Any place they *don't* match is a real, physical error (from noise
    or from an eavesdropper), which is exactly what the QBER stage
    measures.
    """
    alice_bits = []
    bob_bits = []
    used_pair_ids = []

    for r in key_pairs:
        a_bit = 1 if r["alice_outcome"] == 1 else 0
        b_bit = 1 if r["bob_outcome"] == -1 else 0
        alice_bits.append(a_bit)
        bob_bits.append(b_bit)
        used_pair_ids.append(r["pair_id"])

    return alice_bits, bob_bits, used_pair_ids


def compute_qber(alice_bits, bob_bits):
    """
    Stage 07: Quantum Bit Error Rate = fraction of raw-key bit positions
    where Alice's and Bob's bits disagree.

        QBER = (number of mismatched bits) / (total bits)

    A clean, unobserved E91 run has a small QBER caused only by
    imperfect equipment / channel noise. A significantly elevated QBER
    is the signature of an eavesdropper, because any intercept-resend
    attack necessarily introduces detectable errors (this is a direct
    consequence of the no-cloning theorem: Eve cannot measure and
    perfectly retransmit an unknown quantum state).
    """
    n = len(alice_bits)
    if n == 0:
        return 0.0, [], 0

    mismatches = [i for i in range(n) if alice_bits[i] != bob_bits[i]]
    qber = len(mismatches) / n
    return qber, mismatches, n


def security_decision(s_value, qber):
    """
    Stage 08: decide ACCEPT or ABORT using both signatures of
    eavesdropping/noise that E91 exposes:

      * CHSH check: S must clearly exceed the classical bound of 2.0.
        If S has dropped to (or below) 2, the correlations look exactly
        like something a local hidden variable / classical model could
        produce -- which is also exactly what an eavesdropper's
        intercept-resend attack degrades S towards. So a low S is
        treated as a Bell-test FAIL.
      * QBER check: the raw key error rate must stay at or below
        config.QBER_THRESHOLD. Too many mismatches between Alice's and
        Bob's supposedly-identical key bits again points to noise or,
        more worryingly, eavesdropping.

    Both checks must PASS for the protocol to ACCEPT and proceed to
    produce a final key; if either check FAILS, the protocol ABORTs and
    no key is used, exactly as a real QKD system must.
    """
    chsh_pass = s_value > (config.CHSH_CLASSICAL_BOUND + config.CHSH_MARGIN)
    qber_pass = qber <= config.QBER_THRESHOLD

    accept = chsh_pass and qber_pass

    return {
        "chsh_pass": chsh_pass,
        "qber_pass": qber_pass,
        "accept": accept,
    }
