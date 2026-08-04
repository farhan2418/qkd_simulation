"""
run_experiment.py
==================
Main entry point. Running this script executes one complete E91 protocol
run end-to-end and writes a full "laboratory notebook" of the run into
outputs/run_<timestamp>/, with one numbered folder per protocol stage,
data files (CSV/txt) alongside a plain-English explanation file for
every stage, five summary plots, and a top-level summary.txt.

Usage:
    python run_experiment.py
"""

import os
import numpy as np
import hashlib

import config
import utils
import integration
import analysis
import plotting


def write_configuration(run_dir):
    path = os.path.join(run_dir, "00_configuration", "configuration.txt")
    content = f"""E91 PROTOCOL RUN CONFIGURATION
{utils.divider("=")}

Number of photon pairs generated : {config.NUM_PAIRS}
Random seed                      : {config.RANDOM_SEED}
Entangled state                  : {config.BELL_STATE_NAME}

Alice's possible analyser angles :
  A1 = {config.ALICE_BASES['A1']} deg
  A2 = {config.ALICE_BASES['A2']} deg
  A3 = {config.ALICE_BASES['A3']} deg

Bob's possible analyser angles :
  B1 = {config.BOB_BASES['B1']} deg
  B2 = {config.BOB_BASES['B2']} deg
  B3 = {config.BOB_BASES['B3']} deg

Basis combinations used for the CHSH Bell test : {config.CHSH_BASIS_PAIRS}
Basis combinations used for key generation     : {config.KEY_BASIS_PAIRS}

Channel noise probability (per pair) : {config.NOISE_PROBABILITY}
Eavesdropper (Eve) probability       : {config.EVE_PROBABILITY}

QBER acceptance threshold  : {config.QBER_THRESHOLD} ({utils.pct(config.QBER_THRESHOLD)})
CHSH classical bound       : {config.CHSH_CLASSICAL_BOUND}
CHSH acceptance margin     : {config.CHSH_MARGIN}

{utils.divider("=")}
WHY THESE PARAMETERS?
{utils.divider("=")}

NUM_PAIRS is large (thousands) because roughly 4/9 of pairs are spent on
the CHSH Bell test, roughly 2/9 become key material, and the remaining
1/3 are discarded outright (see 04_classification). A statistically
convincing Bell-inequality violation and a low-noise QBER estimate both
need many samples, so a small NUM_PAIRS would make both measurements
noisy and unreliable.

RANDOM_SEED fixes every random choice in the simulation (basis choices,
outcome sampling, noise, eavesdropping) so that this exact run can be
reproduced by re-running the script with the same configuration.

The three-angle scheme (0/45/90 degrees for Alice, 45/90/135 degrees for
Bob) is the original scheme proposed by Artur Ekert in 1991. It is the
smallest set of angles that simultaneously (a) contains two
coinciding-angle pairs for perfect-anti-correlation key bits, and (b)
contains four non-coinciding-angle pairs that reproduce the standard
CHSH form of Bell's inequality.

NOISE_PROBABILITY and EVE_PROBABILITY are both configurable so this
simulator can demonstrate a clean run (both near 0), a realistically
noisy channel, or an actively eavesdropped channel -- and show how each
scenario shows up differently in the CHSH parameter S and the QBER.
"""
    utils.write_text(path, content)


def write_entanglement_stage(run_dir, records):
    txt_path = os.path.join(run_dir, "01_entanglement", "bell_state.txt")
    csv_path = os.path.join(run_dir, "01_entanglement", "generated_pairs.csv")

    txt_content = f"""STAGE 01 -- ENTANGLEMENT GENERATION
{utils.divider("=")}

WHAT IS A BELL STATE?

A Bell state is one of four maximally entangled two-particle quantum
states. E91 uses the singlet state:

    {config.BELL_STATE_NAME}

"Maximally entangled" means that neither particle has a well-defined
individual state on its own -- only the pair, taken together, is fully
described by quantum mechanics. If you measure one particle, its
outcome is completely random (50/50), but that measurement instantly
fixes the *statistics* of what a measurement on the other particle will
show, no matter how far apart the two particles are.

WHY MAXIMALLY ENTANGLED?

Maximal entanglement gives the strongest possible correlations allowed
by quantum mechanics -- strong enough to violate the CHSH form of
Bell's inequality (S can reach 2*sqrt(2) ~= 2.828, compared to the
classical limit of S <= 2). That gap is precisely what E91 uses to
detect eavesdropping: any attempt to learn information about the
photons from a third party necessarily weakens the entanglement,
pulling S back down toward the classical region.

WHAT DOES EACH PAIR REPRESENT?

For every pair index i, a source (conceptually sitting between Alice
and Bob) emits two photons in the joint singlet state. One photon of
the pair travels to Alice, the other to Bob. Each pair is completely
independent of every other pair.

Pair 1

  Bell State
  {config.BELL_STATE_NAME}
    |
    v
  Photon A -> Alice
  Photon B -> Bob

...(this repeats identically, with fresh randomness, for all
{len(records)} generated pairs -- see generated_pairs.csv for the full
list of pair IDs.)
"""
    utils.write_text(txt_path, txt_content)

    rows = [(r["pair_id"], config.BELL_STATE_NAME, "Alice", "Bob") for r in records]
    utils.write_csv(csv_path, ["pair_id", "bell_state", "photon_a_destination", "photon_b_destination"], rows)


