# AXIS — Complete Project Context for AI Assistants, Documentation & Presentations

> **Instructions for any AI reading this repository (ChatGPT / Claude / Gemini):**
> This file is the **complete, authoritative source of truth** for the **AXIS Graduation Project 2 (GP2)** repository.
> 1. **Final Product Scope:** AXIS is strictly a **Windows Desktop Python application** (`main.py`, `axis/`, `evaluation/`, `training/`, `tests/`). There is **no web application** in the final project — do **not** mention or include any browser/web-app UI in the presentation or final report.
> 2. **Facts vs Pending Human Data:** Use only the exact verified architecture, fixes, and test/benchmark metrics listed in Sections 4–7. **Never fabricate participant study scores** (`SUS`, `NASA-TLX`, `Task Completion Time`, or live human Accuracy) and **never claim `100%` synthetic accuracy as real-world accuracy** — keep unmeasured human-study cells marked **`TBD`**.

---

## 1. Project Identity & Motivation

- **Title:** AXIS — Adaptive Vision-Based Touchless Human-Computer Interaction Interface
- **Academic Level:** Computer Science / Software Engineering Graduation Project 2 (GP2)
- **Core Problem Solved:** Conventional touchless hand-gesture prototypes suffer from four usability barriers that make real OS control impractical:
  1. **Midas Touch Problem:** Transitions between poses fire accidental clicks or shortcuts.
  2. **Fingertip Drift During Clicking:** Aiming with the index fingertip (`landmark[8]`) causes the cursor to pull downward/sideways the moment the user curls fingers into a fist to click.
  3. **Cursor Jitter vs. Lag Trade-off:** Raw smoothing either jitters on tiny targets or lags on fast screen-wide movements.
  4. **Real-World Fragility:** Low-light rooms, 4:3 webcam aspect-ratio distortion, Windows scroll/zoom scaling differences, stuck drag states, and tilted open-palm false `Thumb_Up` detections (`Alt+Tab`).

---

## 2. Repository Structure (Clean Desktop Deliverable)

| Path | Responsibility |
|---|---|
| `main.py` | Unified CLI entry point (`python main.py`, `--study`, `--eval`, `--analyze`) |
| `axis_config.json` | Runtime defaults (640×480 camera, 0.50 confidence, 0.72 ML threshold, `adaptive_ema`, `hold_frames=4`) |
| `RUN_AXIS.bat` / `RUN_AXIS_LOCAL.bat` | One-click Windows launchers for the Desktop GUI |
| `RUN_TESTER_STUDY.bat` | One-click launcher for the HCI Participant Experiment & SUS/NASA-TLX Suite |
| `RUN_EVALUATION.bat` | One-click launcher for the ML Confusion Matrix & Classification Evaluator |
| `axis/tracker.py` | Background threaded webcam pipeline, proportional scaling (`_prepare_inference_frame`), adaptive gamma + LAB CLAHE low-light normalization, monotonic MediaPipe timestamps, bundled offline `assets/gesture_recognizer.task` |
| `axis/gestures.py` | 4-tier hybrid gesture recognizer (`GestureRecognizer`), modal temporal smoothing, hold-to-confirm state machine, `_is_valid_thumbs_up()` geometric veto, `Thumb_Down` unmapping |
| `axis/classifier.py` | `FeatureExtractor` (28 scale-invariant geometric features from 21 landmarks), `FallbackRuleClassifier` (with curled-index `pinch` vs `fist` disambiguation), and `GestureClassifierML` (scikit-learn SVM/RF) |
| `axis/kalman.py` | 4-state `[x, y, dx, dy]` Kalman filter for smooth cursor trajectory prediction |
| `axis/actions.py` | OS mouse/keyboard executor via PyAutoGUI: palm-knuckle cursor anchor (`landmark[9]`), `kalman_ema` / `adaptive_ema` smoothing, corner fail-safe, Windows `±120` wheel notches, pinch vertical/spread zoom with `finally: pyautogui.keyUp("ctrl")`, auto-drag + anti-double-click nudge, `release_drag()` |
| `axis/interface.py` | Tkinter GUI, explicit `ACTIONS` opt-in safety toggle, click-arming state machine, early closing-intent protection (`0.65` rad curl entry / `0.55` rad natural open-palm release), hold-fist-move auto-drag, safe cleanup on stop/quit |
| `axis/logger.py` | Real-time CSV/JSON session telemetry logger (FPS, latency, confidence, gesture transitions) |
| `axis/diagnostics.py` | Optional structured event hooks (`emit_diagnostic`) for safety and transition debugging |
| `evaluation/experiment_logger.py` | `TesterExperimentWindow` + `ExperimentLogger` for counterbalanced within-subject studies (Gesture vs Mouse kinematics, TCT, Path Efficiency, Jitter, Error Counts) |
| `evaluation/sus_questionnaire.py` | Combined Post-Test Survey UI: System Usability Scale (10 items, `0–100`) + Raw NASA-TLX workload (6 sliders, `0–100`) saving `sus_results.csv`, `nasa_tlx_results.csv`, and JSON |
| `evaluation/compare_stages.py` | Side-by-side benchmark comparing Stage 1 (Geometric Rules Baseline) vs Stage 2 (Trained ML Classifier) on any labeled landmark CSV |
| `evaluation/analyze_study.py` | Paired statistical comparison & chart generator for participant study CSVs |
| `training/*.py` | Landmark collection (`collect_landmarks.py`), extraction (`extract_landmarks.py`), synthetic dev data generation (`generate_sample_data.py`), classifier training (`train_classifier.py`), evaluation (`evaluate.py`) |
| `assets/gesture_recognizer.task` | Bundled offline Google MediaPipe neural hand-landmark & gesture model |
| `models/gesture_model.pkl` | Trained scikit-learn SVM model (28 geometric features) |
| `data/landmarks_sample.csv` | Synthetic biomechanical landmark development sample (1,500 rows) used so offline benchmarks run out of the box (never used at runtime) |
| `tests/*.py` | 9 automated unit & regression test suites (**59 / 59 tests passing**) |

