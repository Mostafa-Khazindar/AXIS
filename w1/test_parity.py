"""Automated W1 parity assertions for Python and ONNX Runtime."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo))
    from axis.classifier import GestureClassifierML  # noqa: WPS433

    with (args.out / "fixtures.json").open(encoding="utf-8") as handle:
        fixtures = json.load(handle)
    with (args.out / "reference.json").open(encoding="utf-8") as handle:
        reference = json.load(handle)

    clf = GestureClassifierML()
    clf.load_model(str(args.repo / "models" / "gesture_model.pkl"))
    x = np.asarray([item["features"] for item in fixtures], dtype=np.float64)
    py_probs = clf.model.predict_proba(x)
    py_indices = np.argmax(py_probs, axis=1)

    session = ort.InferenceSession(str(args.out / "gesture_model.onnx"), providers=["CPUExecutionProvider"])
    outputs = session.run(None, {session.get_inputs()[0].name: x.astype(np.float32)})
    onnx_probs = np.asarray(next(item for item in outputs if getattr(item, "ndim", 0) == 2), dtype=np.float64)
    onnx_indices = np.argmax(onnx_probs, axis=1)

    np.testing.assert_array_equal(py_indices, np.asarray(reference["predicted_indices"]))
    np.testing.assert_array_equal(py_indices, onnx_indices)
    np.testing.assert_array_equal(
        np.max(py_probs, axis=1) >= 0.72,
        np.max(onnx_probs, axis=1) >= 0.72,
    )
    max_abs = float(np.max(np.abs(py_probs - onnx_probs)))
    if max_abs > 0.0001:
        raise AssertionError(f"max probability difference {max_abs} > 0.0001")
    print(f"PASS: {len(fixtures)} fixtures; classes, threshold decisions, and probabilities agree; max_abs={max_abs:.9f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
