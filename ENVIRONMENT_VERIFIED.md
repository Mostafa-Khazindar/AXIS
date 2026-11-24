# Verified Environment — AXIS Shared Baseline

هذه القائمة **verified manually by the project owner** خارج Codex sandbox بتاريخ 2026-11-24. لم يقم هذا الإجراء بتثبيت أو إزالة أو ترقية أي package.

## Python 3.12 environment

| Package | Verified version | Role |
|---|---:|---|
| Python | 3.12.10 | Runtime |
| MediaPipe | 0.10.21 | Hand/gesture tracking |
| opencv-python | 4.11.0.86 | Camera and image processing |
| opencv-contrib-python | 4.11.0.86 | Duplicate OpenCV distribution; investigate before future rebuild |
| NumPy | 1.26.4 | Numeric features and arrays |
| scikit-learn | 1.9.1 | SVM/Random Forest |
| SciPy | 1.17.1 | Installed environment dependency |
| PyAutoGUI | 0.9.54 | Mouse/keyboard actions |
| pynput | 1.8.2 | Declared optional input fallback |
| PyInstaller | 6.22.3 | Build-only |
| JAX / JAXLIB | 0.7.1 / 0.7.1 | Installed environment packages; not direct AXIS imports |
| protobuf | 4.25.9 | Installed MediaPipe dependency |
| matplotlib | 3.11.2 | Evaluation/reporting |

Manual `pip check` passed according to the owner. This file is an evidence record, not a generated lockfile; the complete `pip freeze` output was not supplied.

## Import audit

- Runtime imports: `cv2`, `mediapipe`, `numpy`, `pyautogui`, `PIL`, `sklearn`, and standard-library modules.
- Evaluation imports: `matplotlib`.
- Build imports: `PyInstaller` through `AXIS.spec`.
- No direct source import of `jax`, `jaxlib`, `scipy`, or `protobuf` was found.
- `joblib` is declared in the legacy requirements file but the model loader uses Python `pickle`; its exact installed version was not provided.

## Python compatibility status

Python 3.12.10 is manually reported working with `pip check` passing. This does not prove full GUI, camera, cursor-control, model-load, or packaging compatibility. Python 3.10/3.11 remain proposed compatibility targets and require a separate smoke test; no older environment was verified in this audit.
