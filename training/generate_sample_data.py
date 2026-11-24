"""
training/generate_sample_data.py
─────────────────────────────────
Synthesizes a realistic sample dataset of 21 MediaPipe hand landmarks for
the 6 core AXIS gestures plus neutral ("none").

Each gesture starts from canonical 3D biomechanical joint configurations
and applies randomized translation, rotation, scale, and sensor noise to
simulate real webcam detections.

Usage:
    python -m training.generate_sample_data --samples-per-class 100 --output data/landmarks_sample.csv
"""

import argparse
import csv
import math
import os
import random
import numpy as np


def _rotate_points_3d(pts, angle_x=0.0, angle_y=0.0, angle_z=0.0):
    """Applies small 3D Euler rotations around hand center."""
    cx = np.mean(pts[:, 0])
    cy = np.mean(pts[:, 1])
    cz = np.mean(pts[:, 2])

    p = pts - np.array([cx, cy, cz])

    # Rot Z
    cz_, sz_ = math.cos(angle_z), math.sin(angle_z)
    Rz = np.array([[cz_, -sz_, 0], [sz_, cz_, 0], [0, 0, 1]])

    # Rot Y
    cy_, sy_ = math.cos(angle_y), math.sin(angle_y)
    Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]])

    # Rot X
    cx_, sx_ = math.cos(angle_x), math.sin(angle_x)
    Rx = np.array([[1, 0, 0], [0, cx_, -sx_], [0, sx_, cx_]])

    p = p @ (Rz @ Ry @ Rx).T
    return p + np.array([cx, cy, cz])


def _canonical_hand(gesture: str):
    """Returns canonical 21-landmark (x, y, z) coordinates for a given gesture.
    
    Coordinates are in normalized camera coordinates [0, 1], with wrist at (0.5, 0.8, 0.0)
    and y pointing downwards.
    """
    # Base wrist position
    pts = np.zeros((21, 3))
    pts[0] = [0.50, 0.80, 0.00]  # Wrist

    # Palm MCP bases (indices: thumb=1, index=5, middle=9, ring=13, pinky=17)
    pts[1]  = [0.45, 0.74, 0.01]  # Thumb CMC
    pts[2]  = [0.42, 0.68, 0.01]  # Thumb MCP
    pts[5]  = [0.46, 0.62, 0.00]  # Index MCP
    pts[9]  = [0.50, 0.60, 0.00]  # Middle MCP
    pts[13] = [0.54, 0.62, 0.00]  # Ring MCP
    pts[17] = [0.57, 0.65, 0.00]  # Pinky MCP

    def extend_finger(mcp_idx, tip_dx, tip_dy, tip_dz):
        mcp = pts[mcp_idx]
        pip_idx = mcp_idx + 1
        dip_idx = mcp_idx + 2
        tip_idx = mcp_idx + 3
        pts[pip_idx] = mcp + np.array([tip_dx * 0.35, tip_dy * 0.35, tip_dz * 0.35])
        pts[dip_idx] = mcp + np.array([tip_dx * 0.70, tip_dy * 0.70, tip_dz * 0.70])
        pts[tip_idx] = mcp + np.array([tip_dx, tip_dy, tip_dz])

    def curl_finger(mcp_idx, inward_dx, inward_dy):
        mcp = pts[mcp_idx]
        pip_idx = mcp_idx + 1
        dip_idx = mcp_idx + 2
        tip_idx = mcp_idx + 3
        pts[pip_idx] = mcp + np.array([inward_dx * 0.5, -0.06, 0.02])
        pts[dip_idx] = mcp + np.array([inward_dx * 0.7, -0.02, 0.04])
        pts[tip_idx] = mcp + np.array([inward_dx * 0.8, 0.03, 0.03])

    if gesture == "fist":
        # All fingers curled tightly
        curl_finger(5,  0.01, 0.04)
        curl_finger(9,  0.00, 0.04)
        curl_finger(13, -0.01, 0.04)
        curl_finger(17, -0.02, 0.04)
        # Thumb folded across index/middle
        pts[3] = [0.44, 0.64, 0.03]
        pts[4] = [0.47, 0.63, 0.04]

    elif gesture == "point":
        # Index extended up, others curled
        extend_finger(5, 0.00, -0.25, -0.01)
        curl_finger(9,  0.00, 0.04)
        curl_finger(13, -0.01, 0.04)
        curl_finger(17, -0.02, 0.04)
        pts[3] = [0.43, 0.65, 0.03]
        pts[4] = [0.46, 0.66, 0.03]

    elif gesture == "peace":
        # Index & middle extended in V-shape
        extend_finger(5, -0.05, -0.24, -0.01)
        extend_finger(9,  0.05, -0.25, -0.01)
        curl_finger(13, -0.01, 0.04)
        curl_finger(17, -0.02, 0.04)
        pts[3] = [0.43, 0.66, 0.03]
        pts[4] = [0.46, 0.66, 0.03]

    elif gesture == "open_palm":
        # All 5 fingers extended outward
        extend_finger(5,  -0.04, -0.25, -0.01)
        extend_finger(9,   0.00, -0.27, -0.01)
        extend_finger(13,  0.04, -0.25, -0.01)
        extend_finger(17,  0.08, -0.22, -0.01)
        pts[2] = [0.42, 0.68, 0.01]
        pts[3] = [0.38, 0.63, 0.02]
        pts[4] = [0.34, 0.58, 0.02]


    elif gesture == "pinch":
        # Thumb and index tips touching, others curled
        pts[5] = [0.46, 0.62, 0.00]
        pts[6] = [0.45, 0.57, 0.01]
        pts[7] = [0.44, 0.53, 0.02]
        pts[8] = [0.43, 0.50, 0.02]
        pts[2] = [0.42, 0.68, 0.01]
        pts[3] = [0.42, 0.59, 0.02]
        pts[4] = [0.43, 0.50, 0.02]
        curl_finger(9,  0.00, 0.04)
        curl_finger(13, -0.01, 0.04)
        curl_finger(17, -0.02, 0.04)

    elif gesture == "ok_sign":
        # Thumb and index tips touching (O ring), middle/ring/pinky extended
        pts[5] = [0.46, 0.62, 0.00]
        pts[6] = [0.45, 0.57, 0.01]
        pts[7] = [0.44, 0.53, 0.02]
        pts[8] = [0.43, 0.50, 0.02]
        pts[2] = [0.42, 0.68, 0.01]
        pts[3] = [0.42, 0.59, 0.02]
        pts[4] = [0.43, 0.50, 0.02]
        extend_finger(9,   0.00, -0.27, -0.01)
        extend_finger(13,  0.04, -0.25, -0.01)
        extend_finger(17,  0.08, -0.22, -0.01)

    elif gesture == "thumbs_up":
        # Fingers curled, thumb pointing straight up
        curl_finger(5,  0.01, 0.04)
        curl_finger(9,  0.00, 0.04)
        curl_finger(13, -0.01, 0.04)
        curl_finger(17, -0.02, 0.04)
        pts[2] = [0.43, 0.67, 0.01]
        pts[3] = [0.41, 0.58, 0.02]
        pts[4] = [0.40, 0.48, 0.02]  # Tip pointing up (lower y)

    else:  # "none"
        # Half-open resting posture
        for mcp in (5, 9, 13, 17):
            idx = mcp
            pts[idx+1] = pts[idx] + np.array([0.0, -0.08, 0.02])
            pts[idx+2] = pts[idx] + np.array([0.0, -0.13, 0.04])
            pts[idx+3] = pts[idx] + np.array([0.0, -0.16, 0.06])
        pts[3] = [0.42, 0.68, 0.03]
        pts[4] = [0.40, 0.64, 0.04]

    return pts


