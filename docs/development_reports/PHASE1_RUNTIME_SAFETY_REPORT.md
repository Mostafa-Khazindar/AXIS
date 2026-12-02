# AXIS Phase 1 Runtime Safety Report

**Project:** AXIS Shared Baseline
**Phase:** Phase 1 — Runtime Safety and Frame Gating
**Date:** 2 December 2026
**Commit:** `56a4895` — `fix(runtime): gate action dispatch and latch emergency fail-safe`

## 1. Executive Summary

Exploratory pilot testing identified unintended gesture-driven actions, repeated processing of cached camera results, incomplete emergency-stop behaviour, and fatigue associated with continuous gestures. A read-only runtime audit then traced the live execution path through the tracker, interface polling loop, classifier, gesture definitions, and action executor.

Phase 1 introduced narrowly scoped safety controls. Gesture actions are now dispatched at most once for each unique tracker instance and `frame_id`. Tracker restarts reset the gate, while hand-loss cleanup remains available independently of the valid-frame gate. The action executor now latches itself disabled when a `pyautogui.FailSafeException` occurs, attempts to release active input states, synchronises the user interface, and requires explicit reactivation. Drag execution also stops immediately after fail-safe shutdown.

Verification included manual camera and hand-tracking checks, emergency fail-safe checks, syntax validation, and four mocked regression tests. The working-tree test run passed with four tests and zero failures in 0.002 seconds. The committed snapshot was selectively staged and committed; isolated execution of commit `56a4895` has not yet been verified.

## 2. Initial Problems

The audit recorded the following problems:

- Unintended gesture-driven actions could occur during ordinary movement and gesture transitions.
- The UI polling loop could process the same cached camera result repeatedly, causing duplicate action dispatch.
- Cursor drift was observed during transitions such as Open Palm to Fist.
- Scrolling was intermittent and zoom was not reliably successful.
- Emergency fail-safe exceptions could be suppressed, and drag could continue into mouse movement after shutdown.
- Continuous gestures imposed hand and arm fatigue.

Phase 1 addressed repeated dispatch, fail-safe latching, input-state cleanup, drag interruption, explicit reactivation, and related UI synchronisation. Cursor drift, gesture-transition stability, scrolling, zoom, fatigue reduction, drag exposure, and mapping customisation were deliberately deferred to later work. No classifier, feature-extraction, model, or gesture-mapping redesign was included.

## 3. Runtime Architecture Audit

The live pipeline is hybrid rather than SVM-primary:

1. MediaPipe provides hand tracking and the 21 hand landmarks.
2. Geometric gesture rules use landmark relationships and the extracted geometric representation.
3. MediaPipe gesture classification contributes a gesture result where available.
4. Rule-based classification resolves or validates recognised gesture states.
5. The trained SVM is a late fallback in the classification path, not the primary live runtime classifier.

The 21 landmarks represent the tracked wrist, finger joints, and fingertips. They provide the spatial coordinates needed for hand geometry, cursor mapping, gesture rules, and temporal state decisions. AXIS extracts 28 geometric features from these landmark relationships. Those features form the compact input representation used by the rule and model components; they are not replaced or changed by Phase 1.

## 4. Root Cause Analysis

The tracker produces camera results independently from the UI polling loop. Because the UI can poll more frequently than the camera produces new frames, multiple polls may observe the same cached result and the same `frame_id`. Before Phase 1, action execution was tied to polling rather than to frame identity, so a single recognised gesture could be dispatched repeatedly.

Fail-safe exceptions were previously handled by broad exception paths in the action layer. This allowed the executor to remain apparently active after `pyautogui.FailSafeException`. In the drag path, shutdown could occur during `mouseDown()` while control then continued to the mouse-movement operation in the same method call. That continuation was unsafe because the executor had already lost its valid action state.

## 5. Implementation

The committed implementation contains the following targeted changes:

- [`UserInterface._update_live`](../../axis/interface.py) gates action dispatch using tracker object identity and `frame_id`.
- Tracker start and stop paths reset the dispatch identity and frame state, allowing a restarted tracker to use its new frame sequence.
- Hand loss or a `none` gesture dispatches cleanup independently of the valid-frame gate.
- [`ActionExecutor.execute`](../../axis/actions.py) catches fail-safe exceptions from dispatched actions and prevents later action work when shutdown has disabled the executor.
- [`ActionExecutor._disable_after_failsafe`](../../axis/actions.py) latches `enabled` to `False`, records the fail-safe state, resets drag/scroll/zoom modes and anchors, and attempts mouse-button and modifier-key releases.
- [`ActionExecutor._do_drag`](../../axis/actions.py) returns immediately after fail-safe shutdown and checks executor state before mouse movement.
- The interface updates the ACTIONS button when the executor disables itself. Reactivation remains an explicit user operation; no automatic reactivation was introduced.

The changes were selectively staged from the runtime files. The unrelated scroll rewrite was left unstaged.

## 6. Development Problems and Corrections

The configured Python environment could not be executed by the Codex runtime because its virtual-environment launcher referenced an unavailable base interpreter. Python 3.12.10 nevertheless worked in the user's VS Code PowerShell terminal, where the required checks were performed.

