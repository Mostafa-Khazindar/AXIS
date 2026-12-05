# AXIS — Code Explanation & Defense Companion
### "How to Explain Every File and Every Line to Your Professors"

---

## 💡 The Golden Rule for Code Defense

If a professor points to any file or line and asks: *"What does this do and why is it written this way?"*, follow this 3-step formula:

1. **The Purpose**: *"This file/function is responsible for [X]."*
2. **The Input & Output**: *"It takes [inputs] from the previous stage, and outputs [result]."*
3. **The Simple Logic**: *"Instead of doing [slow/naive approach], we do [simple clean logic] so that [benefit: smooth/fast/accurate]."*

---

## 🗂️ Module-by-Module Walkthrough

---

### 1. `axis/kalman.py` — The 2D Kalman Filter (112 lines)

#### What is it?
A mathematical filter that predicts where the cursor should be based on hand velocity, eliminating hand tremor without adding lag.

#### Key Code Elements:
- **`self.state = np.zeros(4)`** (Line 30):
  The state vector has 4 numbers: $[x, y, v_x, v_y]^T$.
  - $x, y$: Current cursor position on screen.
  - $v_x, v_y$: Velocity (how fast the hand is moving in $x$ and $y$).
- **`self.F` (State Transition Matrix)** (Line 36):
  Newton's basic motion equation: $\text{New Position} = \text{Old Position} + (\text{Velocity} \times \Delta t)$.
  $$\begin{bmatrix} x_{t} \\ y_{t} \\ v_{xt} \\ v_{yt} \end{bmatrix} = \begin{bmatrix} 1 & 0 & \Delta t & 0 \\ 0 & 1 & 0 & \Delta t \\ 0 & 0 & 1 & 0 \\ 0 & 0 & 0 & 1 \end{bmatrix} \begin{bmatrix} x_{t-1} \\ y_{t-1} \\ v_{xt-1} \\ v_{yt-1} \end{bmatrix}$$
- **`self.H` (Observation Matrix)** (Line 44):
  The camera can only see $(x, y)$, it cannot directly see velocity. $H$ maps the 4-state vector down to the 2 observed values $(x, y)$.
- **`self.Q` & `self.R` (Noise Covariances)** (Lines 50, 53):
  - $Q$ (Process Noise): How much we expect hand velocity to change.
  - $R$ (Measurement Noise): How noisy the camera detection is.
- **`predict()`** (Line 55):
  Uses the velocity to calculate where the hand *should* be right now before reading the camera.
- **`update(mx, my)`** (Line 70):
  Compares the camera measurement $(mx, my)$ with the predicted position. The difference is called the **residual** ($y = Z - H X$). It calculates the **Kalman Gain** ($K$), which balances camera trust vs prediction trust, and outputs the smoothed $(x, y)$.

#### How to answer an examiner:
> *"We chose a 4-state Kalman filter because a simple moving average creates noticeable lag. By tracking velocity as well as position, the filter predicts motion, giving us both zero tremor and instantaneous responsiveness."*

---

### 2. `axis/classifier.py` — Feature Extraction & ML Classifier (280 lines)

#### What is it?
Extracts 28 geometric measurements from 21 MediaPipe hand landmarks and uses an SVM or Random Forest to classify the hand gesture.

#### Key Code Elements:
- **`FeatureExtractor.extract_features(landmarks)`** (Line 53):
  1. **Base Scale Normalization** (Line 64):
     Calculates `hand_size = distance(wrist, middle_mcp)`. Every distance is divided by `hand_size`.
     *Why?* Whether your hand is close to the camera or far away, the features stay identical (**scale-invariance**).
  2. **5 Fingertip-to-Wrist Distances** (Line 75):
     Are fingertips extended far from the wrist or close (fist)?
  3. **5 Finger Extension Ratios** (Line 80):
     Distance from fingertip to knuckle divided by palm size.
  4. **10 Inter-Finger Angles** (Line 86):
     Angle between pairs of fingertips (e.g. index vs middle for the peace sign V-shape).
     Uses standard vector dot product: $\cos(\theta) = \frac{\mathbf{v}_1 \cdot \mathbf{v}_2}{\|\mathbf{v}_1\| \|\mathbf{v}_2\|}$.
  5. **Hand Aspect Ratio** (Line 95): Hand bounding box width divided by height.
  6. **5 Finger Curl Amounts** (Line 114): Angles between MCP-PIP and PIP-TIP bones (detects if fingers are bent).
