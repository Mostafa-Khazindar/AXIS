"""
evaluation/experiment_logger.py
───────────────────────────────
Tester & Participant Experiment Logging Suite for HCI User Studies.

Implements the experimental protocol described in the HCI Project Report:
  • Within-subject counterbalanced design (Gesture vs Mouse)
  • Standardized tasks: Pointing, Target Selection, Document Scrolling, Window Switching
  • Real-time kinematic metrics:
      - Task Completion Time (TCT in seconds)
      - Trajectory Path Length (pixels)
      - Straight-Line Distance & Path Efficiency Ratio (Actual / Straight)
      - Cursor Jitter / Tremor Index (acceleration variance)
      - Error counts (tester-flagged missteps or missed targets)
  • Central study summary CSV for ANOVA / SPSS / Python statistical analysis
  • Direct integration with the System Usability Scale (SUS) questionnaire
"""

import os
import csv
import json
import time
import math
import datetime
import threading
import numpy as np
from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Dict, Any

try:
    import pyautogui
    _HAS_PYAUTOGUI = True
except ImportError:
    _HAS_PYAUTOGUI = False

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
    _HAS_TK = True
except ImportError:
    _HAS_TK = False

# Theme palette matching AXIS
_BG      = "#08080a"
_BG2     = "#131318"
_LINE    = "#26262e"
_ACCENT  = "#ff4d6d"
_ACCENT2 = "#5eead4"
_WHITE   = "#e5e5ea"
_DIM     = "#6b7280"
_WARN    = "#fbbf24"
_OK      = "#34d399"
_MONO    = "Consolas"


@dataclass
class TrialMetrics:
    """Computed metrics for a single experiment trial."""
    participant_id: str
    condition: str          # 'gesture' or 'mouse'
    task_name: str          # e.g., 'Task 1: Pointing'
    trial_num: int
    duration_sec: float = 0.0
    path_length_px: float = 0.0
    straight_line_px: float = 0.0
    path_efficiency_ratio: float = 1.0
    mean_speed_px_s: float = 0.0
    jitter_index: float = 0.0
    error_count: int = 0
    sample_count: int = 0
    dominant_gesture: str = "none"
    timestamp: str = ""


