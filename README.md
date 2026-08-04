# QKD Simulator (BB84 + E91)

A desktop simulator for two quantum key distribution (QKD) protocols —
**BB84** and **E91** — with a single GUI that lets you switch between
them and see protocol-specific inputs and results for each.

This project models the full life cycle of a QKD run: photon/pair
generation, measurement, public basis reconciliation, error-rate
estimation, the security decision, and (for E91) information
reconciliation and privacy amplification down to a final secret key.

---

## 1. Quick start

```bash
pip install -r requirements.txt
python gui2.py
```

At the top of the window, pick **BB84** or **E91**. The left panel's
inputs and the right panel's results dashboard both switch to match
the selected protocol. Click **Run Simulation**.

---

## 2. What's in this GUI

### Protocol selector
A radio-button group ("BB84" / "E91") at the top of the window drives
two `QStackedWidget`s — one for inputs, one for results — so each
protocol only shows fields that are actually meaningful for it.

### BB84 tab
- **Inputs:** number of photons, random seed, Ideal/Fiber channel,
  distance (km), attenuation (dB/km), bit-flip probability.
- **Results:** photons sent/received/lost, channel efficiency, basis
  agreement, sifting efficiency, sifted key length, QBER, and a
  QBER-threshold accept/proceed decision.
- Wired to `main.run_simulation()`, which internally runs this
  project's real E91 physics engine under the hood (see
  [Section 5](#5-a-note-on-how-bb84-is-wired-up) for why, and what
  that means for interpreting BB84 results).

### E91 tab
- **Inputs:** number of entangled pairs, random seed, Ideal/Fiber
  channel, distance (km), attenuation (dB/km), channel noise
  probability, eavesdropper (Eve) probability.
- **Results dashboard:** pairs generated, pairs lost to the fiber
  channel, transmittance, key pairs / CHSH pairs / discarded pairs,
  CHSH *S* value vs. the classical (2.0) and quantum/Tsirelson (2.828)
  bounds, Bell-test pass/fail, sifted key length, QBER, and the
  combined ACCEPT/ABORT security decision.
- **Reconciliation & Privacy Amplification box:** LDPC code rate,
  public information leaked (bits), belief-propagation convergence,
  final secret key length, and whether Alice's and Bob's final keys
  match. This stage only runs when the security decision is ACCEPT
  and the sifted key is non-empty — otherwise it's marked "Skipped."
- Wired to `e91_gui_adapter.run_e91_simulation()`.

### Shared
- Simulation log console (protocol-specific text per run).
- One "Run Simulation" button that dispatches to the correct backend
  based on the selected protocol.

---

## 3. Project structure

```
.
├── gui2.py                        # Main GUI: protocol selector + BB84/E91 panels
├── e91_gui_adapter.py             # GUI-facing E91 pipeline (physics -> ... -> final key)
├── main.py                        # GUI-facing BB84-shaped adapter (see Section 5)
│
├── e91.py                         # E91 core physics: entangled-pair generation & measurement
├── config.py                      # All tunable E91 parameters (bases, noise, thresholds, seed)
├── integration.py                 # Standalone E91 pipeline runner -> .npz export
├── analysis.py                    # Classification, CHSH, QBER, ACCEPT/ABORT decision
├── reconciliation.py              # LDPC syndrome coding + belief-propagation decoder
├── privacy_amplification.py       # Toeplitz-hash privacy amplification
├── pipeline.py                    # End-to-end E91 -> reconciliation -> privacy amplification
├── plotting.py                    # Bell-violation / correlation / QBER / key-generation plots
├── run_experiment.py              # Full scripted run that writes outputs/run_<timestamp>/...
├── utils.py                       # Small I/O helpers (run directories, CSV/text writers)
├── generate_mock_data.py          # Synthetic data generator for testing downstream stages
│
├── BB84_july2026.ipynb                    # BB84 walkthrough notebook (reference implementation)
├── BB84_july2026-photon loss.ipynb        # BB84 + fiber photon-loss variant
├── BB84-bit flip.ipynb                    # BB84 + bit-flip noise variant
├── BB84_intercept-resend-attack.ipynb     # BB84 + intercept-resend eavesdropping variant
├── reconciliation_test.ipynb              # Standalone reconciliation sanity-check notebook
│
├── outputs/                       # Per-run artifacts from run_experiment.py (CSVs, plots, reports)
├── docs/protocol_flow.md          # Written walkthrough of the E91 protocol stages
├── requirements.txt
└── README.md                      # This file
```

