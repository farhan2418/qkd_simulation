# E91 Quantum Key Distribution Simulator

A complete, educational simulation of the **E91 protocol** (Artur Ekert,
1991) — the entanglement-based quantum key distribution scheme built
around a violation of the CHSH form of Bell's inequality.

This isn't just a script that prints a final key. Every run produces a
full "laboratory notebook": a timestamped output folder with one
numbered subfolder per protocol stage, each containing both the raw
data and a plain-English explanation of what happened, why, and how it
feeds into the next stage. A reader with no prior E91 knowledge should
be able to open the output folder and follow the entire protocol from
entanglement generation to final key (or abort).

## Quick start

```bash
pip install -r requirements.txt
python run_experiment.py
```

This creates `outputs/run_<timestamp>/`. Start by reading
`summary.txt` in that folder, then drill into whichever numbered stage
folder interests you.

## Project layout

```
E91-Simulator/
├── README.md
├── requirements.txt
├── config.py            # every tunable parameter, documented
├── run_experiment.py    # main entry point / orchestrator
├── e91.py                # entanglement + measurement physics
├── analysis.py           # classification, CHSH, keys, QBER, security
├── plotting.py            # all figures
├── utils.py                # small IO / formatting helpers
├── docs/
│   └── protocol_flow.md   # narrative walkthrough of the whole protocol
└── outputs/
    └── run_<timestamp>/    # generated fresh on every run
        ├── 00_configuration/
        ├── 01_entanglement/
        ├── 02_measurement/
        ├── 03_basis_reveal/
        ├── 04_classification/
        ├── 05_chsh/
        ├── 06_key_generation/
        ├── 07_qber/
        ├── 08_security/
        ├── 09_final_key/
        ├── plots/
        └── summary.txt
```

## What the protocol does, in one paragraph

A source distributes entangled photon pairs (singlet Bell state) to
Alice and Bob. Each independently and randomly picks one of three
analyser angles per pair and measures. They then publicly announce
*only* which angle they used for each pair (never the outcome). Pairs
where their angles coincided become secret key bits (the singlet state
makes those outcomes perfectly anti-correlated). Pairs where their
angles were among a specific non-coinciding set are used instead to
compute the CHSH Bell parameter `S`. If `S` clearly exceeds the
classical bound of 2, the entanglement is confirmed genuine and
undisturbed; combined with a low Quantum Bit Error Rate (QBER) on the
key pairs, Alice and Bob accept the key. Otherwise, they abort — a
compromised or noisy channel is unsafe to use.

## Configuring a run

All parameters live in `config.py`, with inline comments explaining the
reasoning behind each default:

- `NUM_PAIRS`, `RANDOM_SEED` — experiment size and reproducibility.
- `ALICE_BASES`, `BOB_BASES`, `CHSH_BASIS_PAIRS`, `KEY_BASIS_PAIRS` —
  the Ekert three-angle measurement scheme.
- `NOISE_PROBABILITY` — models a realistic, imperfect channel.
- `EVE_PROBABILITY` — set above 0 to simulate an intercept-resend
  eavesdropper and watch `S` drop and QBER rise in the output.
- `QBER_THRESHOLD`, `CHSH_CLASSICAL_BOUND`, `CHSH_MARGIN` — the
  security acceptance criteria.

Try setting `EVE_PROBABILITY = 0.3` and re-running to see the protocol
correctly detect the eavesdropper and ABORT.

## Learning more

See `docs/protocol_flow.md` for a narrative, stage-by-stage walkthrough
of the whole protocol, independent of any particular run's output.
