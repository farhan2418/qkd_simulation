# The E91 Protocol, Step by Step

E91, proposed by Artur Ekert in 1991, is a quantum key distribution
(QKD) protocol that derives its security from quantum entanglement and
a violation of Bell's inequality, rather than (as in BB84) from the
no-cloning theorem applied to single photons directly. Both ideas are
closely related, but E91's use of a Bell test gives it a distinctive,
self-contained way to certify that no eavesdropper has touched the
channel.

## 1. Entanglement generation

A source prepares pairs of photons in the singlet Bell state:

```
|Psi-> = (|01> - |10>) / sqrt(2)
```

One photon of each pair is sent to Alice, the other to Bob. The
singlet state is rotationally symmetric: no matter what angle you
measure it at, each individual photon's outcome is completely random
(50/50). What's special is the *joint* statistics between the two
photons, which depend only on the angle difference between Alice's and
Bob's analysers.

## 2–4. Random basis choice and measurement

Independently, for every pair, Alice randomly picks one of three
analyser angles (0°, 45°, 90°) and Bob randomly picks one of three
analyser angles (45°, 90°, 135°). Each measures their photon and
records a result of +1 or -1. Nobody communicates yet.

## 5–6. Channel noise and eavesdropping (optional)

Real channels are not perfect. This simulator can model:

- **Noise**: a small, fixed probability that Bob's detector outcome
  gets randomly flipped, unrelated to any eavesdropper.
- **Eavesdropping**: a probability that an intercept-resend attacker,
  Eve, measures the photon en route to Bob in her own randomly chosen
  basis and forwards a freshly prepared photon based on what she
  found. Because Eve cannot know Alice's chosen basis in advance, and
  because quantum states cannot be perfectly cloned, this attack
  unavoidably introduces extra disturbance into the correlations Bob
  and Alice will later observe.

## 7–8. Recording and public basis announcement

Every measurement (basis + outcome) is logged privately by its owner.
Then, over a public but authenticated classical channel, Alice and Bob
announce *only* which basis they used for each pair index. The
outcomes themselves are never announced, at any point in the protocol.

## 9. Classification

Now that bases are public, each pair is sorted, using only its basis
labels, into one of three groups:

- **CHSH pairs** — basis combinations where Alice's and Bob's angles
  never coincide: (A1,B1), (A1,B3), (A3,B1), (A3,B3). Used only for
  the Bell test.
- **Key pairs** — basis combinations where the angles coincide:
  (A2,B1) at 45°, (A3,B2) at 90°. Used only for the secret key.
- **Discarded** — every other combination (e.g. A1 paired with B2).
  These carry no usable correlation for either purpose.

## 10–11. The CHSH Bell test

For each of the four CHSH basis combinations, Alice and Bob compute
the expectation value of the product of their outcomes,
`E = <a*b>`, averaged over every pair that used that combination. They
combine the four values into the CHSH parameter:

```
S = E(A1,B1) - E(A1,B3) + E(A3,B1) + E(A3,B3)
```

Any theory where each photon secretly carries a predetermined answer
for every possible measurement angle (a "local hidden variable"
theory) is mathematically constrained to give `S <= 2`. Quantum
mechanics, for the singlet state and these angles, predicts `S`
approaching `2*sqrt(2) ≈ 2.828`. A measured `S` clearly above 2 is
direct evidence of genuine, undisturbed entanglement.

## 12–13. Key generation

For the key pairs, the singlet state's perfect anti-correlation at
matching angles means Alice's and Bob's outcomes should always be
opposite. Alice converts her outcomes to bits directly; Bob converts
his using the opposite convention, so that — absent noise or
eavesdropping — their two bit strings come out identical. That shared
string is the raw key.

## 14. QBER

Alice and Bob (in a real deployment, by sacrificing/comparing a
subset, or here, for teaching purposes, the whole raw key) compare
their bit strings and count how many positions disagree. The fraction
of mismatches is the Quantum Bit Error Rate. A clean channel gives a
QBER near the baseline noise level; eavesdropping pushes it higher,
because no measurement-and-retransmission strategy can perfectly
preserve an unknown quantum state.

## 15. Security decision

Alice and Bob accept the run only if **both**:

- `S` clearly exceeds the classical bound of 2 (the Bell test passes),
  **and**
- QBER is at or below the acceptance threshold (commonly ~11%, as used
  in BB84-style protocols).

If either check fails, they abort and discard all key material from
this run — using a compromised key would defeat the entire point of
quantum key distribution.

## 16. Final key

If accepted, the raw key becomes the shared secret (in a full
production system, followed by classical error-correction and privacy
amplification, which are outside this simulator's educational scope).
If aborted, no key is produced, and Alice and Bob would typically
retry — possibly after investigating the source of the excess noise or
disturbance.
