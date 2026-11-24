# Handover Checklist

## Before handover

- [ ] Confirm current directory is the selected `AXIS_Shared_Baseline` workspace.
- [ ] Confirm the original OneDrive project was not modified.
- [ ] Confirm branch, clean status, staged file list, and commit hash.
- [ ] Confirm no participant CSV, raw image/video, logs, cache, venv, backup, or build is staged.
- [ ] Confirm model SHA-256 and baseline model file are unchanged.
- [ ] Record Python, pip, scikit-learn, numpy, mediapipe, OpenCV, and joblib versions when an environment is available.

## Developer A handover

- [ ] Data protocol and 104-column proposal reviewed.
- [ ] Data quality and leakage reports attached outside the repository.
- [ ] Participant split manifest is reproducible.
- [ ] Candidate model is separate from `models/gesture_model.pkl`.
- [ ] SVM/RF comparison and compatibility metadata are recorded.

## Developer B handover

- [ ] BUG-001 investigation result recorded.
- [ ] PERF-001 controlled benchmark recorded.
- [ ] TEST-001 command matrix completed.
- [ ] CPU/RAM, stability, HCI, SUS, user testing, and packaging evidence recorded.

## Final integration

- [ ] Contract, labels, feature order, dependencies, and model compatibility reviewed jointly.
- [ ] Integration tests pass after merge.
- [ ] Remaining blockers are listed in `KNOWN_ISSUES.md` and `PROJECT_STATUS.md`.