def write_measurement_stage(run_dir, records):
    csv_path = os.path.join(run_dir, "02_measurement", "measurements.csv")
    txt_path = os.path.join(run_dir, "02_measurement", "measurement_explanation.txt")

    rows = []
    for r in records:
        rows.append((
            r["pair_id"],
            r["alice_basis"], r["alice_angle"],
            r["bob_basis"], r["bob_angle"],
            r["alice_outcome"], r["bob_outcome"],
            "Yes" if r["noise_applied"] else "No",
            "Yes" if r["eve_present"] else "No",
        ))
    utils.write_csv(
        csv_path,
        ["pair_id", "alice_basis", "alice_angle_deg", "bob_basis", "bob_angle_deg",
         "alice_outcome", "bob_outcome", "noise_applied", "eve_present"],
        rows,
    )

    sample = records[min(41, len(records) - 1)]
    txt_content = f"""STAGE 02 -- RAW MEASUREMENT
{utils.divider("=")}

For every entangled pair, Alice and Bob each independently and randomly
pick one of their three analyser angles, and each measures the photon
that arrived at their station. This stage records EVERYTHING the
detectors produced -- no filtering, no comparison between Alice and Bob
yet. This is exactly what the two labs' equipment logged.

Example record (pair {sample['pair_id']}):

  Pair {sample['pair_id']}

  Alice Basis
  {sample['alice_basis']} ({sample['alice_angle']:.0f} deg)

  Bob Basis
  {sample['bob_basis']} ({sample['bob_angle']:.0f} deg)

  Alice Result
  {'+1' if sample['alice_outcome'] == 1 else '-1'}

  Bob Result
  {'+1' if sample['bob_outcome'] == 1 else '-1'}

  Noise
  {'Yes' if sample['noise_applied'] else 'No'}

  Eve
  {'Yes' if sample['eve_present'] else 'No'}

The full table of all {len(records)} pairs is in measurements.csv.

WHY NO FILTERING YET?

At this point Alice and Bob have not communicated at all. Neither of
them yet knows which angle the other one used. The measurement outcomes
(+1/-1) are also being kept completely private -- they are never
transmitted over any channel, public or private, at any point in the
protocol. Only the *choice of basis* will be announced next, in stage
03.
"""
    utils.write_text(txt_path, txt_content)


def write_basis_reveal_stage(run_dir, records):
    csv_path = os.path.join(run_dir, "03_basis_reveal", "announced_bases.csv")
    txt_path = os.path.join(run_dir, "03_basis_reveal", "explanation.txt")

    rows = [(r["pair_id"], r["alice_basis"], r["bob_basis"]) for r in records]
    utils.write_csv(csv_path, ["pair_id", "alice_announced_basis", "bob_announced_basis"], rows)

    txt_content = f"""STAGE 03 -- PUBLIC BASIS ANNOUNCEMENT
{utils.divider("=")}

Over an authenticated (but not necessarily secret) public classical
channel, Alice and Bob now announce, for every pair, WHICH analyser
angle they used -- for example "A2" or "B3". They do NOT announce the
outcome they measured (+1 or -1).

WHY IS BASIS ANNOUNCEMENT PUBLIC?

Announcing only the basis leaks no information about the actual secret
bit values. An eavesdropper listening to this channel learns, at most,
which of Alice's/Bob's three angles was used for each pair -- but that
alone tells them nothing about whether the outcome was +1 or -1, and
nothing about the resulting key bit. This is safe to make public
precisely because of how measurement outcomes are used next
(classification in stage 04) and how the key is extracted (stage 06):
knowing the *basis* only lets you sort pairs into CHSH-test / key /
discard groups, not read their content.

WHY DO MEASUREMENT VALUES REMAIN SECRET?

The actual +1/-1 outcomes are the raw material of both the security
check (CHSH) and the secret key itself. If those were made public, an
eavesdropper would immediately know the key bits (from the
matching-basis pairs) or could fabricate consistent Bell-test data
(compromising the eavesdropping check). So measurement OUTCOMES never
appear on the public channel at any stage of this protocol -- only
basis CHOICES do.

announced_bases.csv lists the publicly revealed basis for all
{len(records)} pairs.
"""
    utils.write_text(txt_path, txt_content)


