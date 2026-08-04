"""
config.py
=========
Central configuration for the E91 Quantum Key Distribution simulator.

Every tunable parameter of the experiment lives here so that a run can be
reproduced exactly (given the same RANDOM_SEED) and so that a reader can see,
in one place, every choice that shapes the protocol run.
"""

# ---------------------------------------------------------------------------
# Experiment size and reproducibility
# ---------------------------------------------------------------------------

# Number of entangled photon pairs Alice and Bob's source generates. E91
# needs many pairs because roughly half are "wasted" on the CHSH Bell test
# and only pairs measured in matching bases become key material.
NUM_PAIRS = 15000

# Seed for NumPy's random generator. Using a fixed seed makes the entire
# run -- entanglement generation, basis choices, noise, eavesdropping --
# perfectly reproducible. Change it to explore a different random run.
RANDOM_SEED = 42

# ---------------------------------------------------------------------------
# The entangled state
# ---------------------------------------------------------------------------

# E91 was originally proposed using the singlet state, |Psi-> = (|01> -
# |10>) / sqrt(2). It is "maximally entangled" (measuring one particle
# fully determines what the other particle's outcome distribution looks
# like) and rotationally invariant, meaning the strength of the
# correlation between Alice's and Bob's outcomes depends only on the
# *difference* between their analyser angles, not on the angles
# themselves. This is what makes it useful for both key generation
# (choose the same angle -> perfect anti-correlation) and Bell testing
# (choose different angles -> partial correlation that violates the CHSH
# inequality classically-impossible amounts).
BELL_STATE_NAME = "|Psi-> singlet state = (|01> - |10>) / sqrt(2)"

# Quantum mechanical correlation function for the singlet state, measured
# with spin/polarisation analysers at angles theta_a (Alice) and theta_b
# (Bob), given in degrees:
#
#     E(theta_a, theta_b) = -cos(theta_a - theta_b)
#
# This lives here as a documented constant; the actual function is
# implemented in e91.py so it can be imported alongside the geometry.

# ---------------------------------------------------------------------------
# Measurement bases (Ekert 1991 three-angle scheme)
# ---------------------------------------------------------------------------

# Alice randomly picks one of three analyser angles for every pair.
ALICE_BASES = {
    "A1": 0.0,
    "A2": 45.0,
    "A3": 90.0,
}

# Bob randomly picks one of three analyser angles for every pair.
BOB_BASES = {
    "B1": 45.0,
    "B2": 90.0,
    "B3": 135.0,
}

# Two of Bob's angles coincide with two of Alice's angles (45 degrees and
# 90 degrees). When both parties happen to have chosen a coinciding
# angle, the singlet state guarantees a perfectly (anti-)correlated
# outcome -- ideal for building a shared secret key.
KEY_BASIS_PAIRS = [("A2", "B1"), ("A3", "B2")]

# The remaining four basis combinations, where Alice's and Bob's angles
# never coincide, are exactly the four combinations Ekert selected to
# reproduce the CHSH form of Bell's inequality.
CHSH_BASIS_PAIRS = [("A1", "B1"), ("A1", "B3"), ("A3", "B1"), ("A3", "B3")]

# ---------------------------------------------------------------------------
# Channel imperfections
# ---------------------------------------------------------------------------

# Probability that a given pair suffers depolarising channel noise, model
# as a random flip of Bob's measured outcome. Represents realistic fibre
# / free-space channel imperfection, unrelated to eavesdropping.
NOISE_PROBABILITY = 0.02

# Probability that a given pair is intercepted by an eavesdropper (Eve)
# performing an intercept-resend attack: Eve measures Alice's photon in a
# randomly chosen basis of her own and forwards a freshly prepared
# photon to Bob based on what she found. This necessarily disturbs the
# entangled state, which both raises the QBER and lowers the observed
# CHSH parameter S -- that is precisely how E91 detects eavesdropping.
# Set to 0.0 to simulate a clean, eavesdropper-free channel.
EVE_PROBABILITY = 0.0

# ---------------------------------------------------------------------------
# Security thresholds
# ---------------------------------------------------------------------------

# Any local-hidden-variable (i.e. classical, non-quantum) theory obeys
# S <= 2. Genuine quantum entanglement can reach up to 2*sqrt(2) ~=
# 2.828 (Tsirelson's bound). We require S to clear the classical bound
# by a small margin to call the Bell test "passed".
CHSH_CLASSICAL_BOUND = 2.0
CHSH_MARGIN = 0.05  # how far above 2.0 we require S to be

# Commonly cited QBER security threshold for BB84 / E91-style protocols.
# Above this, an eavesdropper could plausibly have enough information
# about the key that privacy amplification cannot guarantee secrecy.
QBER_THRESHOLD = 0.11