def generate_samples(samples_per_class: int = 100):
    """Generates a diverse set of synthetic hand landmark frames."""
    classes = [
        "open_palm", "fist", "point", "peace", "pinch", "ok_sign",
        "thumbs_up", "none"
    ]
    rows = []

    header = ["label"] + [f"x{i}" for i in range(21)] + \
                         [f"y{i}" for i in range(21)] + \
                         [f"z{i}" for i in range(21)]

    for gesture in classes:
        canonical = _canonical_hand(gesture)
        for _ in range(samples_per_class):
            pts = canonical.copy()

            # Random 3D rotation (±15 degrees)
            ax = random.uniform(-0.15, 0.15)
            ay = random.uniform(-0.15, 0.15)
            az = random.uniform(-0.25, 0.25)
            pts = _rotate_points_3d(pts, ax, ay, az)

            # Random scaling (0.85x to 1.15x)
            scale = random.uniform(0.85, 1.15)
            center = np.mean(pts, axis=0)
            pts = center + (pts - center) * scale

            # Random translation (±0.08 screen fraction)
            dx = random.uniform(-0.08, 0.08)
            dy = random.uniform(-0.08, 0.08)
            pts[:, 0] += dx
            pts[:, 1] += dy

            # Gaussian joint jitter / sensor noise (sigma = 0.004)
            noise = np.random.normal(0, 0.004, pts.shape)
            pts += noise

            row = [gesture]
            row += [round(float(pts[i, 0]), 5) for i in range(21)]
            row += [round(float(pts[i, 1]), 5) for i in range(21)]
            row += [round(float(pts[i, 2]), 5) for i in range(21)]
            rows.append(row)

    return header, rows


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic gesture landmarks")
    parser.add_argument("--samples-per-class", type=int, default=120,
                        help="Number of samples per gesture class (default: 120)")
    parser.add_argument("--output", default=None,
                        help="Output CSV path (default: data/landmarks_sample.csv)")
    args = parser.parse_args()

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    output_path = args.output or os.path.join(project_root, "data", "landmarks_sample.csv")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    header, rows = generate_samples(args.samples_per_class)
    random.shuffle(rows)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

    print(f"Generated {len(rows)} samples across 7 classes -> {output_path}")


if __name__ == "__main__":
    main()