def write_classification_stage(run_dir, chsh_pairs, key_pairs, discarded_pairs, total):
    dirpath = os.path.join(run_dir, "04_classification")

    utils.write_csv(
        os.path.join(dirpath, "chsh_pairs.csv"),
        ["pair_id", "alice_basis", "bob_basis", "alice_outcome", "bob_outcome"],
        [(r["pair_id"], r["alice_basis"], r["bob_basis"], r["alice_outcome"], r["bob_outcome"]) for r in chsh_pairs],
    )
    utils.write_csv(
        os.path.join(dirpath, "key_pairs.csv"),
        ["pair_id", "alice_basis", "bob_basis", "alice_outcome", "bob_outcome"],
        [(r["pair_id"], r["alice_basis"], r["bob_basis"], r["alice_outcome"], r["bob_outcome"]) for r in key_pairs],
    )
    utils.write_csv(
        os.path.join(dirpath, "discarded_pairs.csv"),
        ["pair_id", "alice_basis", "bob_basis"],
        [(r["pair_id"], r["alice_basis"], r["bob_basis"]) for r in discarded_pairs],
    )

    ex_chsh = chsh_pairs[min(87, len(chsh_pairs) - 1)] if chsh_pairs else None
    ex_key = key_pairs[min(102, len(key_pairs) - 1)] if key_pairs else None
    ex_disc = discarded_pairs[min(41, len(discarded_pairs) - 1)] if discarded_pairs else None

    example_block = ""
    if ex_disc is not None:
        example_block += f"""
Pair {ex_disc['pair_id']}

  {ex_disc['alice_basis']}
  {ex_disc['bob_basis']}
    |
    v
  Discarded

  Reason
  Not used for Bell test
  Not used for key generation
"""
    if ex_chsh is not None:
        example_block += f"""
Pair {ex_chsh['pair_id']}

  {ex_chsh['alice_basis']}
  {ex_chsh['bob_basis']}
    |
    v
  Used for CHSH
"""
    if ex_key is not None:
        example_block += f"""
Pair {ex_key['pair_id']}

  {ex_key['alice_basis']}
  {ex_key['bob_basis']}
    |
    v
  Used for Secret Key
"""

    txt_content = f"""STAGE 04 -- CLASSIFICATION
{utils.divider("=")}

This is the most important bookkeeping step in the whole protocol. Now
that bases (but not outcomes) are public, Alice and Bob each locally
sort every pair index into exactly one of three buckets, purely by
looking at the basis names -- no new communication is needed for this
step itself, because everyone already knows every pair's bases from
stage 03.

  * CHSH pairs: the basis combination is one of
    {config.CHSH_BASIS_PAIRS} -- the four "non-matching-angle" combinations
    that are used only to test the CHSH Bell inequality (stage 05).

  * Key pairs: the basis combination is one of
    {config.KEY_BASIS_PAIRS} -- the two "matching-angle" combinations,
    where the singlet state guarantees (near) perfect anti-correlation,
    making them ideal secret-key material (stage 06).

  * Discarded pairs: every other basis combination. These carry no
    useful information for either purpose and are dropped.

Examples:
{example_block}
Totals for this run:

Generated pairs
{total}
    |
    v
CHSH
{len(chsh_pairs)}
    |
    v
Key
{len(key_pairs)}
    |
    v
Discarded
{len(discarded_pairs)}

Full listings are in chsh_pairs.csv, key_pairs.csv and
discarded_pairs.csv.
"""
    utils.write_text(os.path.join(dirpath, "explanation.txt"), txt_content)


