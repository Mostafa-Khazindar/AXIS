# Development Roadmap — AXIS Shared Baseline

هذا roadmap يصف العمل المستقبلي ولا ينفذ الميزات.

## Phase 0 — Baseline and contracts (current)

- Freeze tracker, classifier, feature extraction, gesture definitions, dependencies, data contract, and baseline model.
- Create local branches and reviewable ownership boundaries.
- Record known manual observations and setup blockers.

## Phase 1 — Developer A: Data/ML

- Implement Guided Data Studio against the approved 104-column proposal.
- Collect the 14-participant protocol: 8 classes, 2 sessions, 3 repetitions, 3 seconds, 5 Hz; target 10,080 rows.
- Validate quality, clean data, create participant-based 10/2/2 splits, and produce leakage evidence.
- Train and compare SVM and Random Forest candidates without overwriting the baseline model.

## Phase 2 — Developer B: Application Engineering

- Reproduce and isolate BUG-001.
- Run systematic gesture-command functional testing.
- Conduct controlled FPS/latency/CPU/RAM measurement; investigate PERF-001.
- Complete HCI, SUS, user testing, stability, and packaging dependency analysis.

## Phase 3 — Integration

- Review contract compatibility, merge one branch at a time, run integration tests, and publish a handover package.
