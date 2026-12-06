
import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import cv2
from PIL import Image, ImageTk
import time
import math
import os
import json
from collections import deque
from enum import Enum

# ── backend modules ─────────────────────────────────────────────────

try:
    from .tracker import HandTracker
    _HAS_TRACKER = True
except ImportError:
    import traceback
    traceback.print_exc()
    _HAS_TRACKER = False

try:
    from .actions import ActionExecutor
    _HAS_EXECUTOR = True
except ImportError:
    _HAS_EXECUTOR = False

try:
    from .logger import SessionLogger
    _HAS_LOGGER = True
except ImportError:
    _HAS_LOGGER = False

from .diagnostics import emit as emit_diagnostic


# ── Enums ─────────────────────────────────────────────────────────────────────

class GestureType(str, Enum):
    NONE          = "none"
    OPEN_PALM     = "open_palm"
    FIST          = "fist"
    POINT         = "point"
    PEACE         = "peace"
    PINCH         = "pinch"
    OK_SIGN       = "ok_sign"
    THUMBS_UP     = "thumbs_up"


class ActionType(str, Enum):
    NONE          = "none"
    MOVE_MOUSE    = "move_mouse"
    LEFT_CLICK    = "left_click"
    RIGHT_CLICK   = "right_click"
    SCROLL_MODE   = "scroll_mode"
    ZOOM_MODE     = "zoom_mode"
    SWITCH_WINDOW = "switch_window"
    CONFIRM       = "confirm"
    DRAG          = "drag"


# ── Config manager ────────────────────────────────────────────────────────────

class ConfigurationManager:
    _CONFIG_FILE = "axis_config.json"

    _DEFAULTS = {
        "camera_index":               0,
        "camera_width":               640,
        "camera_height":              480,
        "max_hands":                  1,
        "detection_confidence":       0.50,
        "tracking_confidence":        0.50,
        "gesture_confidence_threshold": 0.72,
        "mouse_control_enabled":      True,
        "mouse_smoothing":            0.35,
        "cursor_smoothing_mode":      "adaptive_ema",
        "click_cooldown":             0.50,
        "hold_frames":                4,
        "brightness":                 0,
        "contrast":                   1.0,
        "show_landmarks":             True,
        "show_fps":                   True,
        "show_bounding_box":          True,
        "mirror_display":             True,
        "action_execution_enabled":   False,
        "gesture_mappings":           {},
    }

    _DEFAULT_MAPPINGS = {
        GestureType.OPEN_PALM.value:     ActionType.MOVE_MOUSE.value,
        GestureType.FIST.value:          ActionType.LEFT_CLICK.value,
        GestureType.POINT.value:         ActionType.RIGHT_CLICK.value,
        GestureType.PEACE.value:         ActionType.SCROLL_MODE.value,
        GestureType.PINCH.value:         ActionType.ZOOM_MODE.value,
        GestureType.THUMBS_UP.value:     ActionType.SWITCH_WINDOW.value,
        GestureType.OK_SIGN.value:       ActionType.CONFIRM.value,
    }

    def __init__(self, path: str = None):
        self.path = path or self._CONFIG_FILE
        self.settings: dict = {}
        self.reset_to_defaults()

    def reset_to_defaults(self):
        self.settings = {**self._DEFAULTS, "gesture_mappings": dict(self._DEFAULT_MAPPINGS)}

    def load_settings(self) -> bool:
        if not os.path.exists(self.path):
            return False
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged = {**self._DEFAULTS, **data}
            if not merged.get("gesture_mappings"):
                merged["gesture_mappings"] = dict(self._DEFAULT_MAPPINGS)
            self.settings = merged
            return True
        except Exception:
            return False

    def save_settings(self) -> bool:
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
            return True
        except Exception:
            return False

    def get(self, key: str, default=None):
        return self.settings.get(key, default)

    def set(self, key: str, value):
        self.settings[key] = value

    def get_mappings(self) -> dict:
        return self.settings.get("gesture_mappings", {})

    def set_mapping(self, gesture: str, action: str):
        self.settings.setdefault("gesture_mappings", {})[gesture] = action


# ── Visual language ───────────────────────────────────────────────────────────
# Full-bleed video with a floating HUD instead of a boxed control panel.
# The ring communicates the live gesture's confidence — gestures fire the
# instant they're detected, with no hold-to-confirm delay. Gesture name,
# confidence, FPS and latency all live in this floating HUD now — nothing
# is burned into the camera frame itself.

_BG      = "#08080a"
_BG2     = "#131318"
_LINE    = "#26262e"
_ACCENT  = "#ff4d6d"   # primary — gesture confidence
_ACCENT2 = "#5eead4"   # secondary — accents (sparkline, section headers, menu)
_WHITE   = "#e5e5ea"
_DIM     = "#6b7280"
_WARN    = "#fbbf24"
_OK      = "#34d399"

_MONO = "Consolas"

_DRAWER_W = 340


