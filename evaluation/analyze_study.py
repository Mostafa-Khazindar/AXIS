"""
evaluation/analyze_study.py
───────────────────────────
Statistical analysis script for HCI user study evaluation.

Reads:
  1. evaluation/tester_logs/study_summary.csv  (Trial kinematics & performance)
  2. evaluation/results/sus_results.csv        (SUS usability questionnaires)

Outputs:
  • Comparative statistics (Gesture vs Mouse) for:
      - Task Completion Time (TCT in seconds) [Hypothesis H1]
      - Trajectory Path Efficiency Ratio (Actual / Straight)
      - Jitter Index (kinematic stability)
      - Error counts
  • Composite SUS score analysis [Hypothesis H2]
  • High-resolution comparative bar plots saved to evaluation/results/

Usage:
    python -m evaluation.analyze_study
"""

import os
import csv
import sys
import numpy as np

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def analyze():
    summary_path = os.path.join(_PROJECT_ROOT, "evaluation", "tester_logs", "study_summary.csv")
    sus_path     = os.path.join(_PROJECT_ROOT, "evaluation", "results", "sus_results.csv")
    results_dir  = os.path.join(_PROJECT_ROOT, "evaluation", "results")
    os.makedirs(results_dir, exist_ok=True)

    print("=" * 70)
    print("      AXIS - HCI USER STUDY STATISTICAL EVALUATION")
    print("=" * 70)

    # ── 1. Analyze Trial Kinematics ───────────────────────────────────────────
    if not os.path.exists(summary_path):
        print(f"\n[INFO] No trial summary found at {summary_path}")
        print("  To generate data, launch AXIS, click 'TEST' in the dock,")
        print("  and record participant trials for Gesture and Mouse conditions.")
        return

    data = []
    with open(summary_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                data.append({
                    "pid":       row.get("Participant_ID", "").strip(),
                    "condition": row.get("Condition", "").strip().lower(),
                    "task":      row.get("Task", "").strip(),
                    "trial":     int(row.get("Trial", 1)),
                    "duration":  float(row.get("Duration_s", 0.0)),
                    "path_len":  float(row.get("Path_Length_px", 0.0)),
                    "ratio":     float(row.get("Path_Efficiency_Ratio", 1.0)),
                    "speed":     float(row.get("Mean_Speed_px_s", 0.0)),
                    "jitter":    float(row.get("Jitter_Index", 0.0)),
                    "errors":    int(row.get("Error_Count", 0)),
                })
            except ValueError:
                continue

    if not data:
        print("\n[INFO] Trial summary CSV is empty. Complete some trials in TEST mode first.")
        return

    # Group by Condition
    gesture_trials = [d for d in data if d["condition"] == "gesture"]
    mouse_trials   = [d for d in data if d["condition"] == "mouse"]

    print(f"\n[DATA SUMMARY] Total trials recorded: {len(data)}")
    print(f"  - Gesture condition: {len(gesture_trials)} trials")
    print(f"  - Mouse condition:   {len(mouse_trials)} trials")

    def calc_stats(arr):
        if not arr:
            return 0.0, 0.0
        return float(np.mean(arr)), float(np.std(arr))

    # Overall Metric Comparison
    metrics = [
        ("Task Completion Time (s)", "duration"),
        ("Path Efficiency Ratio",     "ratio"),
        ("Cursor Jitter Index",       "jitter"),
        ("Error Count",               "errors"),
    ]

    print("\n" + "-" * 70)
    print(f"{'Metric':<28} | {'Gesture Mean (SD)':<18} | {'Mouse Mean (SD)':<18}")
    print("-" * 70)

    plot_data = {}
    for label, key in metrics:
        g_vals = [d[key] for d in gesture_trials]
        m_vals = [d[key] for d in mouse_trials]

        g_m, g_s = calc_stats(g_vals)
        m_m, m_s = calc_stats(m_vals)

        plot_data[label] = {
            "g_m": g_m, "g_s": g_s,
            "m_m": m_m, "m_s": m_s
        }

        print(f"{label:<28} | {g_m:6.2f} ({g_s:5.2f})    | {m_m:6.2f} ({m_s:5.2f})")

    print("-" * 70)

    # ── 2. Analyze SUS Questionnaire ──────────────────────────────────────────
    print("\n[SYSTEM USABILITY SCALE (SUS) EVALUATION]")
    if os.path.exists(sus_path):
        sus_scores = []
        with open(sus_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            for r in reader:
                if len(r) >= 13:
                    try:
                        sus_scores.append(float(r[12]))
                    except ValueError:
                        pass

        if sus_scores:
            s_mean = float(np.mean(sus_scores))
            s_std  = float(np.std(sus_scores))
            interp = "Not Acceptable"
            if s_mean > 85: interp = "Excellent"
            elif s_mean > 70: interp = "Acceptable"
            elif s_mean >= 50: interp = "Marginal"

            print(f"  - Participants completed: {len(sus_scores)}")
            print(f"  - Mean SUS Score:         {s_mean:.2f} (SD = {s_std:.2f})")
            print(f"  - Benchmark Category:     {interp}")
            print(f"  - Industry Standard (68): {'ABOVE AVERAGE' if s_mean >= 68 else 'BELOW AVERAGE'}")
    else:
        print("  - No SUS responses recorded yet (use 'SUS' button in AXIS dock).")

    # ── 3. Render High-Resolution Comparison Chart ───────────────────────────
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))

        # Subplot 1: TCT (Duration)
        conditions = ["Gesture (AXIS)", "Physical Mouse"]
        durations  = [plot_data["Task Completion Time (s)"]["g_m"], plot_data["Task Completion Time (s)"]["m_m"]]
        dur_errs   = [plot_data["Task Completion Time (s)"]["g_s"], plot_data["Task Completion Time (s)"]["m_s"]]
        colors = ["#ff4d6d", "#5eead4"]

        bars1 = ax1.bar(conditions, durations, yerr=dur_errs, capsize=6, color=colors, alpha=0.85, edgecolor="#131318")
        ax1.set_ylabel("Duration (seconds)")
        ax1.set_title("H1: Task Completion Time (TCT)")
        ax1.grid(axis="y", linestyle="--", alpha=0.4)

        for bar, val in zip(bars1, durations):
            ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() / 2, f"{val:.2f}s",
                     ha="center", va="center", color="black", fontweight="bold")

        # Subplot 2: Path Efficiency Ratio
        ratios     = [plot_data["Path Efficiency Ratio"]["g_m"], plot_data["Path Efficiency Ratio"]["m_m"]]
        rat_errs   = [plot_data["Path Efficiency Ratio"]["g_s"], plot_data["Path Efficiency Ratio"]["m_s"]]

        bars2 = ax2.bar(conditions, ratios, yerr=rat_errs, capsize=6, color=colors, alpha=0.85, edgecolor="#131318")
        ax2.set_ylabel("Path Efficiency Ratio (Actual / Straight)")
        ax2.set_title("Kinematic Efficiency (Lower = More Direct)")
        ax2.grid(axis="y", linestyle="--", alpha=0.4)

        for bar, val in zip(bars2, ratios):
            ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() / 2, f"{val:.2f}",
                     ha="center", va="center", color="black", fontweight="bold")

        plt.tight_layout()
        chart_path = os.path.join(results_dir, "study_comparison_chart.png")
        plt.savefig(chart_path, dpi=180)
        plt.close(fig)
        print(f"\n[CHART EXPORTED] High-res comparative chart saved to:\n  {chart_path}")
    except ImportError:
        pass

    print("\nEvaluation analysis complete.")


if __name__ == "__main__":
    analyze()
