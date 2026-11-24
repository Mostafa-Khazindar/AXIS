"""
training/extract_landmarks.py
─────────────────────────────
Converts raw gesture image datasets into MediaPipe 21-landmark CSV files.

Supported datasets:
  • LeapGestRecog  – 20 000 images, 10 gesture classes
  • Sign Language MNIST – 27 455 grayscale 28×28 images

Usage:
    python -m training.extract_landmarks --dataset leapgestrecog --input data/leapGestRecog --output data/landmarks_leap.csv
    python -m training.extract_landmarks --dataset signmnist --input data/sign_mnist_train.csv --output data/landmarks_sign.csv
"""

import argparse
import csv
import os
import sys
import time

import cv2
import numpy as np


def _init_mediapipe():
    """Initialise MediaPipe hand-landmark detector (static-image mode)."""
    import mediapipe as mp

    tasks  = getattr(mp, "tasks", None)
    vision = getattr(tasks, "vision", None) if tasks else None

    if vision and hasattr(vision, "HandLandmarker"):
        model_dir  = os.path.join(os.path.expanduser("~"), ".axis")
        model_path = os.path.join(model_dir, "hand_landmarker.task")
        os.makedirs(model_dir, exist_ok=True)

        if not os.path.isfile(model_path) or os.path.getsize(model_path) < 10_000:
            import urllib.request
            url = ("https://storage.googleapis.com/mediapipe-models/"
                   "hand_landmarker/hand_landmarker/float16/latest/"
                   "hand_landmarker.task")
            print(f"[extract] Downloading hand_landmarker.task …")
            urllib.request.urlretrieve(url, model_path)

        opts = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=model_path),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_hands=1,
            min_hand_detection_confidence=0.50,
        )
        detector = mp.tasks.vision.HandLandmarker.create_from_options(opts)

        def _detect(rgb_array):
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_array)
            result = detector.detect(mp_img)
            if not result.hand_landmarks:
                return None
            return [(p.x, p.y, p.z) for p in result.hand_landmarks[0]]

        return _detect

    # Legacy fallback
    hands = mp.solutions.hands.Hands(
        static_image_mode=True, max_num_hands=1,
        min_detection_confidence=0.50,
    )

    def _detect_legacy(rgb_array):
        result = hands.process(rgb_array)
        if not result.multi_hand_landmarks:
            return None
        return [(lm.x, lm.y, lm.z) for lm in result.multi_hand_landmarks[0].landmark]

    return _detect_legacy


# ── Column headers ───────────────────────────────────────────────────────────

_HEADER = ["label"] + [f"x{i}" for i in range(21)] + \
                       [f"y{i}" for i in range(21)] + \
                       [f"z{i}" for i in range(21)]


# ── LeapGestRecog loader ─────────────────────────────────────────────────────

# Default class mapping for LeapGestRecog → AXIS gesture names
_LEAP_MAP = {
    "01_palm":     "four_fingers",
    "02_l":        "point",
    "03_fist":     "fist",
    "04_fist_moved": "fist",
    "05_thumb":    "thumbs_up",
    "06_index":    "point",
    "07_ok":       "peace",
    "08_palm_moved": "four_fingers",
    "09_c":        "none",
    "10_down":     "thumbs_down",
}


def extract_leapgestrecog(input_dir: str, output_csv: str, detect_fn):
    """Walk the LeapGestRecog directory tree and extract landmarks."""
    rows = []
    total = skipped = 0

    for subject_dir in sorted(os.listdir(input_dir)):
        subj_path = os.path.join(input_dir, subject_dir)
        if not os.path.isdir(subj_path):
            continue
        for gesture_dir in sorted(os.listdir(subj_path)):
            gest_path = os.path.join(subj_path, gesture_dir)
            if not os.path.isdir(gest_path):
                continue
            label = _LEAP_MAP.get(gesture_dir, "none")
            for img_name in os.listdir(gest_path):
                img_path = os.path.join(gest_path, img_name)
                total += 1
                try:
                    img = cv2.imread(img_path)
                    if img is None:
                        skipped += 1
                        continue
                    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    lm  = detect_fn(rgb)
                    if lm is None:
                        skipped += 1
                        continue
                    row = [label]
                    row += [p[0] for p in lm]
                    row += [p[1] for p in lm]
                    row += [p[2] for p in lm]
                    rows.append(row)
                except Exception:
                    skipped += 1

                if total % 500 == 0:
                    print(f"  [{total}] extracted {len(rows)}, skipped {skipped}")

    _write_csv(output_csv, rows)
    print(f"LeapGestRecog: {len(rows)}/{total} extracted → {output_csv}")


