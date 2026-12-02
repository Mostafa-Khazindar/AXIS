"""
evaluation/experiment_logger.py
───────────────────────────────
Tester & Participant Experiment Logging Suite for HCI User Studies.

Implements the experimental protocol described in the HCI Project Report:
  • Within-subject counterbalanced design (Gesture vs Mouse)
  • Guided tasks: Pointing, Target Clicking, Document Scrolling, Drag and Drop; manual Window Switching
  • Real-time kinematic metrics:
      - Task Completion Time (TCT in seconds)
      - Trajectory Path Length (pixels)
      - Straight-Line Distance & Path Efficiency Ratio (Actual / Straight)
      - Cursor speed-change proxy (mean absolute successive speed difference)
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
import re
import uuid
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
    path_efficiency_ratio: Optional[float] = None
    mean_speed_px_s: float = 0.0
    jitter_index: float = 0.0
    error_count: int = 0
    sample_count: int = 0
    dominant_gesture: str = "none"
    timestamp: str = ""
    outcome: str = "completed"
    auto_errors: int = 0
    manual_errors: int = 0
    trajectory_file: str = ""


class ExperimentLogger:
    """Thread-safe trial logger that tracks cursor kinematics and tester observations."""

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tester_logs_v2")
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
        self.auto_errors = 0
        self.manual_errors = 0
        self.ui_sampling = False
        self._latest_gesture = ("none", 0.0)
        self.path_length_live = 0.0

        # Trajectory samples: [(timestamp, x, y, gesture, confidence)]
        self._trajectory: List[Tuple[float, float, float, str, float]] = []

    def start_trial(self, participant_id: str, condition: str, task_name: str, trial_num: int):
        """Starts recording a new participant trial."""
        with self._lock:
            self.participant_id = participant_id.strip() or "P01"
            self.condition = condition
            self.task_name = task_name
            self.trial_num = trial_num
            self.start_time = time.perf_counter()
            self.error_count = 0
            self.auto_errors = self.manual_errors = 0
            self.path_length_live = 0.0
            self._latest_gesture = ("none", 0.0)
            self._trajectory.clear()
            self.is_recording = True

    def record_frame(self, x=None, y=None, gesture="none", confidence=0.0):
        """Existing AXIS hook: use frame metadata, not extra samples, in UI mode."""
        with self._lock:
            if not self.is_recording:
                return
            self._latest_gesture = (str(gesture or "none"), float(confidence))
            if self.ui_sampling:
                return
            if x is None or y is None:
                if not _HAS_PYAUTOGUI:
                    return
                x, y = pyautogui.position()
            self._append_sample(x, y)

    def _append_sample(self, x, y):
        x, y = float(x), float(y)
        if self._trajectory:
            prev = self._trajectory[-1]
            self.path_length_live += math.hypot(x-prev[1], y-prev[2])
        g, c = self._latest_gesture if self.condition == "gesture" else ("none", 0.0)
        self._trajectory.append((time.perf_counter(), x, y, g, c))

    def sample_cursor(self, x, y):
        with self._lock:
            if self.is_recording:
                self._append_sample(x, y)

    def record_error(self, automatic=False):
        with self._lock:
            if self.is_recording:
                self.error_count += 1
                if automatic:
                    self.auto_errors += 1
                else:
                    self.manual_errors += 1
            return self.error_count

    def end_trial(self, outcome="completed") -> TrialMetrics:
        """Stops recording, calculates kinematic metrics, and writes summary files."""
        with self._lock:
            if not self.is_recording:
                return TrialMetrics(self.participant_id, self.condition, self.task_name, self.trial_num)

            self.is_recording = False
            duration = max(time.perf_counter() - self.start_time, 0.001)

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

            efficiency = path_len / straight_line if straight_line > 1.0 else None
            mean_speed = (path_len / duration) if duration > 0 else 0.0
            jitter_index = float(np.mean(jitter_vals)) if jitter_vals else 0.0

            dominant_gesture = "none"
            if gesture_counts:
                # Exclude 'none' if other gestures exist
                non_none = {k: v for k, v in gesture_counts.items() if k != "none"}
                dominant_gesture = max(non_none, key=non_none.get) if non_none else "none"

            ts_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            clean_p = re.sub(r"[^A-Za-z0-9_-]", "_", self.participant_id)
            clean_task = self.task_name.split(":")[0].replace(" ", "_")
            traj_filename = f"{clean_p}_{self.condition}_{clean_task}_t{self.trial_num}_{uuid.uuid4().hex[:12]}.csv"
            traj_path = os.path.join(self.trials_dir, traj_filename)

            metrics = TrialMetrics(
                participant_id       = self.participant_id,
                condition            = self.condition,
                task_name            = self.task_name,
                trial_num            = self.trial_num,
                duration_sec         = round(duration, 3),
                path_length_px       = round(path_len, 1),
                straight_line_px     = round(straight_line, 1),
                path_efficiency_ratio= round(efficiency, 3) if efficiency is not None else None,
                mean_speed_px_s      = round(mean_speed, 1),
                jitter_index         = round(jitter_index, 2),
                error_count          = self.error_count,
                sample_count         = n,
                dominant_gesture     = dominant_gesture,
                timestamp            = ts_str,
                outcome              = outcome,
                auto_errors          = self.auto_errors,
                manual_errors        = self.manual_errors,
                trajectory_file      = traj_filename,
            )

            # Store trajectory before summary; propagate errors to the UI.
            with open(traj_path, "x", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["time_s", "cursor_x", "cursor_y", "gesture", "confidence"])
                for t, x, y, g, conf in self._trajectory:
                    writer.writerow([round(t-self.start_time, 4), int(x), int(y), g, round(conf, 2)])
            header = ["Participant_ID", "Condition", "Task", "Trial", "Duration_s",
                      "Path_Length_px", "Straight_Line_px", "Path_Efficiency_Ratio",
                      "Mean_Speed_px_s", "Jitter_Index", "Error_Count", "Sample_Count",
                      "Dominant_Gesture", "Timestamp", "Outcome", "Auto_Errors", "Manual_Errors", "Trajectory_File"]
            exists = os.path.isfile(self.summary_csv) and os.path.getsize(self.summary_csv) > 0
            if exists:
                with open(self.summary_csv, newline="", encoding="utf-8") as f:
                    if next(csv.reader(f), None) != header:
                        raise ValueError("Summary schema mismatch; use a new output folder.")
            with open(self.summary_csv, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not exists:
                    writer.writerow(header)
                writer.writerow([metrics.participant_id, metrics.condition, metrics.task_name, metrics.trial_num,
                                 metrics.duration_sec, metrics.path_length_px, metrics.straight_line_px,
                                 metrics.path_efficiency_ratio, metrics.mean_speed_px_s, metrics.jitter_index,
                                 metrics.error_count, metrics.sample_count, metrics.dominant_gesture,
                                 metrics.timestamp, metrics.outcome, metrics.auto_errors, metrics.manual_errors,
                                 metrics.trajectory_file])
            return metrics


class TesterExperimentWindow:
    """Guided HCI trials; identical geometry and completion rules for both conditions."""

    TASKS = ("Task 1: Pointing", "Task 2: Target Clicking", "Task 3: Document Scrolling",
             "Task 4: Window / Tab Switching", "Task 5: Drag and Drop", "Free Exploration")
    W, H = 640, 300
    HOME = (320, 150)
    TARGETS = ((110, 65), (530, 65), (530, 235), (110, 235))
    RADIUS = 24
    DWELL = 0.5
    TIMEOUT = 60.0

    def __init__(self, master, logger=None):
        self.master = master
        self.logger = logger or ExperimentLogger()
        self.master.title("AXIS - Guided HCI Evaluation")
        self.master.geometry("790x760")
        self.master.minsize(740, 690)
        self.master.configure(bg=_BG)
        self.master.protocol("WM_DELETE_WINDOW", self._close)
        self.state = "idle"
        self._after = None
        self._dwell_since = None
        self._dragging = False
        self._setup_ui()
        self._load_recent_summary()
        self._preview()

    def _setup_ui(self):
        main = tk.Frame(self.master, bg=_BG, padx=18, pady=12)
        main.pack(fill=tk.BOTH, expand=True)
        tk.Label(main, text="AXIS / GUIDED HCI EVALUATION", font=(_MONO, 15, "bold"), bg=_BG, fg=_ACCENT2).pack(anchor="w")
        tk.Label(main, text="Same tasks. Two input conditions. Measurable outcomes.", bg=_BG, fg=_DIM, font=(_MONO, 9)).pack(anchor="w", pady=(0,10))
        cfg = tk.Frame(main, bg=_BG2, padx=10, pady=8)
        cfg.pack(fill=tk.X)
        self.pid_var = tk.StringVar(value="P01")
        self.cond_var = tk.StringVar(value="mouse")
        self.task_var = tk.StringVar(value=self.TASKS[0])
        self.trial_var = tk.IntVar(value=1)
        def label(text, row, col):
            tk.Label(cfg, text=text, bg=_BG2, fg=_WHITE, font=(_MONO, 9)).grid(row=row, column=col, sticky="w", padx=4,pady=4)
        label("Participant",0,0); label("Condition",0,2); label("Task",1,0); label("Trial #",1,2)
        self.pid_entry = tk.Entry(cfg,textvariable=self.pid_var,width=12)
        self.cond_cb = ttk.Combobox(cfg,textvariable=self.cond_var,values=("mouse","gesture"),state="readonly",width=12)
        self.task_cb = ttk.Combobox(cfg,textvariable=self.task_var,values=self.TASKS,state="readonly",width=32)
        self.trial_sp = ttk.Spinbox(cfg,from_=1,to=999,textvariable=self.trial_var,width=6)
        for widget,r,c in [(self.pid_entry,0,1),(self.cond_cb,0,3),(self.task_cb,1,1),(self.trial_sp,1,3)]:
            widget.grid(row=r,column=c,sticky="w",padx=6,pady=4)
        self.task_cb.bind("<<ComboboxSelected>>",lambda e:self._preview())
        self.status = tk.StringVar()
        tk.Label(main,textvariable=self.status,wraplength=700,justify="left",anchor="w",bg=_BG,fg=_WHITE,font=(_MONO,10)).pack(fill=tk.X,pady=8)
        self.canvas = tk.Canvas(main,width=self.W,height=self.H,bg=_BG2,highlightthickness=1,highlightbackground=_LINE)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>",self._press)
        self.canvas.bind("<B1-Motion>",self._move)
        self.canvas.bind("<ButtonRelease-1>",self._release)
        self.canvas.bind("<MouseWheel>",self._wheel)
        self.canvas.bind("<Button-4>",self._wheel)
        self.canvas.bind("<Button-5>",self._wheel)
        telemetry=tk.Frame(main,bg=_BG2,pady=7); telemetry.pack(fill=tk.X,pady=8)
        self.time_lbl=tk.Label(telemetry,text="0.00 s",bg=_BG2,fg=_WHITE,font=(_MONO,17,"bold"))
        self.path_lbl=tk.Label(telemetry,text="0 px",bg=_BG2,fg=_ACCENT2,font=(_MONO,17,"bold"))
        self.err_lbl=tk.Label(telemetry,text="0",bg=_BG2,fg=_WARN,font=(_MONO,17,"bold"))
        for i,(name,w) in enumerate(zip(("ELAPSED TIME","CURSOR PATH","ERRORS"),(self.time_lbl,self.path_lbl,self.err_lbl))):
            telemetry.grid_columnconfigure(i,weight=1)
            tk.Label(telemetry,text=name,bg=_BG2,fg=_DIM,font=(_MONO,9)).grid(row=0,column=i)
            w.grid(row=1,column=i)
        bar=tk.Frame(main,bg=_BG); bar.pack(fill=tk.X)
        def button(text,cmd,fg):
            w=tk.Button(bar,text=text,command=cmd,bg=_BG2,fg=fg,activebackground=_LINE,activeforeground=fg,font=(_MONO,10,"bold"),padx=8,pady=7); w.pack(side=tk.LEFT,expand=True,fill=tk.X,padx=3); return w
        self.start_btn=button("START TRIAL",self._start,_OK)
        self.end_btn=button("COMPLETE",lambda:self._finish("completed_manual"),_ACCENT2)
        self.abort_btn=button("ABORT",self._abort,_ACCENT)
        self.err_btn=button("FLAG ERROR",lambda:self._error(False),_WARN)
        self.sus_btn=button("SUS FORM",self._open_sus,_WHITE)
        tk.Label(main,text="RECENT RESULTS / tester_logs_v2",bg=_BG,fg=_DIM,font=(_MONO,9)).pack(anchor="w",pady=(9,3))
        self.log_text=tk.Text(main,bg=_BG2,fg=_WHITE,font=(_MONO,9),height=4,bd=0,state="disabled")
        self.log_text.pack(fill=tk.BOTH,expand=True)
        self._controls(False)

    def _controls(self, busy):
        for w in (self.pid_entry,self.trial_sp): w.configure(state="disabled" if busy else "normal")
        for w in (self.cond_cb,self.task_cb): w.configure(state="disabled" if busy else "readonly")
        self.start_btn.configure(state="disabled" if busy else "normal")
        self.abort_btn.configure(state="normal" if busy else "disabled")
        self.err_btn.configure(state="normal" if self.state=="running" else "disabled")
        self.end_btn.configure(state="normal" if self.state=="running" and self.task in (3,5) else "disabled")
        self.sus_btn.configure(state="disabled" if busy else "normal")

    def _preview(self):
        if self.state!="idle": return
        self.canvas.delete("all")
        task=self.TASKS.index(self.task_var.get())
        instructions=("Pointing: hold the cursor over the target for 0.5 s.","Clicking: left-click the target once.","Scrolling: scroll until the highlighted row is aligned with the guide for 0.5 s.","Window switching: tester verifies external task and clicks COMPLETE.","Drag and drop: drag the square into the outlined target.","Free exploration: tester ends the task manually.")
        self.status.set(instructions[task]+" Press START TRIAL when ready.")
        self.canvas.create_text(self.W/2,self.H/2,text=instructions[task],fill=_DIM,font=(_MONO,11),width=550)

    def _start(self):
        if self.state!="idle" or self.logger.is_recording: return
        pid=self.pid_var.get().strip()
        try: trial=int(self.trial_var.get())
        except (ValueError,tk.TclError): trial=0
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}",pid) or not 1<=trial<=999:
            messagebox.showerror("Invalid setup","Enter a coded participant ID and trial number 1–999.",parent=self.master); return
        self.task=self.TASKS.index(self.task_var.get())
        self.target=self.TARGETS[(trial-1)%len(self.TARGETS)]
        self.state="armed"
        self._dwell_since=None
        self.time_lbl.configure(text="0.00 s"); self.path_lbl.configure(text="0 px"); self.err_lbl.configure(text="0")
        self._controls(True)
        self.canvas.delete("all")
        if self.task in (3,5):
            self._begin()
        else:
            x,y=self.HOME
            self.canvas.create_oval(x-30,y-30,x+30,y+30,outline=_ACCENT2,width=3)
            self.canvas.create_text(x,y,text="HOME",fill=_ACCENT2,font=(_MONO,10,"bold"))
            self.status.set("Move the cursor into HOME and hold for 0.5 s. Timing starts automatically.")
        self._tick()

    def _begin(self):
        self.logger.ui_sampling=True
        self.logger.start_trial(self.pid_var.get(),self.cond_var.get(),self.task_var.get(),int(self.trial_var.get()))
        self.state="running"
        self._dwell_since=None
        self._dragging=False
        self.scroll_offset=0
        self.drag_pos=self.HOME
        self._controls(True)
        self._draw_task()
        self.logger.sample_cursor(*self._pointer(screen=True))

    def _draw_task(self):
        self.canvas.delete("all")
        x,y=self.target; r=self.RADIUS
        if self.task in (0,1):
            self.canvas.create_oval(x-r,y-r,x+r,y+r,fill=_ACCENT2,outline=_WHITE,width=2)
            self.canvas.create_text(x,y,text="+",fill=_BG,font=(_MONO,18,"bold"))
            self.status.set("Hold over the target for 0.5 s." if self.task==0 else "Left-click the target. Missed clicks count as errors.")
        elif self.task==2:
            self._draw_scroll()
            self.status.set("Scroll down to align TARGET 12 with the cyan guide. Hold for 0.5 s.")
        elif self.task==4:
            self.canvas.create_rectangle(x-38,y-38,x+38,y+38,outline=_ACCENT2,width=3,dash=(5,3))
            dx,dy=self.drag_pos
            self.drag_item=self.canvas.create_rectangle(dx-19,dy-19,dx+19,dy+19,fill=_ACCENT,outline=_WHITE,width=2)
            self.status.set("Drag the pink square into the outlined target and release.")
        else:
            self.canvas.create_text(self.W/2,self.H/2,text="External / manual trial\nTester: press COMPLETE when verified.",fill=_WHITE,font=(_MONO,13),justify="center")
            self.status.set("Manual completion; analyze separately from automatic tasks.")

    def _draw_scroll(self):
        self.canvas.delete("all")
        for i in range(20):
            y=20+i*44-self.scroll_offset
            if -30<y<self.H+30:
                self.canvas.create_rectangle(35,y-17,self.W-35,y+17,fill=_ACCENT2 if i==11 else _LINE,outline="")
                self.canvas.create_text(55,y,anchor="w",text="TARGET 12" if i==11 else f"Document item {i+1:02d}",fill=_BG if i==11 else _WHITE,font=(_MONO,11))
        self.canvas.create_line(10,150,self.W-10,150,fill=_ACCENT2,width=2,dash=(5,3))

    def _pointer(self,screen=False):
        x,y=self.canvas.winfo_pointerxy()
        return (x,y) if screen else (x-self.canvas.winfo_rootx(),y-self.canvas.winfo_rooty())

    def _inside(self,x,y,center,r):
        return math.hypot(x-center[0],y-center[1])<=r

    def _held(self,condition,now):
        if not condition: self._dwell_since=None; return False
        if self._dwell_since is None: self._dwell_since=now
        return now-self._dwell_since>=self.DWELL

    def _tick(self):
        self._after=None
        if self.state not in ("armed","running"): return
        now=time.perf_counter(); x,y=self._pointer()
        if self.state=="armed":
            if self._held(self._inside(x,y,self.HOME,30),now): self._begin()
        else:
            elapsed=now-self.logger.start_time
            self.logger.sample_cursor(*self._pointer(screen=True))
            self.time_lbl.configure(text=f"{elapsed:.2f} s")
            self.path_lbl.configure(text=f"{self.logger.path_length_live:.0f} px")
            if elapsed>=self.TIMEOUT and self.task!=5: self._finish("timeout"); return
            if self.task==0 and self._held(self._inside(x,y,self.target,self.RADIUS),now): self._finish(); return
            if self.task==2 and self._held(abs(20+11*44-self.scroll_offset-150)<=22,now): self._finish(); return
        if self.state in ("armed","running"): self._after=self.master.after(50,self._tick)

    def _press(self,e):
        if self.state!="running": return
        if self.task==1:
            if self._inside(e.x,e.y,self.target,self.RADIUS): self._finish()
            else: self._error(True)
        elif self.task==4:
            dx,dy=self.drag_pos
            if abs(e.x-dx)<=19 and abs(e.y-dy)<=19:
                self._dragging=True; self._drag_offset=(dx-e.x,dy-e.y)
            else: self._error(True)

    def _move(self,e):
        if self.state=="running" and self.task==4 and self._dragging:
            x=max(19,min(self.W-19,e.x+self._drag_offset[0])); y=max(19,min(self.H-19,e.y+self._drag_offset[1]))
            self.drag_pos=(x,y); self.canvas.coords(self.drag_item,x-19,y-19,x+19,y+19)

    def _release(self,e):
        if self.state!="running" or self.task!=4 or not self._dragging: return
        self._move(e); self._dragging=False
        x,y=self.drag_pos; tx,ty=self.target
        if abs(x-tx)<=19 and abs(y-ty)<=19: self._finish()
        else:
            self._error(True); self.drag_pos=self.HOME; self._draw_task()

    def _wheel(self,e):
        if self.state!="running" or self.task!=2: return
        delta=getattr(e,"delta",0)
        step=(-1 if delta>0 else 1) if delta else (-1 if getattr(e,"num",0)==4 else 1)
        self.scroll_offset=max(0,min(600,self.scroll_offset+step*22))
        self._draw_scroll()

    def _error(self,auto):
        self.err_lbl.configure(text=str(self.logger.record_error(automatic=auto)))

    def _stop_timer(self):
        if self._after is not None:
            self.master.after_cancel(self._after); self._after=None

    def _finish(self,outcome="completed"):
        if self.state!="running": return
        self._stop_timer(); self.state="idle"
        self.logger.sample_cursor(*self._pointer(screen=True))
        try:
            m=self.logger.end_trial(outcome)
        except Exception as exc:
            self.status.set("SAVE FAILED: trial not confirmed in summary.")
            messagebox.showerror("Save failed",str(exc),parent=self.master)
            self._controls(False); return
        finally:
            self.logger.ui_sampling=False
        self.time_lbl.configure(text=f"{m.duration_sec:.2f} s"); self.path_lbl.configure(text=f"{m.path_length_px:.0f} px")
        self.status.set(f"Saved: {m.outcome} | {m.duration_sec:.2f} s | {m.error_count} errors. Review results before next trial.")
        self.canvas.delete("all"); self.canvas.create_text(self.W/2,self.H/2,text=m.outcome.upper(),fill=_OK if m.outcome.startswith("completed") else _WARN,font=(_MONO,20,"bold"))
        self.trial_var.set(min(999,m.trial_num+1)); self._controls(False); self._load_recent_summary()

    def _abort(self):
        if self.state=="running": self._finish("aborted")
        elif self.state=="armed":
            self._stop_timer(); self.state="idle"; self._controls(False); self._preview()

    def _close(self):
        self._abort(); self.master.destroy()

    def _open_sus(self):
        try:
            from evaluation.sus_questionnaire import SUSQuestionnaire
            top=tk.Toplevel(self.master); sus=SUSQuestionnaire(top)
            sus.pid_entry.delete(0,tk.END); sus.pid_entry.insert(0,self.pid_var.get().strip() or "P01")
        except Exception as e: messagebox.showerror("SUS Error",str(e),parent=self.master)

    def _load_recent_summary(self):
        self.log_text.configure(state="normal"); self.log_text.delete("1.0",tk.END)
        try:
            with open(self.logger.summary_csv,encoding="utf-8",newline="") as f: rows=list(csv.DictReader(f))[-8:]
            for r in rows:
                self.log_text.insert(tk.END,f"{r['Participant_ID']} | {r['Condition']} | {r['Task']} T{r['Trial']} | {r['Duration_s']}s | {r['Outcome']} | errors {r['Error_Count']}\n")
        except FileNotFoundError: self.log_text.insert(tk.END,"No trials recorded yet.\n")
        except Exception as e: self.log_text.insert(tk.END,f"Cannot read summary: {e}\n")
        self.log_text.see(tk.END); self.log_text.configure(state="disabled")


if __name__ == "__main__":
    root=tk.Tk()
    TesterExperimentWindow(root)
    root.mainloop()
