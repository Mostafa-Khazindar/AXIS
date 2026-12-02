"""
training/collect_landmarks.py
────────────────────────────
Standalone webcam landmark collector for AXIS.

The collector reuses ``axis.tracker.HandTracker`` for the same MediaPipe
capture/detection path used by AXIS and ``axis.classifier.FeatureExtractor``
for the classifier-compatible derived features.  Only landmarks and metadata
are written; camera frames are never saved.

Usage example (PowerShell):
    python training/collect_landmarks.py `
        --participant-id P01 `
        --session-id S01 `
        --gesture open_palm `
        --output data/collected_P01_S01.csv

Controls in the preview window:
    S        Start/resume recording
    P        Pause recording
    Q/Esc    Stop, save, and exit
    [ / ]    Previous/next gesture label
    1..9, 0   Select one of the ten labels shown in the window
    H        Show the controls again in the console

The output file is opened with exclusive-create mode and is never overwritten.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence


# Allow ``python training/collect_landmarks.py`` from the project root, matching
# the import setup used by the existing training scripts.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import cv2

from axis.classifier import FeatureExtractor
from axis.tracker import HandTracker


# This is the union of labels used by the current AXIS synthetic generator and
# the existing dataset extractor.  The runtime fallback does not emit every
# legacy label (for example, MediaPipe Thumb_Down is mapped to ``fist``), but
# keeping them here preserves compatibility with the existing CSV datasets.
SUPPORTED_LABELS = (
    "open_palm",
    "fist",
    "point",
    "peace",
    "pinch",
    "ok_sign",
    "thumbs_up",
    "none",
    "four_fingers",
    "thumbs_down",
)

# FeatureExtractor currently returns:
# 5 tip distances + 5 extension ratios + 10 tip angles + aspect ratio,
# palm angle + web angle + 5 curl angles = 28 derived classifier features.
EXPECTED_CLASSIFIER_FEATURE_COUNT = 28
DEFAULT_WARMUP_FRAMES = 5
REJECTION_REASONS = (
    "no_hand",
    "invalid_landmarks",
    "non_finite_landmarks",
    "out_of_frame",
    "invalid_engineered_features",
    "non_finite_engineered_features",
    "validation_error",
)
WARNING_TEXT = {
    "no_hand": "No hand detected",
    "invalid_landmarks": "Invalid landmark shape/value",
    "non_finite_landmarks": "Non-finite raw landmark",
    "out_of_frame": "x/y outside [0,1]",
    "invalid_engineered_features": "Invalid engineered features",
    "non_finite_engineered_features": "Non-finite engineered features",
    "validation_error": "Validation error",
}


def _safe_token(value: str) -> str:
    """Return a filesystem-safe token for an automatically generated name."""
    token = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return token.strip("._") or "unknown"


def _default_output(participant_id: str, session_id: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"collected_{_safe_token(participant_id)}_{_safe_token(session_id)}_{stamp}.csv"
    return PROJECT_ROOT / "data" / name


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect labeled AXIS MediaPipe hand landmarks without saving images."
    )
    parser.add_argument("--participant-id", required=True, help="Participant identifier, e.g. P01")
    parser.add_argument("--session-id", required=True, help="Recording session identifier, e.g. S01")
    parser.add_argument(
        "--gesture",
        choices=SUPPORTED_LABELS,
        default=SUPPORTED_LABELS[0],
        help=f"Initial label (default: {SUPPORTED_LABELS[0]})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="New CSV path; if omitted, a timestamped file is created under data/",
    )
    parser.add_argument("--camera", type=int, default=0, help="OpenCV camera index (default: 0)")
    parser.add_argument("--width", type=int, default=640, help="Requested camera width")
    parser.add_argument("--height", type=int, default=480, help="Requested camera height")
    parser.add_argument(
        "--warmup-frames",
        type=int,
        default=DEFAULT_WARMUP_FRAMES,
        help=f"Frames to skip after start/label change (default: {DEFAULT_WARMUP_FRAMES})",
    )
    return parser.parse_args()


def _csv_header() -> list[str]:
    raw = [f"x{i}" for i in range(21)]
    raw += [f"y{i}" for i in range(21)]
    raw += [f"z{i}" for i in range(21)]
    derived = [f"classifier_feature_{i}" for i in range(EXPECTED_CLASSIFIER_FEATURE_COUNT)]
    return [
        "participant_id",
        "session_id",
        "label",
        "frame_id",
        "timestamp_utc",
        *raw,
        *derived,
    ]


def _landmark_values(landmarks: Sequence[Sequence[float]]) -> list[float]:
    if len(landmarks) != 21 or any(len(point) != 3 for point in landmarks):
        raise ValueError("Expected exactly 21 landmarks with x, y, z values.")

    # Match the existing dataset layout: all x values, then all y, then all z.
    return [float(point[axis]) for axis in range(3) for point in landmarks]


def _validate_sample(landmarks):
    """Validate one frame without changing any coordinate values.

    Returns ``((raw_values, classifier_features), None)`` when valid, or
    ``(None, reason)`` when the frame must not be written.  The manual label is
    intentionally not inspected here: it remains the collection ground truth.
    """
    if landmarks is None:
        return None, "no_hand"

    try:
        raw_values = _landmark_values(landmarks)
    except (TypeError, ValueError, OverflowError):
        return None, "invalid_landmarks"

    if not all(math.isfinite(value) for value in raw_values):
        return None, "non_finite_landmarks"

    # The first 42 values are x0..x20 followed by y0..y20 because the raw
    # dataset layout is x-block, y-block, z-block.
    if any(value < 0.0 or value > 1.0 for value in raw_values[:42]):
        return None, "out_of_frame"

    try:
        classifier_features = FeatureExtractor.extract_features(
            [
                (float(point[0]), float(point[1]), float(point[2]))
                for point in landmarks
            ]
        )
    except Exception:
        return None, "invalid_engineered_features"

    try:
        if len(classifier_features) != EXPECTED_CLASSIFIER_FEATURE_COUNT:
            return None, "invalid_engineered_features"
        classifier_features = [float(value) for value in classifier_features]
    except (TypeError, ValueError, OverflowError):
        return None, "invalid_engineered_features"

    if not all(math.isfinite(value) for value in classifier_features):
        return None, "non_finite_engineered_features"

    return (raw_values, classifier_features), None


def _make_row(
    participant_id: str,
    session_id: str,
    label: str,
    frame_id: int,
    timestamp_utc: str,
    landmarks: Sequence[Sequence[float]],
) -> list[object]:
    validated, reason = _validate_sample(landmarks)
    if reason is not None:
        raise ValueError(reason)
    raw_values, classifier_features = validated

    return [
        participant_id,
        session_id,
        label,
        frame_id,
        timestamp_utc,
        *[f"{value:.8f}" for value in raw_values],
        *[f"{float(value):.8f}" for value in classifier_features],
    ]

def _read_key() -> int:
    key = cv2.waitKey(1) & 0xFF

    if ord("A") <= key <= ord("Z"):
        key += 32

    return key

def _write_controls() -> None:
    print(
        "Controls: S=start/resume, P=pause, Q/Esc=stop, "
        "[/]=previous/next label, 1-9/0=select label, H=help."
    )


def _draw_text(frame, lines: Iterable[str]) -> None:
    for index, line in enumerate(lines):
        cv2.putText(
            frame,
            line,
            (12, 28 + index * 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.62,
            (40, 240, 220),
            2,
            cv2.LINE_AA,
        )


def main() -> int:
    args = _parse_args()
    participant_id = args.participant_id.strip()
    session_id = args.session_id.strip()
    if not participant_id or not session_id:
        raise SystemExit("participant-id and session-id must not be empty.")
    if args.warmup_frames < 0:
        raise SystemExit("--warmup-frames must be zero or greater.")

    output_path = args.output or _default_output(participant_id, session_id)
    if not output_path.is_absolute():
        output_path = PROJECT_ROOT / output_path
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Exclusive creation prevents accidental overwrite of any existing file.
    try:
        output_file = output_path.open("x", newline="", encoding="utf-8")
    except FileExistsError:
        raise SystemExit(f"Refusing to overwrite existing file: {output_path}")

    writer = csv.writer(output_file)
    writer.writerow(_csv_header())
    output_file.flush()

    label_index = SUPPORTED_LABELS.index(args.gesture)
    recording = False
    accepted_samples = 0
    rejected_samples = 0
    no_hand_events = 0
    warmup_skipped = 0
    per_label = {label: 0 for label in SUPPORTED_LABELS}
    rejection_counts = {reason: 0 for reason in REJECTION_REASONS}
    last_processed_frame_id = -1
    warmup_remaining = 0
    last_warning = "None"
    tracker = HandTracker(
        camera_index=args.camera,
        camera_width=args.width,
        camera_height=args.height,
        # Collection is manually labeled; the tracker is used only for capture
        # and landmarks, not for OS actions or automatic labeling.
        hold_frames=1,
    )

    _write_controls()
    print(f"Output: {output_path}")
    print(f"Selected label: {SUPPORTED_LABELS[label_index]}")

    def begin_warmup(message: str) -> None:
        nonlocal warmup_remaining, last_warning
        warmup_remaining = args.warmup_frames
        last_warning = message

    def select_label(new_index: int) -> None:
        nonlocal label_index
        label_index = new_index % len(SUPPORTED_LABELS)
        if recording:
            begin_warmup("Warm-up after label change")

    try:
        if not tracker.start():
            print("Could not open the webcam.", file=sys.stderr)
            return 1

        window_name = "AXIS landmark collection"
        while True:
            frame, detected_gesture, confidence, fps, latency, landmarks = tracker.get_results(
                copy_frame=True
            )
            if frame is None:
                key = _read_key()
                if key in (ord("q"), 27):
                    break
                continue

            current_label = SUPPORTED_LABELS[label_index]
            current_frame_id = tracker.frame_id
            if recording and current_frame_id != last_processed_frame_id:
                last_processed_frame_id = current_frame_id
                if warmup_remaining > 0:
                    warmup_remaining -= 1
                    warmup_skipped += 1
                else:
                    try:
                        row = _make_row(
                            participant_id,
                            session_id,
                            current_label,
                            current_frame_id,
                            datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                            landmarks,
                        )
                    except ValueError as exc:
                        reason = str(exc)
                        if reason not in rejection_counts:
                            reason = "validation_error"
                        rejection_counts[reason] += 1
                        rejected_samples += 1
                        if reason == "no_hand":
                            no_hand_events += 1
                        last_warning = WARNING_TEXT.get(reason, reason)
                    except Exception:
                        rejection_counts["validation_error"] += 1
                        rejected_samples += 1
                        last_warning = WARNING_TEXT["validation_error"]
                    else:
                        writer.writerow(row)
                        output_file.flush()
                        accepted_samples += 1
                        per_label[current_label] += 1

            state = "RECORDING" if recording else "PAUSED"
            display = frame.copy()
            _draw_text(
                display,
                [
                    f"{state} | label: {current_label} | accepted: {accepted_samples} | rejected: {rejected_samples}",
                    f"label: {per_label[current_label]} | no-hand: {no_hand_events} | warm-up: {warmup_remaining}",
                    f"model (info): {detected_gesture or 'none'} ({confidence:.2f}) | FPS: {fps:.1f} | latency: {latency:.1f} ms",
                    f"rejects: no-hand {rejection_counts['no_hand']} | frame {rejection_counts['out_of_frame']} | shape {rejection_counts['invalid_landmarks']} | rawNF {rejection_counts['non_finite_landmarks']} | eng {rejection_counts['invalid_engineered_features'] + rejection_counts['non_finite_engineered_features']}",
                    f"last warning: {last_warning}",
                    "S start/resume | P pause | Q/Esc stop | [/] label | 1-9/0 choose",
                ],
            )
            cv2.imshow(window_name, display)

            key = _read_key()
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                if not recording:
                    recording = True
                    begin_warmup("Warm-up after recording start")
            elif key == ord("p"):
                recording = False
            elif key == ord("["):
                select_label(label_index - 1)
            elif key == ord("]"):
                select_label(label_index + 1)
            elif key == ord("h"):
                _write_controls()
            elif key == ord("0"):
                select_label(9)
            elif ord("1") <= key <= ord("9"):
                select_label(key - ord("1"))

    finally:
        recording = False
        tracker.stop()
        output_file.close()
        cv2.destroyAllWindows()

    print(f"Saved {accepted_samples} accepted samples to {output_path}")
    print(f"Rejected samples: {rejected_samples}; no-hand events: {no_hand_events}")
    print(f"Warm-up frames skipped: {warmup_skipped}")
    print("Per-label counts:")
    for label in SUPPORTED_LABELS:
        if per_label[label]:
            print(f"  {label}: {per_label[label]}")
    print("Rejection counts:")
    for reason, count in rejection_counts.items():
        if count:
            print(f"  {reason}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