class ExperimentLogger:
    """Thread-safe trial logger that tracks cursor kinematics and tester observations."""

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tester_logs")
        self.base_dir = base_dir
        self.trials_dir = os.path.join(self.base_dir, "trials")
        os.makedirs(self.trials_dir, exist_ok=True)

        self.summary_csv = os.path.join(self.base_dir, "study_summary.csv")
        self._lock = threading.Lock()

        # Active trial state
        self.is_recording = False
        self.participant_id = "P01"
        self.condition = "gesture"
        self.task_name = "Task 1: Pointing"
        self.trial_num = 1
        self.start_time = 0.0
        self.error_count = 0

        # Trajectory samples: [(timestamp, x, y, gesture, confidence)]
        self._trajectory: List[Tuple[float, float, float, str, float]] = []

    def start_trial(self, participant_id: str, condition: str, task_name: str, trial_num: int):
        """Starts recording a new participant trial."""
        with self._lock:
            self.participant_id = participant_id.strip() or "P01"
            self.condition = condition
            self.task_name = task_name
            self.trial_num = trial_num
            self.start_time = time.time()
            self.error_count = 0
            self._trajectory.clear()
            self.is_recording = True

    def record_frame(self, x: float = None, y: float = None, gesture: str = "none", confidence: float = 0.0):
        """Records a single trajectory point during the trial."""
        if not self.is_recording:
            return

        with self._lock:
            now = time.time()
            if x is None or y is None:
                if _HAS_PYAUTOGUI:
                    try:
                        pos = pyautogui.position()
                        x, y = float(pos[0]), float(pos[1])
                    except Exception:
                        x, y = 0.0, 0.0
                else:
                    x, y = 0.0, 0.0

            self._trajectory.append((now, float(x), float(y), gesture or "none", float(confidence)))

    def record_error(self):
        """Increments the error count (e.g. miss-click, target overshoot, wrong action)."""
        with self._lock:
            self.error_count += 1
            return self.error_count

    def end_trial(self) -> TrialMetrics:
        """Stops recording, calculates kinematic metrics, and writes summary files."""
        with self._lock:
            if not self.is_recording:
                return TrialMetrics(self.participant_id, self.condition, self.task_name, self.trial_num)

            self.is_recording = False
            duration = max(time.time() - self.start_time, 0.001)

            # Compute kinematic metrics from trajectory
            path_len = 0.0
            straight_line = 0.0
            speeds = []
            jitter_vals = []
            gesture_counts = {}

            n = len(self._trajectory)
            if n > 1:
                p_start = (self._trajectory[0][1], self._trajectory[0][2])
                p_end   = (self._trajectory[-1][1], self._trajectory[-1][2])
                straight_line = math.hypot(p_end[0] - p_start[0], p_end[1] - p_start[1])

                for i in range(1, n):
                    t0, x0, y0, g0, _ = self._trajectory[i - 1]
                    t1, x1, y1, g1, _ = self._trajectory[i]

                    dt = max(t1 - t0, 0.0001)
                    dist = math.hypot(x1 - x0, y1 - y0)
                    path_len += dist
                    spd = dist / dt
                    speeds.append(spd)

                    gesture_counts[g1] = gesture_counts.get(g1, 0) + 1

                # Jitter: mean absolute difference in successive velocities (acceleration jerk)
                if len(speeds) > 1:
                    for i in range(1, len(speeds)):
                        jitter_vals.append(abs(speeds[i] - speeds[i - 1]))

            efficiency = path_len / max(straight_line, 1.0) if straight_line > 1.0 else 1.0
            mean_speed = (path_len / duration) if duration > 0 else 0.0
            jitter_index = float(np.mean(jitter_vals)) if jitter_vals else 0.0

            dominant_gesture = "none"
            if gesture_counts:
                # Exclude 'none' if other gestures exist
                non_none = {k: v for k, v in gesture_counts.items() if k != "none"}
                dominant_gesture = max(non_none, key=non_none.get) if non_none else "none"

            ts_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            metrics = TrialMetrics(
                participant_id       = self.participant_id,
                condition            = self.condition,
                task_name            = self.task_name,
                trial_num            = self.trial_num,
                duration_sec         = round(duration, 3),
                path_length_px       = round(path_len, 1),
                straight_line_px     = round(straight_line, 1),
                path_efficiency_ratio= round(efficiency, 3),
                mean_speed_px_s      = round(mean_speed, 1),
                jitter_index         = round(jitter_index, 2),
                error_count          = self.error_count,
                sample_count         = n,
                dominant_gesture     = dominant_gesture,
                timestamp            = ts_str,
            )

            # ── 1. Append to study summary CSV ──────────────────────────────
            file_exists = os.path.isfile(self.summary_csv)
            try:
                with open(self.summary_csv, "a", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    if not file_exists:
                        writer.writerow([
                            "Participant_ID", "Condition", "Task", "Trial",
                            "Duration_s", "Path_Length_px", "Straight_Line_px",
                            "Path_Efficiency_Ratio", "Mean_Speed_px_s",
                            "Jitter_Index", "Error_Count", "Sample_Count",
                            "Dominant_Gesture", "Timestamp"
                        ])
                    writer.writerow([
                        metrics.participant_id, metrics.condition, metrics.task_name, metrics.trial_num,
                        metrics.duration_sec, metrics.path_length_px, metrics.straight_line_px,
                        metrics.path_efficiency_ratio, metrics.mean_speed_px_s,
                        metrics.jitter_index, metrics.error_count, metrics.sample_count,
                        metrics.dominant_gesture, metrics.timestamp
                    ])
            except Exception as e:
                print(f"[ExperimentLogger] Error writing study summary CSV: {e}")

            # ── 2. Save detailed trajectory CSV for this trial ───────────────
            clean_p = self.participant_id.replace(" ", "_")
            clean_task = self.task_name.split(":")[0].replace(" ", "_")
            ts_code = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            traj_filename = f"{clean_p}_{self.condition}_{clean_task}_t{self.trial_num}_{ts_code}.csv"
            traj_path = os.path.join(self.trials_dir, traj_filename)

            try:
                with open(traj_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["time_s", "cursor_x", "cursor_y", "gesture", "confidence"])
                    for t, x, y, g, conf in self._trajectory:
                        writer.writerow([round(t - self.start_time, 4), int(x), int(y), g, round(conf, 2)])
            except Exception as e:
                print(f"[ExperimentLogger] Error writing trajectory CSV: {e}")

            return metrics


class TesterExperimentWindow:
    """Tkinter window providing testers with trial control, live telemetry, and error logging."""

    def __init__(self, master: tk.Tk | tk.Toplevel, logger: ExperimentLogger = None):
        self.master = master
        self.master.title("AXIS - Participant Testing & Experiment Logger")
        self.master.geometry("720x640")
        self.master.configure(bg=_BG)
        self.master.minsize(600, 500)

        self.logger = logger or ExperimentLogger()
        self._timer_running = False

        self._setup_ui()

    def _setup_ui(self):
        main = tk.Frame(self.master, bg=_BG, padx=20, pady=16)
        main.pack(fill=tk.BOTH, expand=True)

        # Header
        header = tk.Frame(main, bg=_BG)
        header.pack(fill=tk.X, pady=(0, 14))
        tk.Label(header, text="EXPERIMENT LOGGING SUITE", font=(_MONO, 13, "bold"), bg=_BG, fg=_ACCENT2).pack(side=tk.LEFT)
        tk.Label(header, text="HCI Evaluation", font=(_MONO, 9), bg=_BG, fg=_DIM).pack(side=tk.RIGHT)

        tk.Frame(main, bg=_LINE, height=1).pack(fill=tk.X, pady=(0, 14))

        # Trial Setup Card
        card = tk.Frame(main, bg=_BG2, padx=16, pady=12, highlightthickness=1, highlightbackground=_LINE)
        card.pack(fill=tk.X, pady=(0, 14))

        tk.Label(card, text="TRIAL CONFIGURATION", font=(_MONO, 9, "bold"), bg=_BG2, fg=_WHITE).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))

        # Participant ID
        tk.Label(card, text="Participant ID:", font=(_MONO, 9), bg=_BG2, fg=_DIM).grid(row=1, column=0, sticky="w", pady=4)
        self.pid_var = tk.StringVar(value="P01")
        self.pid_entry = tk.Entry(card, textvariable=self.pid_var, font=(_MONO, 10), bg=_BG, fg=_WHITE, insertbackground=_WHITE, width=12)
        self.pid_entry.grid(row=1, column=1, sticky="w", padx=8, pady=4)

        # Condition (Mouse vs Gesture)
        tk.Label(card, text="Condition:", font=(_MONO, 9), bg=_BG2, fg=_DIM).grid(row=1, column=2, sticky="w", padx=(16, 0), pady=4)
        self.cond_var = tk.StringVar(value="gesture")
        cond_cb = ttk.Combobox(card, textvariable=self.cond_var, values=["gesture", "mouse"], state="readonly", width=10)
        cond_cb.grid(row=1, column=3, sticky="w", padx=8, pady=4)

        # Task Name
        tk.Label(card, text="Task:", font=(_MONO, 9), bg=_BG2, fg=_DIM).grid(row=2, column=0, sticky="w", pady=4)
        self.task_var = tk.StringVar(value="Task 1: Pointing")
        tasks = [
            "Task 1: Pointing",
            "Task 2: Target Clicking",
            "Task 3: Document Scrolling",
            "Task 4: Window / Tab Switching",
            "Task 5: Drag and Drop",
            "Free Exploration",
        ]
        task_cb = ttk.Combobox(card, textvariable=self.task_var, values=tasks, state="readonly", width=22)
        task_cb.grid(row=2, column=1, columnspan=2, sticky="w", padx=8, pady=4)

        # Trial Number
        tk.Label(card, text="Trial #:", font=(_MONO, 9), bg=_BG2, fg=_DIM).grid(row=2, column=2, sticky="e", pady=4)
        self.trial_var = tk.IntVar(value=1)
        trial_sp = ttk.Spinbox(card, from_=1, to=20, textvariable=self.trial_var, width=5)
        trial_sp.grid(row=2, column=3, sticky="w", padx=8, pady=4)

        # Telemetry Display Card
        telemetry = tk.Frame(main, bg=_BG2, padx=16, pady=14, highlightthickness=1, highlightbackground=_LINE)
        telemetry.pack(fill=tk.X, pady=(0, 14))

        t_row = tk.Frame(telemetry, bg=_BG2)
        t_row.pack(fill=tk.X)

        # Timer
        time_box = tk.Frame(t_row, bg=_BG2)
        time_box.pack(side=tk.LEFT, expand=True)
        tk.Label(time_box, text="ELAPSED TIME", font=(_MONO, 8), bg=_BG2, fg=_DIM).pack()
        self.time_lbl = tk.Label(time_box, text="0.00 s", font=(_MONO, 20, "bold"), bg=_BG2, fg=_WHITE)
        self.time_lbl.pack()

        # Path Length
        path_box = tk.Frame(t_row, bg=_BG2)
        path_box.pack(side=tk.LEFT, expand=True)
        tk.Label(path_box, text="PATH LENGTH", font=(_MONO, 8), bg=_BG2, fg=_DIM).pack()
        self.path_lbl = tk.Label(path_box, text="0 px", font=(_MONO, 20, "bold"), bg=_BG2, fg=_ACCENT2)
        self.path_lbl.pack()

        # Errors
        err_box = tk.Frame(t_row, bg=_BG2)
        err_box.pack(side=tk.LEFT, expand=True)
        tk.Label(err_box, text="ERRORS FLAGGED", font=(_MONO, 8), bg=_BG2, fg=_DIM).pack()
        self.err_lbl = tk.Label(err_box, text="0", font=(_MONO, 20, "bold"), bg=_BG2, fg=_WARN)
        self.err_lbl.pack()

        # Control Buttons
        btn_bar = tk.Frame(main, bg=_BG)
        btn_bar.pack(fill=tk.X, pady=(0, 12))

        self.start_btn = tk.Button(btn_bar, text="▶  START TRIAL", font=(_MONO, 11, "bold"),
                                   bg=_BG2, fg=_OK, activebackground=_LINE, activeforeground=_OK,
                                   bd=1, relief=tk.SOLID, padx=16, pady=10, cursor="hand2",
                                   command=self._toggle_trial)
        self.start_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 6))

        self.err_btn = tk.Button(btn_bar, text="+ FLAG ERROR", font=(_MONO, 10, "bold"),
                                 bg=_BG2, fg=_WARN, activebackground=_LINE, activeforeground=_WARN,
                                 bd=1, relief=tk.SOLID, padx=12, pady=10, cursor="hand2",
                                 state=tk.DISABLED, command=self._add_error)
        self.err_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=6)

        self.sus_btn = tk.Button(btn_bar, text="✎  SUS FORM", font=(_MONO, 10, "bold"),
                                 bg=_BG2, fg=_ACCENT2, activebackground=_LINE, activeforeground=_ACCENT2,
                                 bd=1, relief=tk.SOLID, padx=12, pady=10, cursor="hand2",
                                 command=self._open_sus)
        self.sus_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(6, 0))

        # Recent Results Log Box
        log_frame = tk.Frame(main, bg=_BG2, padx=12, pady=10, highlightthickness=1, highlightbackground=_LINE)
        log_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(log_frame, text="COMPLETED TRIALS (SAVED TO study_summary.csv)", font=(_MONO, 8, "bold"), bg=_BG2, fg=_DIM).pack(anchor="w", pady=(0, 4))

        self.log_text = tk.Text(log_frame, bg=_BG, fg=_WHITE, font=(_MONO, 8), bd=0, relief=tk.FLAT, height=8)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self._load_recent_summary()

    def _toggle_trial(self):
        if not self.logger.is_recording:
            # Start
            pid = self.pid_var.get().strip() or "P01"
            cond = self.cond_var.get()
            task = self.task_var.get()
            trial = int(self.trial_var.get())

            self.logger.start_trial(pid, cond, task, trial)
            self._timer_running = True
            self.start_btn.configure(text="⏹  END TRIAL", fg=_ACCENT)
            self.err_btn.configure(state=tk.NORMAL)
            self.err_lbl.configure(text="0")
            self._tick_timer()
        else:
            # End
            self._timer_running = False
            metrics = self.logger.end_trial()
            self.start_btn.configure(text="▶  START TRIAL", fg=_OK)
            self.err_btn.configure(state=tk.DISABLED)

            # Auto increment trial number
            self.trial_var.set(self.trial_var.get() + 1)

            # Format log entry
            log_line = (f"[{metrics.timestamp.split()[1]}] {metrics.participant_id} | {metrics.condition.upper()} | "
                        f"{metrics.task_name} (T{metrics.trial_num}) -> {metrics.duration_sec}s, "
                        f"{metrics.path_length_px}px, Ratio: {metrics.path_efficiency_ratio}, "
                        f"Jitter: {metrics.jitter_index}, Errors: {metrics.error_count}\n")
            self.log_text.insert(tk.END, log_line)
            self.log_text.see(tk.END)

            # Prompt to open SUS
            res = messagebox.askyesno(
                "Trial Saved",
                f"Trial recorded successfully!\n\n"
                f"Duration: {metrics.duration_sec:.2f} s\n"
                f"Path Efficiency: {metrics.path_efficiency_ratio:.2f}\n"
                f"Jitter Index: {metrics.jitter_index:.1f}\n"
                f"Errors: {metrics.error_count}\n\n"
                f"Open SUS Usability Questionnaire for {metrics.participant_id} now?"
            )
            if res:
                self._open_sus()

    def _add_error(self):
        count = self.logger.record_error()
        self.err_lbl.configure(text=str(count))

    def _tick_timer(self):
        if not self._timer_running or not self.logger.is_recording:
            return

        elapsed = time.time() - self.logger.start_time
        self.time_lbl.configure(text=f"{elapsed:.2f} s")

        # Record mouse position for kinematics
        self.logger.record_frame()
        dist = 0.0
        traj = self.logger._trajectory
        if len(traj) > 1:
            for i in range(1, len(traj)):
                dist += math.hypot(traj[i][1] - traj[i-1][1], traj[i][2] - traj[i-1][2])
        self.path_lbl.configure(text=f"{int(dist)} px")

        self.master.after(50, self._tick_timer)

    def _open_sus(self):
        try:
            from evaluation.sus_questionnaire import SUSQuestionnaire
            top = tk.Toplevel(self.master)
            sus = SUSQuestionnaire(top)
            # Pre-populate participant ID
            sus.pid_entry.delete(0, tk.END)
            sus.pid_entry.insert(0, self.pid_var.get().strip() or "P01")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open SUS Questionnaire: {e}")

    def _load_recent_summary(self):
        if not os.path.exists(self.logger.summary_csv):
            self.log_text.insert(tk.END, "No previous trials recorded yet.\n")
            return

        try:
            with open(self.logger.summary_csv, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                header = next(reader, None)
                rows = list(reader)[-8:]  # show last 8 trials
                for r in rows:
                    if len(r) >= 11:
                        self.log_text.insert(tk.END, f"{r[0]} | {r[1].upper()} | {r[2]} (T{r[3]}) -> {r[4]}s, Eff:{r[7]}, Err:{r[10]}\n")
            self.log_text.see(tk.END)
        except Exception:
            pass


if __name__ == "__main__":
    root = tk.Tk()
    app = TesterExperimentWindow(root)
    root.mainloop()
