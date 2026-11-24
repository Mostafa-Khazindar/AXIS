"""
training/train_classifier.py
─────────────────────────────
Trains an SVM and/or Random Forest gesture classifier on extracted landmark
CSV files, then saves the best model to ``models/gesture_model.pkl``.

Usage:
    python -m training.train_classifier --data data/landmarks.csv
    python -m training.train_classifier --data data/landmarks.csv --classifier rf
"""

import argparse
import csv
import os
import sys
import time

import numpy as np

# Ensure the project root is on the path so we can import axis.*
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from axis.classifier import FeatureExtractor, GestureClassifierML


def load_landmark_csv(path: str):
    """Load a landmarks CSV produced by extract_landmarks.py.

    Returns
    -------
    landmarks : list[list[tuple[float,float,float]]]
        Each entry is a list of 21 (x,y,z) tuples.
    labels : list[str]
        Corresponding gesture label strings.
    """
    landmarks = []
    labels    = []

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            label = row["label"]
            try:
                lm = [
                    (float(row[f"x{i}"]), float(row[f"y{i}"]), float(row[f"z{i}"]))
                    for i in range(21)
                ]
            except (KeyError, ValueError):
                continue
            landmarks.append(lm)
            labels.append(label)

    return landmarks, labels


def extract_features(landmarks_list, extractor=None):
    """Convert raw landmarks → feature matrix.

    Returns
    -------
    X : np.ndarray   shape (n_samples, n_features)
    valid_idx : list[int]   indices of successfully extracted samples
    """
    X = []
    valid_idx = []
    for i, lm in enumerate(landmarks_list):
        try:
            feat = FeatureExtractor.extract_features(lm)
            if feat is not None:
                X.append(feat)
                valid_idx.append(i)
        except (ValueError, Exception):
            continue
    return np.array(X, dtype=np.float64), valid_idx


def main():
    parser = argparse.ArgumentParser(description="Train gesture classifier")
    parser.add_argument("--data", required=True,
                        help="Path to landmark CSV (or comma-separated list)")
    parser.add_argument("--classifier", choices=["svm", "rf", "both"], default="both",
                        help="Classifier type (default: both, keeps best)")
    parser.add_argument("--output", default=None,
                        help="Output model path (default: models/gesture_model.pkl)")
    parser.add_argument("--test-split", type=float, default=0.20,
                        help="Fraction of data for testing (default: 0.20)")
    args = parser.parse_args()

    output_path = args.output or os.path.join(_PROJECT_ROOT, "models", "gesture_model.pkl")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # ── Load data ─────────────────────────────────────────────────────────────
    data_files = [p.strip() for p in args.data.split(",")]
    all_landmarks = []
    all_labels    = []
    for p in data_files:
        print(f"Loading {p} ...")
        lm, lb = load_landmark_csv(p)
        all_landmarks.extend(lm)
        all_labels.extend(lb)
        print(f"  -> {len(lm)} samples")

    if not all_landmarks:
        print("ERROR: No data loaded. Check your CSV path(s).")
        sys.exit(1)

    print(f"\nTotal raw samples: {len(all_landmarks)}")

    # -- Extract features ------------------------------------------------------
    print("Extracting features ...")
    t0 = time.time()
    X, valid_idx = extract_features(all_landmarks)
    y = np.array([all_labels[i] for i in valid_idx])
    print(f"  -> {X.shape[0]} valid samples, {X.shape[1]} features  ({time.time()-t0:.1f}s)")

    # Class distribution
    unique, counts = np.unique(y, return_counts=True)
    print("\nClass distribution:")
    for cls, cnt in zip(unique, counts):
        print(f"  {cls:20s}: {cnt:5d}")

    # -- Train/test split ------------------------------------------------------
    from sklearn.model_selection import train_test_split

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=args.test_split, random_state=42, stratify=y
    )
    print(f"\nTrain: {len(X_train)}   Test: {len(X_test)}")

    # -- Train classifier(s) --------------------------------------------------
    from sklearn.metrics import accuracy_score, classification_report

    results = {}

    if args.classifier in ("svm", "both"):
        print("\n-- Training SVM (RBF kernel) --")
        clf_svm = GestureClassifierML(model_type="svm")
        t0 = time.time()
        clf_svm.train(X_train, y_train)
        dt = time.time() - t0
        y_pred = []
        for x in X_test:
            feat = x.reshape(1, -1)
            probs = clf_svm.model.predict_proba(feat)[0]
            y_pred.append(str(clf_svm.classes_[np.argmax(probs)]))
        acc = accuracy_score(y_test, y_pred)
        print(f"  Accuracy: {acc:.4f}  ({dt:.1f}s)")
        print(classification_report(y_test, y_pred, zero_division=0))
        results["svm"] = (acc, clf_svm)

    if args.classifier in ("rf", "both"):
        print("\n-- Training Random Forest --")
        clf_rf = GestureClassifierML(model_type="rf")
        t0 = time.time()
        clf_rf.train(X_train, y_train)
        dt = time.time() - t0
        y_pred = []
        for x in X_test:
            feat = x.reshape(1, -1)
            probs = clf_rf.model.predict_proba(feat)[0]
            y_pred.append(str(clf_rf.classes_[np.argmax(probs)]))
        acc = accuracy_score(y_test, y_pred)
        print(f"  Accuracy: {acc:.4f}  ({dt:.1f}s)")
        print(classification_report(y_test, y_pred, zero_division=0))
        results["rf"] = (acc, clf_rf)

    # -- Save best model ------------------------------------------------------
    best_name = max(results, key=lambda k: results[k][0])
    best_acc, best_clf = results[best_name]
    print(f"\n[BEST] {best_name.upper()} ({best_acc:.4f})")
    best_clf.save_model(output_path)
    print(f"  Saved to: {output_path}")
    print("Done.")


if __name__ == "__main__":
    main()