- **`GestureClassifierML`** (Line 174):
  - Wrapper around standard scikit-learn: `SVC(kernel='rbf', probability=True)` or `RandomForestClassifier(n_estimators=100)`.
  - `classify(landmarks)`: Extracts features, calls `model.predict_proba()`, returns the highest probability gesture and confidence score.
- **`FallbackRuleClassifier`** (Line 125):
  - If no ML model is installed, simple heuristic rules check: is fingertip farther from wrist than the knuckle? If index is UP and others are DOWN, it returns `"point"`.

#### How to answer an examiner:
> *"Instead of passing raw pixel matrices to a heavy deep neural network, we extract 28 scale-invariant geometric features from the 21 landmarks. This makes our classifier invariant to distance, lighting, and skin-tone, and inference takes only 0.18 milliseconds on a standard CPU."*

---

### 3. `axis/gestures.py` — Hybrid Recognizer & Hold-to-Confirm (197 lines)

#### What is it?
Coordinates the hybrid classification hierarchy and implements temporal debounce to stop accidental clicks.

#### Key Code Elements:
- **The Priority Chain in `classify()`** (Line 108):
  1. Primary: If a trained ML model exists (`models/gesture_model.pkl`), use it.
  2. Secondary: If MediaPipe has a high-confidence built-in gesture, use it.
  3. Fallback: If both are unavailable, use rule-based geometric heuristics.
- **`_hold_check()` (Hold-to-Confirm / Midas Touch Defense)** (Line 174):
  - Takes the raw recognized gesture.
  - Uses a sliding window `Counter(deque)` to find the most common gesture across recent frames (temporal smoothing).
  - Checks if the gesture has persisted for `hold_frames` consecutive frames (default = 4 frames, approx 130 ms).
  - Only when it reaches 4 consecutive frames is `self._confirmed` updated!

#### How to answer an examiner:
> *"In touchless HCI, the 'Midas Touch' occurs when unintended hand shapes during transitions trigger actions. Our `_hold_check` function requires a gesture to persist for 4 consecutive frames before confirming it, filtering out transient transition poses."*

---

### 4. `axis/actions.py` — OS Action Dispatcher & Modes (340 lines)

#### What is it?
Translates confirmed gestures into operating system events (mouse move, clicks, scroll, zoom, drag) using PyAutoGUI.

#### Key Code Elements:
- **`_ACTIVE_REGION = 0.60`** (Line 56):
  We only use the central 60% of the webcam view. Moving your hand from 20% to 80% of camera width moves the cursor all the way from left to right of the monitor.
  *Why?* The user doesn't have to stretch their arm off-camera to reach the screen corners.
- **`_move_mouse(landmarks)`** (Line 180):
  1. Reads index tip landmark `(x, y)`.
  2. Maps camera coordinates to screen pixel coordinates `(raw_x, raw_y)`.
  3. Passes `(raw_x, raw_y)` into `self._kalman.update()`.
  4. Clamps coordinates away from absolute corners (`m = 6`) to prevent triggering PyAutoGUI's corner fail-safe.
  5. Checks dead-zone: if movement is smaller than 0.003 screen width, ignore it (prevents micro-shaking when trying to click).
  6. Calls `pyautogui.moveTo(kx, ky)`.
- **`_do_drag(landmarks)`** (Line 300):
  When gesture is fist, calls `pyautogui.mouseDown()` on first frame, moves cursor while dragging, and calls `pyautogui.mouseUp()` as soon as the gesture is released.
- **`_enter_scroll_mode(landmarks)`** (Line 236):
  Records starting hand height (`_scroll_anchor`). Moving hand up scrolls up; moving hand down scrolls down. Speed scales with distance from anchor.
- **`_enter_zoom_mode(landmarks)`** (Line 270):
  Measures distance between thumb tip and index tip. Expanding fingers zooms in (`Ctrl + scroll up`), pinching zooms out (`Ctrl + scroll down`).

#### How to answer an examiner:
> *"We map the central 60% active camera region to the entire monitor for ergonomic comfort, apply Kalman smoothing and a dead-zone filter to steady the pointer, and use modal state machines to handle continuous gestures like dragging, variable-speed scrolling, and pinch-zooming."*

---

### 5. `axis/tracker.py` — Video Processing & MediaPipe Thread (370 lines)

#### What is it?
Manages the camera feed, image preprocessing, and MediaPipe landmark detection on a separate background thread.

#### Key Code Elements:
- **Multi-Threading Architecture** (Lines 140–200):
  - `start()` launches `_process_loop()` in a Python daemon thread (`threading.Thread`).
  - The background thread captures frames from `cv2.VideoCapture`.
  - The UI thread reads results via `get_results()` protected by `self._lock = threading.Lock()`.
  - *Why?* Camera capture and MediaPipe processing never block or freeze the Tkinter user interface.
