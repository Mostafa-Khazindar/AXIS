"""
training/evaluate.py
────────────────────
Evaluates a trained gesture classifier on a test dataset.

Generates:
  • Accuracy, precision, recall, F1 per class
  • Confusion matrix (printed + saved as PNG if matplotlib is available)
  • Overall classification report

Usage:
    python -m training.evaluate --model models/gesture_model.pkl --data data/landmarks_test.csv
"""

import argparse
import os
import sys
import json
import time
from datetime import datetime

import numpy as np

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from axis.classifier import FeatureExtractor, GestureClassifierML
from training.train_classifier import load_landmark_csv, extract_features


def main():
    parser = argparse.ArgumentParser(description="Evaluate gesture classifier")
    parser.add_argument("--model", required=True, help="Path to trained .pkl model")
    parser.add_argument("--data", required=True, help="Path to test landmark CSV")
    parser.add_argument("--output-dir", default=None,
                        help="Output directory for reports (default: evaluation/results)")
    args = parser.parse_args()

    output_dir = args.output_dir or os.path.join(_PROJECT_ROOT, "evaluation", "results")
    os.makedirs(output_dir, exist_ok=True)

    # ── Load model ────────────────────────────────────────────────────────────
    print(f"Loading model: {args.model}")
    clf = GestureClassifierML()
    clf.load_model(args.model)

    # ── Load test data ────────────────────────────────────────────────────────
    print(f"Loading test data: {args.data}")
    landmarks, labels = load_landmark_csv(args.data)
    print(f"  -> {len(landmarks)} samples")

    X, valid_idx = extract_features(landmarks)
    y_true = np.array([labels[i] for i in valid_idx])
    print(f"  -> {X.shape[0]} valid, {X.shape[1]} features")

    # -- Predict ---------------------------------------------------------------
    print("\nRunning inference ...")
    t0 = time.time()
    y_pred = []
    confidences = []
    for x in X:
        feat = x.reshape(1, -1)
        probs = clf.model.predict_proba(feat)[0]
        best_idx = np.argmax(probs)
        gesture = str(clf.classes_[best_idx])
        conf = float(probs[best_idx])
        y_pred.append(gesture)
        confidences.append(conf)
    dt = time.time() - t0
    y_pred = np.array(y_pred)
    print(f"  {len(X)} samples in {dt:.2f}s  ({len(X)/dt:.0f} samples/sec)")

    # -- Metrics ---------------------------------------------------------------
    from sklearn.metrics import (
        accuracy_score, precision_recall_fscore_support,
        classification_report, confusion_matrix,
    )

    accuracy = accuracy_score(y_true, y_pred)
    print(f"\n{'='*60}")
    print(f"  OVERALL ACCURACY:  {accuracy:.4f}  ({accuracy*100:.1f}%)")
    print(f"{'='*60}")

    report_str = classification_report(y_true, y_pred, zero_division=0)
    print(f"\nClassification Report:\n{report_str}")

    # Confusion matrix
    classes = sorted(set(y_true) | set(y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=classes)

    print("Confusion Matrix:")
    header = "".join(f"{c[:8]:>10s}" for c in classes)
    print(f"{'':>14s}{header}")
    for i, cls in enumerate(classes):
        row = "".join(f"{cm[i,j]:>10d}" for j in range(len(classes)))
        print(f"  {cls:>12s}{row}")

    # -- Save report -----------------------------------------------------------
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report = {
        "timestamp":  ts,
        "model_path": args.model,
        "data_path":  args.data,
        "n_samples":  int(len(X)),
        "accuracy":   round(float(accuracy), 4),
        "per_class":  {},
        "confusion_matrix": cm.tolist(),
        "class_labels": classes,
        "inference_time_sec": round(dt, 3),
        "samples_per_sec": round(len(X) / dt, 1),
    }

    prec, rec, f1, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=classes, zero_division=0
    )
    for i, cls in enumerate(classes):
        report["per_class"][cls] = {
            "precision": round(float(prec[i]), 4),
            "recall":    round(float(rec[i]), 4),
            "f1_score":  round(float(f1[i]), 4),
            "support":   int(sup[i]),
        }

    report_path = os.path.join(output_dir, f"eval_{ts}.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved: {report_path}")

    # -- Confusion matrix image (optional) -------------------------------------
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 6))
        im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
        ax.set_title(f"Confusion Matrix - Accuracy {accuracy:.2%}")
        ax.set_xticks(range(len(classes)))
        ax.set_yticks(range(len(classes)))
        ax.set_xticklabels(classes, rotation=45, ha="right", fontsize=8)
        ax.set_yticklabels(classes, fontsize=8)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("True")

        # Annotate cells
        for i in range(len(classes)):
            for j in range(len(classes)):
                ax.text(j, i, str(cm[i, j]), ha="center", va="center",
                        color="white" if cm[i, j] > cm.max() / 2 else "black",
                        fontsize=9)

        fig.colorbar(im)
        fig.tight_layout()
        cm_path = os.path.join(output_dir, f"confusion_matrix_{ts}.png")
        fig.savefig(cm_path, dpi=150)
        plt.close(fig)
        print(f"Confusion matrix image: {cm_path}")
    except ImportError:
        print("(matplotlib not available - skipping confusion matrix image)")

    # -- Meets target? ---------------------------------------------------------
    target = 0.80
    if accuracy >= target:
        print(f"\n[PASS] Accuracy {accuracy:.1%} >= target {target:.0%}")
    else:
        print(f"\n[WARNING] BELOW TARGET: Accuracy {accuracy:.1%} < target {target:.0%}")

    print("Done.")


if __name__ == "__main__":
    main()
