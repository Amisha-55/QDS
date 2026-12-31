"""
Automated Benchmarking Engine for Quantum-Inspired QDS Threat Detection
Evaluates TPR, FPR, Precision, Recall, F1, Latency across various channel noise levels.
Smart India Hackathon 2026
"""

import os
import sys
import time
import csv
from typing import List, Dict, Any

# Ensure src is in sys.path
SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from attack_suite import QDSAttackSuite
from config import STATES

PAULI_ATTACKS = ["bit_flip", "phase_flip", "bit_phase_flip"]

OUTPUT_CSV = os.path.join(os.path.dirname(__file__), "..", "data", "sih_benchmark_results.csv")


def summarize(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Confusion counts and rates computed from benchmark rows."""
    labels = [r["eval_classification"] for r in records]
    tp, tn, fp, fn = (
        labels.count(name)
        for name in ("TRUE_POSITIVE", "TRUE_NEGATIVE", "FALSE_POSITIVE", "FALSE_NEGATIVE")
    )

    def ratio(part: int, whole: int) -> float:
        return part / whole if whole else 0.0

    return {
        "trials": len(records),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": ratio(tp + tn, len(records)),
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "fpr": ratio(fp, fp + tn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
    }


def execute_comprehensive_benchmark(trials_per_scenario: int = 5) -> List[Dict[str, Any]]:
    suite = QDSAttackSuite(shots=1000, threshold=0.05)
    records = []

    print(f"Starting QDS Threat Detection Benchmark ({trials_per_scenario} trials per scenario)...")
    
    # Packet scope: full signed packets, as the gateway sees them.
    # Single-state scope: one noisy qubit state. A Pauli operator does not change
    # its own eigenstates, so 3 of these 9 attack cases are undetectable by design.
    scenarios = [
        ("CLEAN_LEGITIMATE", "packet", lambda: suite.run_clean_scenario("AUTHORIZED_DATA_PACKET"), False),
        ("SIGNATURE_FORGERY", "packet", lambda: suite.run_forgery_attack("TRANSFER_100", "TRANSFER_99999"), True),
        ("IMPERSONATION", "packet", lambda: suite.run_impersonation_attack("FORGED_SENDER_IDENTITY"), True),
        ("REPLAY_ATTACK", "packet", lambda: suite.run_replay_attack("REPLAYED_COMMAND"), True),
    ]
    for attack in PAULI_ATTACKS:
        scenarios.append((
            f"PACKET_CHANNEL_{attack.upper()}", "packet",
            lambda attack=attack: suite.run_packet_channel_attack("CHANNEL_PACKET", attack), True,
        ))
    for state in STATES:
        scenarios.append((
            f"CLEAN_CHANNEL_{state}", "single_state",
            lambda state=state: suite.run_channel_manipulation(state, None, 0.05), False,
        ))
        for attack in PAULI_ATTACKS:
            scenarios.append((
                f"CHANNEL_{attack.upper()}_{state}", "single_state",
                lambda state=state, attack=attack: suite.run_channel_manipulation(state, attack, 0.05), True,
            ))

    for scenario_name, scope, runner, is_attack in scenarios:
        for trial in range(1, trials_per_scenario + 1):
            suite.reset_replay_cache()
            start = time.perf_counter()
            res = runner()
            elapsed_ms = (time.perf_counter() - start) * 1000.0

            detected = res.get("detected", False)
            decision = res.get("final_decision", "UNKNOWN")

            # Ground truth classification
            if not is_attack and decision == "ACCEPT":
                eval_class = "TRUE_NEGATIVE"   # Correctly accepted legitimate
            elif not is_attack and decision == "REJECT":
                eval_class = "FALSE_POSITIVE"  # Incorrectly rejected legitimate
            elif is_attack and decision == "REJECT":
                eval_class = "TRUE_POSITIVE"   # Correctly rejected attack
            else:
                eval_class = "FALSE_NEGATIVE"  # Failed to reject attack

            record = {
                "trial_id": f"{scenario_name}_{trial}",
                "scenario": scenario_name,
                "scope": scope,
                "is_attack": is_attack,
                "detected": detected,
                "final_decision": decision,
                "eval_classification": eval_class,
                "latency_ms": round(elapsed_ms, 2),
                "error_rate": round(res.get("error_rate", 0.0), 4),
                "threat_classification": res.get("threat_classification", "NONE"),
            }
            records.append(record)
            print(f"  [{scenario_name:<30} | Trial {trial}] -> {eval_class} ({elapsed_ms:.1f} ms)")

    # Save to CSV
    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
    if records:
        keys = records[0].keys()
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(records)

    print(f"\n[OK] Benchmark completed. Results saved to: {OUTPUT_CSV}")
    
    for scope in ("packet", "single_state"):
        summary = summarize([r for r in records if r["scope"] == scope])
        print(f"\n--- {scope.upper()} SCOPE ---")
        for name, value in summary.items():
            print(f"  {name:<10} {value:.2%}" if isinstance(value, float) else f"  {name:<10} {value}")

    return records


if __name__ == "__main__":
    execute_comprehensive_benchmark(trials_per_scenario=5)
