# AXIS — Presentation, Report & AI Context Brief (Single Source of Truth)

> **للفريق وأدوات الذكاء الاصطناعي (Read First / اقرأ هذا أولاً):**
> هذا الملف هو المرجع الرسمي الوحيد والمحدّث لحالة مشروع **AXIS (GP2)** عند إعداد العروض التقديمية أو التقارير النهائية.
> - **النطاق النهائي المعتمد:** تطبيق **AXIS Desktop (Python)** فقط — تم استبعاد تطبيق المتصفح (`web/`) ولن يُستخدم أو يُعرض كمنتج نهائي.
> - **الوثائق التاريخية القديمة** (`PROJECT_STATUS.md`, `KNOWN_ISSUES.md`, `docs/TECHNICAL_DEVELOPMENT_REPORT.md`) تعكس مراحل سابقة ولا تمثل الأخطاء أو الحالة الحالية.

---

## 1. Executive Project Scope — النطاق النهائي

- **Project:** AXIS — Vision-Based Touchless Human-Computer Interaction (Graduation Project 2).
- **Primary Deliverable:** **AXIS Desktop** (`main.py`, `axis/`, `evaluation/`, `training/`), running 100% locally via standard webcam on Windows.
- **Disregarded / Excluded:** The `web/` directory (browser companion / `axis-preview`) is **archived and excluded** from final project delivery, presentations, and user testing plans. Do **not** present `web/` as an active deliverable or mix its UI flows with the Desktop app.

---

## 2. Architecture & Gesture Mapping (Implemented in Code)

### Pipeline Stages
1. **Capture & Pre-Processing (`axis/tracker.py`):**
   - Captures webcam frames (`640x480`), mirrors selfie view (`mirror_display`), preserves aspect ratio during inference scaling (`HandTracker._prepare_inference_frame`, proportional max bounds `640x480` — never squashes 4:3 frames to `640x360`), applies adaptive low-light normalization (gamma LUT lift when `mean_luma < 75.0` followed by LAB CLAHE), enforces strictly monotonic MediaPipe timestamps, and loads bundled offline `assets/gesture_recognizer.task`.
2. **4-Tier Hybrid Gesture Recognition (`axis/gestures.py`, `axis/classifier.py`):**
   - Extracts **21 hand landmarks** and **28 scale-invariant geometric features** (fingertip-wrist distances, extension ratios, inter-finger angles, bounding-box aspect ratio, palm angle, thumb-index web angle, and 5 finger curl angles).
   - **Priority Order:**
     1. Strict geometric rules for `pinch` (disambiguated before `fist`) and `ok_sign`.
     2. MediaPipe built-in neural categories (`confidence >= 0.60`), with a strict geometric veto on `Thumb_Up` (`confidence >= 0.70` and `_is_valid_thumbs_up`: all 4 fingers curled toward wrist + thumb raised) so tilted open-palm movement never triggers unintended window switches; `Thumb_Down` unmapped to avoid accidental clicks.
     3. Geometric rule-based fallback (`FallbackRuleClassifier`).
     4. Trained SVM model (`models/gesture_model.pkl`, `gesture_confidence_threshold = 0.72`).
   - **Midas-Touch Prevention:** Temporal modal filter (`smoothing_frames = 5`) + hold confirmation (`hold_frames = 4`), preserving active click arming/drag/scroll across brief 1-frame tracking blinks.
3. **Control, Filtering & OS Action Execution (`axis/interface.py`, `axis/actions.py`, `axis/kalman.py`):**
   - Uses **middle-finger MCP knuckle (`landmark[9]`)** instead of fingertip for cursor aiming and drag anchoring, eliminating cursor drift when curling fingers to click.
   - **Speed-adaptive EMA smoothing (`adaptive_ema`)** paired with `KalmanFilter2D` filtering and `0.003` dead-zone suppression.
   - **Closing-intent gating:** Halts cursor movement and arming early if fingers begin curling (`>= 0.65` rad), and cleanly releases once natural open palm returns (`< 0.55` rad).
   - **Safety guarantees:** Explicit `ACTIONS` opt-in toggle, PyAutoGUI corner fail-safe latch (`pyautogui.FAILSAFE = True`), automatic `release_drag()` on open palm / `ACTIONS` toggle / `_stop_tracking()` / `_quit()` / sustained hand loss, anti-double-click drag nudge (`6 px`), `finally: pyautogui.keyUp("ctrl")` on zoom, and standard Windows wheel notches (`_WHEEL_DELTA = 120`).

