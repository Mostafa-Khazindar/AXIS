# Known Issues and Blockers

## Runtime

- **BUG-001:** Open Palm is recognized and mouse control appears enabled, but the Windows mouse cursor does not move. Root cause is not yet verified.
- **PERF-001:** One manual observation showed 15 FPS, below the 20 FPS project target. This is not a controlled benchmark.
- **TEST-001:** All gesture commands still require systematic functional testing.

## Reproducibility

- Exact `pip freeze` output was not captured in the repository; the verified package list is recorded in `ENVIRONMENT_VERIFIED.md` from the owner's manual check.
- Python 3.12.10 is manually verified; Python 3.10/3.11 remain unverified compatibility targets.
- A scikit-learn 1.9.0 versus 1.9.1 model compatibility warning is documented. Do not replace or retrain the model as a workaround.
- `hand_landmarker.task` is downloaded by the existing tracker when absent; network access and asset redistribution rights must be verified on a new Windows computer.
- The two OpenCV distributions are both present in the verified environment; keep them unchanged for now, but use only `opencv-python` in a future clean runtime environment unless a contrib API is required.

## Data and model

- The requested 8-class/10,080-sample protocol and 104-column schema are proposed only; current code still exposes legacy-compatible labels and a 96-column collector schema.
- No raw image/video or participant CSV is part of this baseline. The pilot CSV supplied for review remains outside the repository.
