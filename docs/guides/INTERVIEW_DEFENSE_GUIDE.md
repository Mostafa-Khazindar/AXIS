# AXIS — Graduation Project Defense & Interview Guide

This guide is designed to help you confidently present, explain, and defend the **AXIS Touchless Gesture Interface** to supervisors and examination committee members.

---

## 🎯 1. The 30-Second Elevator Pitch

> *"AXIS is a vision-based touchless human-computer interface that allows users to interact with their operating system using natural hand gestures captured through an ordinary webcam. To overcome the traditional pitfalls of touchless interaction—specifically cursor jitter, tracking lag, and accidental command triggering—AXIS integrates a 4-state Kalman filter for trajectory prediction, a 28-feature geometric machine learning classifier (SVM/Random Forest), and a temporal hold-to-confirm mechanism to eliminate the classic 'Midas Touch' problem. We validated the system through a within-subject user study evaluating task completion times, path efficiency, and the System Usability Scale."*

---

## 🎙️ 2. The 2-Minute Project Walkthrough (Demonstration Script)

When asked to demonstrate your project during the interview, follow this 4-step sequence:

1. **Launch the Interface**:
   - Double-click `RUN_AXIS.bat` (or run `python main.py`).
   - Mention: *"Notice the clean, dark HUD overlay. We separate the interface controls from the camera surface so the user has full situational awareness."*
2. **Demonstrate Smooth Cursor & Kalman Filter**:
   - Click **`TRACK`** and then **`ACTIONS`**.
   - Show an **Open Palm** to move the cursor smoothly across the screen.
   - Mention: *"Notice how smooth the cursor moves without tremor or lag. That's our 4-state Kalman filter coupled with adaptive speed-based EMA smoothing estimating both position and velocity in real time at 30+ frames per second."*
3. **Demonstrate Clicking, Dragging & Modal Gestures**:
   - Form a **Closed Fist** to left-click.
   - Point your **Index Finger** to right-click (open context menu).
   - Show **Two Fingers (Peace Sign)** to scroll vertically up/down.
   - Close into a **Fist and Move** to demonstrate **Drag and Drop**.
   - Show **Thumb Up** to switch windows (`Alt+Tab`), and **OK Sign** to confirm (`Enter`).
   - Mention: *"Gestures must be held for 4 consecutive frames before firing. This temporal threshold guarantees that intermediate transitions are ignored, preventing accidental clicks."*
4. **Demonstrate the Evaluation & Tester Suite**:
   - Click the **`⚑ TEST`** button on the dock.
   - Mention: *"For our experimental evaluation, we built a dedicated tester harness. It records participant ID, condition (mouse vs gesture), task completion time, cursor path length, and Fitts' law path efficiency. At the end of each trial, it automatically prompts for the standard System Usability Scale questionnaire."*

---

## 🏗️ 3. System Architecture (The 4 Layers)

```
┌─────────────────────────────────────────────────────────────┐
│ 1. VISION LAYER                                             │
│    • OpenCV webcam capture (1280x720 @ 30 FPS)              │
│    • Real-time brightness & contrast adjustment             │
└──────────────────────────────┬──────────────────────────────┘
                               │ BGR Frame
┌──────────────────────────────▼──────────────────────────────┐
│ 2. LANDMARK TRACKING LAYER                                  │
│    • MediaPipe Hand Landmarker (Single-shot detector)       │
│    • 21 3D keypoints (x, y, z) per frame                    │
└──────────────────────────────┬──────────────────────────────┘
                               │ 21 (x, y, z) Landmarks
┌──────────────────────────────▼──────────────────────────────┐
│ 3. FEATURE EXTRACTION & ML CLASSIFICATION                   │
│    • FeatureExtractor computes 28 scale-invariant features: │
│      - 5 fingertip-to-wrist normalized distances            │
│      - 5 finger extension ratios                            │
│      - 10 inter-finger vector angles                        │
│      - 5 joint curl angles + web angle + aspect ratio       │
│    • Hybrid Classifier Chain:                               │
│      1. SVM (RBF kernel) / Random Forest (Primary)          │
│      2. MediaPipe Gesture Recognizer (Secondary)            │
│      3. Biomechanical Rule Heuristics (Fallback)            │
└──────────────────────────────┬──────────────────────────────┘
                               │ Raw Gesture & Coordinates
┌──────────────────────────────▼──────────────────────────────┐
│ 4. FILTERING, DEBOUNCE & DISPATCH LAYER                     │
│    • 4-State 2D Kalman Filter: State [x, y, dx, dy]         │
│    • Midas Touch Defense: 4-frame hold-to-confirm debounce  │
│    • PyAutoGUI OS Event Dispatcher with corner safety margin│
└─────────────────────────────────────────────────────────────┘
```