def write_chsh_stage(run_dir, grouped, expectation_values, s_value, e_components):
    dirpath = os.path.join(run_dir, "05_chsh")

    ev_txt_path = os.path.join(dirpath, "expectation_values.txt")
    corr_csv_path = os.path.join(dirpath, "correlations.csv")
    calc_txt_path = os.path.join(dirpath, "chsh_calculation.txt")
    ex_txt_path = os.path.join(dirpath, "explanation.txt")

    ev_lines = []
    for combo in config.CHSH_BASIS_PAIRS:
        pair_ids = [p["pair_id"] for p in grouped[combo]]
        shown_ids = pair_ids[:10]
        ellipsis = "..." if len(pair_ids) > 10 else ""
        ev_lines.append(f"""
Pairs used
{', '.join(str(i) for i in shown_ids)}{(' ' + ellipsis) if ellipsis else ''}
({len(pair_ids)} total)
    |
    v
E{combo}
{expectation_values[combo]:.3f}
{utils.divider('-', 40)}""")
    utils.write_text(ev_txt_path, "STAGE 05 -- EXPECTATION VALUES\n" + utils.divider("=") + "\n" + "\n".join(ev_lines) + "\n")

    corr_rows = []
    for combo in config.CHSH_BASIS_PAIRS:
        corr_rows.append((combo[0], combo[1], len(grouped[combo]), f"{expectation_values[combo]:.4f}"))
    utils.write_csv(corr_csv_path, ["alice_basis", "bob_basis", "num_pairs", "expectation_value"], corr_rows)

    calc_content = f"""STAGE 05 -- CHSH CALCULATION
{utils.divider("=")}

The CHSH combination used for the Ekert 0/45/90/135 degree scheme is:

    S_raw = E(A1,B1) - E(A1,B3) + E(A3,B1) + E(A3,B3)

Substituting the measured expectation values:

    S_raw = ({e_components['E(A1,B1)']:.3f}) - ({e_components['E(A1,B3)']:.3f}) + ({e_components['E(A3,B1)']:.3f}) + ({e_components['E(A3,B3)']:.3f})
    S_raw = {e_components['S_raw']:.3f}

Both the classical bound and the quantum mechanical bound apply to the
*magnitude* of this sum (the sign is just a labelling artifact of which
angle is called "0" and which term gets a plus vs a minus):

    S = |S_raw| = {s_value:.3f}

Classical (local hidden variable) theories require:  S <= 2
Quantum mechanical maximum (Tsirelson's bound):       S <= 2*sqrt(2) ~= 2.828

Measured S = {s_value:.3f}  ->  {"VIOLATES the classical bound (S > 2): consistent with genuine quantum entanglement." if s_value > config.CHSH_CLASSICAL_BOUND else "Does NOT clearly violate the classical bound: consistent with a classical/eavesdropped channel."}
"""
    utils.write_text(calc_txt_path, calc_content)

    ex_content = f"""STAGE 05 -- WHY THE CHSH TEST
{utils.divider("=")}

WHAT DOES AN EXPECTATION VALUE MEAN?

For a fixed pair of analyser angles (theta_a, theta_b), the expectation
value E(theta_a, theta_b) is the average, over many pairs measured with
those angles, of the product of Alice's and Bob's outcomes
(each +1 or -1):

    E(theta_a, theta_b) = average( alice_outcome * bob_outcome )

E = +1 means always the same sign (perfectly correlated), E = -1 means
always opposite sign (perfectly anti-correlated), and E = 0 means no
correlation at all -- exactly what two independent, unentangled random
coins would give.

WHY ONLY THESE FOUR BASIS COMBINATIONS?

(A1,B1), (A1,B3), (A3,B1) and (A3,B3) are the four combinations where
Alice's and Bob's angles never coincide. This specific set of angles
(0, 90 degrees for Alice; 45, 135 degrees for Bob, i.e. everything
except the "key" angle pairs) is exactly the set that reproduces the
classic CHSH form of Bell's inequality when combined with the
alternating +/-/+/+ sign pattern above.

HOW IS THE CHSH EQUATION FORMED?

Adding and subtracting these four expectation values with the signs
shown makes the terms interfere constructively for genuinely quantum
correlations, and destructively (bounded by 2) for any theory where
each photon secretly "carries" a predetermined answer for every
possible angle (a local hidden variable model). This is the content of
Bell's theorem, specialised to this experimental arrangement by Clauser,
Horne, Shimony and Holt (hence "CHSH").

WHY DOES S > 2 PROVE A BELL VIOLATION?

No local hidden variable theory -- no theory where Alice's and Bob's
particles carry pre-agreed, independent instruction sets -- can ever
produce S greater than 2, regardless of how the instruction sets are
chosen. Quantum mechanics predicts, and this simulation reproduces
(given a low-noise, eavesdropper-free channel), a value close to
2*sqrt(2) ~= 2.828. Observing S clearly above 2 is therefore direct
evidence that the photon pairs were genuinely entangled and that no
one has meaningfully disturbed them -- which is exactly the security
guarantee E91 relies on.
"""
    utils.write_text(ex_txt_path, ex_content)