Hand tracking initially failed at startup because [`axis/classifier.py`](../../axis/classifier.py) contained unexpected leading indentation. The indentation was repaired without intentionally changing classifier logic, feature extraction, the trained model, or the data contract. Syntax validation then passed for nine core Python files. The classifier change remains uncommitted and is excluded from commit `56a4895`.

Two initial safety tests failed because their test executors remained disabled by default. Consequently, one test never reached the fail-safe mock and another never reached drag cleanup. The test initialisation was corrected by explicitly enabling the executor in those tests; assertions were not weakened or removed. All four automated tests subsequently passed.

## 7. Verification Results

The following evidence was recorded during development:

- Python version: 3.12.10.
- Syntax validation: nine core Python files passed.
- Camera and hand tracking: manual PASS.
- Open Palm recognition: observed.
- Emergency fail-safe: manual PASS.
- Explicit reactivation requirement: verified.
- Automated regression tests: 4 passed, 0 failures.
- Automated test execution time: 0.002 seconds.
- Observed instantaneous frame rate: 30 FPS.
- Displayed processing latency: 25 ms.

The 30 FPS and 25 ms values are instantaneous runtime observations, not formal performance benchmarks. The 0.002-second value is automated test execution time and must not be interpreted as system latency. The tests passed in the working tree; isolated execution of commit `56a4895` has not yet been verified.

## 8. Git and Reproducibility

Commit `56a4895` contains exactly four files:

- [`axis/actions.py`](../../axis/actions.py)
- [`axis/interface.py`](../../axis/interface.py)
- [`tests/test_action_safety.py`](../../tests/test_action_safety.py)
- [`tests/test_frame_gating.py`](../../tests/test_frame_gating.py)

Remaining uncommitted modifications after the runtime commit were:

- The unrelated scroll rewrite in [`axis/actions.py`](../../axis/actions.py).
- The classifier indentation correction in [`axis/classifier.py`](../../axis/classifier.py).
- Existing changes in [`evaluation/experiment_logger.py`](../../evaluation/experiment_logger.py) and [`training/collect_landmarks.py`](../../training/collect_landmarks.py).
- The existing backup [`evaluation/experiment_logger.py.bak.py`](../../evaluation/experiment_logger.py.bak.py).

Backups were created before affected-file edits, including Phase 1 backups for the action, interface, and classifier files. Selective staging was used instead of staging the repository globally. Mocked regression tests were used to validate safety without real mouse or keyboard automation.

## 9. Remaining Limitations

- Successful fail-safe cleanup is not externally reported to the user.
- Emergency shutdown may be detected on the next attempted action rather than immediately when the pointer enters a screen corner.
- Automated tests use mocks and do not prove every operating-system input-driver behaviour.
- Full operating-system compatibility remains unverified.
- Gesture stability, cursor drift, scrolling, zoom, drag exposure, and customisation remain open issues.
- Formal ML accuracy, HCI usability, latency, and FPS targets have not yet been established experimentally.

## 10. Academic Contribution and Learning Outcomes

This phase applies Human-Computer Interaction principles to reduce unintended commands and improve the safety of gesture-based input. It addresses the Midas Touch Problem by treating action dispatch as a controlled state transition rather than as an unconditional response to every polling cycle.

From a Software Engineering perspective, the work demonstrates incremental change, preservation of interfaces and data contracts, explicit failure handling, selective version control, and regression testing. The independent tracker and UI loops illustrate a multithreading and scheduling concern: shared runtime state must be associated with a specific producer frame. The frame gate and fail-safe latch provide explicit state management, while mocked tests make safety behaviour reproducible without external input side effects.

## 11. Next Phase

**Phase 2 — Gesture Stability and Intent Recognition** will focus on unintended commands, gesture transitions, cursor drift, temporal stability, and action debouncing. Phase 2 should begin only after the documented Phase 1 commit and working-tree boundaries have been reviewed.

## 12. Defense Preparation

1. **Why is the runtime classifier described as hybrid?**
   MediaPipe tracking and gesture classification, geometric rules, rule-based decisions, and a late SVM fallback all appear in the runtime path. The SVM is not the primary live classifier.

2. **Why was frame identity necessary?**
   The UI can poll faster than the tracker produces camera results. `frame_id` distinguishes a new tracker result from a repeated cached result and prevents duplicate action dispatch.

3. **How does the emergency fail-safe protect the user?**
   A `FailSafeException` disables and latches the executor, resets active modes, attempts input release, updates the UI state, and requires explicit reactivation.

4. **How was safety tested without risking the operating system?**
   The regression tests replaced pyautogui with fakes and used mocked dispatch methods. They verified latching, drag interruption, cleanup, reactivation, frame gating, restart handling, stale frames, and hand loss without real input automation.

5. **What remains outside the evidence of Phase 1?**
   The tests establish targeted runtime safety behaviour, not ML accuracy, usability, cross-platform compatibility, or formal FPS and latency performance. Those require separate controlled experiments.