- **Brightness & Contrast** (Lines 262–265):
  - `cv2.convertScaleAbs(frame, alpha=self.contrast, beta=self.brightness)`:
    Adjusts image brightness and contrast before feeding to MediaPipe, improving tracking in dim lighting.
- **Horizontal Mirroring** (Line 269):
  - `cv2.flip(frame, 1)`: Flips the image so moving your right hand moves the cursor to the right (like looking into a mirror).

---

### 6. `axis/interface.py` — GUI & Floating HUD (850 lines)

#### What is it?
The main user interface window built in standard Tkinter.

#### Key Code Elements:
- **`_update_live()`** (Line 550):
  The heartbeat of the app. Every ~28 ms (approx 35 FPS), it calls `root.after(28, self._update_live)`:
  1. Reads frame and gesture from `tracker.get_results()`.
  2. If actions are enabled, calls `executor.execute(action, landmarks)`.
  3. If logging is enabled, logs frame to `_logger.log_frame()`.
  4. Draws the camera image on the Tkinter canvas.
  5. Updates the floating HUD (FPS sparkline, confidence ring arc).
- **`_draw_ring()`** (Line 720):
  Draws the circular confidence ring using `canvas.create_arc(..., extent=-360 * confidence)`.
- **Dock Buttons**:
  - `TRACK`, `ACTIONS`, `LOG`, `TEST`, `SUS`, `GUIDE`, `MENU`.

---

### 7. `evaluation/experiment_logger.py` — Tester Logging Suite (390 lines)

#### What is it?
Records participant trials for user studies, calculating kinematic metrics and exporting to CSV.

#### Key Code Elements:
- **Metrics Calculated**:
  - **Duration**: Elapsed time from Start Trial to End Trial.
  - **Path Length**: Cumulative Euclidean distance: $\sum \sqrt{(x_i - x_{i-1})^2 + (y_i - y_{i-1})^2}$.
  - **Straight-Line Distance**: $\sqrt{(x_{\text{end}} - x_{\text{start}})^2 + (y_{\text{end}} - y_{\text{start}})^2}$.
  - **Path Efficiency Ratio**: $\frac{\text{Actual Path Length}}{\text{Straight-Line Distance}}$ (Fitts' law efficiency).
  - **Jitter Index**: Mean variation in cursor acceleration.
  - **Error Count**: Number of times the tester clicked `+ FLAG ERROR`.
- Automatically appends trial rows to `evaluation/tester_logs/study_summary.csv`.

---

### 8. `evaluation/sus_questionnaire.py` — SUS Usability Scale (195 lines)

#### What is it?
Digital System Usability Scale (SUS) questionnaire with 10 standard questions.

#### The Scoring Formula (Line 113):
$$\text{SUS Score} = 2.5 \times \left[ \sum_{\text{odd } i} (R_i - 1) + \sum_{\text{even } i} (5 - R_i) \right]$$
- Odd questions (1, 3, 5, 7, 9) are positive statements: score is $(R - 1)$.
- Even questions (2, 4, 6, 8, 10) are negative statements: score is $(5 - R)$.
- Multiplying the sum by $2.5$ gives a normalized score between **0 and 100**.
- Scores $\ge 68$ are average; $\ge 85$ are excellent.

---

### 9. `main.py` — Canonical Entry Point (65 lines)

#### What is it?
The standard Python entry point using `argparse`:
- `python main.py` -> Runs `UserInterface().run()`.
- `python main.py --study` -> Runs `TesterExperimentWindow()`.
- `python main.py --eval` -> Runs `training.evaluate`.
- `python main.py --analyze` -> Runs `evaluation.analyze_study`.

---

## 🎯 Summary of Buzzwords in Plain English

| Academic Term in Report | What it actually means in our code |
|---|---|
| **Multi-threaded Architecture** | Camera runs in a background thread; UI runs in the main thread so it never lags. |
| **Scale-Invariant Features** | We divide joint distances by palm size so sitting closer or farther from the camera doesn't break recognition. |
| **Temporal Discriminant** | Gestures must be held for 4 frames in a row before triggering commands (stops accidental clicks). |
| **Fitts' Law Path Efficiency** | Comparing the wiggly path taken by the hand against the perfect straight line to the target. |
| **Hybrid Fallback Hierarchy** | Try ML model first $\rightarrow$ if not found, try MediaPipe $\rightarrow$ if not found, use knuckle heuristics. |
| **Kalman Prediction** | Using hand speed to predict where the hand will be next frame, stopping tremor while staying responsive. |