### Default Gesture-to-Action Mapping (`axis/interface.py`)
| Gesture | Action | Notes / Ergonomics |
|---|---|---|
| `open_palm` | `move_mouse` | Arms single click; natural relaxed 5-finger palm (`~0.43–0.51` rad curl supported) |
| `fist` | `left_click` / `drag` | Stationary fist clicks once; moving fist >= `0.035` auto-promotes to drag; releasing palm drops immediately |
| `point` | `right_click` | Armed single right-click with cooldown (`0.50s`) |
| `peace` | `scroll_mode` | Palm vertical delta with `0.03` neutral dead-zone, Windows `±120` wheel notches |
| `pinch` | `zoom_mode` | Supports pinched hand vertical motion (`up`/`down`) and thumb-index spread (`Ctrl + mousewheel`) |
| `thumbs_up` | `switch_window` | Executes `Alt+Tab` (`1.2s` cooldown) only when all 4 fingers are curled |
| `ok_sign` | `confirm` | Presses `Enter` (`0.6s` cooldown) |

---

## 3. Verified Engineering Results vs Pending Study Metrics (`TBD`)

> **CRITICAL AI / PRESENTER RULE — DO NOT HALLUCINATE OR MISREPRESENT:**
> - **DO NOT claim `100%` accuracy / `1.00` F1 from `synthetic_samples.csv`** as real-world performance. Those files contain synthetic samples and are unsuitable as proof of generalization.
> - **DO NOT invent participant study numbers** (`SUS`, `NASA-TLX`, `Task Completion Time`, `Accuracy` from live humans). Any unmeasured human-study figure **MUST remain marked `TBD`** until recorded with real participants.

### What Is Verified in Code & Automated Testing Right Now
- **Automated Desktop Unit & Regression Suite:** **59 / 59 tests PASS** (`python -m unittest discover -s tests -p "test*.py"`), covering action safety, frame gating, click re-arming, closing intent, transition gating, Kalman/adaptive EMA integration, Windows scroll/zoom deltas, `release_drag()` teardown, aspect-ratio frame prep, `Thumb_Up` veto, and SUS/NASA-TLX scoring.
- **Stage 1 vs Stage 2 Benchmark (`python -m evaluation.compare_stages --data data/landmarks_sample.csv`, 1,500 labeled samples):**
  - **Stage 1 (Baseline — Geometric Rules Only):** Accuracy `70.00%` | Macro F1 `0.6167` | Mean Latency `0.0093 ms/sample`
  - **Stage 2 (Trained ML — SVM on 28 Features):** Accuracy `80.00%` | Macro F1 `0.7294` | Mean Latency `0.4404 ms/sample`
- **Isolated Real-Photo E2E Desktop Simulation (mocked OS `pyautogui`, 121-frame replay + dim-light test `luma 26.3–41.5`):**
  - Recognition across normal and dim lighting: **10 / 10 PASS** (`open_palm`, `fist`, `peace`, `point`, `thumbs_up`).
  - Full threaded pipeline (`HandTracker._loop` -> `UserInterface._update_live` -> `ActionExecutor`): **13.23 ms** mean compute latency, **25.7** mean FPS; verified cursor move, left click, right click, `mouseDown`/`mouseUp` auto-drag cycle, `±120` Windows scroll ticks, `Alt+Tab` hotkey, and hand-loss cleanup.

### Pending Real-Participant Study (`TBD` — Ready to Collect via Study Tools)
- **Physical-webcam held-out ML evaluation:** Run `python -m training.collect_landmarks` and `python -m evaluation.compare_stages --data <real_csv>` to record live Accuracy, Precision/Recall/Macro-F1, and Confusion Matrix.
- **User Evaluation (`RUN_TESTER_STUDY.bat` / `evaluation/experiment_logger.py` + `evaluation/sus_questionnaire.py`):**
  - **Phase 1 (Controlled):** Pointing, Click, Scroll, Drag (Mouse vs AXIS counterbalanced) -> logs TCT, Path Length, Path Efficiency Ratio, Jitter Index, Errors (`study_summary.csv`).
  - **Phase 2 (Free Exploration):** Paint, Word, Web Browsing, App Switching (`docs/EVALUATION_PLAN.md`).
  - **Post-Test Survey:** Standard **SUS** (`0–100`, GP1 target `>= 70`) + **Raw NASA-TLX** 6-scale workload (`0–100`) saved to `sus_results.csv`, `nasa_tlx_results.csv`, and JSON.

---

## 4. Quick Commands & Participant Windows Note

```bash
# Run main AXIS Desktop app
python main.py                    # or double-click RUN_AXIS.bat

# Run full unit test suite (59 tests)
python -m unittest discover -s tests -p "test*.py"

# Compare Stage 1 (Rules) vs Stage 2 (Trained ML)
python -m evaluation.compare_stages --data data/landmarks_sample.csv

# Run Stage 3 Participant Experiment & SUS/NASA-TLX Suite
python -m evaluation.experiment_logger   # or double-click RUN_TESTER_STUDY.bat
```

- **Windows SmartScreen Note:** Because student builds are unsigned, downloading a `.zip` from the internet triggers Windows SmartScreen (`"Windows protected your PC"`). For user testing, run via supervisor laptop / USB / `git clone`, or tell downloaders to right-click the `.zip` -> **Properties -> Unblock -> OK** before extracting (or **More info -> Run anyway**). See [docs/EVALUATION_PLAN.md](docs/EVALUATION_PLAN.md).