def write_key_generation_stage(run_dir, key_pairs, alice_bits, bob_bits, used_pair_ids):
    dirpath = os.path.join(run_dir, "06_key_generation")

    utils.write_text(os.path.join(dirpath, "alice_raw_key.txt"), utils.bits_to_string(alice_bits) + "\n")
    utils.write_text(os.path.join(dirpath, "bob_raw_key.txt"), utils.bits_to_string(bob_bits) + "\n")

    rows = list(zip(used_pair_ids,
                     [r["alice_basis"] for r in key_pairs], [r["bob_basis"] for r in key_pairs],
                     alice_bits, bob_bits))
    utils.write_csv(os.path.join(dirpath, "raw_key_table.csv"),
                     ["pair_id", "alice_basis", "bob_basis", "alice_bit", "bob_bit"], rows)

    shown_ids = used_pair_ids[:12]
    ex_content = f"""STAGE 06 -- KEY GENERATION
{utils.divider("=")}

Pairs used (first {len(shown_ids)} of {len(used_pair_ids)} shown)

{', '.join(str(i) for i in shown_ids)} ...

Alice

{utils.bits_to_string(alice_bits[:64])}{'...' if len(alice_bits) > 64 else ''}

Bob

{utils.bits_to_string(bob_bits[:64])}{'...' if len(bob_bits) > 64 else ''}

(Full keys are in alice_raw_key.txt and bob_raw_key.txt.)

HOW WAS EACH BIT PRODUCED?

Only pairs where Alice's and Bob's chosen angles coincided
({config.KEY_BASIS_PAIRS}) reach this stage. For those pairs, the
singlet state guarantees near-perfect anti-correlation: whenever Alice
measures +1, Bob (absent noise/eavesdropping) measures -1, and vice
versa. Alice maps her raw outcome directly to a bit (+1 -> 1, -1 -> 0);
Bob maps his raw outcome to the OPPOSITE convention (-1 -> 1, +1 -> 0),
so that in the ideal, noiseless case their bit strings come out
identical -- that shared string is the raw key.

WHY ONLY THIS BASIS COMBINATION CREATES THE KEY?

Only equal analyser angles give E(theta,theta) = -cos(0) = -1, i.e.
*perfect* anti-correlation. Any other angle difference gives a weaker,
imperfect correlation that would make Alice's and Bob's bits agree only
part of the time -- useless as a key, since Bob wouldn't reliably know
which bits matched Alice's without extra communication that would also
tip off an eavesdropper.

WHY ARE BELL-TEST PAIRS NEVER USED AS KEY BITS?

The CHSH pairs are, by construction, measured at *different* angles, so
their outcomes are only partially correlated -- not usable as key
material. More importantly, the CHSH pairs' outcomes are the very data
whose *statistics* (not individual values) get used to compute S. Never
mixing the two pools keeps the security test (CHSH) and the secret
payload (the key) cleanly separated: the security check reveals nothing
about the key, and the key never needs to be spent proving security.
"""
    utils.write_text(os.path.join(dirpath, "explanation.txt"), ex_content)


def write_qber_stage(run_dir, alice_bits, bob_bits, mismatches, qber):
    dirpath = os.path.join(run_dir, "07_qber")

    n_show = min(len(alice_bits), 64)
    marker_line = "".join("^" if i in mismatches else " " for i in range(n_show))

    report_content = f"""STAGE 07 -- QUANTUM BIT ERROR RATE (QBER)
{utils.divider("=")}

Alice
{utils.bits_to_string(alice_bits[:n_show])}

Bob
{utils.bits_to_string(bob_bits[:n_show])}

{marker_line}
({len([m for m in mismatches if m < n_show])} mismatch(es) shown above, marked with ^)

Errors
{len(mismatches)}

Total
{len(alice_bits)}

QBER
{utils.pct(qber)}
"""
    utils.write_text(os.path.join(dirpath, "qber_report.txt"), report_content)

    utils.write_csv(
        os.path.join(dirpath, "bit_errors.csv"),
        ["bit_index", "alice_bit", "bob_bit"],
        [(i, alice_bits[i], bob_bits[i]) for i in mismatches],
    )

    ex_content = f"""STAGE 07 -- WHY QBER MATTERS
{utils.divider("=")}

WHAT DOES QBER MEASURE?

The Quantum Bit Error Rate is simply the fraction of raw-key bit
positions where Alice's and Bob's bits disagree, even though the
protocol design (matching analyser angles, singlet anti-correlation)
predicts they should always agree:

    QBER = (mismatched bits) / (total bits) = {len(mismatches)} / {len(alice_bits)} = {utils.pct(qber)}

WHY DOES A HIGH QBER SUGGEST NOISE OR EAVESDROPPING?

In a perfect, isolated channel, matching-basis outcomes would be
perfectly anti-correlated and QBER would be exactly 0. Two physical
effects can push it above 0:

  1. Channel noise: imperfect fibres, detectors, or free-space links
     randomly flip some outcomes, independent of any eavesdropper.
  2. Eavesdropping: by the no-cloning theorem, no eavesdropper can
     measure an unknown quantum state and perfectly retransmit it. Any
     intercept-resend attack (or more general attack) necessarily
     introduces extra disturbance, which shows up as *additional*
     mismatches beyond the baseline noise level.

A low QBER close to the baseline noise level is consistent with a
clean, unobserved channel. A QBER that jumps well above that baseline
is the key operational signature E91 (and QKD protocols generally) use
to flag that the channel may have been tampered with.

WHAT THRESHOLD DOES THIS SIMULATION USE?

QBER_THRESHOLD = {config.QBER_THRESHOLD} ({utils.pct(config.QBER_THRESHOLD)}). This mirrors the
commonly cited security threshold used for BB84-style QKD protocols:
above roughly 11%, standard error-correction and privacy-amplification
procedures can no longer guarantee that an eavesdropper's information
about the key can be squeezed down to a negligible amount, so the
protocol aborts rather than risk using a compromised key.
"""
    utils.write_text(os.path.join(dirpath, "explanation.txt"), ex_content)


