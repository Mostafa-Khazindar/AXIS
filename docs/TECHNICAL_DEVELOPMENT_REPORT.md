> **[CURRENT SCOPE & STATUS NOTICE — READ FIRST](../PRESENTATION_AND_DOCS_BRIEF.md):**
> This technical report was written as a historical audit of the `web/` integration branch. **The `web/` browser plan has since been disregarded — AXIS Desktop (Python) is the sole final deliverable.** See [../PRESENTATION_AND_DOCS_BRIEF.md](../PRESENTATION_AND_DOCS_BRIEF.md) and [EVALUATION_PLAN.md](EVALUATION_PLAN.md) for the current Desktop architecture, fixes, **59/59** test status, and verified benchmarks.

# AXIS Technical Development Report

**Project:** AXIS — Touchless Human-Computer Interaction  
**Scope:** Desktop implementation through the current browser deployment  
**Repository:** private unified AXIS repository  
**Audit branch:** `integration/axis-web`  
**Audit HEAD:** `8032708` (`fix(web): include UI runtime in public artifact`)  
**Status:** documentation update only; runtime, models, research data, and deployment settings were not modified.

## Evidence and status conventions

This report is based on the current source tree, Git history, existing reports, test pages, W1 parity artifacts, and the deployment workflow. It uses these labels:

- **Implemented and verified:** supported by source plus a recorded automated or browser result.
- **Implemented, manual verification pending:** present in source, but not proven by a controlled physical-camera or participant study.
- **Planned:** described in the project requirements or deferred implementation, not represented as a completed result.
- **Target:** an academic acceptance objective, not an achieved measurement.

No accuracy, FPS, latency, SUS, participant result, or research statistic is inferred from code or from a passing unit test.

## 1. Objectives and system scope

AXIS is a touchless HCI system that uses a standard webcam to detect one hand, classify gestures, and translate them into computer or browser-local actions. The academic objectives are to investigate gesture-based pointing and interaction while reducing unintended actions through temporal confirmation, filtering, frame freshness, explicit activation, and fail-safe cleanup.

The project now contains two related products:

1. **AXIS Desktop:** Python/OpenCV/MediaPipe application with operating-system input actions, configurable mappings, logging, and HCI evaluation modules.
2. **AXIS Web:** a browser companion that keeps webcam processing local, uses browser-compatible MediaPipe and ONNX Runtime Web assets, and limits actions to an in-page virtual interaction workspace.

The Web version is not a replacement for the Desktop runtime. It is a platform adaptation with a shared behavioral reference and a separate public-artifact boundary.

## 2. Current repository and branch state

The unified repository is on `integration/axis-web` at `8032708`. The working tree contains intentionally uncommitted Web navigation changes and the colleague comparison report:

- [web/public/app.js](../web/public/app.js)
- [web/public/index.html](../web/public/index.html)
- [web/public/styles.css](../web/public/styles.css)
- [web/ci/run-browser-regression.mjs](../web/ci/run-browser-regression.mjs)
- [AXIS_COLLEAGUE_INTEGRATION_REVIEW.md](./AXIS_COLLEAGUE_INTEGRATION_REVIEW.md)

The Desktop paths and runtime files were not modified by this documentation task. A local checkpoint tag, `checkpoint/pre-navigation-colleague-review`, identifies the state before the latest navigation edits. No commit, push, merge, or redeployment was performed for those edits.

### Repository integration

The Desktop repository history remains the ancestry of the unified repository. AXIS Web was imported under `web/` with subtree history preserved, as shown by the merge commit `7863863` (`Add 'web/' from commit ...`) and the Web development commits reachable below it. This kept existing Desktop paths unchanged and allowed Web-specific work to continue without rewriting the Desktop history.

The working branches represent different responsibilities:

- `dev/data-ml`: Desktop/data development line, with the selected Mostafa files imported in `b1b3440`.
- `integration/axis-web`: unified integration line containing Desktop history plus the Web subtree.
- `main`: protected/default integration line used to register the deployment workflow; it is not the same as the current development worktree.
- `axis-preview` `gh-pages`: separate public deployment repository containing only generated browser artifact files, not the private source history.

## 3. Desktop architecture

The Desktop runtime is organized as a producer/consumer pipeline:

1. [axis/tracker.py](../axis/tracker.py) owns camera capture, MediaPipe initialization, background processing, frame identity, hand landmarks, and tracker lifecycle.
2. [axis/gestures.py](../axis/gestures.py) maintains gesture state, smoothing, hold confirmation, and gesture results.
3. [axis/classifier.py](../axis/classifier.py) provides the 28-feature extractor, geometric fallback rules, and the trained ML classifier wrapper.
4. [axis/interface.py](../axis/interface.py) polls tracker results, applies live transition and intent logic, dispatches mapped actions, updates the Tk interface, and manages settings.
5. [axis/actions.py](../axis/actions.py) executes cursor, click, scroll, zoom, drag, and other Desktop actions with cooldowns, filtering, state cleanup, and fail-safe handling.
6. [axis/kalman.py](../axis/kalman.py) provides the optional Kalman filtering path. The active configured cursor mode is Adaptive EMA.
7. [evaluation/experiment_logger.py](../evaluation/experiment_logger.py), [evaluation/sus_questionnaire.py](../evaluation/sus_questionnaire.py), and [evaluation/analyze_study.py](../evaluation/analyze_study.py) provide evaluation and analysis support. Full Web persistence is intentionally deferred.

The main Desktop configuration is [axis_config.json](../axis_config.json). It records 640×480 camera defaults, one hand, detection confidence `0.7`, tracking confidence `0.5`, model confidence threshold `0.72`, smoothing `0.35`, Adaptive EMA, four hold frames, mirrored display, disabled action execution by default, and the default gesture mappings.

## 4. Desktop development and safety improvements

The development history documents a sequence of narrowly scoped runtime corrections:

| Commit | Decision | Validation and limitation |
|---|---|---|
| `56a4895` | Gate action dispatch by tracker identity and `frame_id`; latch emergency fail-safe; release active input state; require explicit reactivation. | Four mocked safety tests passed. Mocks do not prove every OS input-driver behavior. |
| `46e588d` | Document Phase 1 runtime safety and frame gating. | Traceability report preserved in [PHASE1_RUNTIME_SAFETY_REPORT.md](./development_reports/PHASE1_RUNTIME_SAFETY_REPORT.md). |
| `82218ce` | Organize development reports under `docs/development_reports/`. | Documentation-only organization. |
| `9bc0b6d` | Add click rearming so one confirmed gesture does not repeatedly click. | Covered by `test_click_rearming.py`. |
| `2e62426` | Add transition movement gating, diagnostics, and Adaptive EMA integration while retaining Kalman+EMA as an alternative. | Covered by filtering and transition tests; practical precision still needed. |
| `c1aca0c` | Reject unstable raw/confirmed actions and invalid confidence values. | Covered by filter-integration tests. |
| `9f9ce7c` | Add early intent recognition, closing hysteresis, and decision diagnostics. | Thresholds are experimental and not formally calibrated. |
| `b1b3440` | Import the selected Mostafa documentation/data files into the Desktop development line. | Model and approved sample dataset hashes were preserved. |

The runtime safety model addresses the Midas Touch problem by treating actions as stateful transitions rather than unconditional responses to every polling cycle. Hand loss resets active state; stale frames are rejected; dragging and modifier-key modes are cleaned up; fail-safe shutdown latches action execution off.

### Gesture stability and intent recognition

The Desktop gesture recognizer requires a gesture to persist for the configured hold period, normally four frames. Phase 2 adds geometric closing intent: movement is suppressed when the index curl is at least `0.65` radians and at least one other non-thumb finger also reaches that entry threshold. Release uses `0.40` radians, at most one finger above release, and two relaxed frames. These values are explicitly experimental, not accuracy claims.