---

## 3. End-to-End Runtime Architecture

### Stage A — Camera Capture, Pre-Processing & Offline Model (`axis/tracker.py`)
1. Threaded camera grabber reads frames (`640×480` default) and optionally mirrors selfie display (`mirror_display = True`).
2. **Aspect-Ratio-Preserving Downscale (`_prepare_inference_frame`):** Scales proportionally only when a frame exceeds `640×480`, preventing 4:3 webcams from being squashed to 16:9 `640×360` (which previously degraded `peace` / finger detection).
3. **Adaptive Low-Light Normalization (`_normalize_low_light`):**
   - Computes frame mean/std luminance (`Y` channel).
   - If dim (`mean_luma < 75.0` and non-blank `std_luma >= 2.0`), applies an **adaptive gamma LUT** to lift shadow detail, followed by **LAB-space CLAHE** contrast enhancement only when still under-lit (`mean_luma < 110`).
4. **MediaPipe GestureRecognizer (`VIDEO` mode):** Loaded strictly from local bundled `assets/gesture_recognizer.task` with strictly monotonic integer timestamps (`_ts_ms`) and tuned confidence (`0.50` detection / `0.50` tracking) for dim-room recall.

### Stage B — 28 Engineered Features & 4-Tier Hybrid Recognition (`axis/classifier.py`, `axis/gestures.py`)
Every detected 21-landmark hand is converted into **28 scale- and translation-invariant geometric features** normalized by palm size (`dist(WRIST[0], MIDDLE_MCP[9])`):
- **5** normalized fingertip-to-wrist distances
- **5** finger extension ratios (tip-to-MCP / palm size)
- **10** pairwise inter-finger angles around the wrist
- **1** hand bounding-box aspect ratio (`width / height`)
- **1** palm orientation angle vs vertical
- **1** thumb–index web angle
- **5** MCP–PIP–TIP joint curl angles

**4-Tier Classification Priority Order:**
1. **Strict Geometric Rules (`pinch` / `ok_sign`):** MediaPipe's neural categories omit `pinch` and `ok_sign`, so `FallbackRuleClassifier` detects them first—checking curled-index pinch (`idx_ext > 0.48`, `pinch_dist < 0.20`) before the `fist` rule so pinches never fire accidental left clicks.
2. **MediaPipe Neural Categories (`_MP_CATEGORY_MAP`):** High-accuracy detection for `Open_Palm`, `Closed_Fist`, `Pointing_Up`, `Victory`, and `Thumb_Up` (`conf >= 0.60`), **with two critical safety guards**:
   - **`Thumb_Up` Geometric Veto (`_is_valid_thumbs_up`, `conf >= 0.70`):** Rejects `Thumb_Up` unless all 4 non-thumb fingers are actually curled toward the wrist and the thumb points upward—preventing tilted 5-finger open palms from triggering accidental `Alt+Tab`.
   - **`Thumb_Down` Unmapped (`None`):** Prevents lowering the hand from firing an unintended left click.