def write_security_stage(run_dir, s_value, qber, decision):
    dirpath = os.path.join(run_dir, "08_security")

    chsh_result = "PASS" if decision["chsh_pass"] else "FAIL"
    qber_result = "PASS" if decision["qber_pass"] else "FAIL"
    final = "ACCEPT" if decision["accept"] else "ABORT"

    reason_lines = []
    if not decision["chsh_pass"]:
        reason_lines.append(
            f"- CHSH FAILED: measured S = {s_value:.3f} does not clearly exceed the classical "
            f"bound of {config.CHSH_CLASSICAL_BOUND} (+ margin {config.CHSH_MARGIN}). This is "
            f"consistent with the channel having been observed/disturbed by a third party, or "
            f"with excessive noise having degraded the entanglement."
        )
    if not decision["qber_pass"]:
        reason_lines.append(
            f"- QBER FAILED: measured QBER = {utils.pct(qber)} exceeds the acceptance threshold "
            f"of {utils.pct(config.QBER_THRESHOLD)}. Too many raw-key bits disagree for the key "
            f"to be trusted as secret."
        )
    if decision["accept"]:
        reason_lines.append(
            f"- CHSH PASSED (S = {s_value:.3f} > {config.CHSH_CLASSICAL_BOUND}) and QBER PASSED "
            f"({utils.pct(qber)} <= {utils.pct(config.QBER_THRESHOLD)}). Both signatures of "
            f"eavesdropping/excess noise are absent, so the shared entanglement and the raw key "
            f"are trusted."
        )

    content = f"""STAGE 08 -- SECURITY DECISION
{utils.divider("=")}

CHSH
{chsh_result}   (S = {s_value:.3f}, need S > {config.CHSH_CLASSICAL_BOUND + config.CHSH_MARGIN:.2f})

QBER
{qber_result}   (QBER = {utils.pct(qber)}, need <= {utils.pct(config.QBER_THRESHOLD)})
    |
    v
Security
{final}

Reasoning:
{chr(10).join(reason_lines)}
"""
    utils.write_text(os.path.join(dirpath, "security_report.txt"), content)


def write_reconciliation_stage(run_dir, report):
    dirpath = os.path.join(run_dir, "10_reconciliation")

    if not report.get("recon_attempted"):
        explanation = f"""STAGE 10 -- INFORMATION RECONCILIATION
{utils.divider("=")}

SKIPPED.

The security check in stage 08 ABORTED the run, so the raw key is not
trusted. No reconciliation was attempted.
"""
        utils.write_text(os.path.join(dirpath, "explanation.txt"), explanation)
        return

    if report.get("recon_stage_failed") == "block_too_small":
        explanation = f"""STAGE 10 -- INFORMATION RECONCILIATION
{utils.divider("=")}

FAILED.

The sifted key length ({report['sifted_length']} bits) was too short to form even a
single LDPC block with the available codes. No reconciliation was possible.
"""
        utils.write_text(os.path.join(dirpath, "explanation.txt"), explanation)
        return

    status = "SUCCESS"
    if report.get("recon_stage_failed") == "reconciliation":
        status = "FAILED"

    recon_report = f"""STAGE 10 -- INFORMATION RECONCILIATION
{utils.divider("=")}

Status
{status}

Sifted key length
{report['sifted_length']} bits
    |
    v
LDPC block size
{report['n_used']} bits ({report['n_dropped']} bits dropped)
    |
    v
Belief Propagation
{'Converged' if report['bp_converged'] else 'Did not converge'}
    |
    v
Verification Hash
{'Match' if report['recon_verified'] else 'Mismatch'}
    |
    v
Information Leak
{report['leak_bits']} bits (syndrome + verification hash)

{utils.divider("-")}
DETAILED VIEW
{utils.divider("-")}

Parity-Check Matrix (H) shape: {report.get('H', np.array([])).shape}
(Matrix is too large to display here, but was used for decoding)

Syndrome (s = H @ x_alice):
{utils.bits_to_string(report.get('syndrome', []))}

Verification Hash (Alice): {utils.bits_to_string(report.get('h_alice', []))}
Verification Hash (Bob):   {utils.bits_to_string(report.get('h_bob', []))}

"""
    utils.write_text(os.path.join(dirpath, "reconciliation_report.txt"), recon_report)

    explanation = f"""STAGE 10 -- WHY RECONCILIATION IS NEEDED
{utils.divider("=")}

The raw key from stage 06 still contains errors (the QBER). To produce a
usable secret key, Alice and Bob must find and fix these errors so their
keys are identical. This process is called Information Reconciliation.

This simulator uses Low-Density Parity-Check (LDPC) codes. Alice computes
a short "syndrome" of her key using a public parity-check matrix and sends
only this syndrome to Bob. Bob uses this syndrome, his own noisy key, and
a belief propagation algorithm to find the most likely error pattern. He
then flips those bits in his key to correct it.

After correction, a public hash is used to verify that their keys now match.
The syndrome and the verification hash both leak information to a potential
eavesdropper. This total leakage, measured in bits, must be accounted for
in the next stage, Privacy Amplification.
"""
    utils.write_text(os.path.join(dirpath, "explanation.txt"), explanation)


