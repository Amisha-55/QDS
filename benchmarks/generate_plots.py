"""
Publication-Grade Visual Analytics & Figure Generator
Creates confusion matrices, channel separation and forgery probability scaling plots.
Smart India Hackathon 2026
"""

import csv
import os
import sys
import numpy as np
import matplotlib.pyplot as plt

# Ensure src is in sys.path
SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from math_model import QDSMathematicalModel
from noisy_channel import run_noisy_experiment
from run_benchmarks import OUTPUT_CSV, summarize

FIG_DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "figures")
os.makedirs(FIG_DIR, exist_ok=True)


def plot_forgery_scaling():
    """Plots the idealised Hoeffding bound on basis-guessing forgery."""
    qubit_range = np.arange(8, 256, 4)

    plt.figure(figsize=(8, 5))
    for tau in [0.10, 0.15, 0.20]:
        probs = [QDSMathematicalModel.calculate_forgery_probability(n, tau) for n in qubit_range]
        plt.semilogy(qubit_range, probs, label=f"Threshold $\\tau$ = {tau:.2f}", linewidth=2.2)

    plt.title("Idealised Forgery Bound vs. Signature Length (secret bases assumed)", fontsize=12, fontweight="bold")
    plt.xlabel("Number of Signature Qubits (N)", fontsize=11)
    plt.ylabel("Upper Bound on $P_{forgery}$ (Log Scale)", fontsize=11)
    plt.grid(True, which="both", ls="--", alpha=0.5)
    plt.legend(fontsize=10)
    plt.tight_layout()

    out_path = os.path.join(FIG_DIR, "forgery_probability_scaling.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"[OK] Saved: {out_path}")


def plot_confusion_matrix():
    """Renders confusion matrices from the saved benchmark results."""
    with open(OUTPUT_CSV, newline="", encoding="utf-8") as f:
        records = list(csv.DictReader(f))

    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for ax, scope, title in zip(axes, ("packet", "single_state"), ("Full packets", "Single qubit states")):
        s = summarize([r for r in records if r["scope"] == scope])
        cm = np.array([[s["tn"], s["fp"]], [s["fn"], s["tp"]]])
        ax.matshow(cm, cmap="Blues", alpha=0.85)
        for (i, j), val in np.ndenumerate(cm):
            color = "white" if val > cm.max() * 0.6 else "black"
            ax.text(j, i, str(val), va="center", ha="center", fontsize=18, fontweight="bold", color=color)
        ax.set_xticks([0, 1], ["Accepted", "Flagged"])
        ax.set_yticks([0, 1], ["Clean", "Attack"])
        ax.xaxis.set_ticks_position("bottom")
        ax.set_xlabel("Verdict")
        ax.set_ylabel("Ground truth")
        ax.set_title(f"{title} (accuracy {s['accuracy']:.1%})", fontweight="bold")
    plt.tight_layout()

    out_path = os.path.join(FIG_DIR, "threat_confusion_matrix.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"[OK] Saved: {out_path}")


def plot_error_vs_noise():
    """Plots simulated error rates of clean and attacked channels against noise."""
    noise_levels = np.linspace(0.0, 0.25, 11)
    shots = 4000

    def error(state, attack, noise):
        counts = run_noisy_experiment(state, attack, float(noise), shots, state)
        return 100.0 * counts.get("1", 0) / shots

    plt.figure(figsize=(8, 5))
    for label, state, attack, style in [
        ("Clean channel (Z state)", "Z", None, "g-o"),
        ("Bit flip on Z state", "Z", "bit_flip", "r-s"),
        ("Bit flip on X state (undetectable)", "X", "bit_flip", "m--^"),
    ]:
        plt.plot(noise_levels * 100, [error(state, attack, n) for n in noise_levels], style, label=label)
    plt.axhline(5.0, color="b", ls="-.", label="Verification threshold $\\tau$ = 5%")

    plt.title("Simulated Error Rate vs. Channel Noise", fontsize=13, fontweight="bold")
    plt.xlabel("Depolarizing Noise Parameter (%)", fontsize=11)
    plt.ylabel("Measurement Error Rate (%)", fontsize=11)
    plt.ylim(0, 105)
    plt.grid(True, ls="--", alpha=0.5)
    plt.legend(loc="center right", fontsize=10)
    plt.tight_layout()

    out_path = os.path.join(FIG_DIR, "channel_noise_separation.png")
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"[OK] Saved: {out_path}")


if __name__ == "__main__":
    print("Generating publication-grade figures for documentation and SIH deck...")
    plot_forgery_scaling()
    plot_confusion_matrix()
    plot_error_vs_noise()
    print("[OK] All figures generated in docs/figures/")
