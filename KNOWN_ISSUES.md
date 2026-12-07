> **[CURRENT STATUS UPDATE — READ FIRST](PRESENTATION_AND_DOCS_BRIEF.md):**
> Entries below (`BUG-001`, `PERF-001`, "4 tests") are **archived historical records from December 2, 2026**. Cursor movement, Windows `±120` scroll/zoom, hold-fist drag & release, `Thumb_Up` open-palm false triggers, 4:3 aspect-ratio distortion, low-light recovery, and **59/59 unit tests** have since been fixed and verified. See [PRESENTATION_AND_DOCS_BRIEF.md](PRESENTATION_AND_DOCS_BRIEF.md) and [docs/EVALUATION_PLAN.md](docs/EVALUATION_PLAN.md) for current verified facts vs remaining live-participant `TBD` items.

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

## Phase 1 status — 2 December 2026

The runtime-safety subset is implemented and committed in `56a4895`. Frame-gated dispatch, tracker-restart handling, hand-loss cleanup, fail-safe latching, explicit reactivation, input-release attempts, and drag interruption were verified manually or with mocked tests. The test suite reported 4 passed and 0 failures in 0.002 seconds in the working tree.

The following remain open or deferred: gesture-transition stability, cursor drift, intermittent scrolling, unsuccessful zoom, fatigue from continuous gestures, drag exposure in the menu, custom mapping persistence, formal performance measurement, full operating-system compatibility, and systematic ML/HCI evaluation. The older BUG-001 and PERF-001 entries above are retained as historical records; Phase 1 verification does not constitute a formal benchmark or a complete cross-platform resolution.

The classifier indentation correction, unrelated scroll rewrite, evaluation changes, training changes, and backup files remain uncommitted and are outside commit `56a4895`.
