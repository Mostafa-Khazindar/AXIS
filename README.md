# AXIS — Touchless Hand Gesture Interface

> **[CURRENT STATUS — READ FIRST](PRESENTATION_AND_DOCS_BRIEF.md):**
> **AXIS Desktop (Python)** is the sole final GP2 deliverable (**59/59 unit tests passing**, all major tracking/click/scroll/drag/zoom/low-light fixes applied; see [docs/EVALUATION_PLAN.md](docs/EVALUATION_PLAN.md)). **The `web/` browser app plan has been disregarded and archived** — do not include it in final presentations or reports. Text below describing "Shared Baseline" reflects earlier repo history.

هذا المجلد هو **Shared Baseline** للتطوير المتوازي. يحتوي على نسخة العمل المشتركة فقط؛ لا يُعدّل مشروع AXIS الأصلي ولا تُرفع بيانات المشاركين أو السجلات أو builds.

للمسؤوليات وقواعد الدمج راجع [TEAM_TASKS.md](TEAM_TASKS.md)، [DATA_ML_TASKS.md](DATA_ML_TASKS.md)، [COLLEAGUE_TASKS.md](COLLEAGUE_TASKS.md)، و[MERGE_GUIDE.md](MERGE_GUIDE.md).

AXIS is an ergonomic, vision-based Human-Computer Interaction (HCI) interface that translates natural hand gestures into real-time operating system mouse and keyboard commands using a standard webcam.

---

## 🚀 Quick Start (Academic Standard)

Ensure you have Python 3.10 or 3.11 installed. Open a terminal in this directory:

```bash
# 1. Create an isolated environment (first setup only)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install approved project requirements
python -m pip install -r requirements.txt

# 3. Launch AXIS GUI
python main.py
```

ملاحظة: التطبيق يستخدم `assets/gesture_recognizer.task` الموجود في baseline، وقد يحاول أيضًا توفير `gesture_recognizer.task` و`hand_landmarker.task` داخل `%USERPROFILE%\.axis` عند الحاجة. يلزم التحقق من إمكانية إعادة توزيع الأصول قبل أي إصدار خارجي.

For a new Windows computer: install Python 3.10/3.11, open PowerShell in this folder, create and activate `.venv`, run `python -m pip install -r requirements.txt`, then run `python main.py`. Network access may be required if MediaPipe must download `hand_landmarker.task`.

## Reproducibility files

- [ENVIRONMENT_VERIFIED.md](ENVIRONMENT_VERIFIED.md) records the manually verified Python 3.12.10 environment.
- [requirements-runtime-py312.txt](requirements-runtime-py312.txt) contains verified runtime pins, but is not yet a complete lockfile because Pillow and joblib versions are missing from the evidence.
- [requirements-development.txt](requirements-development.txt) and [requirements-build.txt](requirements-build.txt) separate evaluation and PyInstaller dependencies.
- [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md) defines the no-retrain policy for the scikit-learn 1.9.0/1.9.1 warning.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) records MediaPipe attribution and the remaining asset-license clearance requirement.

### Optional CLI Commands:
```bash
python main.py            # Launch full AXIS GUI (Default)
python main.py --study    # Launch Participant & Tester Experiment Suite
python main.py --eval     # Run ML Benchmark & Confusion Matrix Evaluator
python main.py --analyze  # Compute comparative statistics & generate charts
```

---

## 🎓 Preparing for Your Defense / Interview

The original project contains separate defense material; it is not a runtime dependency of this shared baseline. This package documents setup, ownership, contracts, and acceptance criteria.

---

## 🎮 Interface Controls & Mappings

### Dock Buttons (Bottom Bar):
- **TRACK**: Starts / stops the webcam hand tracker.
- **ACTIONS**: Enables / disables OS cursor and keyboard control (includes emergency corner fail-safe).
- **LOG**: Toggles continuous real-time performance logging (FPS, latency, confidence).
- **TEST**: Opens the **Participant & Tester Experiment Suite** for user studies.
- **SUS**: Opens the **System Usability Scale (SUS)** evaluation questionnaire.
- **MENU (≡)**: Opens the slide-out drawer to customize gesture mappings, camera resolution, smoothing, and hold-time thresholds.

### Default Gesture Mappings (Presentation Slide 10 Alignment):
| Gesture | Default OS Action | Description |
|---|---|---|
| **Open Palm** | `move_mouse` | Moves cursor with Kalman + Adaptive EMA trajectory smoothing |
| **Closed Fist** | `left_click` | Primary mouse click with cooldown debounce |
| **Index Pointing** | `right_click` | Secondary contextual click with cooldown debounce |
| **Two Fingers (Peace)** | `scroll_mode` | Hand vertical displacement controls dynamic variable-speed scrolling |
| **Pinch** | `zoom_mode` | Distance between thumb tip and index tip controls zoom level (`Ctrl + Wheel`) |
| **Thumb Up** | `switch_window` | Switches active application window (`Alt + Tab`) |
| **OK Sign** | `confirm` | Select / Confirm action (`Enter` key) |
| **Fist Move** | `drag` | Hold fist while moving for drag-and-drop operations |

