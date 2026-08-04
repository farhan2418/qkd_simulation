"""
utils.py
========
Small, reusable helper functions used across the simulator: directory
handling, timestamped run folders, CSV writing, and human-readable text
formatting. Keeping these here means the "physics" modules (e91.py,
analysis.py) stay focused on the protocol itself.
"""

import os
import csv
import datetime


def make_run_directory(base_output_dir="outputs"):
    """
    Create (and return the path to) a fresh, timestamped run directory
    of the form outputs/run_YYYY-MM-DD_HH-MM-SS, together with all the
    numbered protocol-stage subfolders and the plots folder.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir = os.path.join(base_output_dir, f"run_{timestamp}")

    stage_dirs = [
        "00_configuration",
        "01_entanglement",
        "02_measurement",
        "03_basis_reveal",
        "04_classification",
        "05_chsh",
        "06_key_generation",
        "07_qber",
        "08_security",
        "10_reconciliation",
        "11_privacy_amplification",
        "12_final_key",
        "plots",
    ]
    # Note: 09 is deliberately skipped, as it was the old final_key stage.
    for stage in stage_dirs:
        os.makedirs(os.path.join(run_dir, stage), exist_ok=True)

    return run_dir


def write_text(path, content):
    """Write a plain-text explanation or report file."""
    with open(path, "w") as f:
        f.write(content)


def write_csv(path, header, rows):
    """Write a list of row-tuples/lists to a CSV file with a header."""
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def bits_to_string(bits):
    """Convert a list/array of 0/1 integers into a compact bit string."""
    return "".join(str(int(b)) for b in bits)


def pct(x):
    """Format a fraction as a percentage string with 2 decimal places."""
    return f"{x * 100:.2f}%"


def divider(char="-", width=70):
    return char * width