---

## ❓ 4. Top 10 Examiner Questions & Model Answers

### Q1: Why use a Kalman filter instead of a simple Moving Average (EMA)?
**Answer**:
> *"A simple moving average or exponential moving average (EMA) creates a trade-off between jitter and latency: if you increase smoothing, the cursor feels sluggish and lags behind the hand. The Kalman filter solves this because it maintains a dynamic state vector containing both position and velocity: $\mathbf{x} = [x, y, v_x, v_y]^T$. During each frame, it predicts where the hand will be based on its velocity before incorporating the new measurement. This eliminates hand tremors and micro-jitters while preserving instantaneous responsiveness."*

---

### Q2: What is the "Midas Touch" problem in HCI, and how did you solve it?
**Answer**:
> *"The Midas Touch problem refers to touchless interfaces where any unintended hand movement or transitional pose accidentally triggers a computer command (like King Midas turning everything he touched into gold). We solved this by implementing a **temporal discriminant**: a gesture must achieve a confidence $\ge 0.72$ and persist across **4 consecutive frames** (approx. 130 ms) before the action is confirmed. Brief transient hand shapes that occur while shifting between poses are completely ignored."*

---

### Q3: Why did you train on 21 landmark coordinates instead of raw pixel images (like CNNs)?
**Answer**:
> *"Training directly on pixel matrices (e.g. standard CNNs) is computationally heavy, vulnerable to background clutter, lighting changes, and skin-tone variations. By using MediaPipe to first extract 21 3D joint landmarks and then calculating 28 scale-invariant geometric features (angles and ratios normalized to palm size), our classifier is invariant to hand scale, distance from camera, and skin tone. Furthermore, inference takes only **0.18 milliseconds** per frame, allowing the system to run on any ordinary CPU without requiring an expensive GPU."*

---

### Q4: How does your system achieve $\ge 30$ FPS and $< 110$ ms latency?
**Answer**:
> *"We decoupled video capture and tracking from the GUI rendering using a multi-threaded architecture. The `HandTracker` runs in a dedicated background worker thread capturing and processing camera frames, while the Tkinter UI runs on the main thread reading results through a thread-safe mutex lock. This guarantees that UI animations and HUD rendering never stall the camera pipeline."*

---

### Q5: What datasets were involved in your project?
**Answer**:
> *"Our project leverages three datasets as outlined in our report:
> 1. **MediaPipe Hand Dataset**: Google's dataset of 30,000+ real-world and synthetic hands that powers the 21-landmark detector.
> 2. **LeapGestRecog & Sign Language MNIST**: Benchmark datasets for hand gestures. We created an automated parser (`extract_landmarks.py`) to convert raw images into landmark coordinates.
> 3. **AXIS Biomechanical Dataset**: A dataset of 1,500 synthesized 3D landmark configurations across interaction classes with rotation, scale, translation, and sensor noise perturbations used to train and validate our SVM and Random Forest models."*

---

### Q6: What were your hypotheses ($H_1, H_2, H_3$)?
**Answer**:
> - **$H_1$ (Speed & Accuracy)**: *Physical mouse control achieves lower Task Completion Time (TCT) and fewer errors than touchless gestures due to lack of physical tactile feedback.*
> - **$H_2$ (Customizability & Usability)**: *Allowing users to customize their gesture-to-command mappings significantly improves System Usability Scale (SUS) scores.*
> - **$H_3$ (Variability)**: *High individual variability exists in user preference for gesture mappings, confirming the necessity of a flexible configuration drawer rather than rigid hard-coded bindings.*