---

## 🧪 Conducting User Studies (Tester Logging)

AXIS includes a dedicated experiment harness designed for within-subject counterbalanced user studies:

1. Click **`TEST`** in the bottom dock bar.
2. Enter the **Participant ID** (e.g. `P01`, `P02`).
3. Select the **Condition** (`gesture` vs `mouse`).
4. Select the **Task** (`Task 1: Pointing`, `Task 2: Target Clicking`, `Task 3: Document Scrolling`, etc.).
5. Click **▶ START TRIAL**. The tester suite will record:
   - Task Completion Time (TCT)
   - Cursor Trajectory Path Length (pixels)
   - Fitts' Law Path Efficiency Ratio ($\text{Actual Path} / \text{Straight Line}$)
   - Cursor Jitter & Tremor Index
6. Click **+ FLAG ERROR** whenever the participant misses a target or performs an unintended action.
7. Click **⏹ END TRIAL**. The trial results will be saved to `evaluation/tester_logs/study_summary.csv`.
8. The window will prompt you to open the **SUS Questionnaire** for that participant with their ID already filled in.

### 📈 Analyzing Study Data & Generating Charts:
To automatically process all recorded participant trials and generate statistical tables and high-resolution comparison plots:

```bash
python -m evaluation.analyze_study
```

This generates:
- Mean and standard deviation comparison table for Gesture vs Mouse.
- System Usability Scale (SUS) composite benchmark score.
- High-resolution comparative bar chart saved to:
  `evaluation/results/study_comparison_chart.png`.

---

## 🧠 Machine Learning Classifier & Training Pipeline

AXIS uses a hybrid recognition pipeline:
1. **Machine Learning Model (`models/gesture_model.pkl`)**: SVM (RBF kernel) or Random Forest trained on 28 scale-invariant geometric hand landmark features.
2. **MediaPipe Gesture Recognizer**: Built-in deep neural network.
3. **Rule-Based Heuristics**: Biomechanical finger joint geometry fallback.
4. **Hold-to-Confirm Filter**: Eliminates the "Midas Touch" effect by requiring gestures to persist for a configurable number of frames before triggering.

### Retraining or Evaluating the Model:

```bash
# 1. Synthesize benchmark landmark data (or extract from LeapGestRecog / SignMNIST):
python -m training.generate_sample_data --samples-per-class 150 --output data/landmarks_sample.csv

# 2. Train and compare SVM vs Random Forest (automatically saves best model):
python -m training.train_classifier --data data/landmarks_sample.csv

# 3. Evaluate accuracy, precision, recall, F1, and generate confusion matrix plot:
python -m training.evaluate --model models/gesture_model.pkl --data data/landmarks_sample.csv
```

---

## 📁 Repository Structure

```
├── main.py                                      # Main launcher
├── requirements.txt                             # Python dependencies
├── axis_config.json                             # User settings & mappings
├── README.md                                    # Project documentation
│
├── axis/                                        # Core system package
│   ├── tracker.py                               # OpenCV + MediaPipe background capture
│   ├── gestures.py                              # Hybrid classifier + hold-to-confirm logic
│   ├── classifier.py                            # FeatureExtractor + SVM/RF + Rule Fallback
│   ├── kalman.py                                # 4-state 2D Kalman filter for cursor smoothing
│   ├── actions.py                               # OS action dispatcher + modal states (drag, scroll, zoom)
│   ├── logger.py                                # Live FPS/latency session logger
│   └── interface.py                             # Tkinter dark UI + floating HUD + dock
│
├── evaluation/                                  # User study & evaluation tools
│   ├── experiment_logger.py                     # Tester experiment suite UI & kinematics recorder
│   ├── sus_questionnaire.py                     # 10-question SUS questionnaire UI
│   ├── analyze_study.py                         # Statistical analysis & plot generator
│   ├── tester_logs/                             # Participant trial CSVs & study_summary.csv
│   └── results/                                 # SUS scores, confusion matrices, and charts
│
├── training/                                    # Dataset ingestion & model training
│   ├── generate_sample_data.py                  # Realistic 3D landmark generator
│   ├── extract_landmarks.py                     # LeapGestRecog / SignMNIST dataset parser
│   ├── train_classifier.py                      # Multi-model training pipeline
│   └── evaluate.py                              # Benchmarking & confusion matrix evaluator
│
├── models/                                      # Pre-trained ML models
│   └── gesture_model.pkl                        # Ready-to-use gesture classifier
│
└── data/                                        # Datasets & landmarks
    └── landmarks_sample.csv                     # 1,050 labeled landmark samples
```

## Baseline status

لا توجد هنا تحسينات Data Studio أو تحسينات تطبيقية جديدة. النموذج `models/gesture_model.pkl`، classifier، feature extraction، gesture definitions، requirements، و`axis_config.json` مجمدة. تفاصيل الحالة والمشكلات المعروفة في [PROJECT_STATUS.md](PROJECT_STATUS.md) و[KNOWN_ISSUES.md](KNOWN_ISSUES.md).
