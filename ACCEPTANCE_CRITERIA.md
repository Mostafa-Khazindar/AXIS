# Acceptance Criteria

## Shared baseline

- Original AXIS project is unchanged.
- Baseline contains no participant data, personal information, logs, caches, virtual environments, backups, or generated builds.
- `models/gesture_model.pkl`, `requirements.txt`, `axis_config.json`, labels, and 28-feature order remain unchanged.
- Required runtime asset is present under `assets/` and redistribution status is recorded.

## Developer A — Data/ML

- Guided Data Studio displays participant/session/class/repetition state and records no raw images/video.
- Dataset follows 14 participants, 8 classes, 2 sessions, 3 repetitions, 3 seconds, 5 Hz, target 10,080 samples.
- Schema validation proves exact column count/order, valid types, finite values, and accepted enumerations.
- Participant-based split is exactly 10 train / 2 validation / 2 test with no participant overlap.
- Leakage report covers participant, session, repetition, duplicate, and near-duplicate checks.
- SVM and Random Forest reports include accuracy, precision, recall, F1, confusion matrix, support, environment versions, and model metadata.

## Developer B — Application Engineering

- Every gesture command has a repeatable positive, negative, and fail-safe test result.
- BUG-001 is reproduced or ruled out with evidence and a documented root cause.
- FPS and latency are measured under a controlled protocol; CPU/RAM are recorded.
- Stability, camera loss/recovery, action enable/disable, HCI, SUS, user testing, and packaging checks are documented.

## Integration

- Merge diff and staged files are reviewed.
- Static/import checks, model-load compatibility, contract checks, and launch smoke test pass.
- No frozen-file change is merged without joint review.