def write_privacy_amplification_stage(run_dir, report):
    dirpath = os.path.join(run_dir, "11_privacy_amplification")

    if not report.get("recon_attempted") or report.get("recon_stage_failed"):
        explanation = f"""STAGE 11 -- PRIVACY AMPLIFICATION
{utils.divider("=")}

SKIPPED.

Reconciliation was not successfully completed, so there is no error-free
key to amplify.
"""
        utils.write_text(os.path.join(dirpath, "explanation.txt"), explanation)
        return

    explanation = f"""STAGE 11 -- PRIVACY AMPLIFICATION
{utils.divider("=")}

The reconciliation process was public, so an eavesdropper (Eve) learned
the {report['leak_bits']}-bit syndrome. Privacy Amplification is the process of distilling the
reconciled key down to a shorter, but highly secure, final key that Eve
has negligible information about.

This is done using a universal hash function (here, a Toeplitz matrix
generated from a public seed). The length of the final key is determined
by the Leftover Hash Lemma, which subtracts the information leak from the
reconciled key length, plus a security margin.

Reconciled key length : {report['n_used']} bits
Information leak      : {report['leak_bits']} bits
Final secret key      : {report['final_key_length']} bits
"""
    utils.write_text(os.path.join(dirpath, "explanation.txt"), explanation)


def write_final_key_stage(run_dir, decision, alice_bits):
    dirpath = os.path.join(run_dir, "12_final_key")

    if decision["accept"]:
        final_key_str = utils.bits_to_string(alice_bits)
        final_key_len = len(alice_bits)
        final_key_hash = hashlib.sha256(final_key_str.encode()).hexdigest()

        key_txt = f"""Final Shared Secret
{utils.divider("=")}

Length: {final_key_len} bits
SHA-256: {final_key_hash}

Key:
{final_key_str}
"""
        explanation = f"""STAGE 12 -- FINAL KEY
{utils.divider("=")}

The security check in stage 08 ACCEPTED this run: the CHSH parameter
clearly violated the classical bound and the QBER stayed within the
acceptance threshold. The raw key was successfully error-corrected
(Stage 10) and distilled into the shorter, secure final key shown in
final_key.txt (Stage 11).
"""
    else:
        key_txt = "No final key generated.\n"
        explanation = f"""STAGE 12 -- FINAL KEY
{utils.divider("=")}

No final key generated.

The security check in stage 08 ABORTED this run: either the measured
CHSH parameter S did not clearly exceed the classical bound of
{config.CHSH_CLASSICAL_BOUND}, or the measured QBER exceeded the
acceptance threshold of {utils.pct(config.QBER_THRESHOLD)} (or both).
Continuing to use the raw key material from 06_key_generation would
risk handing a compromised or partially-known key to Alice and Bob, so
the protocol correctly discards it rather than ever exposing it as a
usable secret. See 08_security/security_report.txt for the exact
reason(s) this run was rejected.
"""
    utils.write_text(os.path.join(dirpath, "final_key.txt"), key_txt)
    utils.write_text(os.path.join(dirpath, "explanation.txt"), explanation)