---

## 4. The protocols

### 4.1 BB84 (prepare-and-measure)

Alice encodes random bits into single-photon polarization states using
one of two randomly chosen bases (`+` rectilinear or `X` diagonal).
Bob measures each photon in a randomly chosen basis of his own. Where
their bases happen to match, Bob's measurement reproduces Alice's bit
exactly (in the ideal case); where they don't match, his result is
random. Publicly comparing (only) the *bases* — never the bit values —
lets them keep only the matching-basis positions: the **sifted key**.
A random sample of the sifted key is compared to estimate the **QBER**
(quantum bit error rate); a QBER above threshold signals noise or an
eavesdropper and the run is aborted.

The reference implementation of this logic lives in the BB84 Jupyter
notebooks (`BB84_july2026.ipynb` and its noise/loss/attack variants).
It is *not* currently a standalone importable Python module — see
Section 5 for exactly what that means for the GUI's BB84 tab.

### 4.2 E91 (entanglement-based)

A source generates entangled photon pairs in the singlet Bell state
`|Ψ⁻⟩ = (|01⟩ − |10⟩)/√2` and sends one photon of each pair to Alice,
the other to Bob. Both independently and randomly choose one of three
analyser angles per pair (Ekert's 1991 three-angle scheme:
Alice ∈ {0°, 45°, 90°}, Bob ∈ {45°, 90°, 135°}).

- When their angles **coincide** (two of the nine combinations), the
  singlet state guarantees (near-)perfect anti-correlation — these
  pairs become **key material**.
- When their angles form one of four specific **non**-matching
  combinations, they're used for a **CHSH Bell test**: the measured
  correlations are combined into a parameter *S*. Any classical
  (local hidden-variable) theory obeys *S* ≤ 2; genuine quantum
  entanglement can reach up to 2√2 ≈ 2.828 (Tsirelson's bound). A
  clear violation of the classical bound is direct evidence the
  channel carried real, untampered entanglement — this is what makes
  E91 self-testing in a way BB84 is not.
- The remaining basis combinations are discarded.

An eavesdropper doing an intercept-resend attack necessarily disturbs
the entangled state (a consequence of the no-cloning theorem), which
both raises the QBER **and** pulls the measured *S* value down toward
the classical bound — E91 exposes an eavesdropper through two
independent signatures at once.

If the run is accepted, the sifted key goes through **information
reconciliation** (LDPC syndrome decoding via belief propagation, so
Alice and Bob agree on identical bits despite channel noise) and then
**privacy amplification** (Toeplitz universal hashing, which compresses
the reconciled key down to a shorter string about which an
eavesdropper provably has negligible information) to produce the
final secret key.

---

## 5. A note on how BB84 is wired up

This is important for interpreting the BB84 tab's results correctly.

The BB84 *notebooks* implement the real BB84 protocol logic (encoding,
sifting, QBER sampling, intercept-resend, bit-flip noise, photon
loss). However, there is currently no `bb84.py` module built from that
logic. The GUI's BB84 tab inputs (channel type, distance, attenuation,
bit-flip probability) were originally built against such a module, but
`main.py` is actually an **adapter that quietly runs the E91 engine
instead**:

- `main.run_simulation()` accepts BB84-shaped parameters (`channel_type`,
  `distance_km`, `attenuation_db_per_km`, `bit_flip_probability`) so the
  GUI doesn't crash and the fields keep working, but **these values are
  not physically applied** — E91's core physics has no fiber-loss or
  free-standing bit-flip noise source of its own.
- `photons_received` / `photons_lost` / `channel_efficiency` are always
  reported as "no loss modeled" (received == sent, 0 lost, 100%
  efficiency).
- Everything else shown on the BB84 tab — basis agreement, sifting
  efficiency, QBER, the sifted key — is a **real E91 run** via
  `integration.py` / `analysis.py`, just displayed through BB84-shaped
  labels.
- `main.py` prints a one-time console note whenever a non-default
  channel/loss input is supplied, so this substitution is never silent.

**In short:** today, selecting "BB84" in the GUI does not run actual
BB84 physics — it runs E91 physics and presents it through the BB84
dashboard's field names. This was left exactly as it was found; only
the E91 tab was built out with a protocol-correct backend
(`e91_gui_adapter.py`). Building a real `bb84.py` module from the
notebook logic — so the BB84 tab runs true BB84 physics — is the
natural next step if/when you want it.