class UserInterface:

    def __init__(self):
        self.config  = ConfigurationManager()
        self.config.load_settings()

        self.mappings: dict = dict(self.config.get_mappings())

        # Runtime state
        self.is_tracking = False
        self.tracker     = None
        self.executor    = (
            ActionExecutor(
                smoothing=self.config.get("mouse_smoothing", 0.35),
                click_cooldown=self.config.get("click_cooldown", 0.50),
                smoothing_mode=self.config.get("cursor_smoothing_mode", "adaptive_ema"),
            )
            if _HAS_EXECUTOR else None
        )
        # Action dispatch is keyed to the tracker instance and its monotonically
        # increasing frame id.  This is intentionally separate from rendering:
        # the UI may poll faster than the camera produces new frames.
        self._last_action_tracker  = None
        self._last_action_frame_id = None
        # Clicks are one-shot per movement-armed gesture episode.  This state
        # is owned by the UI because it already receives confirmed gestures,
        # mappings, frame gating, and lifecycle transitions.
        self._click_armed = False
        self._drag_anchor = None
        self._fist_drag_active = False
        self._closing_intent_latched = False
        self._closing_intent_streak = 0
        self._closing_intent_release_streak = 0

        self.current_gesture     = GestureType.NONE   # latest detection — drives the action
        self.current_confidence  = 0.0
        self.current_action      = ActionType.NONE
        self.fps                 = 0.0
        self.latency_ms          = 0.0
        self._fps_hist           = deque(maxlen=50)

        self._drawer_x    = 0        # 0 = closed, -_DRAWER_W = open
        self._drawer_open = False
        self._idle_running = False
        self._idle_angle   = 0.0

        # Session logger
        self._logger       = SessionLogger() if _HAS_LOGGER else None
        self._logging      = False

        self._build_gui()
        self._show_placeholder()

    # ── GUI construction ──────────────────────────────────────────────────────

    def _build_gui(self):
        self.root = tk.Tk()
        self.root.title("AXIS")
        self.root.geometry("1180x760")
        self.root.minsize(860, 560)
        self.root.configure(bg=_BG)

        self._apply_styles()

        # Full-bleed video surface — everything else floats on top of it.
        self.canvas = tk.Canvas(self.root, bg="#000000", highlightthickness=0)
        self.canvas.place(relx=0, rely=0, relwidth=1, relheight=1)

        self._build_mark()
        self._build_stat_badge()
        self._build_ring()
        self._build_dock()
        self._build_drawer()

        self._set_badge_visible(self._show_fps.get())

        self.root.protocol("WM_DELETE_WINDOW", self._quit)

    def _build_mark(self):
        mark = tk.Frame(self.root, bg=_BG2)
        mark.place(x=16, y=14)
        self.status_dot = tk.Label(mark, text="●", bg=_BG2, fg=_DIM, font=(_MONO, 11))
        self.status_dot.pack(side=tk.LEFT, padx=(12, 6), pady=8)
        tk.Label(mark, text="AXIS", bg=_BG2, fg=_WHITE, font=(_MONO, 13, "bold"))\
            .pack(side=tk.LEFT, padx=(0, 14), pady=8)

    def _build_stat_badge(self):
        self.stat_badge = tk.Frame(self.root, bg=_BG2)
        self._badge_place = dict(relx=1.0, x=-16, y=14, anchor="ne")
        self.stat_badge.place(**self._badge_place)

        row = tk.Frame(self.stat_badge, bg=_BG2)
        row.pack(padx=12, pady=(8, 2))
        self.fps_lbl = tk.Label(row, text="FPS —", bg=_BG2, fg=_WHITE, font=(_MONO, 9, "bold"))
        self.fps_lbl.pack(side=tk.LEFT)
        tk.Label(row, text="   ", bg=_BG2).pack(side=tk.LEFT)
        self.lat_lbl = tk.Label(row, text="— ms", bg=_BG2, fg=_DIM, font=(_MONO, 9))
        self.lat_lbl.pack(side=tk.LEFT)

        self.spark = tk.Canvas(self.stat_badge, width=96, height=22, bg=_BG2, highlightthickness=0)
        self.spark.pack(padx=12, pady=(0, 8))

    def _set_badge_visible(self, visible: bool):
        if visible:
            self.stat_badge.place(**self._badge_place)
        else:
            self.stat_badge.place_forget()

    def _build_ring(self):
        self.ring = tk.Canvas(self.root, width=150, height=150, bg=_BG2, highlightthickness=0)
        self.ring.place(relx=0.5, rely=1.0, y=-70, anchor="s")
        self._draw_ring()

    def _build_dock(self):
        dock = tk.Frame(self.root, bg=_BG2)
        dock.place(relx=0.5, rely=1.0, y=-14, anchor="s")

        self.start_btn   = self._dock_toggle(dock, "TRACK",   self._toggle_tracking)
        self._dock_sep(dock)
        self.actions_btn = self._dock_toggle(dock, "ACTIONS", self._toggle_actions)
        self._dock_sep(dock)
        self.log_btn     = self._dock_toggle(dock, "LOG",     self._toggle_logging, glyph="◉")
        self._dock_sep(dock)
        self.test_btn    = self._dock_toggle(dock, "TEST",    self._launch_experiment, glyph="⚑")
        self._dock_sep(dock)
        self.sus_btn     = self._dock_toggle(dock, "SUS",     self._launch_sus, glyph="✎")
        self._dock_sep(dock)
        self.guide_btn   = self._dock_toggle(dock, "GUIDE",   self._show_guide, glyph="?")
        self._dock_sep(dock)
        self.menu_btn    = self._dock_toggle(dock, "MENU",    self._toggle_drawer, glyph="≡")

    def _dock_toggle(self, parent, text, command, glyph="○"):
        lbl = tk.Label(parent, text=f"{glyph}  {text}", bg=_BG2, fg=_DIM,
                        font=(_MONO, 10, "bold"), padx=16, pady=10, cursor="hand2")
        lbl.pack(side=tk.LEFT)
        lbl.bind("<Button-1>", lambda e: command())
        return lbl

    def _dock_sep(self, parent):
        tk.Frame(parent, bg=_LINE, width=1).pack(side=tk.LEFT, fill=tk.Y, pady=8)

    # ── Slide-out drawer (mappings + settings) ────────────────────────────────

    def _build_drawer(self):
        self.drawer = tk.Frame(self.root, bg=_BG2)
        self.drawer.place(relx=1.0, x=0, y=0, width=_DRAWER_W, relheight=1.0)

        header = tk.Frame(self.drawer, bg=_BG2)
        header.pack(fill=tk.X)
        tk.Label(header, text="MENU", bg=_BG2, fg=_WHITE, font=(_MONO, 11, "bold"))\
            .pack(side=tk.LEFT, padx=16, pady=14)
        close = tk.Label(header, text="×", bg=_BG2, fg=_DIM, font=(_MONO, 16), cursor="hand2")
        close.pack(side=tk.RIGHT, padx=16)
        close.bind("<Button-1>", lambda e: self._toggle_drawer())
        self._rule(self.drawer)

        canvas = tk.Canvas(self.drawer, bg=_BG2, highlightthickness=0)
        sb     = ttk.Scrollbar(self.drawer, orient="vertical", command=canvas.yview)
        inner  = tk.Frame(canvas, bg=_BG2)

        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw", width=_DRAWER_W - 16)
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self._build_mappings_section(inner)
        self._build_settings_section(inner)

        self._rule(self.drawer)
        footer = tk.Frame(self.drawer, bg=_BG2)
        footer.pack(fill=tk.X)
        self._text_btn(footer, "SAVE",  self._save).pack(side=tk.LEFT, expand=True, fill=tk.X, pady=10)
        self._text_btn(footer, "RESET", self._reset).pack(side=tk.LEFT, expand=True, fill=tk.X, pady=10)
        self._text_btn(footer, "QUIT",  self._quit).pack(side=tk.LEFT, expand=True, fill=tk.X, pady=10)

    def _toggle_drawer(self):
        self._drawer_open = not self._drawer_open
        target = -_DRAWER_W if self._drawer_open else 0
        self.menu_btn.configure(fg=_ACCENT2 if self._drawer_open else _DIM)
        self._animate_drawer(target)

    def _animate_drawer(self, target: int):
        diff = target - self._drawer_x
        if abs(diff) < 6:
            self._drawer_x = target
            self.drawer.place_configure(x=target)
            return
        self._drawer_x += diff * 0.35
        self.drawer.place_configure(x=int(self._drawer_x))
        self.root.after(15, lambda: self._animate_drawer(target))

    # ── Small style helpers ──────────────────────────────────────────────────

    def _rule(self, parent):
        tk.Frame(parent, bg=_LINE, height=1).pack(fill=tk.X)

    def _text_btn(self, parent, text: str, command) -> tk.Label:
        lbl = tk.Label(parent, text=text, bg=_BG2, fg=_DIM,
                        font=(_MONO, 9, "bold"), cursor="hand2")
        lbl.bind("<Button-1>", lambda e: command())
        lbl.bind("<Enter>", lambda e: lbl.configure(fg=_ACCENT))
        lbl.bind("<Leave>", lambda e: lbl.configure(fg=_DIM))
        return lbl

    def _flat_btn(self, fg: str) -> dict:
        return dict(
            bg=_BG2, fg=fg, activebackground=_LINE, activeforeground=fg,
            font=(_MONO, 10, "bold"), bd=0, relief=tk.FLAT,
            highlightthickness=1, highlightbackground=_LINE, highlightcolor=_LINE,
            cursor="hand2",
        )

    def _section(self, parent, text: str):
        tk.Label(parent, text=text, bg=_BG2, fg=_ACCENT2,
                  font=(_MONO, 9, "bold")).pack(anchor="w", padx=16, pady=(16, 4))
        tk.Frame(parent, bg=_LINE, height=1).pack(fill=tk.X, padx=16, pady=(0, 6))

    def _apply_styles(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TFrame",       background=_BG2)
        s.configure("TCheckbutton", background=_BG2, foreground=_WHITE, font=(_MONO, 9))
        s.map("TCheckbutton", background=[("active", _BG2)])
        s.configure("TScale",       background=_BG2, troughcolor=_LINE)
        s.configure("TSpinbox",     font=(_MONO, 9), fieldbackground=_BG,
                    background=_BG, foreground=_WHITE, arrowcolor=_WHITE, bordercolor=_LINE)
        s.configure("TCombobox",    font=(_MONO, 9), fieldbackground=_BG,
                    background=_BG, foreground=_WHITE, arrowcolor=_WHITE)
        s.map("TCombobox", fieldbackground=[("readonly", _BG)],
              foreground=[("readonly", _WHITE)])
        s.configure("Vertical.TScrollbar", background=_BG2, troughcolor=_BG2,
                    bordercolor=_BG2, arrowcolor=_DIM)

    # ── Mappings section ──────────────────────────────────────────────────────

    def _build_mappings_section(self, parent):
        self._section(parent, "GESTURE → ACTION")

        self._mapping_vars: dict[str, tk.StringVar] = {}
        action_values = [a.value for a in ActionType]

        for gesture in GestureType:
            if gesture == GestureType.NONE:
                continue
            row = tk.Frame(parent, bg=_BG2)
            row.pack(fill=tk.X, pady=2, padx=16)

            label = gesture.value.replace("_", " ").upper()
            tk.Label(row, text=label, bg=_BG2, fg=_WHITE, font=(_MONO, 9),
                      width=13, anchor="w").pack(side=tk.LEFT)

            current = self.mappings.get(gesture.value, ActionType.NONE.value)
            var = tk.StringVar(value=current)
            self._mapping_vars[gesture.value] = var

            cb = ttk.Combobox(row, textvariable=var, values=action_values,
                              state="readonly", width=15)
            cb.pack(side=tk.LEFT, padx=4)
            cb.bind("<<ComboboxSelected>>",
                    lambda e, g=gesture.value: self._on_mapping_changed(g))

    def _on_mapping_changed(self, gesture: str):
        action = self._mapping_vars[gesture].get()
        self.mappings[gesture] = action
        self.config.set_mapping(gesture, action)

    # ── Settings section ──────────────────────────────────────────────────────

    def _build_settings_section(self, parent):
        # ── Camera ────────────────────────────────────────────────────────────
        self._section(parent, "CAMERA")
        tk.Label(parent, text="Index", bg=_BG2, fg=_DIM, font=(_MONO, 9)).pack(anchor="w", padx=16)
        self._cam_idx = tk.IntVar(value=self.config.get("camera_index", 0))
        ttk.Spinbox(parent, from_=0, to=9, textvariable=self._cam_idx, width=5)\
            .pack(anchor="w", padx=16, pady=(2, 4))

        # ── Detection ─────────────────────────────────────────────────────────
        self._section(parent, "DETECTION")
        self._det_conf   = self._slider(parent, "Detection confidence",   "detection_confidence",   0.10, 1.0)
        self._trk_conf   = self._slider(parent, "Tracking confidence",    "tracking_confidence",    0.10, 1.0)
        self._gest_conf  = self._slider(parent, "Gesture threshold",      "gesture_confidence_threshold", 0.30, 1.0)
        self._hold_frames= self._slider(parent, "Hold-to-confirm frames", "hold_frames", 1.0, 15.0)

        # ── Mouse ─────────────────────────────────────────────────────────────
        self._section(parent, "MOUSE")
        self._mouse_en   = tk.BooleanVar(value=self.config.get("mouse_control_enabled", True))
        ttk.Checkbutton(parent, text="Enable mouse control", variable=self._mouse_en)\
            .pack(anchor="w", padx=16, pady=(0, 4))

        self._smoothing  = self._slider(parent, "Smoothing (0=fast, 1=slow)", "mouse_smoothing",  0.0, 0.95)
        self._smoothing_mode = tk.StringVar(value=self.config.get("cursor_smoothing_mode", "adaptive_ema"))
        self._click_cd   = self._slider(parent, "Click cooldown (s)",         "click_cooldown",   0.1, 2.0)

        # ── Display ───────────────────────────────────────────────────────────
        self._section(parent, "DISPLAY")
        self._show_lm    = tk.BooleanVar(value=self.config.get("show_landmarks",   True))
        self._show_fps   = tk.BooleanVar(value=self.config.get("show_fps",         True))
        self._show_bbox  = tk.BooleanVar(value=self.config.get("show_bounding_box",True))
        self._mirror     = tk.BooleanVar(value=self.config.get("mirror_display",   True))

        for text, var in [
            ("Landmarks",         self._show_lm),
            ("FPS / latency HUD", self._show_fps),
            ("Tracking frame",    self._show_bbox),
            ("Mirror",            self._mirror),
        ]:
            ttk.Checkbutton(parent, text=text, variable=var).pack(anchor="w", padx=16)

        tk.Button(parent, text="APPLY", command=self._apply_settings,
                  **self._flat_btn(_ACCENT)).pack(pady=16, padx=16, fill=tk.X, ipady=5)

    def _slider(self, parent, label: str, key: str, lo: float, hi: float) -> tk.DoubleVar:
        tk.Label(parent, text=label, bg=_BG2, fg=_DIM, font=(_MONO, 9)).pack(anchor="w", padx=16)
        var = tk.DoubleVar(value=self.config.get(key, (lo + hi) / 2))
        ttk.Scale(parent, from_=lo, to=hi, variable=var, orient="horizontal")\
            .pack(fill=tk.X, padx=16, pady=(0, 6))
        return var

    def _apply_settings(self):
        self.config.set("camera_index",               self._cam_idx.get())
        self.config.set("detection_confidence",       round(self._det_conf.get(),  2))
        self.config.set("tracking_confidence",        round(self._trk_conf.get(),  2))
        self.config.set("gesture_confidence_threshold", round(self._gest_conf.get(), 2))
        self.config.set("hold_frames",                int(round(self._hold_frames.get())))
        self.config.set("mouse_control_enabled",      self._mouse_en.get())
        self.config.set("mouse_smoothing",            round(self._smoothing.get(), 2))
        self.config.set("cursor_smoothing_mode",      self._smoothing_mode.get())
        self.config.set("click_cooldown",             round(self._click_cd.get(),  2))
        self.config.set("show_landmarks",             self._show_lm.get())
        self.config.set("show_fps",                   self._show_fps.get())
        self.config.set("show_bounding_box",          self._show_bbox.get())
        self.config.set("mirror_display",             self._mirror.get())

        self._set_badge_visible(self._show_fps.get())

        if self.tracker and hasattr(self.tracker, "_recognizer"):
            self.tracker._recognizer.hold_frames = int(round(self._hold_frames.get()))

        if self.executor:
            self.executor.update_settings(
                smoothing      = self._smoothing.get(),
                click_cooldown = self._click_cd.get(),
                smoothing_mode = self._smoothing_mode.get(),
            )
        messagebox.showinfo("Settings", "Settings applied.")

    # ── Tracking control ──────────────────────────────────────────────────────

    def _toggle_tracking(self):
        if self.is_tracking:
            self._stop_tracking()
        else:
            self._start_tracking()

    def _start_tracking(self):
        if not _HAS_TRACKER:
            messagebox.showerror("Missing module",
                "Tracker module not found.\n"
                "Make sure the axis package is intact.")
            return

        cfg = self.config
        self.tracker = HandTracker(
            camera_index        = cfg.get("camera_index",     0),
            camera_width        = cfg.get("camera_width",     1280),
            camera_height       = cfg.get("camera_height",    720),
            detection_conf      = cfg.get("detection_confidence", 0.70),
            tracking_conf       = cfg.get("tracking_confidence",  0.50),
            gesture_conf_thresh = cfg.get("gesture_confidence_threshold", 0.72),
            hold_frames         = cfg.get("hold_frames",          4),
        )

        if not self.tracker.start():
            messagebox.showerror("Camera Error",
                "Could not open the webcam.\n"
                "Try a different Camera Index in the menu.")
            self.tracker = None
            return

        # A restarted tracker has a fresh frame-id sequence.  Reset dispatch
        # state so frame 0 from the new tracker is eligible again.
        self._last_action_tracker  = self.tracker
        self._last_action_frame_id = None
        self._last_rendered_fid    = -1
        self._click_armed          = False
        self._reset_drag_state()
        self._reset_closing_intent()

        self._stop_idle()
        self.is_tracking = True
        self.start_btn.configure(text="●  TRACK", fg=_OK)
        self.status_dot.configure(fg=_OK)
        self._update_live()

    def _stop_tracking(self):
        self.is_tracking = False
        if self.tracker:
            self.tracker.stop()
            self.tracker = None
        if self.executor:
            release_fn = getattr(self.executor, "release_drag", None)
            if callable(release_fn):
                release_fn()
            self.executor.enabled = False
            self.actions_btn.configure(text="○  ACTIONS", fg=_DIM)
        self._last_action_tracker  = None
        self._last_action_frame_id = None
        self._click_armed          = False
        self._reset_drag_state()
        self._reset_closing_intent()
        self.start_btn.configure(text="○  TRACK", fg=_DIM)
        self.status_dot.configure(fg=_DIM)
        self._reset_status()
        self._show_placeholder()

    # ── Live update loop ──────────────────────────────────────────────────────

    _CLOSING_CURL_THRESHOLD = 0.65  # radians; initial experimental value
    _CLOSING_MIN_FINGERS = 2
    _CLOSING_RELEASE_THRESHOLD = 0.55  # radians; allows natural relaxed open-palm curl (~0.43-0.51 rad) while still blocking half-curled transitions
    _CLOSING_RELEASE_MAX_FINGERS = 1
    _CLOSING_RELEASE_FRAMES = 2
    _DRAG_MOVE_THRESHOLD = 0.035

    def _reset_drag_state(self):
        self._drag_anchor = None
        self._fist_drag_active = False

    @staticmethod
    def _finger_curl_angles(landmarks):
        """Return non-thumb MCP-PIP-TIP curl angles, or None if invalid."""
        if landmarks is None or len(landmarks) != 21:
            return None

        angles = []
        # MediaPipe finger triplets: index, middle, ring, pinky.
        for mcp, pip, tip in ((5, 6, 8), (9, 10, 12),
                              (13, 14, 16), (17, 18, 20)):
            try:
                v1 = np.asarray(landmarks[pip], dtype=float) - np.asarray(landmarks[mcp], dtype=float)
                v2 = np.asarray(landmarks[tip], dtype=float) - np.asarray(landmarks[pip], dtype=float)
                norm1 = float(np.linalg.norm(v1))
                norm2 = float(np.linalg.norm(v2))
                if norm1 <= 1e-9 or norm2 <= 1e-9:
                    return None
                cosine = float(np.clip(np.dot(v1, v2) / (norm1 * norm2), -1.0, 1.0))
                angle = math.acos(cosine)
                if not math.isfinite(angle):
                    return None
                angles.append(angle)
            except (TypeError, ValueError, IndexError):
                return None
        return tuple(angles)

    def _reset_closing_intent(self):
        self._closing_intent_latched = False
        self._closing_intent_streak = 0
        self._closing_intent_release_streak = 0

    def _update_closing_intent(self, landmarks):
        """Update early closing state using translation-invariant finger angles."""
        if not hasattr(self, "_closing_intent_latched"):
            self._reset_closing_intent()
        angles = self._finger_curl_angles(landmarks)
        if angles is None:
            return False, None, "invalid_geometry"

        curled = sum(angle >= self._CLOSING_CURL_THRESHOLD for angle in angles)
        sufficient_evidence = (
            angles[0] >= self._CLOSING_CURL_THRESHOLD
            and curled >= self._CLOSING_MIN_FINGERS
        )
        relaxed_fingers = sum(
            angle >= self._CLOSING_RELEASE_THRESHOLD for angle in angles
        )
        release_evidence = (
            angles[0] < self._CLOSING_RELEASE_THRESHOLD
            and relaxed_fingers <= self._CLOSING_RELEASE_MAX_FINGERS
        )
        if sufficient_evidence:
            self._closing_intent_streak = getattr(self, "_closing_intent_streak", 0) + 1
            self._closing_intent_release_streak = 0
            self._closing_intent_latched = True
            reason = "closing_curl_detected"
        elif getattr(self, "_closing_intent_latched", False):
            self._closing_intent_streak = 0
            if release_evidence:
                self._closing_intent_release_streak += 1
            else:
                self._closing_intent_release_streak = 0
            if self._closing_intent_release_streak >= self._CLOSING_RELEASE_FRAMES:
                self._closing_intent_latched = False
                self._closing_intent_release_streak = 0
                reason = "closing_curl_released"
            else:
                reason = (
                    "closing_curl_hysteresis"
                    if release_evidence else "closing_curl_retained"
                )
        else:
            self._closing_intent_streak = 0
            self._closing_intent_release_streak = 0
            reason = "no_closing_curl"

        return self._closing_intent_latched, angles, reason

    def _update_live(self):
        if not self.is_tracking or not self.tracker:
            return

        # Push display settings to tracker and executor
        self.tracker.show_landmarks    = self._show_lm.get()
        self.tracker.show_bounding_box = self._show_bbox.get()
        self.tracker.mirror_display    = self._mirror.get()
        if self.executor:
            self.executor.mirror       = self._mirror.get()
        self.tracker.brightness        = self.config.get("brightness", 0)
        self.tracker.contrast          = self.config.get("contrast", 1.0)

        tracker = self.tracker
        get_snapshot = getattr(tracker, "get_snapshot", None)
        if callable(get_snapshot):
            snapshot = get_snapshot()
            frame = snapshot["frame"]
            gesture = snapshot["gesture"]
            confidence = snapshot["confidence"]
            raw_gesture = snapshot["raw_gesture"]
            fps = snapshot["fps"]
            latency = snapshot["latency"]
            landmarks = snapshot["landmarks"]
            frame_id = snapshot["frame_id"]
        else:
            frame, gesture, confidence, fps, latency, landmarks = tracker.get_results()
            raw_gesture = gesture
            frame_id = getattr(tracker, "frame_id", -1)

        # Keep the UI state synchronized if the executor disabled itself (for
        # example after pyautogui's emergency fail-safe was triggered).
        if self.executor and not self.executor.enabled:
            self.actions_btn.configure(text="○  ACTIONS", fg=_DIM)
            self._click_armed = False
            self._reset_drag_state()
            self._reset_closing_intent()

        if self.executor and hasattr(self.executor, "set_diagnostic_frame"):
            self.executor.set_diagnostic_frame(frame_id)
        tracker_changed = tracker is not self._last_action_tracker
        new_action_frame = (
            not tracker_changed
            and isinstance(frame_id, int)
            and frame_id >= 0
            and frame_id != self._last_action_frame_id
        )
        if tracker_changed:
            self._last_action_tracker  = tracker
            self._last_action_frame_id = None
            self._click_armed = False
            self._reset_drag_state()
            self._reset_closing_intent()
            new_action_frame = isinstance(frame_id, int) and frame_id >= 0

        if frame is not None:
            try:
                self.current_gesture = GestureType(gesture)
            except ValueError:
                self.current_gesture = GestureType.NONE

            self.current_confidence = confidence
            self.fps                = fps
            self.latency_ms         = latency

            action_val = self.mappings.get(gesture, "none")
            raw_action_val = self.mappings.get(raw_gesture, "none")
            try:
                self.current_action = ActionType(action_val)
            except ValueError:
                self.current_action = ActionType.NONE

            # Dispatch at most once for each unique tracker frame.  Hand-loss
            # cleanup is deliberately exempt so active modes are released even
            # when the tracker repeats a no-hand result.
            click_action = action_val in (
                ActionType.LEFT_CLICK.value,
                ActionType.RIGHT_CLICK.value,
            )
            discrete_action = action_val in (
                ActionType.LEFT_CLICK.value,
                ActionType.RIGHT_CLICK.value,
                ActionType.SWITCH_WINDOW.value,
            )
            discrete_confidence_valid = (
                isinstance(confidence, (int, float))
                and math.isfinite(float(confidence))
                and float(confidence) > 0.0
            )
            discrete_mapping_agrees = raw_action_val == action_val
            if self.executor and self.executor.enabled:
                if gesture == "none":
                    self._click_armed = False
                    self._reset_drag_state()
                    self._reset_closing_intent()
                    self.executor.execute("none", None)
                elif landmarks is None:
                    # Brief tracking blink while GestureRecognizer still holds the
                    # confirmed gesture: keep click arm, drag, and scroll intact.
                    pass
                elif new_action_frame:
                    if (
                        getattr(self, "_fist_drag_active", False)
                        and action_val != ActionType.LEFT_CLICK.value
                    ):
                        release_fn = getattr(self.executor, "release_drag", None)
                        if callable(release_fn):
                            release_fn()
                        self._reset_drag_state()
                    if discrete_action:
                        cooldown_eligible = None
                        if click_action:
                            try:
                                last_click = self.executor._last.get("click", 0.0)
                                cooldown_eligible = (
                                    time.time() - float(last_click)
                                    >= float(self.executor.click_cooldown)
                                )
                            except (AttributeError, TypeError, ValueError):
                                cooldown_eligible = None

                        if not discrete_confidence_valid:
                            rejection_reason = "invalid_confidence"
                        elif not discrete_mapping_agrees:
                            rejection_reason = "mapping_mismatch"
                        elif click_action and not self._click_armed:
                            rejection_reason = "not_armed"
                        elif click_action and cooldown_eligible is False:
                            rejection_reason = "cooldown"
                        else:
                            rejection_reason = "eligible"

                        emit_diagnostic(
                            "discrete_action_decision",
                            frame_id=frame_id,
                            gesture=gesture,
                            raw_gesture=raw_gesture,
                            action=action_val,
                            confidence=confidence,
                            click_armed=bool(self._click_armed),
                            mapping_agrees=discrete_mapping_agrees,
                            cooldown_eligible=cooldown_eligible,
                            executor_enabled=bool(self.executor.enabled),
                            frame_fresh=True,
                            rejection_reason=rejection_reason,
                        )

                    if discrete_action and (
                        not discrete_confidence_valid
                        or not discrete_mapping_agrees
                    ):
                        # Do not dispatch an outdated discrete action during a
                        # raw/confirmed gesture transition.  Preserve an
                        # existing movement arm so a later stable frame in
                        # the same intended episode can execute once.
                        pass
                    elif action_val == ActionType.MOVE_MOUSE.value:
                        # Do not feed closing-hand landmarks into the cursor
                        # filters while the confirmed movement gesture is
                        # being replaced by a non-movement raw gesture.
                        closing_intent, curl_angles, intent_reason = \
                            self._update_closing_intent(landmarks)
                        suppressed = bool(
                            closing_intent
                            or raw_action_val != ActionType.MOVE_MOUSE.value
                        )
                        if not closing_intent and raw_action_val != ActionType.MOVE_MOUSE.value:
                            intent_reason = "raw_mapping_mismatch"
                        emit_diagnostic(
                            "closing_intent",
                            frame_id=frame_id,
                            curl_angles=curl_angles,
                            latched=closing_intent,
                            suppressed=suppressed,
                            reason=intent_reason,
                        )
                        if raw_action_val == ActionType.MOVE_MOUSE.value:
                            if not closing_intent:
                                self._click_armed = True
                                self.executor.execute(action_val, landmarks)
                    elif click_action:
                        if self._click_armed:
                            self.executor.execute(action_val, landmarks)
                            # Consume the arm even if the executor's cooldown
                            # rejects the attempt; never queue a delayed click.
                            self._click_armed = False
                            if (
                                action_val == ActionType.LEFT_CLICK.value
                                and landmarks is not None
                                and len(landmarks) > 9
                            ):
                                self._drag_anchor = (
                                    float(landmarks[9][0]),
                                    float(landmarks[9][1]),
                                )
                                self._fist_drag_active = False
                        elif (
                            action_val == ActionType.LEFT_CLICK.value
                            and landmarks is not None
                            and len(landmarks) > 9
                        ):
                            if getattr(self, "_fist_drag_active", False):
                                self.executor.execute(ActionType.DRAG.value, landmarks)
                            else:
                                anchor = getattr(self, "_drag_anchor", None)
                                if anchor is not None:
                                    disp = math.hypot(
                                        float(landmarks[9][0]) - anchor[0],
                                        float(landmarks[9][1]) - anchor[1],
                                    )
                                    if disp >= self._DRAG_MOVE_THRESHOLD:
                                        self._fist_drag_active = True
                                        self.executor.execute(ActionType.DRAG.value, landmarks)
                    else:
                        self.executor.execute(action_val, landmarks)
                    self._last_action_frame_id = frame_id
                    if not self.executor.enabled:
                        self._click_armed = False
                        self._reset_drag_state()
                        self._reset_closing_intent()

            # Log frame data if session recording is active
            if self._logging and self._logger:
                self._logger.log_frame(
                    timestamp     = time.time(),
                    gesture       = gesture,
                    confidence    = confidence,
                    mapped_action = action_val,
                    fps           = fps,
                    latency_ms    = latency,
                )

            # Forward to experiment tester logger if a participant trial is active
            if hasattr(self, '_experiment_logger') and self._experiment_logger and self._experiment_logger.is_recording:
                self._experiment_logger.record_frame(gesture=gesture, confidence=confidence)

            # Only re-render video when a new camera frame has actually arrived
            fid = getattr(tracker, "frame_id", -1)
            if fid != getattr(self, "_last_rendered_fid", -2):
                self._last_rendered_fid = fid
                self._display_frame(frame)

            self._draw_hud()

        if self.is_tracking:
            self.root.after(16, self._update_live)   # ~60 fps UI poll (renders only on new frame)

    # ── Actions toggle ────────────────────────────────────────────────────────

    def _toggle_actions(self):
        if not self.executor:
            messagebox.showwarning("Unavailable",
                "Action module not found.\nCannot enable actions.")
            return
        if not self.is_tracking:
            messagebox.showinfo("Not tracking",
                "Start tracking first, then enable actions.")
            return

        if self.executor.enabled:
            release_fn = getattr(self.executor, "release_drag", None)
            if callable(release_fn):
                release_fn()
            self._reset_drag_state()
            self.executor.enabled = False
            self._click_armed = False
            self._reset_closing_intent()
            self.actions_btn.configure(text="○  ACTIONS", fg=_DIM)
        else:
            ok = messagebox.askokcancel(
                "Enable Actions — Safety Warning",
                "This will let the app control your mouse and keyboard.\n\n"
                "• Move your physical mouse to any screen corner to abort.\n"
                "• You can disable at any time with the same toggle.\n\n"
                "Continue?",
            )
            if ok:
                self.executor.enabled      = True
                self._click_armed          = False
                self._reset_closing_intent()
                self.executor.smoothing    = self._smoothing.get()
                self.executor.click_cooldown = self._click_cd.get()
                self.actions_btn.configure(text="●  ACTIONS", fg=_WARN)

    # ── Logging toggle ────────────────────────────────────────────────────────

    def _toggle_logging(self):
        if not self._logger:
            messagebox.showwarning("Unavailable",
                "Logger module not found.\nCannot enable session logging.")
            return
        if not self.is_tracking:
            messagebox.showinfo("Not tracking",
                "Start tracking first, then enable logging.")
            return

        if self._logging:
            # Stop logging
            self._logging = False
            stats = self._logger.end_session()
            self.log_btn.configure(text="◉  LOG", fg=_DIM)
            if stats:
                messagebox.showinfo("Session Logged",
                    f"Session saved.\n\n"
                    f"Duration: {stats.duration_sec:.1f}s\n"
                    f"Avg FPS: {stats.avg_fps:.1f}\n"
                    f"Avg Latency: {stats.avg_latency_ms:.1f} ms\n"
                    f"Frames: {stats.total_frames}")
        else:
            # Start logging
            self._logger.start_session()
            self._logging = True
            self.log_btn.configure(text="◉  LOG", fg=_ACCENT)

    # ── Tester Experiment Suite launch ────────────────────────────────────────

    def _launch_experiment(self):
        try:
            import sys, os
            proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if proj_root not in sys.path:
                sys.path.insert(0, proj_root)
            from evaluation.experiment_logger import TesterExperimentWindow, ExperimentLogger
            if not hasattr(self, '_experiment_logger') or self._experiment_logger is None:
                self._experiment_logger = ExperimentLogger()
            exp_win = tk.Toplevel(self.root)
            TesterExperimentWindow(exp_win, self._experiment_logger)
        except Exception as e:
            messagebox.showerror("Experiment Suite Error",
                f"Could not load Experiment Suite:\n{e}")

    # ── SUS Questionnaire launch ──────────────────────────────────────────────

    def _launch_sus(self):
        try:
            import sys, os
            proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if proj_root not in sys.path:
                sys.path.insert(0, proj_root)
            from evaluation.sus_questionnaire import SUSQuestionnaire
            sus_win = tk.Toplevel(self.root)
            SUSQuestionnaire(sus_win)
        except ImportError as e:
            messagebox.showerror("SUS Error",
                f"Could not load SUS questionnaire:\n{e}")
        except Exception as e:
            messagebox.showerror("SUS Error", str(e))

    # ── Quick Guide & Interview Reference ─────────────────────────────────────

    def _show_guide(self):
        guide = tk.Toplevel(self.root)
        guide.title("AXIS - Quick Guide & Interview Reference")
        guide.geometry("780x620")
        guide.configure(bg=_BG)
        guide.minsize(650, 500)

        # Header
        header = tk.Frame(guide, bg=_BG, padx=20, pady=14)
        header.pack(fill=tk.X)
        tk.Label(header, text="AXIS INTERFACE & ARCHITECTURE GUIDE", font=(_MONO, 13, "bold"), bg=_BG, fg=_ACCENT2).pack(side=tk.LEFT)
        tk.Label(header, text="Interview Cheat Sheet", font=(_MONO, 9), bg=_BG, fg=_DIM).pack(side=tk.RIGHT)
        tk.Frame(guide, bg=_LINE, height=1).pack(fill=tk.X)

        # Notebook / Tabs
        style = ttk.Style()
        style.configure("Guide.TNotebook", background=_BG)
        style.configure("Guide.TNotebook.Tab", background=_BG2, foreground=_WHITE, font=(_MONO, 9, "bold"), padding=[12, 6])
        style.map("Guide.TNotebook.Tab", background=[("selected", _LINE)], foreground=[("selected", _ACCENT2)])

        nb = ttk.Notebook(guide, style="Guide.TNotebook")
        nb.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        # Tab 1: Gestures & Controls
        t1 = tk.Frame(nb, bg=_BG2, padx=16, pady=14)
        nb.add(t1, text="GESTURES & ACTIONS")

        gestures_info = [
            ("Open Palm", "move_mouse", "Moves cursor with Kalman + Adaptive EMA trajectory smoothing"),
            ("Closed Fist", "left_click", "Primary left click with cooldown debounce"),
            ("Index Pointing", "right_click", "Secondary contextual click with cooldown debounce"),
            ("Two Fingers", "scroll_mode", "Hand vertical displacement controls dynamic scroll speed"),
            ("Pinch", "zoom_mode", "Pinch thumb-index distance controls zoom level"),
            ("Thumb Up", "switch_window", "Switches active application window (Alt+Tab)"),
            ("OK Sign", "confirm", "Select / Confirm action (Enter key)"),
            ("Fist Move", "drag", "Hold fist while moving for Drag & Drop"),
        ]

        for i, (g, act, desc) in enumerate(gestures_info):
            row = tk.Frame(t1, bg=_BG2)
            row.pack(fill=tk.X, pady=4)
            tk.Label(row, text=g, font=(_MONO, 9, "bold"), bg=_BG2, fg=_WHITE, width=22, anchor="w").pack(side=tk.LEFT)
            tk.Label(row, text=f"-> {act}", font=(_MONO, 9, "bold"), bg=_BG2, fg=_ACCENT, width=16, anchor="w").pack(side=tk.LEFT)
            tk.Label(row, text=desc, font=(_MONO, 8), bg=_BG2, fg=_DIM, anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Tab 2: System Pipeline & Architecture
        t2 = tk.Frame(nb, bg=_BG2, padx=16, pady=14)
        nb.add(t2, text="ARCHITECTURE & PIPELINE")

        arch_steps = [
            ("1. VISION LAYER", "OpenCV video stream (30 FPS) with brightness/contrast adjustment (convertScaleAbs)."),
            ("2. LANDMARK DETECTOR", "MediaPipe Hand Landmarker extracts 21 3D keypoints (x, y, z) per detected hand."),
            ("3. FEATURE EXTRACTION", "FeatureExtractor computes 28 scale-invariant features (joint angles, curl, web angles)."),
            ("4. ML CLASSIFIER", "SVM (RBF kernel) & Random Forest classify hand pose with confidence scoring."),
            ("5. KALMAN FILTER", "4-state filter [x, y, dx, dy] eliminates tremor/jitter for fluid cursor translation."),
            ("6. MIDAS TOUCH DEFENSE", "Hold-to-confirm logic requires gesture persistence (4 frames) before execution."),
            ("7. OS EVENT DISPATCHER", "PyAutoGUI executes OS-level mouse and keyboard events with corner safety margins."),
        ]

        for title, desc in arch_steps:
            box = tk.Frame(t2, bg=_BG2)
            box.pack(fill=tk.X, pady=3)
            tk.Label(box, text=title, font=(_MONO, 9, "bold"), bg=_BG2, fg=_ACCENT2, width=22, anchor="w").pack(side=tk.LEFT)
            tk.Label(box, text=desc, font=(_MONO, 8), bg=_BG2, fg=_WHITE, anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Tab 3: Defense & Examiner Q&A
        t3 = tk.Frame(nb, bg=_BG2, padx=16, pady=14)
        nb.add(t3, text="INTERVIEW Q&A")

        qa_list = [
            ("Q: Why use a Kalman filter over Moving Average?",
             "A: Moving average introduces lag (latency). The Kalman filter uses a dynamic state model (x, y, vx, vy) to predict motion, eliminating tremor while preserving instantaneous responsiveness."),
            ("Q: How did you solve the Midas Touch problem?",
             "A: We implemented temporal discriminant logic: a gesture must persist for 4 consecutive frames before triggering, ignoring transient hand shapes during transitions."),
            ("Q: How did you evaluate the system?",
             "A: Within-subject counterbalanced user study (Gesture vs Mouse) measuring Task Completion Time (H1), Path Efficiency Ratio (Actual/Straight), and System Usability Scale (H2)."),
        ]

        for q, a in qa_list:
            q_box = tk.Frame(t3, bg=_BG2)
            q_box.pack(fill=tk.X, pady=(4, 2))
            tk.Label(q_box, text=q, font=(_MONO, 9, "bold"), bg=_BG2, fg=_WARN, anchor="w").pack(anchor="w")
            tk.Label(q_box, text=a, font=(_MONO, 8), bg=_BG2, fg=_WHITE, wraplength=720, justify=tk.LEFT).pack(anchor="w", padx=10, pady=(0, 4))

    # ── HUD (ring + stat badge) ────────────────────────────────────────────────

    def _draw_hud(self):
        self.fps_lbl.configure(text=f"FPS {self.fps:.0f}" if self.fps else "FPS —")
        self.lat_lbl.configure(text=f"{self.latency_ms:.0f} ms" if self.latency_ms else "— ms")

        self._fps_hist.append(self.fps)
        self._draw_sparkline()
        self._draw_ring()

    def _draw_sparkline(self):
        c = self.spark
        c.delete("spark")
        w, h = 96, 22
        hist = list(self._fps_hist)
        if len(hist) < 2:
            return
        hi = max(max(hist), 1.0)
        step = w / max(len(hist) - 1, 1)
        pts = []
        for i, v in enumerate(hist):
            x = i * step
            y = h - (v / hi) * (h - 3) - 1
            pts.extend([x, y])
        c.create_line(*pts, fill=_ACCENT2, width=1, smooth=True, tags="spark")

    def _draw_ring(self):
        c = self.ring
        c.delete("ring")
        cx, cy, r, thick = 75, 75, 58, 7
        bbox = (cx - r, cy - r, cx + r, cy + r)
        c.create_oval(*bbox, outline=_LINE, width=thick, tags="ring")

        gesture = self.current_gesture
        frac    = self.current_confidence if gesture != GestureType.NONE else 0.0
        frac    = max(0.0, min(1.0, frac))
        if frac > 0.003:
            c.create_arc(*bbox, start=90, extent=-360 * frac, style=tk.ARC,
                         outline=_ACCENT, width=thick, tags="ring")

        center = "—" if gesture == GestureType.NONE else gesture.value.replace("_", " ").upper()
        c.create_text(cx, cy - 8, text=center, fill=_WHITE, font=(_MONO, 10, "bold"),
                      width=124, justify="center", tags="ring")

        sub = self.current_action.value.replace("_", " ").upper() if gesture != GestureType.NONE else ""
        c.create_text(cx, cy + 16, text=sub, fill=_DIM, font=(_MONO, 8), tags="ring")

        # Mode indicator (scroll/zoom/drag)
        mode_text = ""
        if self.executor and hasattr(self.executor, 'mode') and self.executor.mode != "normal":
            mode_text = f"⬤ {self.executor.mode.upper()}"
        if self._logging:
            mode_text = ("◉ REC  " + mode_text).strip()
        if mode_text:
            c.create_text(cx, cy + 32, text=mode_text, fill=_WARN, font=(_MONO, 7, "bold"), tags="ring")

    def _reset_status(self):
        self.fps = self.latency_ms = self.current_confidence = 0.0
        self._fps_hist.clear()
        self.current_gesture = GestureType.NONE
        self.current_action  = ActionType.NONE
        self.fps_lbl.configure(text="FPS —")
        self.lat_lbl.configure(text="— ms")
        self.spark.delete("spark")
        self._draw_ring()

    # ── Video / idle rendering ────────────────────────────────────────────────

    def _display_frame(self, frame):
        try:
            cw = self.canvas.winfo_width()
            ch = self.canvas.winfo_height()
            if cw <= 1 or ch <= 1:
                self.root.after(50, lambda: self._display_frame(frame))
                return

            h, w = frame.shape[:2]
            scale = min(cw / w, ch / h)
            nw, nh = int(w * scale), int(h * scale)

            if nw == w and nh == h:
                resized = frame
            else:
                resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb)
            self._photo = ImageTk.PhotoImage(image=img)

            x = (cw - nw) // 2
            y = (ch - nh) // 2

            vid_item = getattr(self, "_vid_item", None)
            if vid_item and self.canvas.find_withtag(vid_item):
                self.canvas.coords(vid_item, x, y)
                self.canvas.itemconfig(vid_item, image=self._photo)
            else:
                self.canvas.delete("vid")
                self._vid_item = self.canvas.create_image(x, y, anchor=tk.NW, image=self._photo, tags="vid")
        except Exception:
            pass

    def _show_placeholder(self):
        self.canvas.delete("vid")
        self._vid_item = None
        self._idle_running = True
        self._idle_angle = 0.0
        self._idle_tick()

    def _stop_idle(self):
        self._idle_running = False
        self.canvas.delete("idle")

    def _idle_tick(self):
        if not self._idle_running:
            return
        c = self.canvas
        c.delete("idle")
        w = c.winfo_width() or 1180
        h = c.winfo_height() or 700
        cx, cy = w // 2, h // 2

        self._idle_angle = (self._idle_angle + 2.4) % 360
        for i, base_r in enumerate((44, 86, 128)):
            pulse = 1.0 + 0.05 * math.sin(math.radians(self._idle_angle * 2 + i * 50))
            rr = base_r * pulse
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          outline=_LINE, width=1, tags="idle")

        rad = math.radians(self._idle_angle)
        ex, ey = cx + 128 * math.cos(rad), cy + 128 * math.sin(rad)
        c.create_line(cx, cy, ex, ey, fill=_ACCENT, width=2, tags="idle")
        c.create_oval(ex - 3, ey - 3, ex + 3, ey + 3, fill=_ACCENT, outline="", tags="idle")

        c.create_text(cx, cy - 175, text="AXIS", fill=_WHITE,
                      font=(_MONO, 30, "bold"), tags="idle")
        c.create_text(cx, cy - 145, text="GESTURE INTERFACE", fill=_DIM,
                      font=(_MONO, 9), tags="idle")
        c.create_text(cx, cy + 175, text="TRACK to begin", fill=_ACCENT2,
                      font=(_MONO, 10, "bold"), tags="idle")

        self.root.after(40, self._idle_tick)

    # ── Save / Reset / Quit ───────────────────────────────────────────────────

    def _save(self):
        self.config.settings["gesture_mappings"] = dict(self.mappings)
        if self.config.save_settings():
            messagebox.showinfo("Saved", "Configuration saved.")
        else:
            messagebox.showerror("Error", "Failed to save configuration.")

    def _reset(self):
        if messagebox.askyesno("Reset", "Reset all settings to factory defaults?"):
            self.config.reset_to_defaults()
            self.mappings = dict(self.config.get_mappings())
            for g, var in self._mapping_vars.items():
                var.set(self.mappings.get(g, ActionType.NONE.value))
            messagebox.showinfo("Reset", "Settings reset to defaults.")

    def _quit(self):
        self.is_tracking = False
        self._idle_running = False
        # Stop logging if active
        if self._logging and self._logger:
            self._logging = False
            self._logger.end_session()
        if self.executor:
            release_fn = getattr(self.executor, "release_drag", None)
            if callable(release_fn):
                release_fn()
            self.executor.enabled = False
        self._reset_drag_state()
        if self.tracker:
            self.tracker.stop()
            self.tracker = None
        time.sleep(0.05)
        self.root.destroy()

    # ── Run ───────────────────────────────────────────────────────────────────

    def run(self):
        self.root.mainloop()
