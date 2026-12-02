# AXIS Phase 2 Development Checkpoint

**Project:** AXIS Shared Baseline
**Branch:** `dev/data-ml`
**Checkpoint date:** 2 December 2026
**Runtime checkpoint before this document:** `9f9ce7c` — `fix(runtime): improve early intent detection and cursor precision`

## Completed milestones

- **Phase 1 — Runtime safety:** `56a4895` — frame-gated action dispatch, latched emergency fail-safe, input cleanup, drag interruption, and explicit reactivation.
- **Phase 1 documentation:** `46e588d` — runtime safety report and project documentation updates.
- **Documentation organization:** `82218ce` — development reports moved under `docs/development_reports/`.
- **Phase 2.1 — One-shot clicking:** `9bc0b6d` — click execution is rearmed only by fresh confirmed movement.
- **Phase 2.2 — Cursor transition stability and filtering:** `2e62426` — transition movement gating, opt-in diagnostics, and Adaptive EMA integration while retaining Kalman + EMA as an alternative.
- **Phase 2.3 — Discrete action validation:** `c1aca0c` — unstable raw/confirmed discrete actions and invalid-confidence outputs are rejected.
- **Phase 2.4 — Early intent recognition:** `9f9ce7c` — geometric closing-intent movement suppression, release hysteresis, and decision-level diagnostics.

## Technical checkpoint

The Phase 2.4 implementation uses the existing 21 MediaPipe landmarks. It calculates four non-thumb MCP–PIP–TIP curl angles, which are less sensitive to whole-hand translation than fingertip screen coordinates. Movement is suppressed when the index curl is at least `0.65` radians and at least one additional non-thumb finger also exceeds that entry threshold.

The thresholds are experimental and have not been formally calibrated:

- Entry curl threshold: `0.65` radians.
- Release curl threshold: `0.40` radians.
- Maximum fingers above the release threshold: `1`.
- Required relaxed frames for release: `2`.

The release rule deliberately requires genuinely relaxed geometry rather than merely losing the compound entry condition. This prevents partially curled frames from resuming cursor movement prematurely.

The active cursor filter is `adaptive_ema`, as configured in [`axis_config.json`](../axis_config.json). The original `kalman_ema` mode remains available for comparison. Filter mathematics and classifier behavior were not changed in Phase 2.4.

## Verification status

The project owner verified **43/43 automated tests passed locally in 0.031 seconds**. Practical acceptance testing is still pending and has not been claimed as passed. The next practical check is precision testing in Microsoft Paint, including small targets, fist closure, cancelled closures, and missed-click investigation.

## Known limitations

- The early-intent thresholds are initial experimental values, not empirically validated acceptance thresholds.
- Cursor displacement after suppression and release requires final practical validation.
- Click diagnostics now expose arming, confidence, mapping agreement, cooldown eligibility, and rejection reason, but no behavioral click change has been made based on the latest missed-click observation.
- Full operating-system compatibility remains unverified.
- Formal machine-learning accuracy, HCI usability, latency, and FPS targets have not been established experimentally.
- Scroll behavior remains in an unrelated local modification and is not part of the Phase 2.4 commit.

## Remaining uncommitted work

The following files remain intentionally uncommitted and must be preserved:

- `axis/actions.py` — unrelated local scroll rewrite.
- `axis/classifier.py` — pre-existing local indentation/EOF changes.
- `evaluation/experiment_logger.py` — pre-existing local changes.
- `training/collect_landmarks.py` — pre-existing local changes.
- `evaluation/experiment_logger.py.bak.py` — existing backup file.

The Phase 2.4 runtime and test files are committed in `9f9ce7c`.

## Verified project backup

The complete checkpoint backup, including Git history, models, tests, configuration, logs, and project files, is stored at:

`C:\Users\my906\OneDrive\سطح المكتب\AXIS_Shared_Baseline_checkpoints\backup_20261202_110117`

Standard regenerable caches and build artifacts were excluded. The backup was verified to contain `.git`, `axis`, `tests`, `models`, and `axis_config.json`.

## Resume commands

From the repository root:

```powershell
git status --short
git log --oneline -8
& 'C:/Users/my906/axis-venv/Scripts/python.exe' -m unittest discover -s tests -p 'test*.py'
```

After the computer restart, the next task is **final practical precision validation in Microsoft Paint**. Do not change thresholds or commit unrelated local files until that validation is reviewed.