3. **Rule-Based Heuristic Fallback (`FallbackRuleClassifier`):** Rescues standard poses when MediaPipe returns `None`.
4. **Trained SVM Classifier (`GestureClassifierML`, threshold `0.72`):** Classifies ambiguous 28-feature poses.

**Temporal Filtering & Hold-to-Confirm (`_hold_check`):**
- Majority vote across `smoothing_frames = 5` frames, followed by `hold_frames = 4` consecutive frames before changing confirmed state.
- `HandTracker` keeps calling `_recognizer.classify()` even on brief 1-frame landmark dropouts so transient blinks never cancel click arming, active drag, or scroll mode.

### Stage C — Control Pipeline & Safety Guards (`axis/interface.py`, `axis/actions.py`, `axis/kalman.py`)
1. **Palm-Knuckle Pinpoint Tracking (`_IDX_PALM = 9`, `MIDDLE_MCP`):** Replaces fingertip tracking so cursor aim remains rock-steady while flexing fingers into a click or drag.
2. **Central Active Region & Filtering:** Maps the central `60%` of the webcam frame (`0.20..0.80`) to full screen; applies `adaptive_ema` (`speed_factor ** 1.35`, smooth slow-motion floor `0.18` for fine button targeting) and `0.003` dead-zone suppression (with `KalmanFilter2D` available as well).
3. **Closing-Intent & Transition Gating (`_update_closing_intent`):**
   - Computes translation-invariant finger curl angles (`[index, middle, ring, pinky]`).
   - If `>= 2` fingers curl past `0.65` rad while `open_palm` is ending, cursor movement freezes immediately so pre-click finger motion doesn't drag the pointer off target.
   - Releases smoothly after 2 consecutive relaxed open-palm frames below **`0.55` rad** (calibrated to tolerate natural relaxed open-palm curl of `~0.43–0.51` rad so movement and click re-arming never get stuck).
4. **Click Arming & Auto-Drag State Machine:**
   - Discrete actions (`left_click`, `right_click`, `switch_window`) require an armed state (`_click_armed = True` from stable `open_palm`), positive confidence, and raw/confirmed agreement—preventing post-drag or transition frames from double-firing.
   - Holding a stationary `fist` fires one left click; moving the palm `>= 0.035` normalized units while holding `fist` nudges `6 px` outside the Windows double-click box (`< 0.60s` guard) and promotes to `drag` (`mouseDown`); opening the hand immediately calls `release_drag()` (`mouseUp`).
5. **Lifecycle & Fail-Safe Teardown:** PyAutoGUI corner fail-safe latch, explicit `ACTIONS` opt-in toggle, guaranteed `release_drag()` on disabling `ACTIONS`, stopping tracking (`_stop_tracking()`), window close (`_quit()`), and sustained hand loss (`gesture == "none"`).

---

## 4. Supported Gesture-to-Action Mappings (Default)

| Gesture | Mapped Action | Detailed Behavior |
|---|---|---|
| `open_palm` | `move_mouse` | Smooth palm-knuckle cursor control; arms single-click actions |
| `fist` | `left_click` → `drag` | Stationary = single left click; hold & move palm `>= 0.035` = left-button drag; open palm drops immediately |
| `point` | `right_click` | Single right click (`0.50s` cooldown, requires open-palm re-arm) |
| `peace` | `scroll_mode` | Continuous vertical scroll from palm displacement with `0.03` neutral dead-zone and Windows `±120` wheel notches |
| `pinch` | `zoom_mode` | Supports pinched hand vertical motion (up = zoom in, down = zoom out) or thumb-index spread via `Ctrl + mousewheel` (`finally: keyUp("ctrl")`) |
| `thumbs_up` | `switch_window` | Switches active window (`Alt+Tab`, `1.2s` cooldown); protected by `_is_valid_thumbs_up()` geometric veto |
| `ok_sign` | `confirm` | Presses `Enter` (`0.60s` cooldown) |

---

## 5. Summary of Verified Engineering Improvements & Fixes

