"""AXIS W1: convert the trusted baseline SVC to ONNX and measure parity.

This script is intentionally outside the AXIS repository. It reads the
repository's model and Python feature extractor without modifying either.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pickle
import random
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType


EXPECTED_SHA256 = "9d18b797b6035ad2f584a531c61e90ffb03975bc04b0d693a04f1308acaee480"
CLASSES = ["fist", "none", "ok_sign", "open_palm", "peace", "pinch", "point", "thumbs_up"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_baseline(repo: Path):
    model_path = repo / "models" / "gesture_model.pkl"
    before = sha256(model_path)
    if before != EXPECTED_SHA256:
        raise RuntimeError(f"Unexpected baseline model hash: {before}")
    sys.path.insert(0, str(repo))
    from axis.classifier import FeatureExtractor  # noqa: WPS433

    with model_path.open("rb") as handle:
        payload = pickle.load(handle)
    model = payload["model"]
    classes = [str(x) for x in payload["classes_"]]
    if classes != CLASSES:
        raise RuntimeError(f"Unexpected class ordering: {classes}")
    if model.n_features_in_ != 28:
        raise RuntimeError(f"Unexpected feature count: {model.n_features_in_}")
    return model_path, model, classes, FeatureExtractor, before


def make_fixtures(repo: Path, extractor):
    # These canonical hands are deterministic, non-participant fixtures from
    # the project's synthetic generator. No participant or project CSV rows
    # are read.
    from training.generate_sample_data import _canonical_hand, _rotate_points_3d

    rng = np.random.default_rng(20261205)
    random.seed(20261205)
    fixtures = []
    for class_name in CLASSES:
        base = _canonical_hand(class_name)
        variants = [
            ("canonical", base),
            ("translated_scaled_rotated", _rotate_points_3d(base, 0.07, -0.05, 0.11)),
        ]
        transformed = variants[1][1].copy()
        center = transformed.mean(axis=0)
        transformed = center + (transformed - center) * 1.08
        transformed[:, 0] += 0.037
        transformed[:, 1] -= 0.021
        transformed += rng.normal(0.0, 0.0005, transformed.shape)
        variants[1] = (variants[1][0], transformed)
        for variant_name, points in variants:
            fixtures.append({
                "id": f"{class_name}__{variant_name}",
                "expected_source_class": class_name,
                "landmarks": points.astype(float).tolist(),
            })

    # Edge cases exercise the extractor's finite-value guards without using
    # private data. They remain valid 21-landmark tensors.
    zero = np.zeros((21, 3), dtype=float)
    tiny = np.zeros((21, 3), dtype=float)
    tiny[9] = [1e-7, 0.0, 0.0]
    fixtures.extend([
        {"id": "edge__all_zero", "expected_source_class": None, "landmarks": zero.tolist()},
        {"id": "edge__tiny_hand", "expected_source_class": None, "landmarks": tiny.tolist()},
    ])

    for fixture in fixtures:
        fixture["features"] = extractor.extract_features(fixture["landmarks"]).tolist()
        if not all(math.isfinite(float(v)) for v in fixture["features"]):
            raise RuntimeError(f"Non-finite feature vector: {fixture['id']}")
    return fixtures


def convert(model, output_path: Path):
    initial_types = [("features", FloatTensorType([None, 28]))]
    onx = convert_sklearn(
        model,
        initial_types=initial_types,
        options={id(model): {"zipmap": False}},
        target_opset=17,
        name="axis_gesture_svc",
    )
    output_path.write_bytes(onx.SerializeToString())


def original_outputs(model, fixtures):
    x64 = np.asarray([f["features"] for f in fixtures], dtype=np.float64)
    probs = model.predict_proba(x64)
    indices = np.argmax(probs, axis=1)
    return x64, probs, indices


def onnx_outputs(model_path: Path, x64: np.ndarray):
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    outputs = session.run(None, {session.get_inputs()[0].name: x64.astype(np.float32)})
    probability_output = next((x for x in outputs if getattr(x, "ndim", 0) == 2), None)
    if probability_output is None:
        raise RuntimeError(f"Could not locate probability tensor; outputs={[(x.shape, x.dtype) for x in outputs]}")
    probabilities = np.asarray(probability_output, dtype=np.float64)
    return session, probabilities, outputs


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    model_path, model, classes, extractor, original_hash = load_baseline(args.repo)
    fixtures = make_fixtures(args.repo, extractor)
    fixture_path = args.out / "fixtures.json"
    fixture_path.write_text(json.dumps(fixtures, indent=2), encoding="utf-8")

    x64, py_probs, py_indices = original_outputs(model, fixtures)
    reference = {
        "classes": classes,
        "features": x64.tolist(),
        "predicted_indices": py_indices.tolist(),
        "predicted_classes": [classes[i] for i in py_indices],
        "probabilities": py_probs.tolist(),
        "threshold": 0.72,
        "threshold_decisions": (np.max(py_probs, axis=1) >= 0.72).tolist(),
    }
    (args.out / "reference.json").write_text(json.dumps(reference, indent=2), encoding="utf-8")

    onnx_path = args.out / "gesture_model.onnx"
    convert(model, onnx_path)
    session, onnx_probs, raw_outputs = onnx_outputs(onnx_path, x64)
    onnx_indices = np.argmax(onnx_probs, axis=1)
    max_abs = float(np.max(np.abs(py_probs - onnx_probs)))
    class_agreement = float(np.mean(py_indices == onnx_indices))
    threshold_agreement = float(np.mean((np.max(py_probs, axis=1) >= 0.72) == (np.max(onnx_probs, axis=1) >= 0.72)))
    report = {
        "original_model_sha256_before": original_hash,
        "original_model_sha256_after": sha256(model_path),
        "original_model_unchanged": sha256(model_path) == original_hash == EXPECTED_SHA256,
        "onnx_sha256": sha256(onnx_path),
        "fixture_count": len(fixtures),
        "classes": classes,
        "python_probability_shape": list(py_probs.shape),
        "onnx_probability_shape": list(onnx_probs.shape),
        "onnx_input": {"name": session.get_inputs()[0].name, "shape": str(session.get_inputs()[0].shape), "type": session.get_inputs()[0].type},
        "onnx_outputs": [{"name": x.name, "shape": str(x.shape), "type": x.type} for x in session.get_outputs()],
        "class_agreement": class_agreement,
        "threshold_agreement": threshold_agreement,
        "max_abs_probability_difference": max_abs,
        "python_predicted_classes": [classes[i] for i in py_indices],
        "onnx_predicted_classes": [classes[i] for i in onnx_indices],
        "zipmap_disabled": True,
        "acceptance": {
            "class_agreement_pass": class_agreement == 1.0,
            "threshold_agreement_pass": threshold_agreement == 1.0,
            "probability_tolerance_pass": max_abs <= 0.0001,
            "model_unchanged_pass": sha256(model_path) == original_hash,
        },
        "raw_output_summary": [{"shape": list(x.shape), "dtype": str(x.dtype)} for x in raw_outputs],
    }
    (args.out / "parity_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if all(report["acceptance"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