Cursor behavior includes active-region mapping, smoothing, click cooldown, transition gating, and fresh movement requirements for rearming. The current Desktop implementation supports scroll, zoom, and drag, but practical OS-level behavior remains separate from browser-local Web behavior.

## 5. Machine-learning model and feature contract

The trusted model is the existing `sklearn.svm.SVC` with an RBF kernel, eight classes, probability estimates enabled, and 151 support vectors. The original pickle SHA-256 is:

```text
9d18b797b6035ad2f584a531c61e90ffb03975bc04b0d693a04f1308acaee480
```

The Web conversion did not retrain or replace this model. The conversion artifacts and parity code are under [web/w1/](../web/w1/), including [convert_and_parity.py](../web/w1/convert_and_parity.py) and [test_parity.py](../web/w1/test_parity.py).

### Landmark and feature representation

MediaPipe supplies 21 three-dimensional landmarks. The 28-feature vector is defined by [axis/classifier.py](../axis/classifier.py) and mirrored by [web/src/feature-contract.js](../web/src/feature-contract.js):

1. Five tip-to-wrist distances normalized by wrist-to-middle-MCP hand size.
2. Five tip-to-MCP distances normalized by the same hand size.
3. Ten pairwise angles between the five tip vectors relative to the wrist.
4. Bounding-box width/height ratio.
5. Middle-MCP orientation relative to the upward axis.
6. Thumb-tip-to-thumb-CMC versus index-tip-to-index-MCP angle.
7. Five MCP-to-PIP and PIP-to-tip curl angles.

The implementation rejects non-21-landmark inputs and rejects non-finite feature output. Zero or near-zero hand size is protected with a small lower bound. Class ordering in the browser is:

```text
fist, none, ok_sign, open_palm, peace, pinch, point, thumbs_up
```

This is the 28-feature contract used by the current implementation. Earlier academic material referring to 42 features is not the active runtime contract; the discrepancy remains a documentation issue and neither source is modified by this report.

## 6. W1 ONNX conversion and parity

The SVC was exported to ONNX with ZipMap disabled so the browser receives a numeric probability tensor. The ONNX model input is `features`, shape `[None, 28]`, type `tensor(float)`. Outputs are a string label tensor and an `[None, 8]` probability tensor.

The recorded result in [web/w1/parity_results.json](../web/w1/parity_results.json) is:

| Criterion | Recorded result |
|---|---:|
| Fixtures | 18 |
| Class agreement | 1.0 |
| Threshold-decision agreement | 1.0 |
| Maximum absolute probability difference | `1.9927406058606323e-7` |
| Probability tolerance | Pass (`≤ 0.0001`) |
| Original model unchanged | `true` |
| ZipMap disabled | `true` |

The browser self-check in [web/public/app.js](../web/public/app.js) repeats the feature, probability, class, and `0.72` threshold checks against the browser assets. This is conversion parity, not gesture recognition accuracy.

## 7. Browser architecture and behavior

AXIS Web is a static, client-side application. It has no backend, upload endpoint, analytics service, database, or participant-record persistence in the current prototype. Webcam frames remain in the browser.

The runtime is split into:

- [web/public/app.js](../web/public/app.js): camera lifecycle, MediaPipe recognition, ONNX inference, UI metrics, hybrid dispatch, and safe shutdown.
- [web/src/feature-contract.js](../web/src/feature-contract.js): browser port of the 28-feature extractor.
- [web/src/interaction-controller.js](../web/src/interaction-controller.js): hybrid recognition, temporal hold confirmation, cursor filtering, action gating, and browser-local action callbacks.
- [web/public/consent-state.js](../web/public/consent-state.js): separate camera acknowledgement, research consent, and submission consent states.
- [web/public/ui.js](../web/public/ui.js): Arabic/English translations, RTL/LTR, icons, filters, and presentation-level UI behavior.
- [web/public/index.html](../web/public/index.html) and [web/public/styles.css](../web/public/styles.css): AXIS landing page, Participant Portal, Researcher dashboard, practice workspace, and responsive styling.

