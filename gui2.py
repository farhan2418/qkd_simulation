import sys

from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QTextEdit,
    QRadioButton,
    QButtonGroup,
    QGroupBox,
    QGridLayout,
    QVBoxLayout,
    QHBoxLayout,
    QStackedWidget,
    QMessageBox,
)

from main import run_simulation as run_bb84_simulation
from e91_gui_adapter import run_e91_simulation


# Indices into the left/right QStackedWidgets. Kept as constants so
# "which protocol is showing" is never a magic 0/1 scattered everywhere.
PROTOCOL_BB84 = 0
PROTOCOL_E91 = 1


class QKDSimulatorGUI(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("QKD Simulator V3.2")
        self.resize(1000, 700)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()

        # Make sure labels / stacked pages agree with whichever radio
        # button starts checked.
        self.on_protocol_changed()

    ##################################################
    # Create Widgets
    ##################################################

    def create_widgets(self):

        # ----------------------------
        # Protocol Selector
        # ----------------------------

        self.bb84_protocol = QRadioButton("BB84")
        self.e91_protocol = QRadioButton("E91")

        self.e91_protocol.setChecked(True)

        self.protocol_group = QButtonGroup()
        self.protocol_group.addButton(self.bb84_protocol)
        self.protocol_group.addButton(self.e91_protocol)

        # ----------------------------
        # Simulation Inputs (shared, label swaps by protocol)
        # ----------------------------

        self.n_label = QLabel("Number of Photons")

        self.n_input = QLineEdit("1000")

        self.seed_input = QLineEdit()
        self.seed_input.setPlaceholderText("Leave blank for random")

        # ----------------------------
        # BB84 Channel Inputs
        # ----------------------------

        self.ideal_channel = QRadioButton("Ideal Channel")
        self.fiber_channel = QRadioButton("Fiber Channel")

        self.fiber_channel.setChecked(True)

        self.channel_group = QButtonGroup()
        self.channel_group.addButton(self.ideal_channel)
        self.channel_group.addButton(self.fiber_channel)

        self.distance_input = QLineEdit("10")
        self.attenuation_input = QLineEdit("0.20")

        self.bitflip_input = QLineEdit("0.00")
        self.bitflip_input.setPlaceholderText("0.00 - 1.00")

        # ----------------------------
        # E91 Physics Inputs
        # ----------------------------

        self.noise_prob_input = QLineEdit("0.02")
        self.noise_prob_input.setPlaceholderText("0.00 - 1.00")

        self.eve_prob_input = QLineEdit("0.00")
        self.eve_prob_input.setPlaceholderText("0.00 - 1.00")

        self.e91_ideal_channel = QRadioButton("Ideal Channel")
        self.e91_fiber_channel = QRadioButton("Fiber Channel")

        self.e91_ideal_channel.setChecked(True)

        self.e91_channel_group = QButtonGroup()
        self.e91_channel_group.addButton(self.e91_ideal_channel)
        self.e91_channel_group.addButton(self.e91_fiber_channel)

        self.e91_distance_input = QLineEdit("10")
        self.e91_attenuation_input = QLineEdit("0.20")

        # ----------------------------
        # Run Button
        # ----------------------------

        self.run_button = QPushButton("Run Simulation")

        # ----------------------------
        # BB84 Dashboard Labels
        # ----------------------------

        self.photons_sent = QLabel("-")
        self.photons_received = QLabel("-")
        self.photons_lost = QLabel("-")

        self.channel_efficiency = QLabel("-")
        self.basis_agreement = QLabel("-")
        self.sifting_efficiency = QLabel("-")

        self.sifted_key = QLabel("-")
        self.qber = QLabel("-")

        # ----------------------------
        # E91 Dashboard Labels
        # ----------------------------

        self.pairs_generated = QLabel("-")
        self.key_pairs = QLabel("-")
        self.chsh_pairs = QLabel("-")
        self.discarded_pairs = QLabel("-")

        self.chsh_s_value = QLabel("-")
        self.chsh_bound_label = QLabel("-")
        self.chsh_result = QLabel("-")

        self.e91_sifted_key = QLabel("-")
        self.e91_qber = QLabel("-")
        self.security_decision = QLabel("-")

        self.e91_pairs_lost = QLabel("-")
        self.e91_transmittance = QLabel("-")

        # ----------------------------
        # E91 Reconciliation / Privacy Amplification Labels
        # ----------------------------

        self.recon_status = QLabel("-")
        self.recon_code_rate = QLabel("-")
        self.recon_leak_bits = QLabel("-")
        self.recon_bp = QLabel("-")
        self.final_key_length = QLabel("-")
        self.final_keys_match = QLabel("-")

        # ----------------------------
        # Console
        # ----------------------------

        self.console = QTextEdit()
        self.console.setReadOnly(True)

    ##################################################
    # Layout
    ##################################################

    def create_layout(self):

        main_layout = QVBoxLayout()

        main_layout.addWidget(self.create_protocol_box())

        body_layout = QHBoxLayout()

        left_panel = self.create_left_panel()
        right_panel = self.create_right_panel()

        body_layout.addLayout(left_panel, 1)
        body_layout.addLayout(right_panel, 2)

        main_layout.addLayout(body_layout)

        self.setLayout(main_layout)

    ##################################################
    # Protocol Box
    ##################################################

    def create_protocol_box(self):

        box = QGroupBox("Protocol")

        layout = QHBoxLayout()

        layout.addWidget(self.bb84_protocol)
        layout.addWidget(self.e91_protocol)
        layout.addStretch()

        box.setLayout(layout)

        return box

    ##################################################
    # Left Panel
    ##################################################

    def create_left_panel(self):

        layout = QVBoxLayout()

        layout.addWidget(self.create_simulation_box())

        # Stacked protocol-specific input pages: index 0 = BB84
        # channel box (unchanged), index 1 = E91 physics box.
        self.left_stack = QStackedWidget()
        self.left_stack.addWidget(self.create_channel_box())
        self.left_stack.addWidget(self.create_e91_physics_box())

        layout.addWidget(self.left_stack)

        layout.addStretch()

        layout.addWidget(self.run_button)

        return layout

    ##################################################
    # Right Panel
    ##################################################

    def create_right_panel(self):

        layout = QVBoxLayout()

        # Stacked protocol-specific results pages: index 0 = BB84
        # results dashboard (unchanged), index 1 = E91 results
        # dashboard + reconciliation/PA box stacked together.
        self.right_stack = QStackedWidget()
        self.right_stack.addWidget(self.create_results_box())

        e91_results_page = QWidget()
        e91_results_layout = QVBoxLayout()
        e91_results_layout.addWidget(self.create_e91_results_box())
        e91_results_layout.addWidget(self.create_e91_recon_box())
        e91_results_page.setLayout(e91_results_layout)
        self.right_stack.addWidget(e91_results_page)

        layout.addWidget(self.right_stack)

        layout.addWidget(self.create_console_box())

        return layout

    ##################################################
    # Simulation Box (shared)
    ##################################################

    def create_simulation_box(self):

        box = QGroupBox("Simulation")

        layout = QGridLayout()

        layout.addWidget(self.n_label, 0, 0)
        layout.addWidget(self.n_input, 0, 1)

        layout.addWidget(QLabel("Random Seed"), 1, 0)
        layout.addWidget(self.seed_input, 1, 1)

        box.setLayout(layout)

        return box

    ##################################################
    # Channel Box (BB84 -- unchanged)
    ##################################################

    def create_channel_box(self):

        box = QGroupBox("Channel (BB84)")

        layout = QVBoxLayout()

        layout.addWidget(self.ideal_channel)
        layout.addWidget(self.fiber_channel)

        distance_layout = QGridLayout()
        distance_layout.addWidget(QLabel("Distance (km)"), 0, 0)
        distance_layout.addWidget(self.distance_input, 0, 1)
        layout.addLayout(distance_layout)

        attenuation_layout = QGridLayout()
        attenuation_layout.addWidget(QLabel("Attenuation (dB/km)"), 0, 0)
        attenuation_layout.addWidget(self.attenuation_input, 0, 1)
        layout.addLayout(attenuation_layout)

        bitflip_layout = QGridLayout()
        bitflip_layout.addWidget(QLabel("Bit Flip Probability"), 0, 0)
        bitflip_layout.addWidget(self.bitflip_input, 0, 1)
        layout.addLayout(bitflip_layout)

        box.setLayout(layout)

        return box

    ##################################################
    # Physics Box (E91 -- new)
    ##################################################

    def create_e91_physics_box(self):

        box = QGroupBox("Physics (E91)")

        outer = QVBoxLayout()

        outer.addWidget(self.e91_ideal_channel)
        outer.addWidget(self.e91_fiber_channel)

        layout = QGridLayout()

        layout.addWidget(QLabel("Distance (km)"), 0, 0)
        layout.addWidget(self.e91_distance_input, 0, 1)

        layout.addWidget(QLabel("Attenuation (dB/km)"), 1, 0)
        layout.addWidget(self.e91_attenuation_input, 1, 1)

        layout.addWidget(QLabel("Channel Noise Probability"), 2, 0)
        layout.addWidget(self.noise_prob_input, 2, 1)

        layout.addWidget(QLabel("Eavesdropper (Eve) Probability"), 3, 0)
        layout.addWidget(self.eve_prob_input, 3, 1)

        outer.addLayout(layout)

        note = QLabel(
            "Ekert 1991 three-angle scheme.\n"
            "Half the pairs go to the CHSH Bell test,\n"
            "half (matching bases) become key material.\n"
            "Fiber channel drops pairs in flight before\n"
            "classification (independent of noise/Eve)."
        )
        note.setWordWrap(True)
        outer.addWidget(note)

        box.setLayout(outer)

        return box

    ##################################################
    # Results Box (BB84 -- unchanged)
    ##################################################

    def create_results_box(self):

        box = QGroupBox("Results Dashboard (BB84)")

        layout = QGridLayout()

        layout.addWidget(QLabel("Photons Sent"), 0, 0)
        layout.addWidget(self.photons_sent, 0, 1)

        layout.addWidget(QLabel("Photons Received"), 1, 0)
        layout.addWidget(self.photons_received, 1, 1)

        layout.addWidget(QLabel("Photons Lost"), 2, 0)
        layout.addWidget(self.photons_lost, 2, 1)

        layout.addWidget(QLabel("Channel Efficiency"), 3, 0)
        layout.addWidget(self.channel_efficiency, 3, 1)

        layout.addWidget(QLabel("Basis Agreement"), 4, 0)
        layout.addWidget(self.basis_agreement, 4, 1)

        layout.addWidget(QLabel("Sifting Efficiency"), 5, 0)
        layout.addWidget(self.sifting_efficiency, 5, 1)

        layout.addWidget(QLabel("Sifted Key Length"), 6, 0)
        layout.addWidget(self.sifted_key, 6, 1)

        layout.addWidget(QLabel("QBER"), 7, 0)
        layout.addWidget(self.qber, 7, 1)

        box.setLayout(layout)

        return box

    ##################################################
    # Results Box (E91 -- new)
    ##################################################

    def create_e91_results_box(self):

        box = QGroupBox("Results Dashboard (E91)")

        layout = QGridLayout()

        layout.addWidget(QLabel("Pairs Generated"), 0, 0)
        layout.addWidget(self.pairs_generated, 0, 1)

        layout.addWidget(QLabel("Pairs Lost (fiber channel)"), 1, 0)
        layout.addWidget(self.e91_pairs_lost, 1, 1)

        layout.addWidget(QLabel("Transmittance"), 2, 0)
        layout.addWidget(self.e91_transmittance, 2, 1)

        layout.addWidget(QLabel("Key Pairs (matching basis)"), 3, 0)
        layout.addWidget(self.key_pairs, 3, 1)

        layout.addWidget(QLabel("CHSH Pairs (Bell test)"), 4, 0)
        layout.addWidget(self.chsh_pairs, 4, 1)

        layout.addWidget(QLabel("Discarded Pairs"), 5, 0)
        layout.addWidget(self.discarded_pairs, 5, 1)

        layout.addWidget(QLabel("CHSH S Value"), 6, 0)
        layout.addWidget(self.chsh_s_value, 6, 1)

        layout.addWidget(QLabel("Classical / Quantum Bound"), 7, 0)
        layout.addWidget(self.chsh_bound_label, 7, 1)

        layout.addWidget(QLabel("Bell Test Result"), 8, 0)
        layout.addWidget(self.chsh_result, 8, 1)

        layout.addWidget(QLabel("Sifted Key Length"), 9, 0)
        layout.addWidget(self.e91_sifted_key, 9, 1)

        layout.addWidget(QLabel("QBER"), 10, 0)
        layout.addWidget(self.e91_qber, 10, 1)

        layout.addWidget(QLabel("Security Decision"), 11, 0)
        layout.addWidget(self.security_decision, 11, 1)

        box.setLayout(layout)

        return box

    ##################################################
    # Reconciliation / Privacy Amplification Box (E91 -- new)
    ##################################################

    def create_e91_recon_box(self):

        box = QGroupBox("Reconciliation & Privacy Amplification (E91)")

        layout = QGridLayout()

        layout.addWidget(QLabel("Status"), 0, 0)
        layout.addWidget(self.recon_status, 0, 1)

        layout.addWidget(QLabel("LDPC Code Rate"), 1, 0)
        layout.addWidget(self.recon_code_rate, 1, 1)

        layout.addWidget(QLabel("Public Leak (bits)"), 2, 0)
        layout.addWidget(self.recon_leak_bits, 2, 1)

        layout.addWidget(QLabel("Belief Propagation"), 3, 0)
        layout.addWidget(self.recon_bp, 3, 1)

        layout.addWidget(QLabel("Final Secret Key Length"), 4, 0)
        layout.addWidget(self.final_key_length, 4, 1)

        layout.addWidget(QLabel("Alice/Bob Keys Match"), 5, 0)
        layout.addWidget(self.final_keys_match, 5, 1)

        box.setLayout(layout)

        return box

    ##################################################
    # Console Box
    ##################################################

    def create_console_box(self):

        box = QGroupBox("Simulation Log")

        layout = QVBoxLayout()
        layout.addWidget(self.console)
        box.setLayout(layout)

        return box

    ##################################################
    # Signals
    ##################################################

    def connect_signals(self):

        self.run_button.clicked.connect(self.run_clicked)

        self.bb84_protocol.toggled.connect(self.on_protocol_changed)
        self.e91_protocol.toggled.connect(self.on_protocol_changed)

    ##################################################
    # Protocol Switch
    ##################################################

    def selected_protocol(self):

        return "bb84" if self.bb84_protocol.isChecked() else "e91"

    def on_protocol_changed(self):

        if self.selected_protocol() == "bb84":

            self.n_label.setText("Number of Photons")
            self.left_stack.setCurrentIndex(PROTOCOL_BB84)
            self.right_stack.setCurrentIndex(PROTOCOL_BB84)

        else:

            self.n_label.setText("Number of Entangled Pairs")
            self.left_stack.setCurrentIndex(PROTOCOL_E91)
            self.right_stack.setCurrentIndex(PROTOCOL_E91)

    ##################################################
    # PART 1 ENDS HERE
    ##################################################

    ##################################################
    # Read Inputs
    ##################################################

    def read_common_inputs(self):

        n_text = self.n_input.text().strip()
        seed_text = self.seed_input.text().strip()

        return {
            "n": int(n_text) if n_text else 0,
            "seed": None if seed_text == "" else int(seed_text),
        }

    def read_bb84_inputs(self):

        inputs = self.read_common_inputs()

        distance_text = self.distance_input.text().strip()
        attenuation_text = self.attenuation_input.text().strip()
        bitflip_text = self.bitflip_input.text().strip()

        inputs.update({
            "distance_km": float(distance_text) if distance_text else 0.0,
            "attenuation_db_per_km": (
                float(attenuation_text) if attenuation_text else 0.0
            ),
            "bit_flip_probability": float(bitflip_text) if bitflip_text else 0.0,
            "channel_type": (
                "ideal" if self.ideal_channel.isChecked() else "fiber"
            ),
        })

        return inputs

    def read_e91_inputs(self):

        inputs = self.read_common_inputs()

        noise_text = self.noise_prob_input.text().strip()
        eve_text = self.eve_prob_input.text().strip()
        distance_text = self.e91_distance_input.text().strip()
        attenuation_text = self.e91_attenuation_input.text().strip()

        inputs.update({
            "noise_probability": float(noise_text) if noise_text else 0.0,
            "eve_probability": float(eve_text) if eve_text else 0.0,
            "channel_type": (
                "ideal" if self.e91_ideal_channel.isChecked() else "fiber"
            ),
            "distance_km": float(distance_text) if distance_text else 0.0,
            "attenuation_db_per_km": (
                float(attenuation_text) if attenuation_text else 0.0
            ),
        })

        return inputs

    ##################################################
    # Update Dashboard (BB84 -- unchanged)
    ##################################################

    def update_dashboard(self, report):

        self.photons_sent.setText(str(report["photons_sent"]))
        self.photons_received.setText(str(report["photons_received"]))
        self.photons_lost.setText(str(report["photons_lost"]))

        self.channel_efficiency.setText(f"{report['channel_efficiency']:.2%}")
        self.basis_agreement.setText(f"{report['basis_agreement']:.2%}")
        self.sifting_efficiency.setText(f"{report['sifting_efficiency']:.2%}")

        self.sifted_key.setText(str(len(report["sifted_alice"])))
        self.qber.setText(f"{report['qber']:.2%}")

    ##################################################
    # Update Dashboard (E91 -- new)
    ##################################################

    def update_e91_dashboard(self, report):

        self.pairs_generated.setText(str(report["num_generated"]))
        self.e91_pairs_lost.setText(str(report["num_lost"]))
        self.e91_transmittance.setText(f"{report['transmittance']:.2%}")
        self.key_pairs.setText(str(report["num_key"]))
        self.chsh_pairs.setText(str(report["num_chsh"]))
        self.discarded_pairs.setText(str(report["num_discarded"]))

        self.chsh_s_value.setText(f"{report['chsh_s_value']:.4f}")

        self.chsh_bound_label.setText(
            f"> {report['chsh_classical_bound']:.2f} "
            f"(+{report['chsh_margin']:.2f} margin), Tsirelson 2.8284"
        )

        self.chsh_result.setText(
            "\u2713 Bell inequality violated"
            if report["chsh_pass"]
            else "\u2717 No Bell violation"
        )

        self.e91_sifted_key.setText(str(len(report["alice_bits"])))
        self.e91_qber.setText(f"{report['qber']:.2%}")

        self.security_decision.setText(
            "ACCEPT" if report["accept"] else "ABORT"
        )

    ##################################################
    # Update Reconciliation / PA Dashboard (E91 -- new)
    ##################################################

    def update_e91_recon_dashboard(self, report):

        if not report["recon_attempted"]:
            self.recon_status.setText("Skipped (ABORT or empty key)")
            self.recon_code_rate.setText("-")
            self.recon_leak_bits.setText("-")
            self.recon_bp.setText("-")
            self.final_key_length.setText("-")
            self.final_keys_match.setText("-")
            return

        stage_failed = report.get("recon_stage_failed")

        if stage_failed == "block_too_small":
            self.recon_status.setText("Failed (sifted key too short)")
            self.recon_code_rate.setText("-")
            self.recon_leak_bits.setText("-")
            self.recon_bp.setText("-")
            self.final_key_length.setText("-")
            self.final_keys_match.setText("-")
            return

        self.recon_code_rate.setText(f"{report['code_rate']:.3f}")
        self.recon_leak_bits.setText(str(report["leak_bits"]))
        self.recon_bp.setText(
            "Converged" if report["bp_converged"] else "Did not converge"
        )

        if stage_failed == "reconciliation":
            self.recon_status.setText("Failed (BP/verification)")
            self.final_key_length.setText("-")
            self.final_keys_match.setText("-")
            return

        self.final_key_length.setText(str(report["final_key_length"]))
        self.final_keys_match.setText(
            "Yes" if report["keys_match"] else "No"
        )

        if stage_failed == "privacy_amplification":
            self.recon_status.setText("Reconciled, but PA yielded 0 bits")
        else:
            self.recon_status.setText("Success")

    ##################################################
    # Update Console (BB84 -- unchanged)
    ##################################################

    def update_console(self, report, inputs):

        self.console.clear()

        self.console.append("========== BB84 Simulation Started ==========")
        self.console.append(f"Photons               : {inputs['n']}")

        if inputs["seed"] is None:
            self.console.append("Random Seed           : None")
        else:
            self.console.append(f"Random Seed           : {inputs['seed']}")

        self.console.append(f"Channel               : {inputs['channel_type'].capitalize()}")
        self.console.append(f"Distance              : {inputs['distance_km']:.2f} km")
        self.console.append(f"Attenuation           : {inputs['attenuation_db_per_km']:.2f} dB/km")
        self.console.append(f"Bit Flip Probability  : {inputs['bit_flip_probability']:.2%}")
        self.console.append("")
        self.console.append("Simulation Complete.")
        self.console.append("----------------------------------------")
        self.console.append(f"Photons Sent          : {report['photons_sent']}")
        self.console.append(f"Photons Received      : {report['photons_received']}")
        self.console.append(f"Photons Lost          : {report['photons_lost']}")
        self.console.append("")
        self.console.append(f"Calculated Transmittance : {report['transmission_efficiency']:.2%}")
        self.console.append(f"Channel Efficiency       : {report['channel_efficiency']:.2%}")
        self.console.append(f"Basis Agreement          : {report['basis_agreement']:.2%}")
        self.console.append(f"Sifting Efficiency       : {report['sifting_efficiency']:.2%}")
        self.console.append("")
        self.console.append(f"Sifted Key Length     : {len(report['sifted_alice'])}")
        self.console.append(f"QBER                  : {report['qber']:.2%}")

    ##################################################
    # Update Console (E91 -- new)
    ##################################################

    def update_e91_console(self, report, inputs):

        self.console.clear()

        self.console.append("========== E91 Simulation Started ==========")
        self.console.append(f"Entangled Pairs         : {inputs['n']}")

        if inputs["seed"] is None:
            self.console.append("Random Seed             : None")
        else:
            self.console.append(f"Random Seed             : {inputs['seed']}")

        self.console.append(f"Channel                 : {inputs['channel_type'].capitalize()}")

        if inputs["channel_type"] == "fiber":
            self.console.append(f"Distance                : {inputs['distance_km']:.2f} km")
            self.console.append(f"Attenuation             : {inputs['attenuation_db_per_km']:.2f} dB/km")

        self.console.append(f"Channel Noise Prob.     : {inputs['noise_probability']:.2%}")
        self.console.append(f"Eavesdropper Prob.      : {inputs['eve_probability']:.2%}")
        self.console.append("")
        self.console.append("Simulation Complete.")
        self.console.append("----------------------------------------")
        self.console.append(f"Pairs Generated         : {report['num_generated']}")
        self.console.append(f"Pairs Lost (fiber)      : {report['num_lost']} "
                             f"(transmittance {report['transmittance']:.2%})")
        self.console.append(f"Key Pairs (sifted)      : {report['num_key']}")
        self.console.append(f"CHSH Pairs (Bell test)  : {report['num_chsh']}")
        self.console.append(f"Discarded Pairs         : {report['num_discarded']}")
        self.console.append("")
        self.console.append(f"CHSH S Value            : {report['chsh_s_value']:.4f}")
        self.console.append(
            f"Classical Bound         : {report['chsh_classical_bound']:.2f} "
            f"(+{report['chsh_margin']:.2f} margin)"
        )
        self.console.append(
            "Bell Test               : "
            + ("PASS (entanglement confirmed)" if report["chsh_pass"] else "FAIL")
        )
        self.console.append("")
        self.console.append(f"Sifted Key Length       : {len(report['alice_bits'])}")
        self.console.append(f"QBER                    : {report['qber']:.2%}")
        self.console.append(f"QBER Threshold          : {report['qber_threshold']:.2%}")
        self.console.append("")

        if not report["recon_attempted"]:
            self.console.append("Reconciliation          : Skipped (ABORT or empty sifted key)")
        else:
            stage_failed = report.get("recon_stage_failed")
            if stage_failed == "block_too_small":
                self.console.append("Reconciliation          : Failed -- sifted key too short for any LDPC block size")
            else:
                self.console.append(
                    f"Reconciliation          : code_rate={report['code_rate']:.3f}, "
                    f"leak={report['leak_bits']} bits, "
                    f"BP {'converged' if report['bp_converged'] else 'did not converge'}"
                )
                if stage_failed == "reconciliation":
                    self.console.append("                          FAILED (BP/verification mismatch) -- block discarded")
                else:
                    self.console.append(
                        f"Privacy Amplification   : final key = {report['final_key_length']} bits, "
                        f"Alice/Bob match = {report['keys_match']}"
                    )
        self.console.append("")
        if report.get("notebook_path"):
            self.console.append(f"Full report saved to: {report['notebook_path']}")


    ##################################################
    # Decision (BB84 -- unchanged)
    ##################################################

    def show_decision(self, report):

        self.console.append("")

        QBER_THRESHOLD = 0.08

        if report["qber"] <= QBER_THRESHOLD:
            self.console.append("\u2713 QBER within acceptable threshold.")
            self.console.append("\u2713 Proceeding to Error Correction.")
        else:
            self.console.append("\u2717 QBER exceeds acceptable threshold.")
            self.console.append("\u2717 Error too large for Error Correction.")
            self.console.append("\u2717 Abort key generation and re-transmit.")

    ##################################################
    # Decision (E91 -- new)
    ##################################################

    def show_e91_decision(self, report):

        self.console.append("")

        if report["chsh_pass"]:
            self.console.append("\u2713 CHSH Bell inequality violated -- entanglement confirmed.")
        else:
            self.console.append("\u2717 CHSH Bell test failed -- no confirmed entanglement.")

        if report["qber_pass"]:
            self.console.append("\u2713 QBER within acceptable threshold.")
        else:
            self.console.append("\u2717 QBER exceeds acceptable threshold.")

        if report["accept"]:
            self.console.append("\u2713 Security checks passed -- ACCEPT key, proceed to reconciliation.")
        else:
            self.console.append("\u2717 Security checks failed -- ABORT, discard key material.")
            return

        if not report["recon_attempted"]:
            return

        if report.get("recon_stage_failed") in ("reconciliation", "block_too_small"):
            self.console.append("\u2717 Reconciliation failed -- no usable key from this run.")
        elif report.get("recon_stage_failed") == "privacy_amplification":
            self.console.append("\u2717 Privacy amplification yielded 0 bits -- block too small relative to leak.")
        else:
            self.console.append(
                f"\u2713 Final secret key established: {report['final_key_length']} bits."
            )

    ##################################################
    # Run Simulation
    ##################################################

    def run_clicked(self):

        try:

            protocol = self.selected_protocol()

            if protocol == "bb84":

                inputs = self.read_bb84_inputs()

                report = run_bb84_simulation(
                    n=inputs["n"],
                    alice_seed=inputs["seed"],
                    bob_seed=inputs["seed"],
                    qber_seed=inputs["seed"],
                    channel_type=inputs["channel_type"],
                    distance_km=inputs["distance_km"],
                    attenuation_db_per_km=inputs["attenuation_db_per_km"],
                    bit_flip_probability=inputs["bit_flip_probability"],
                )

                self.update_dashboard(report)
                self.update_console(report, inputs)
                self.show_decision(report)

            else:

                inputs = self.read_e91_inputs()

                report = run_e91_simulation(
                    n=inputs["n"],
                    seed=inputs["seed"],
                    noise_probability=inputs["noise_probability"],
                    eve_probability=inputs["eve_probability"],
                    channel_type=inputs["channel_type"],
                    distance_km=inputs["distance_km"],
                    attenuation_db_per_km=inputs["attenuation_db_per_km"],
                )

                self.update_e91_dashboard(report)
                self.update_e91_recon_dashboard(report)
                self.update_e91_console(report, inputs)
                self.show_e91_decision(report)

        except Exception as e:

            QMessageBox.critical(self, "Simulation Error", str(e))


##################################################
# Main
##################################################

if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = QKDSimulatorGUI()

    window.show()

    sys.exit(app.exec())