---

## 6. The E91 adapter (`e91_gui_adapter.py`)

This is new: a GUI-facing adapter, parallel to `main.py`, but wired to
E91's actual physics and parameters rather than borrowed BB84 fields.
One click runs the entire chain **once**, so every number in the GUI
comes from a single consistent run:

1. **Physics** — `e91.generate_pairs()` (core module, untouched).
2. **Fiber loss** *(new)* — independently drops each pair with
   probability `1 − T`, where `T = 10^(−α·L/10)` is the standard
   optical-fiber transmittance for attenuation `α` (dB/km) and
   distance `L` (km) — the same model the BB84 side already uses.
   This lives only in the adapter; `e91.py`'s core physics has no loss
   model of its own, so it isn't touched. A pair that's lost never
   reaches classification, the Bell test, or the key, distinct from
   noise/Eve, which corrupt a pair that *does* arrive.
3. **Classification** — `analysis.classify_pairs()` into CHSH / Key /
   Discarded buckets.
4. **CHSH Bell test** — `analysis.compute_expectation_values()` /
   `compute_chsh_s()`.
5. **Raw key + QBER** — `analysis.extract_raw_keys()` /
   `compute_qber()`.
6. **Security decision** — `analysis.security_decision()`: ACCEPT
   requires both a CHSH violation and QBER at or below
   `config.QBER_THRESHOLD`.
7. **Reconciliation** *(only if ACCEPT and key is non-empty)* —
   `pipeline.pick_ldpc_block()` sizes an LDPC block to fit the sifted
   key length, then `reconciliation.reconcile()` runs syndrome
   decoding via normalized min-sum belief propagation, with a
   Toeplitz-hash verification step to catch silent BP failures.
8. **Privacy amplification** — `privacy_amplification.privacy_amplify()`
   compresses the reconciled key by the Leftover Hash Lemma bound,
   accounting for all publicly-leaked bits (LDPC syndrome + verification
   hash), producing the final secret key and confirming Alice's and
   Bob's independently-hashed keys match.

`config.py`'s `NOISE_PROBABILITY` and `EVE_PROBABILITY` are read
directly by `e91.generate_pairs()`, so the adapter temporarily
overrides them for the duration of one run (and always restores the
originals afterward, even on error) to let the GUI's noise/Eve sliders
actually drive the physics.

---

## 7. Requirements

```
numpy>=1.24
matplotlib>=3.7
pandas>=2.0
scipy>=1.10       # privacy amplification (Toeplitz matrix construction)
pyldpc>=0.7       # LDPC code construction for reconciliation
PySide6>=6.5       # GUI
```

Install with:

```bash
pip install -r requirements.txt
```

---

## 8. Other entry points (outside the GUI)

- `python integration.py` — runs the E91 physics + CHSH pipeline
  standalone and prints a summary; also saves an `.npz` snapshot.
- `python pipeline.py` — runs the full E91 → reconciliation → privacy
  amplification chain standalone (both a synthetic stand-in run and a
  real E91-backed run), printing every stage's numbers.
- `python run_experiment.py` — a full scripted experiment that writes
  a timestamped `outputs/run_<timestamp>/` folder containing per-stage
  CSVs, explanations, plots, and a final summary/security report (this
  is what populated the existing `outputs/` folder in this repo).
- `python e91_gui_adapter.py` — runs two example E91 simulations
  (ideal channel and a 10 km fiber channel) and prints every field the
  GUI reads, useful for sanity-checking the adapter without launching
  the GUI.

---

## 9. Known gaps / suggested next steps

- **BB84 tab runs E91 physics under BB84-shaped labels** (see
  Section 5) — building a real `bb84.py` module from the notebook
  logic is the main outstanding gap.
- **No in-app plots.** `plotting.py` can generate Bell-violation,
  correlation-matrix, basis-distribution, QBER, and key-generation
  plots to PNG, but the GUI doesn't render them inline yet.
- **No output-folder browsing.** `run_experiment.py` writes rich
  per-run artifacts to `outputs/run_<timestamp>/`, but the GUI can't
  open or browse them.
- **BB84 has no CHSH-equivalent self-test.** Unlike E91, BB84's
  security relies solely on the QBER estimate — this is inherent to
  the protocol, not a gap in this implementation.
