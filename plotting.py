"""
plotting.py
===========
Generates every figure that goes into the run's plots/ folder:

    bell_violation.png     - measured expectation values, S vs bounds
    correlation_matrix.png - full 3x3 heatmap of E(Ai,Bj) for all angles
    basis_distribution.png - how many pairs landed in each basis combo
    qber_plot.png           - bit-by-bit key comparison, errors highlighted
    key_generation.png      - cumulative growth of the raw key

Matplotlib is used with a non-interactive backend so this runs headless.
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import os

import config
from e91 import singlet_correlation


def plot_bell_violation(expectation_values, s_value, out_path):
    labels = ["E(A1,B1)", "E(A1,B3)", "E(A3,B1)", "E(A3,B3)"]
    values = [
        expectation_values[("A1", "B1")],
        expectation_values[("A1", "B3")],
        expectation_values[("A3", "B1")],
        expectation_values[("A3", "B3")],
    ]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))

    colors = ["#4C72B0" if v >= 0 else "#C44E52" for v in values]
    axes[0].bar(labels, values, color=colors)
    axes[0].axhline(0, color="black", linewidth=0.8)
    axes[0].set_ylim(-1.1, 1.1)
    axes[0].set_ylabel("Expectation value")
    axes[0].set_title("Measured correlations used in the CHSH sum")

    bars_labels = ["Classical\nbound", "Measured\nS", "Quantum\nmax"]
    bars_values = [config.CHSH_CLASSICAL_BOUND, s_value, 2 * np.sqrt(2)]
    bar_colors = ["#999999", "#55A868" if s_value > config.CHSH_CLASSICAL_BOUND else "#C44E52", "#999999"]
    axes[1].bar(bars_labels, bars_values, color=bar_colors)
    axes[1].set_ylim(0, 3)
    axes[1].axhline(config.CHSH_CLASSICAL_BOUND, color="black", linestyle="--", linewidth=1)
    axes[1].set_ylabel("CHSH parameter S")
    axes[1].set_title(f"S = {s_value:.3f}")

    fig.suptitle("CHSH Bell Test Result")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_correlation_matrix(out_path):
    """
    Full theoretical vs empirical correlation isn't needed here -- this
    figure shows the *theoretical* quantum prediction E(theta_a,
    theta_b) = -cos(theta_a - theta_b) for all 3x3 combinations of
    Alice's and Bob's analyser angles, so a reader can see at a glance
    why the two matching-angle combinations (used for the key) sit at
    E=-1, while the CHSH combinations sit at intermediate values.
    """
    a_names = list(config.ALICE_BASES.keys())
    b_names = list(config.BOB_BASES.keys())

    matrix = np.zeros((len(a_names), len(b_names)))
    for i, an in enumerate(a_names):
        for j, bn in enumerate(b_names):
            matrix[i, j] = singlet_correlation(config.ALICE_BASES[an], config.BOB_BASES[bn])

    fig, ax = plt.subplots(figsize=(5.5, 5))
    im = ax.imshow(matrix, cmap="RdBu", vmin=-1, vmax=1)
    ax.set_xticks(range(len(b_names)))
    ax.set_xticklabels([f"{n}\n({config.BOB_BASES[n]:.0f} deg)" for n in b_names])
    ax.set_yticks(range(len(a_names)))
    ax.set_yticklabels([f"{n} ({config.ALICE_BASES[n]:.0f} deg)" for n in a_names])

    for i in range(len(a_names)):
        for j in range(len(b_names)):
            ax.text(j, i, f"{matrix[i, j]:.2f}", ha="center", va="center",
                     color="white" if abs(matrix[i, j]) > 0.5 else "black")

    fig.colorbar(im, ax=ax, label="E(theta_a, theta_b) = -cos(theta_a - theta_b)")
    ax.set_title("Theoretical Singlet-State Correlations")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_basis_distribution(records, out_path):
    a_names = list(config.ALICE_BASES.keys())
    b_names = list(config.BOB_BASES.keys())

    counts = np.zeros((len(a_names), len(b_names)))
    for r in records:
        i = a_names.index(r["alice_basis"])
        j = b_names.index(r["bob_basis"])
        counts[i, j] += 1

    fig, ax = plt.subplots(figsize=(5.5, 5))
    im = ax.imshow(counts, cmap="Blues")
    ax.set_xticks(range(len(b_names)))
    ax.set_xticklabels(b_names)
    ax.set_yticks(range(len(a_names)))
    ax.set_yticklabels(a_names)

    chsh_set = set(config.CHSH_BASIS_PAIRS)
    key_set = set(config.KEY_BASIS_PAIRS)

    for i, an in enumerate(a_names):
        for j, bn in enumerate(b_names):
            combo = (an, bn)
            tag = ""
            if combo in chsh_set:
                tag = "\n(CHSH)"
            elif combo in key_set:
                tag = "\n(KEY)"
            else:
                tag = "\n(discard)"
            ax.text(j, i, f"{int(counts[i, j])}{tag}", ha="center", va="center", fontsize=8,
                     color="white" if counts[i, j] > counts.max() / 2 else "black")

    fig.colorbar(im, ax=ax, label="Pair count")
    ax.set_title("Basis Combination Distribution")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_qber(alice_bits, bob_bits, mismatches, out_path, max_bits_shown=200):
    n = min(len(alice_bits), max_bits_shown)
    x = np.arange(n)
    a = np.array(alice_bits[:n])
    b = np.array(bob_bits[:n])

    fig, ax = plt.subplots(figsize=(11, 3.5))
    ax.scatter(x, a + 0.05, s=10, label="Alice bit", color="#4C72B0")
    ax.scatter(x, b - 0.05, s=10, label="Bob bit", color="#DD8452")

    shown_mismatches = [m for m in mismatches if m < n]
    for m in shown_mismatches:
        ax.axvline(m, color="#C44E52", alpha=0.3, linewidth=1)

    ax.set_yticks([0, 1])
    ax.set_ylim(-0.3, 1.3)
    ax.set_xlabel(f"Key bit index (first {n} of {len(alice_bits)} shown)")
    ax.set_title(f"Raw Key Comparison -- {len(mismatches)} errors in {len(alice_bits)} bits "
                 f"(QBER = {100 * len(mismatches) / max(1, len(alice_bits)):.2f}%)")
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_key_generation(chsh_count, key_count, discarded_count, out_path):
    labels = ["CHSH pairs", "Key pairs", "Discarded pairs"]
    values = [chsh_count, key_count, discarded_count]
    colors = ["#55A868", "#4C72B0", "#999999"]

    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.pie(values, labels=[f"{l}\n({v})" for l, v in zip(labels, values)],
           colors=colors, autopct="%1.1f%%", startangle=90)
    ax.set_title("Classification of All Generated Pairs")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def generate_all_plots(run_dir, expectation_values, s_value, records,
                        alice_bits, bob_bits, mismatches,
                        chsh_count, key_count, discarded_count):
    plots_dir = os.path.join(run_dir, "plots")
    plot_bell_violation(expectation_values, s_value, os.path.join(plots_dir, "bell_violation.png"))
    plot_correlation_matrix(os.path.join(plots_dir, "correlation_matrix.png"))
    plot_basis_distribution(records, os.path.join(plots_dir, "basis_distribution.png"))
    plot_qber(alice_bits, bob_bits, mismatches, os.path.join(plots_dir, "qber_plot.png"))
    plot_key_generation(chsh_count, key_count, discarded_count, os.path.join(plots_dir, "key_generation.png"))