The browser action mapping is intentionally in-page:

| Gesture | Browser action |
|---|---|
| Open palm | Virtual cursor movement |
| Fist | In-page click/drag behavior |
| Point | In-page context action notification |
| Peace / two fingers | Bounded scroll area, currently experimental |
| Pinch | Workspace zoom |
| Thumbs up | Switch in-page panel |
| OK sign | Browser-local confirmation |

Operating-system control, browser security bypasses, and external window switching are not reproduced by Web.

### Hybrid recognition order

The browser preserves the intended hybrid structure:

1. Geometry handles `pinch` and `ok_sign` when geometry is decisive.
2. MediaPipe categories are mapped when their score reaches the configured category threshold.
3. The SVM result is used as a fallback when no earlier decision is available and SVM confidence is at least `0.72`.
4. Temporal smoothing and four-frame hold confirmation produce the final hybrid gesture.
5. The action controller rejects stale frame IDs, disabled actions, missing hands, and unsafe transitions.

The UI displays raw SVM diagnostics and the final hybrid decision separately. On hand loss it clears gesture, confidence, active action, cursor state, drag state, and camera-derived metrics.

## 8. Participant navigation fix

The latest local change adds the flow controls in [web/public/index.html](../web/public/index.html#L69), labels and RTL-aware state management in [web/public/app.js](../web/public/app.js#L25), and compact styling in [web/public/styles.css](../web/public/styles.css#L133).

The implementation was selected because it reuses the existing section state, consent state, camera lifecycle, and safety reset paths rather than adding a second navigation engine. The consent gate prevents moving past Introduction until local camera processing is acknowledged. Back navigation remains available so a participant can review earlier instructions. `returnHome()` continues to reset consent explicitly.

The browser regression runner now contains an explicit forward/back and RTL/LTR navigation test in [web/ci/run-browser-regression.mjs](../web/ci/run-browser-regression.mjs#L44). These latest changes are local and uncommitted; they are not part of the public deployment.

## 9. Desktop-to-Web repository integration

The Web subtree was integrated under `web/` without changing existing Desktop paths. The subtree import preserved Web history below `7863863`, while the unified repository retains the Desktop history and branch ancestry.

The integration deliberately keeps duplicate runtime assets at this stage because the Desktop and Web packaging boundaries differ. The public artifact is produced from an explicit allowlist by [web/ci/build-public-preview.mjs](../web/ci/build-public-preview.mjs), rather than by publishing the repository tree.

The colleague archive was extracted to a separate temporary directory and compared read-only. The detailed table is [AXIS_COLLEAGUE_INTEGRATION_REVIEW.md](./AXIS_COLLEAGUE_INTEGRATION_REVIEW.md). No colleague runtime, model, dataset, or test file has been integrated. The archive model and both approved sample CSV hashes matched the current repository. The main behavioral differences were Desktop-specific changes to `actions.py`, `tracker.py`, `kalman.py`, configuration confidence, and additional scroll/zoom/drag tests. These require selective function-level review and benchmark evidence before approval.

## 10. GitHub branching and CI/CD

The private AXIS repository is the source of truth. The deployment workflow is [publish-axis-preview.yml](../.github/workflows/publish-axis-preview.yml):

1. Manual `workflow_dispatch` selects an approved source ref, defaulting to `integration/axis-web`.
2. Ubuntu `24.04` and Node.js 20 are used for reproducibility.
3. CI installs the pinned Playwright `1.55.0` dependency and Chromium.
4. W3 and Participant Flow browser regression tests run before artifact creation.
5. The sanitizer builds an artifact from `web/public` using an allowlist.
6. The artifact is uploaded for review.
7. The publish job pushes only the generated site to the `gh-pages` branch of the separate public `axis-preview` repository using a repository-scoped secret.

The artifact includes the browser HTML/CSS/JavaScript, ONNX model, MediaPipe model/WASM assets and notices, ONNX Runtime Web assets, and deterministic W1 fixtures. It excludes Desktop code, Python models, academic documents, datasets, logs, participant records, internal test pages, credentials, Git history, and development tooling. The public preview is labeled `Public Preview V0.1`; research collection, SUS persistence, centralized submission, and authenticated researcher access remain under development.

The deployment design keeps the source private while allowing a stable public HTTPS URL. Manual dispatch is the current control point. Required-reviewer environment protection was not relied on because GitHub Free private-repository limitations made that mechanism unavailable for this setup.

## 11. Problems, root causes, and solutions

### Duplicate action dispatch

**Root cause:** the UI could poll the same cached tracker result more than once.  
**Solution:** associate action dispatch with tracker identity and `frame_id`; hand loss still triggers cleanup independently.  
**Validation:** frame-gating and hand-loss tests.

### Repeated clicks and accidental transitions

**Root cause:** a held or transitioning gesture could remain eligible for repeated action dispatch.  
**Solution:** click rearming, cooldown, hold confirmation, transition gating, and early closing-intent suppression.  
**Validation:** click-rearming, transition, filter-integration, and early-intent tests; practical precision remains pending.

### Emergency-stop continuation

**Root cause:** broad exception handling could leave the executor apparently active after a `pyautogui.FailSafeException`, including continuation into drag movement.  
**Solution:** latch the executor disabled, release active input state, reset modes, update UI state, and require explicit rearm.  
**Validation:** mocked action-safety tests and prior manual fail-safe check.

### Model/browser compatibility

**Root cause:** Python pickle/SVC runtime is not directly browser-compatible.  
**Solution:** convert the unchanged SVC to ONNX, disable ZipMap, preserve input shape/class order, and validate in ONNX Runtime Web WASM.  
**Validation:** 18/18 fixture parity and browser inference success. This does not establish live-camera accuracy.

### Public artifact leakage risk

**Root cause:** publishing the private repository tree would expose Desktop code, internal tests, research material, and history.  
**Solution:** separate public repository plus generated allowlisted artifact.  
**Validation:** build script scans for unexpected output files and deployment documentation defines exclusions.

### Participant navigation state

**Root cause:** existing section navigation had no consistent flow controls and could bypass the intended guided sequence.  
**Solution:** shared Next/Back controller with consent gating, progress state, and language-direction updates.  
**Validation:** browser-tested forward/back flow and RTL/LTR switching; local changes remain uncommitted and undeployed.

## 12. Testing and verification record

| Area | Result | Evidence and interpretation |
|---|---|---|
| Desktop automated suite | 43/43 passed, as recorded by the project owner | Regression result; not an ML accuracy or performance result. |
| W1 Python/ONNX parity | 18/18; class and threshold agreement 100%; max probability difference `1.9927406058606323e-7` | [parity_results.json](../web/w1/parity_results.json). Conversion parity only. |
| W3 browser controller | 8 assertions passed | [w3-tests.html](../web/public/w3-tests.html). Covers mapping, invalid geometry, fresh/stale frames, hand loss, emergency stop, and bounded scroll. |
| Participant flow safety | 10 assertions passed | [participant-flow-tests.html](../web/public/participant-flow-tests.html). Covers acknowledgement, action activation, hand loss, emergency stop, and Home reset. |
| Latest navigation | Browser verification passed for forward/back, progress, consent persistence, RTL/LTR | Local uncommitted change; not publicly deployed. |
| Browser console/network | No page errors or failed requests during local page checks | Does not replace physical-camera testing. |
| Physical camera | Previously confirmed for camera tracking, Move, Click, Drag, Zoom, and Emergency Stop | Scroll remained unverified; this is not a formal performance benchmark. |
| Formal accuracy/FPS/latency/SUS | Not established by this report | Academic targets remain targets. |

The project targets are accuracy ≥90%, processed FPS ≥20, end-to-end latency ≤100 ms, and SUS ≥70. These values must be measured through an approved participant protocol; they are not achieved results in this report.

## 13. Implemented, pending, and planned features

### Implemented and verified

- Desktop frame gating, safety latch, action cleanup, click rearming, transition gating, and early-intent logic at the tested unit level.
- Exact 28-feature browser contract and unchanged SVC-to-ONNX parity.
- Local browser MediaPipe/ONNX pipeline and public-artifact sanitizer.
- Browser-local virtual cursor, action controller, emergency stop, hand-loss reset, and W3 controller test page.
- Participant consent state separation and latest local guided navigation fix.
- Private-source/public-artifact repository separation and manual CI deployment workflow.

### Implemented but manual verification pending

- Full physical-camera Web behavior across lighting, both hand orientations, browser/device combinations, and long sessions.
- Scroll behavior in the Web playground; it remains experimental until validated.
- Browser performance under real camera load across participant hardware.
- Researcher diagnostic workspace under real camera use.

### Planned or deferred

- Full W4 HCI task orchestration, validated task timing, error taxonomy, cursor trajectory capture, and trial persistence.
- SUS questionnaire scoring and consented result export/submission.
- Validated Mouse-versus-Gesture comparison.
- Researcher authorization/authentication and centralized secure data storage.
- Formal ML accuracy, FPS, latency, usability, and cross-browser studies.
- Selective review of colleague palm-anchor, low-light preprocessing, and scroll/drag changes.

## 14. Known limitations and research integrity boundaries

1. Desktop OS actions cannot be reproduced faithfully in a browser; Web actions are constrained to the page.
2. A passing ONNX parity suite does not prove live hand-recognition accuracy.
3. Browser tests use deterministic fixtures or simulated controller inputs and do not prove camera ergonomics or participant usability.
4. Early-intent thresholds are experimental and require calibration under the approved protocol.
5. Scroll remains unverified and must stay experimental or be disabled for a formal public study.
6. The public preview does not collect participant records or academic results.
7. The Researcher/Participant UI separation is not authorization.
8. Public deployment must continue to use the sanitized allowlist; internal tests and research documents must not be copied into the public repository.

## 15. Recommended next phases

1. Review and approve the local navigation diff and this report without deploying it yet.
2. Run the CI browser regression runner in an environment with Node.js/Playwright and verify the new navigation test in CI.
3. Perform a controlled physical-camera Web test for scroll, hand loss, consent transitions, latency, and processed FPS.
4. Approve or reject individual colleague improvements only after targeted tests and model/feature compatibility checks.
5. Define the W4 evaluation protocol and privacy/storage design before implementing persistence, SUS scoring, or participant submission.
6. Publish only an approved sanitized artifact through the existing manual workflow.

## 16. Phase 5 selective colleague integration

The archive review in [AXIS_COLLEAGUE_INTEGRATION_REVIEW.md](./AXIS_COLLEAGUE_INTEGRATION_REVIEW.md) was followed by a function-level decision rather than a whole-file replacement.

### Accepted locally

The Desktop zoom action now releases `Ctrl` in a `finally` block when `pyautogui.scroll` raises a general exception. This is a narrowly scoped safety correction: it does not change the gesture mapping, model, feature contract, thresholds, scroll direction, or zoom magnitude. A focused regression test was added in [tests/test_zoom_modifier_cleanup.py](../tests/test_zoom_modifier_cleanup.py).

### Rejected or deferred

- Palm-anchor cursor mapping was deferred because it changes cursor semantics from index-tip control to middle-MCP control and requires controlled stability benchmarks.
- Scroll deadzone and Windows wheel-unit changes were deferred because platform-specific wheel behavior and physical-camera validation are still incomplete.
- CLAHE low-light preprocessing was deferred because it changes the input pipeline and adds CPU cost without measured accuracy/FPS evidence.
- The colleague `release_drag()` API and broad drag refactor were not imported because current `_exit_modes()`, hand-loss cleanup, and fail-safe cleanup already release active drag state.
- The full colleague `test_scroll_zoom_drag.py` was not copied because it depends on private fields and assumptions not matching the current implementation. Only the compatible zoom cleanup regression was adapted.

The environment issue was resolved without changing dependencies or the existing virtual environment. `axis-venv` runs with Python 3.12.10, its pinned runtime packages satisfy `pip check`, and the complete Desktop suite passed with 44/44 tests in 0.075 seconds, including `tests/test_zoom_modifier_cleanup.py`. The earlier failure was caused by invoking the system Python without the project dependencies; it was not a runtime or version incompatibility. The 44/44 result is an automated result and does not replace physical-camera verification.

The Web navigation commit and accepted Desktop safety change are local until their respective commits are reviewed. Neither is part of the already published Public Preview artifact. No colleague model, dataset, academic document, configuration threshold, or full source file was integrated.

## Arabic executive summary

### الملخص التنفيذي

بدأ AXIS كتطبيق Desktop بلغة Python يعتمد على webcam وMediaPipe و21 landmark، ثم يستخرج 28 feature هندسية ويستخدم SVC مدرّباً للتصنيف. تم تحسين الأمان تدريجياً عبر `frame gating`، و`click rearming`، و`transition gating`، و`early intent recognition`، و`emergency fail-safe` مع تنظيف حالات drag وscroll وzoom عند فقد اليد أو حدوث خطأ.

تم تحويل النموذج نفسه إلى ONNX من دون retraining. أظهرت نتائج W1 تطابقاً كاملاً في 18 fixture: تطابق class وقرارات threshold بنسبة 100%، وأقصى فرق احتمالات `1.9927406058606323e-7`. هذه النتيجة تثبت model conversion parity فقط ولا تثبت gesture accuracy في الاستخدام الواقعي.

أصبح AXIS Web تطبيقاً static يعمل داخل المتصفح، ويعالج webcam محلياً باستخدام MediaPipe browser runtime وONNX Runtime Web. تم الحفاظ على 28-feature contract وclass ordering وthreshold `0.72`، مع hybrid recognition يجمع geometry وMediaPipe categories وSVM fallback وtemporal hold confirmation. أما actions في Web فهي browser-local داخل الصفحة ولا تتحكم بنظام التشغيل.

تم دمج Web تحت `web/` مع الحفاظ على تاريخ Desktop. مصدر GitHub يبقى private، بينما يتم إنشاء artifact sanitized عبر allowlist ونشره فقط في repository عام منفصل. لا يحتوي public artifact على Desktop source أو academic documents أو datasets أو participant records أو Git history.

آخر تغيير محلي يضيف `Next/Back` وprogress indicator لمسار Participant: `Introduction → Guide → Practice → Test → Survey`، مع consent gate ودعم Arabic RTL وEnglish LTR. تم اختباره محلياً في المتصفح، لكنه غير committed وغير منشور. كما تمت مراجعة مساهمة الزميل دون دمجها؛ أي تحسينات في cursor أو low-light أو scroll تحتاج اختبارات انتقائية وموافقة قبل اعتمادها.

المراحل التالية هي التحقق الفيزيائي بالكاميرا، اعتماد سلوك scroll، تشغيل CI الكامل، مراجعة التغييرات المحلية، ثم تصميم W4 لتقييم HCI وSUS وتخزين النتائج وفق consent وresearch-integrity requirements. الأهداف الأكاديمية مثل accuracy ≥90% وFPS ≥20 وlatency ≤100 ms وSUS ≥70 تبقى أهدافاً تحتاج قياساً منظماً، وليست نتائج محققة في هذا التقرير.