1. Fixed Windows `pyautogui.scroll()` scaling using OS-native notch units (`_WHEEL_DELTA = 120` on `win32`).
2. Fixed cursor drift before clicks by moving aim/drag tracking from `landmark[8]` (fingertip) to `landmark[9]` (`MIDDLE_MCP` palm knuckle) + tuning `adaptive_ema` precision + adding closing-intent gating (`0.65` rad / `0.55` rad).
3. Implemented hold-fist-move auto-drag with `6 px` anti-double-click nudge and guaranteed `release_drag()` across open palm, toggle off, stop tracking, quit, and hand loss.
4. Fixed pinch zoom contradiction (added vertical palm delta while pinched so zoom works without breaking the pinch gesture) and disambiguated curled-index `pinch` before `fist`.
5. Eliminated tilted open-palm `Alt+Tab` false triggers via `_is_valid_thumbs_up()` + `_THUMBS_UP_MIN_CONF = 0.70`, and unmapped `Thumb_Down`.
6. Fixed 4:3 (`640×480`) webcam squashing (`_prepare_inference_frame` proportional scaling instead of `640×360`), added adaptive gamma + LAB CLAHE low-light enhancement, aligned default detection confidence to `0.50`, enforced monotonic MediaPipe timestamps, bundled offline `assets/gesture_recognizer.task`, and preserved state across 1-frame tracking blinks.
7. Built **59 unit/regression tests** and expanded `evaluation/` with Raw NASA-TLX workload sliders (`evaluation/sus_questionnaire.py`) and Stage 1 vs Stage 2 benchmarking (`evaluation/compare_stages.py`).

---

## 6. Verified Automated & Simulation Metrics (Code-Verified Only)

> **Important Note for Reports/Slides:** `data/landmarks_sample.csv` and `data/synthetic_samples.csv` contain **synthetic** biomechanical landmark data generated by `training/generate_sample_data.py`. Real human webcam accuracy and user study metrics remain `TBD` until Stage 3 participant trials are executed.

- **Unit & Regression Test Suite (`python -m unittest discover -s tests -p "test*.py"`):**
  - **59 / 59 tests PASS** across 9 test files (`test_action_safety.py`, `test_click_rearming.py`, `test_cursor_filtering.py`, `test_early_intent.py`, `test_filter_integration.py`, `test_frame_gating.py`, `test_scroll_zoom_drag.py`, `test_transition_gating.py`, `test_zoom_modifier_cleanup.py`).
- **Stage 1 vs Stage 2 Offline Comparison (`python -m evaluation.compare_stages --data data/landmarks_sample.csv`, 1,500 synthetic dev samples):**
  - **Stage 1 (Rule-Based Baseline `FallbackRuleClassifier`, no ML):** Accuracy = **`70.00%`**, Macro F1 = **`0.6167`**, Mean Latency = **`0.0093 ms/sample`**
  - **Stage 2 (Trained SVM on 28 Features):** Accuracy = **`80.00%`**, Macro F1 = **`0.7294`**, Mean Latency = **`0.4404 ms/sample`**
- **Isolated Real-Photo End-to-End Desktop Simulation (OS `pyautogui` mocked; real MediaPipe hand photos + dimmed low-light `luma 26.3–41.5`):**
  - **10 / 10 PASS** across normal and dim low-light lighting (`open_palm`, `fist`, `peace`, `point`, `thumbs_up`).
  - **Threaded `HandTracker` → `UserInterface` → `ActionExecutor` (121 frames):** **`13.23 ms`** avg pipeline compute latency, **`25.7` FPS**, verified move (`25`), left click (`1`), right click (`1`), drag (`mouseDown`+`mouseUp`), Windows scroll (`±120` ticks), `Alt+Tab` hotkey, and idle cleanup on hand loss.

---

## 7. Three-Stage Evaluation Plan, User Study Protocol & GP1 Targets

### Evaluation Stages (`docs/EVALUATION_PLAN.md`)
| Stage | Scope | Metrics Collected | Current Status |
|---|---|---|---|
| **Stage 1 — Baseline (Rules Only)** | Geometric rules without trained ML | Accuracy, Macro-F1, Confusion Matrix, Latency, FPS | Dev sample measured (`70.00%`); real dataset **`TBD`** |
| **Stage 2 — After Training (Hybrid + Hold)** | Full 4-tier hybrid + temporal smoothing/hold | Accuracy, Macro-F1, Confusion Matrix, Latency, FPS, Stability | Dev sample measured (`80.00%`); real photo sim `13.23 ms / 25.7 FPS`; real dataset **`TBD`** |
| **Stage 3 — Real-World User Evaluation** | Controlled tasks + Free exploration + Post-Test Survey | TCT, Path Length, Path Efficiency Ratio, Jitter, Errors, SUS (`/100`), NASA-TLX (`/100`) | Tools implemented (`RUN_TESTER_STUDY.bat`); participant trials **`TBD`** |