def write_summary(run_dir, total, chsh_count, key_count, discarded_count,
                   s_value, qber, raw_key_len, final_key_len, decision, report):
    content = f"""E91 PROTOCOL RUN -- SUMMARY
{utils.divider("=")}
Read this file first for a one-page overview of the run. Every numbered
folder in this directory contains the full detail behind one line here.

Generated Pairs
{total}
    |
    v
CHSH Pairs
{chsh_count}
    |
    v
Key Pairs
{key_count}
    |
    v
Discarded
{discarded_count}
    |
    v
Bell Parameter (S)
{s_value:.3f}
    |
    v
QBER
{utils.pct(qber)}
    |
    v
Raw Key Length
{raw_key_len}
    |
    v
Reconciliation Leak
{report.get('leak_bits', 'N/A')} bits
    |
    v
Final Key Length
{final_key_len}
    |
    v
Decision
{"ACCEPT" if decision["accept"] else "ABORT"}

{utils.divider("=")}
FOLDER GUIDE
{utils.divider("=")}
00_configuration  - run parameters and why they were chosen
01_entanglement   - what a Bell pair is and how pairs are distributed
02_measurement    - raw, unfiltered detector outcomes for every pair
03_basis_reveal   - the public announcement of bases only
04_classification - sorting pairs into CHSH / Key / Discarded
05_chsh           - expectation values, the CHSH equation, and S
06_key_generation - Alice's and Bob's raw key bit strings
07_qber           - bit-by-bit error comparison and QBER
08_security       - the ACCEPT/ABORT decision and its reasoning
10_reconciliation - Error correction using LDPC codes
11_privacy_amplification - Distilling the final secret key
12_final_key      - The final shared secret, or why none was produced
plots/            - five summary figures for all of the above
"""
    utils.write_text(os.path.join(run_dir, "summary.txt"), content)


def main():
    print("E91 Quantum Key Distribution Simulator")
    print(utils.divider("="))
    print(f"Generating {config.NUM_PAIRS} entangled pairs (seed={config.RANDOM_SEED})...")

    run_dir = utils.make_run_directory()

    # Run the full E91 pipeline, including reconciliation and privacy
    # amplification, using the same logic as the GUI adapter.
    # This ensures the command-line report is just as complete.
    from e91_gui_adapter import run_e91_simulation
    report = run_e91_simulation(n=config.NUM_PAIRS, seed=config.RANDOM_SEED,
                                noise_probability=config.NOISE_PROBABILITY, eve_probability=config.EVE_PROBABILITY)

    # For the detailed report, we need to re-generate the raw records and
    # intermediate data structures that the `write_*` functions expect.
    # We use the same parameters from the report to ensure consistency.
    records = e91.generate_pairs(num_pairs=report["num_generated"], seed=report.get("seed"))
    chsh_pairs, key_pairs, discarded_pairs = analysis.classify_pairs(records)
    expectation_values, grouped = analysis.compute_expectation_values(chsh_pairs)
    _, e_components = analysis.compute_chsh_s(expectation_values)
    alice_bits, bob_bits, used_pair_ids = analysis.extract_raw_keys(key_pairs)
    _, mismatches, _ = analysis.compute_qber(alice_bits, bob_bits)

    # Use the results from the single, unified `report` dictionary as the
    # source of truth for all summary values.
    s_value = report["chsh_s_value"]
    qber = report["qber"]
    decision = {"accept": report["accept"], "chsh_pass": report["chsh_pass"], "qber_pass": report["qber_pass"]}
    raw_key_len = len(report["alice_bits"])
    final_key_len = report.get("final_key_length", 0)

    num_generated = report["num_generated"]
    num_chsh = report["num_chsh"]
    num_key = report["num_key"]
    num_discarded = report["num_discarded"]

    print(f"  CHSH pairs: {num_chsh}   Key pairs: {num_key}   Discarded: {num_discarded}")
    print(f"  S = {s_value:.3f}   QBER = {utils.pct(qber)}")
    print(f"  Security decision: {'ACCEPT' if decision['accept'] else 'ABORT'}")
    print("Writing full protocol notebook to:", run_dir)

    # --- Write every stage's data + explanation files.
    write_configuration(run_dir)
    write_entanglement_stage(run_dir, records)
    write_measurement_stage(run_dir, records)
    write_basis_reveal_stage(run_dir, records)
    write_classification_stage(run_dir, chsh_pairs, key_pairs, discarded_pairs, num_generated)
    write_chsh_stage(run_dir, grouped, expectation_values, s_value, e_components)
    write_key_generation_stage(run_dir, key_pairs, alice_bits, bob_bits, used_pair_ids)
    write_qber_stage(run_dir, alice_bits, bob_bits, mismatches, qber)
    write_security_stage(run_dir, s_value, qber, decision)
    write_reconciliation_stage(run_dir, report)
    write_privacy_amplification_stage(run_dir, report)
    final_key_bits = report.get("final_key_alice", [])
    write_final_key_stage(run_dir, decision, final_key_bits)
    write_summary(run_dir, num_generated, num_chsh, num_key, num_discarded,
                  s_value, qber, raw_key_len, final_key_len, decision, report)

    # --- Plots.
    plotting.generate_all_plots(
        run_dir, expectation_values, s_value, records,
        alice_bits, bob_bits, mismatches,
        num_chsh, num_key, num_discarded,
    )

    print("Done. Start with summary.txt in the run folder above.")


if __name__ == "__main__":
    main()
