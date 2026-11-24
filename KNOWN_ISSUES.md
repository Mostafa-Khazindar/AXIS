# Known Issues and Blockers

## Runtime

- **BUG-001:** Open Palm is recognized and mouse control appears enabled, but the Windows mouse cursor does not move. Root cause is not yet verified.
- **PERF-001:** One manual observation showed 15 FPS, below the 20 FPS project target. This is not a controlled benchmark.
- **TEST-001:** All gesture commands still require systematic functional testing.

## Reproducibility

- `RUN_AXIS_LOCAL.bat` contains the personal `%USERPROFILE%\axis-venv` convention. Use the PowerShell `.venv` setup in README.
- Python/pip were not available in PATH during baseline finalization, so exact installed package versions could not be captured here.
- A scikit-learn 1.9.0 versus 1.9.1 model compatibility warning is documented. Do not replace or retrain the model as a workaround.
- `hand_landmarker.task` is downloaded by the existing tracker when absent; network access and asset redistribution rights must be verified on a new Windows computer.

## Data and model

- The requested 8-class/10,080-sample protocol and 104-column schema are proposed only; current code still exposes legacy-compatible labels and a 96-column collector schema.
- No raw image/video or participant CSV is part of this baseline. The pilot CSV supplied for review remains outside the repository.