### User Study Protocol (`evaluation/experiment_logger.py` & `evaluation/sus_questionnaire.py`)
- **Phase 1 — Controlled Testing (Within-Subject, Counterbalanced Mouse vs AXIS):** Pointing, Target Clicking, Scrolling, Drag & Drop, Window Switching (`study_summary.csv` kinematics).
- **Phase 2 — Free Exploration (Qualitative):** Paint, Word, Browser Scrolling/Zooming, Application Switching (recorded separately from Phase 1).
- **Post-Test Survey (`SUSQuestionnaire`):** 10-item **SUS** (`0–100`, saves `sus_results.csv`) + 6-scale **Raw NASA-TLX** workload (`0–100`, saves `nasa_tlx_results.csv`).

### GP1 Academic Target Benchmarks
- Recognition Accuracy: **`>= 90%`**
- End-to-End Pipeline Latency: **`<= 100 ms`**
- Processing Rate: **`>= 20 FPS`**
- System Usability Scale (SUS): **`>= 70 / 100`**
- Learnability: **`<= 5 minutes`**
- Workload (NASA-TLX): **Low to Moderate**

*(Windows SmartScreen Operational Note: Unsigned student executables/downloads trigger `"Windows protected your PC"`. During user testing, run via supervisor laptop / USB / `git clone`, or unblock downloaded `.zip` via Properties → Unblock before extracting / `More info → Run anyway`.)*

### Model / Dataset Training vs. User Familiarization (Strict Separation)
- **Model / Dataset Training (Stage 2, Machine Learning):** Teaching `models/gesture_model.pkl` via `training/train_classifier.py` on labeled landmark CSVs (measured by Accuracy, Macro-F1, Confusion Matrix).
- **User Familiarization / Onboarding (Stage 3, HCI Learnability):** Teaching human participants the 7 gestures during a short pre-trial warm-up (`<= 5 min` GP1 target) before timed evaluation (measured by Learnability time, TCT, Error Rate, SUS, NASA-TLX).
- **No Data Leakage Rule:** User study trials evaluate the finished system and do **not** automatically retrain the model on participants being tested. If real human landmarks are later recorded (`training/collect_landmarks.py`) for ML retraining, training and test splits must be separated **strictly by participant** (held-out unseen users only).

---

## 8. Suggested 12-Slide GP2 Presentation Structure (For AI Deck Generation)

1. **Title Slide:** AXIS — Adaptive Vision-Based Touchless HCI Interface (Team, Supervisor, Date)
2. **Problem Statement & Motivation:** Touchless ergonomics challenges (Midas Touch, fingertip click drift, jitter/lag, dim lighting)
3. **GP1 Objectives & Quantitative Targets:** Accuracy `>= 90%`, Latency `<= 100 ms`, `>= 20 FPS`, SUS `>= 70`, Learnability `<= 5 min`
4. **System Architecture Overview:** 3-stage threaded Desktop pipeline (`Tracker -> 4-Tier Recognizer + Hold -> Palm-Anchor Filter & Safety Executor`)
5. **Computer Vision & Preprocessing:** Offline MediaPipe `gesture_recognizer.task`, proportional aspect-ratio scaling (`640x480`), adaptive gamma + LAB CLAHE low-light normalization
6. **Feature Engineering & 4-Tier Classification:** 21 landmarks -> 28 invariant features; Geometry (`pinch`/`ok_sign`) -> MediaPipe (`Thumb_Up` veto) -> Fallback Rules -> SVM (`models/gesture_model.pkl`)
7. **Precision Control & Safety Engineering:** `MIDDLE_MCP` palm-knuckle cursor/drag anchor, closing-intent gating (`0.65 / 0.55` rad), hold-fist auto-drag + release guards, corner fail-safe, Windows `±120` scroll/zoom
8. **Gesture-to-Action Vocabulary:** Clean visual table of the 7 supported gestures and safeguards
9. **Software Verification & Bug Resolution Summary:** **59/59** automated tests + isolated real-photo E2E (`10/10` normal & low-light, `13.23 ms`, `25.7 FPS`)
10. **Stage 1 vs Stage 2 Benchmark (`compare_stages.py`):** Dev sample comparison (`70.00%` Rules vs `80.00%` Trained ML) with transparent note on real held-out evaluation next
11. **Two-Phase HCI User Study Design & Survey Tools:** Counterbalanced Controlled Phase 1 + Free Exploration Phase 2 + Integrated SUS & Raw NASA-TLX (`RUN_TESTER_STUDY.bat`) — Results table marked `TBD` cleanly
12. **Conclusion, Limitations & Future Work:** Real-participant study execution, independent held-out multi-subject recording, and code-signing for distribution
