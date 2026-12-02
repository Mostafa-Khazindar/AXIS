# AXIS Data Science Continuation — Mohammed

## Starting point

- Branch: `dev/data-science-mohammed`
- Shared baseline: the final handover commit created from verified checkpoint `61b3ad0`.
- Application improvements are now owned by Mostafa on `dev/application-mostafa`.
- Do not modify application-runtime files while performing the tasks below unless coordinated first.

## Current Data Science and ML status

- The project uses 21 hand landmarks and 28 scale-invariant geometric classifier features.
- `models/gesture_model.pkl` is the existing baseline model and must not be replaced without compatibility and evaluation evidence.
- The collector currently exposes a legacy-compatible 96-column schema; the proposed 104-column / 10,080-sample protocol is not yet implemented.
- Current requirements and environment evidence are documented in `requirements*.txt` and `ENVIRONMENT_VERIFIED.md`.
- The owner reported scikit-learn 1.9.1 in the verified environment, while the model compatibility warning references 1.9.0. Do not infer model validity from the warning alone.
- No participant raw images, videos, or pilot CSVs are included in the shared repository.
- Historical accuracy claims are not independent evidence when neighboring frames or the same participant/session cross train/test boundaries.

## Exact next task

Audit the available dataset contract and collector output before training anything:

1. Inspect `DATA_CONTRACT.md`, `DATA_ML_TASKS.md`, `training/collect_landmarks.py`, `training/extract_landmarks.py`, and `training/generate_sample_data.py`.
2. Produce a schema audit documenting every column, label, missing-value rule, participant/session identifier, and feature provenance.
3. Define a participant/session-level split policy and a leakage check; do not use random row splits for the final claim.
4. Run preprocessing on a disposable, local dataset only. Keep raw data outside Git and record a reproducible manifest/hash without exposing participant information.
5. Report blockers and the next approved feature-engineering experiment before retraining `models/gesture_model.pkl`.

## Ownership files

Mohammed may edit `training/`, ML portions of `evaluation/`, `models/` only when a replacement is approved by evidence, dataset/schema documentation, and Data Science reports. Coordinate before editing shared status files. Mostafa owns `axis/`, `main.py`, application tests, and runtime/UI validation.

## Acceptance criteria for the audit

- A schema table reconciles collector output with the declared data contract.
- The report identifies all leakage risks and defines a participant/session-level split.
- Preprocessing is deterministic, preserves label provenance, and does not commit raw or sensitive data.
- The report separates verified observations, proposed protocol, and unverified hypotheses.
- No model replacement or application feature change occurs until the audit is reviewed.

