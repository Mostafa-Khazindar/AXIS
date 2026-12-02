# AXIS Handover — Mostafa-Khazindar

## Handover baseline

- Repository: `https://github.com/malzobaidy0-boop/AXIS`
- Current branch: `dev/data-ml`
- Handover commit: to be recorded after the documentation and legitimate pre-existing changes are committed.
- Verified application checkpoint: `61b3ad0` (`docs: save phase 2 development checkpoint`).
- All local changes and backups were preserved during preparation. The existing remote will not be force-pushed or overwritten.

## Mohammed's completed application work

Mohammed completed the committed application-runtime phases through Phase 2.4. These are complete and must not be repeated:

| Phase | Commit | Verified scope |
|---|---|---|
| Phase 1 runtime safety | `56a4895` | Frame-gated dispatch, emergency fail-safe latch, input cleanup, drag interruption, explicit reactivation |
| Phase 1 documentation | `46e588d` | Runtime safety report and project documentation |
| Documentation organization | `82218ce` | Development reports moved under `docs/development_reports/` |
| Phase 2.1 one-shot clicking | `9bc0b6d` | Click rearming only after fresh confirmed movement |
| Phase 2.2 cursor stability | `2e62426` | Transition movement gating, diagnostics, adaptive EMA integration |
| Phase 2.3 action validation | `c1aca0c` | Rejection of unstable discrete actions and invalid confidence outputs |
| Phase 2.4 early intent | `9f9ce7c` | Geometric closing-intent suppression, release hysteresis, decision diagnostics |
| Documentation checkpoint | `61b3ad0` | Phase 2 status and remaining limitations |

The checkpoint owner reported **43/43 automated tests passed locally in 0.031 seconds**. This is historical evidence from the checkpoint documentation, not a fresh result from this handover.

## Current verification state

- A fresh test run was attempted but could not start: `C:/Users/my906/axis-venv/Scripts/python.exe` points to a missing Python 3.12 installation.
- No package, source, or application logic was changed to work around the broken environment.
- Practical acceptance testing remains pending. Do not describe the following as passed until tested on the target Windows machine:
  - Gesture stability across transitions and hand loss.
  - Cursor control and Open Palm movement.
  - Click accuracy, click cancellation, rearming, and missed-click behavior.
  - UI/UX flows, settings, mappings, and experiment-study usability.
  - Runtime safety, emergency fail-safe, drag interruption, and input cleanup.
  - FPS, latency, and sustained-session performance.

## Legitimate changes included in this handover

The following pre-existing local project changes were reviewed and are committed in the handover checkpoint, but remain **pending functional verification** because the Python environment is broken:

- `axis/actions.py`: scroll-mode neutral zone, wrist-relative displacement, rate limiting, and fail-safe/error handling.
- `axis/classifier.py`: indentation/EOF cleanup only.
- `evaluation/experiment_logger.py`: guided study metrics, cursor sampling, outcome/error fields, and trajectory output changes.
- `training/collect_landmarks.py`: case-insensitive keyboard handling for collection controls.

The existing `evaluation/experiment_logger.py.bak.py`, ignored backups, virtual environments, datasets, logs, and other local artifacts remain local and are not part of the shared commit.

## Mostafa's application continuation

Mostafa should continue application work from the shared application branch without repeating the completed phases above.

### Exact next task

Run the focused end-to-end precision and safety validation on Windows after repairing the Python environment. Use Microsoft Paint and the existing automated tests to measure:

1. Open Palm cursor movement and cursor drift.
2. Fist click accuracy, cancelled closures, one-shot rearming, and missed clicks.
3. Gesture transitions, hand loss, emergency fail-safe, drag interruption, and input cleanup.
4. Scroll behavior and the updated experiment logger's trial capture.
5. FPS and input-to-action latency during a sustained session.

### Relevant files

- Runtime: `axis/actions.py`, `axis/gestures.py`, `axis/tracker.py`, `axis/interface.py`, `main.py`.
- Runtime tests: `tests/test_action_safety.py`, `tests/test_click_rearming.py`, `tests/test_cursor_filtering.py`, `tests/test_early_intent.py`, `tests/test_filter_integration.py`, `tests/test_frame_gating.py`, `tests/test_transition_gating.py`.
- Study logging: `evaluation/experiment_logger.py`.
- Configuration: `axis_config.json`.
- Reports to update only with observed evidence: `KNOWN_ISSUES.md`, `PROJECT_STATUS.md`, and `docs/`.

### Acceptance criteria

- The repaired environment runs the complete automated suite with an explicit pass count and duration.
- A written Windows test record covers every item above, including test setup and observed failures.
- No click occurs from an unstable or cancelled closure; valid clicks occur once after confirmed rearming.
- Cursor movement resumes only after the documented release condition and does not show unacceptable drift.
- Emergency fail-safe, hand-loss cleanup, drag interruption, and button-release behavior are demonstrated safely.
- FPS and latency are measured, with the measurement method and thresholds documented rather than inferred.
- Any code change is isolated to Mostafa's application branch, reviewed, tested, and committed separately from Mohammed's Data Science work.

## Ownership and branch separation

Both development branches must start at the same verified handover baseline commit. Use:

- `dev/application-mostafa`: Mostafa owns `axis/`, `main.py`, application-facing tests, UI/runtime reports, and application integration.
- `dev/data-science-mohammed`: Mohammed owns `training/`, `evaluation/` data-analysis code, `models/`, dataset schemas, ML reports, and Data Science documentation.

Shared coordination files (`README.md`, `HANDOVER.md`, `AXIS_CONTINUATION.md`, `PROJECT_STATUS.md`, `KNOWN_ISSUES.md`, requirements, and notices) require coordination before editing. Do not edit the same file concurrently. Application and Data Science changes should merge through reviewed commits; never force-push.

## Publication safeguards

- Credentials, private keys, participant data, raw datasets, logs, builds, virtual environments, and backups stay local.
- The tracked checkpoint had no detected credential or personal-email patterns in the pre-publication scan.
- `assets/gesture_recognizer.task` and `models/gesture_model.pkl` are tracked deliverables; MediaPipe redistribution rights and model compatibility remain documented blockers.

