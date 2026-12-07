"""
evaluation/compare_stages.py
────────────────────────────
Simple Stage 1 vs Stage 2 classifier benchmark on any labeled landmark CSV.

  Stage 1 (Baseline): Rule-based geometric heuristics only (FallbackRuleClassifier)
  Stage 2 (Trained):  Trained SVM/RF classifier on 28 geometric features

Usage:
    python -m evaluation.compare_stages --data data/landmarks_sample.csv
    python -m evaluation.compare_stages --data data/my_real_test.csv --output evaluation/results/stage_comparison.json
"""

import argparse
import json
import os
import sys
import time
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from axis.classifier import FallbackRuleClassifier, FeatureExtractor, GestureClassifierML
from training.train_classifier import load_landmark_csv


def _score_predictions(y_true, y_pred, elapsed_sec, classes):
    n = len(y_true)
    acc = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, labels=classes, average="macro", zero_division=0)
    ms_per_sample = (elapsed_sec / max(n, 1)) * 1000.0
    cm = confusion_matrix(y_true, y_pred, labels=classes)
    return {
        "samples": n,
        "accuracy": round(float(acc), 4),
        "macro_f1": round(float(macro_f1), 4),
        "mean_latency_ms": round(float(ms_per_sample), 4),
        "confusion_matrix": cm.tolist(),
    }


def compare_stages(data_path: str, model_path: str):
    landmarks, labels = load_landmark_csv(data_path)
    if not landmarks:
        raise ValueError(f"No landmark rows loaded from {data_path}")

    classes = sorted(set(labels))

    # Stage 1: Baseline (rules only, no trained ML)
    t0 = time.perf_counter()
    stage1_preds = [FallbackRuleClassifier.classify(lm)[0] for lm in landmarks]
    stage1_dt = time.perf_counter() - t0
    stage1_metrics = _score_predictions(labels, stage1_preds, stage1_dt, classes)

    # Stage 2: After Training (trained ML classifier)
    clf = GestureClassifierML()
    clf.load_model(model_path)
    t0 = time.perf_counter()
    stage2_preds = []
    for lm in landmarks:
        feat = FeatureExtractor.extract_features(lm).reshape(1, -1)
        probs = clf.model.predict_proba(feat)[0]
        stage2_preds.append(str(clf.classes_[int(np.argmax(probs))]))
    stage2_dt = time.perf_counter() - t0
    stage2_metrics = _score_predictions(labels, stage2_preds, stage2_dt, classes)

    return {
        "data_path": data_path,
        "model_path": model_path,
        "classes": classes,
        "stage1_baseline_rules": stage1_metrics,
        "stage2_trained_ml": stage2_metrics,
    }


def main():
    parser = argparse.ArgumentParser(description="Compare AXIS Stage 1 (rules) vs Stage 2 (trained ML)")
    parser.add_argument("--data", default=os.path.join(_PROJECT_ROOT, "data", "landmarks_sample.csv"))
    parser.add_argument("--model", default=os.path.join(_PROJECT_ROOT, "models", "gesture_model.pkl"))
    parser.add_argument("--output", default=None, help="Optional JSON path to save comparison report")
    args = parser.parse_args()

    if "synthetic" in os.path.basename(args.data).lower():
        print("[WARNING] Dataset filename contains 'synthetic' — use real held-out recordings for final reporting.")

    report = compare_stages(args.data, args.model)
    s1 = report["stage1_baseline_rules"]
    s2 = report["stage2_trained_ml"]

    print(f"\nDataset: {args.data} ({s1['samples']} samples)")
    print("-" * 64)
    print(f"{'Metric':<24} {'Stage 1 (Rules)':>18} {'Stage 2 (Trained ML)':>20}")
    print("-" * 64)
    print(f"{'Accuracy':<24} {s1['accuracy']*100:>17.2f}% {s2['accuracy']*100:>19.2f}%")
    print(f"{'Macro F1':<24} {s1['macro_f1']:>18.4f} {s2['macro_f1']:>20.4f}")
    print(f"{'Mean Latency (ms/sample)':<24} {s1['mean_latency_ms']:>18.4f} {s2['mean_latency_ms']:>20.4f}")
    print("-" * 64)

    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
        print(f"Saved report -> {args.output}")


if __name__ == "__main__":
    main()