# ── Sign Language MNIST loader ────────────────────────────────────────────────

# Map a few MNIST classes → AXIS gestures (many don't correspond)
_SIGN_MAP = {
    0: "fist",          # A = fist
    1: "none",          # B
    2: "none",          # C
    3: "none",          # D
    4: "none",          # E
    5: "four_fingers",  # F ≈ open hand
    6: "point",         # G ≈ pointing
    7: "none",          # H
    8: "point",         # I ≈ pointing
    11: "point",        # L ≈ pointing
    17: "none",         # R
    19: "thumbs_up",    # T ≈ thumb
    21: "peace",        # V = peace
    24: "thumbs_down",  # Y ≈ hang loose
}


def extract_signmnist(input_csv: str, output_csv: str, detect_fn):
    """Read Sign Language MNIST CSV (28×28 pixels) and extract landmarks."""
    rows = []
    total = skipped = 0

    with open(input_csv, "r") as f:
        reader = csv.reader(f)
        header = next(reader)  # skip header
        for line in reader:
            total += 1
            raw_label = int(line[0])
            label = _SIGN_MAP.get(raw_label)
            if label is None:
                skipped += 1
                continue

            pixels = np.array([int(x) for x in line[1:]], dtype=np.uint8)
            img = pixels.reshape(28, 28)
            # Upscale for better MediaPipe detection
            img = cv2.resize(img, (224, 224), interpolation=cv2.INTER_CUBIC)
            rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)

            lm = detect_fn(rgb)
            if lm is None:
                skipped += 1
                continue

            row = [label]
            row += [p[0] for p in lm]
            row += [p[1] for p in lm]
            row += [p[2] for p in lm]
            rows.append(row)

            if total % 1000 == 0:
                print(f"  [{total}] extracted {len(rows)}, skipped {skipped}")

    _write_csv(output_csv, rows)
    print(f"SignMNIST: {len(rows)}/{total} extracted → {output_csv}")


# ── Generic CSV from directory of labelled folders ───────────────────────────

def extract_generic(input_dir: str, output_csv: str, detect_fn):
    """Extract landmarks from a directory with sub-folders as labels."""
    rows = []
    total = skipped = 0

    for label in sorted(os.listdir(input_dir)):
        label_path = os.path.join(input_dir, label)
        if not os.path.isdir(label_path):
            continue
        for img_name in os.listdir(label_path):
            img_path = os.path.join(label_path, img_name)
            total += 1
            try:
                img = cv2.imread(img_path)
                if img is None:
                    skipped += 1
                    continue
                rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                lm  = detect_fn(rgb)
                if lm is None:
                    skipped += 1
                    continue
                row = [label]
                row += [p[0] for p in lm]
                row += [p[1] for p in lm]
                row += [p[2] for p in lm]
                rows.append(row)
            except Exception:
                skipped += 1

            if total % 500 == 0:
                print(f"  [{total}] extracted {len(rows)}, skipped {skipped}")

    _write_csv(output_csv, rows)
    print(f"Generic: {len(rows)}/{total} extracted → {output_csv}")


def _write_csv(path: str, rows: list):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(_HEADER)
        writer.writerows(rows)


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Extract MediaPipe landmarks from gesture image datasets"
    )
    parser.add_argument("--dataset", choices=["leapgestrecog", "signmnist", "generic"],
                        required=True, help="Dataset format")
    parser.add_argument("--input", required=True, help="Input path (directory or CSV)")
    parser.add_argument("--output", required=True, help="Output CSV path")
    args = parser.parse_args()

    print("Initialising MediaPipe …")
    detect_fn = _init_mediapipe()

    t0 = time.time()
    if args.dataset == "leapgestrecog":
        extract_leapgestrecog(args.input, args.output, detect_fn)
    elif args.dataset == "signmnist":
        extract_signmnist(args.input, args.output, detect_fn)
    else:
        extract_generic(args.input, args.output, detect_fn)

    print(f"Done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