---

### Q7: How do you measure Fitts' Law and Path Efficiency?
**Answer**:
> *"In our Tester Experiment Suite, we calculate the **Path Efficiency Ratio**:
> $$\text{Path Efficiency Ratio} = \frac{\text{Total Trajectory Path Length}}{\text{Straight-Line Distance}}$$
> A ratio close to $1.0$ indicates an optimal, direct movement path. Physical mice typically achieve ratios around $1.1 - 1.2$, while touchless gestures produce higher ratios ($1.4 - 1.8$) due to corrective sub-movements. This directly quantifies motor control difficulty under Fitts' Law."*

---

### Q8: How is the System Usability Scale (SUS) calculated?
**Answer**:
> *"The SUS consists of 10 standardized questions with a 1-to-5 Likert scale. The score is calculated as:
> $$\text{SUS Score} = 2.5 \times \left[ \sum_{i \in \text{odd}} (R_i - 1) + \sum_{i \in \text{even}} (5 - R_i) \right]$$
> This normalizes the result to a scale of $0$ to $100$. An industry-standard score of $\ge 68$ is considered average, $\ge 70$ is 'Acceptable', and $\ge 85$ is 'Excellent'. Our in-app SUS module automatically computes this score and logs it to `sus_results.csv`."*

---

### Q9: What are the current limitations of the system?
**Answer**:
> *"The primary limitations are:
> 1. **Extreme Lighting / Shadows**: Poor illumination can degrade landmark detection confidence.
> 2. **Arm Fatigue ('Gorilla Arm Effect')**: Prolonged mid-air gesturing causes physical fatigue. This is why we mapped low-frequency actions (clicking, zooming, window switching) and provided customizable click cooldowns."*

---

### Q10: What future improvements would you propose?
**Answer**:
> *"Future enhancements include:
> 1. **Adaptive Kalman Filtering**: Automatically tuning process noise ($Q$) based on current hand velocity so fast ballistic movements have zero lag while stationary pointing has maximum jitter suppression.
> 2. **Two-Handed Bimanual Interaction**: Using one hand for pointing/navigation and the other for discrete mode selection (e.g. holding left hand to zoom or pan).
> 3. **Depth-Camera / Stereo Integration**: Using depth sensors (RGB-D) to eliminate background interference completely."*

---

## 📐 5. Key Mathematical Formulas Quick-Reference

### 1. Kalman Filter State & Prediction:
$$\mathbf{x}_k = \begin{bmatrix} x \\ y \\ v_x \\ v_y \end{bmatrix}, \quad \mathbf{F} = \begin{bmatrix} 1 & 0 & \Delta t & 0 \\ 0 & 1 & 0 & \Delta t \\ 0 & 0 & 1 & 0 \\ 0 & 0 & 0 & 1 \end{bmatrix}$$
- **Predict Step**:
  $$\hat{\mathbf{x}}_k^- = \mathbf{F} \hat{\mathbf{x}}_{k-1}, \quad \mathbf{P}_k^- = \mathbf{F} \mathbf{P}_{k-1} \mathbf{F}^T + \mathbf{Q}$$
- **Update Step**:
  $$\mathbf{K}_k = \mathbf{P}_k^- \mathbf{H}^T \left( \mathbf{H} \mathbf{P}_k^- \mathbf{H}^T + \mathbf{R} \right)^{-1}, \quad \hat{\mathbf{x}}_k = \hat{\mathbf{x}}_k^- + \mathbf{K}_k (\mathbf{z}_k - \mathbf{H} \hat{\mathbf{x}}_k^-)$$

### 2. Scale-Invariant Geometric Normalization:
$$\text{Hand Scale} = \|\mathbf{p}_{\text{wrist}} - \mathbf{p}_{\text{middle\_mcp}}\|_2$$
$$\text{Normalized Feature}_i = \frac{\|\mathbf{p}_{\text{tip}_i} - \mathbf{p}_{\text{wrist}}\|_2}{\text{Hand Scale}}$$
