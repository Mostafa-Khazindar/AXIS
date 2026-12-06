"""
axis/actions.py
───────────────
Action executor mapping gestures → OS-level mouse/keyboard events.

Features:
  • Kalman-filtered cursor trajectory smoothing (4-state: x, y, dx, dy)
  • Modal gesture states: scroll mode, zoom mode
  • Drag operation (fist-hold + movement)
  • Dead-zone filtering to suppress jitter
  • Cooldown timers to prevent rapid-fire actions
"""

import sys
import time
import threading
import numpy as np

from .kalman import KalmanFilter2D
from .diagnostics import emit as emit_diagnostic

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE    = 0
    _HAS_PYAUTOGUI = True
except ImportError:
    _HAS_PYAUTOGUI = False


# ── Modal states ─────────────────────────────────────────────────────────────

class _Mode:
    NORMAL = "normal"
    SCROLL = "scroll"
    ZOOM   = "zoom"
    DRAG   = "drag"


class ActionExecutor:
    """Maps classified gestures and tracked trajectories into OS-level events.

    Supports:
      - Cursor movement (Kalman-filtered)
      - Left/right/double click
      - Scroll mode (variable speed, directional)
      - Zoom mode (hand distance → Ctrl+mousewheel)
      - Drag (fist-hold while moving)
      - Volume up/down
      - Window switching, tab navigation
    """

    _IDX_TIP   = 8    # index finger tip
    _IDX_THUMB = 4    # thumb tip
    _IDX_WRIST = 0    # wrist
    _IDX_PALM  = 9    # middle-finger MCP knuckle (stable pinpoint & drag anchor)

    # Standard Windows mouse wheel notch unit
    _WHEEL_DELTA = 120 if sys.platform == "win32" else 1

    # Centre fraction of camera frame that maps to full screen
    _ACTIVE_REGION = 0.60

    _SMOOTHING_MODES = {"kalman_ema", "adaptive_ema"}

    def __init__(self, smoothing: float = 0.35, click_cooldown: float = 0.5,
                 smoothing_mode: str = "kalman_ema"):
        self.smoothing      = float(np.clip(smoothing, 0.0, 0.95))
        self.click_cooldown = float(click_cooldown)
        self.smoothing_mode = self._normalise_smoothing_mode(smoothing_mode)
        self.enabled        = False

        # Active region bounds in normalised camera coords [0,1]
        margin          = (1.0 - self._ACTIVE_REGION) / 2.0
        self._cam_min   = margin
        self._cam_max   = 1.0 - margin
        self._cam_span  = self._cam_max - self._cam_min

        if _HAS_PYAUTOGUI:
            self._screen_w, self._screen_h = pyautogui.size()
        else:
            self._screen_w, self._screen_h = 1920, 1080

        # Kalman filter for cursor smoothing (replaces simple EMA)
        self._kalman = KalmanFilter2D(
            process_noise=1e-4,
            measurement_noise=5e-2,
            dt=1.0 / 30,
        )
        self._kalman.reset(self._screen_w / 2, self._screen_h / 2)
        self._kalman_initialised = False

        # Modal state
        self._mode          = _Mode.NORMAL
        self._scroll_anchor = None     # (y,) when scroll mode activated
        self._zoom_anchor   = None     # distance when zoom mode activated
        self._zoom_y_anchor = None     # palm_y when zoom mode activated
        self._drag_active   = False

        # Per-action cooldown timestamps
        self._last: dict[str, float] = {}
        self._failsafe_latched = False

        # Dead-zone
        self._dead_zone = 0.003

        # Display mirror & tracking state
        self.mirror         = True
        self._prev_smooth_x = None
        self._prev_smooth_y = None
        self._diagnostic_frame_id = None

        self._lock = threading.Lock()

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def mode(self) -> str:
        """Current modal state for HUD display."""
        return self._mode

    def set_diagnostic_frame(self, frame_id) -> None:
        """Attach the current tracker frame to optional diagnostic records."""
        self._diagnostic_frame_id = frame_id

    @classmethod
    def _normalise_smoothing_mode(cls, mode: str) -> str:
        mode = str(mode or "kalman_ema").strip().lower()
        return mode if mode in cls._SMOOTHING_MODES else "kalman_ema"

    def _reset_cursor_filter(self) -> None:
        """Discard internal trajectory state without moving the OS cursor."""
        self._kalman_initialised = False
        self._prev_smooth_x = None
        self._prev_smooth_y = None

    def execute(self, action: str, landmarks=None) -> None:
        """Execute the mapped action for the current gesture."""
        emit_diagnostic(
            "action_dispatch",
            frame_id=self._diagnostic_frame_id,
            action=action,
            enabled=self.enabled,
            landmarks_present=landmarks is not None,
        )
        if not self.enabled or not _HAS_PYAUTOGUI:
            return
        if not action or action == "none":
            self._exit_modes()
            return

        with self._lock:
            # If we were dragging and the action is no longer drag, release the mouse
            if self._drag_active and action != "drag":
                try:
                    pyautogui.mouseUp()
                except pyautogui.FailSafeException:
                    self._disable_after_failsafe()
                except Exception:
                    pass
                self._drag_active = False
                if self._mode == _Mode.DRAG:
                    self._mode = _Mode.NORMAL
                if not self.enabled:
                    return

            # If we were in scroll mode and action changed, reset scroll mode
            if self._mode == _Mode.SCROLL and action != "scroll_mode":
                self._mode = _Mode.NORMAL
                self._scroll_anchor = None

            # If we were in zoom mode and action changed, reset zoom mode
            if self._mode == _Mode.ZOOM and action != "zoom_mode":
                self._mode = _Mode.NORMAL
                self._zoom_anchor = None
                self._zoom_y_anchor = None

            dispatch = {
                "move_mouse":    lambda: self._move_mouse(landmarks),
                "left_click":    lambda: self._click("left"),
                "right_click":   lambda: self._click("right"),
                "double_click":  lambda: self._double_click(),
                "confirm":       lambda: self._confirm(),
                "scroll_up":     lambda: self._scroll(1),
                "scroll_down":   lambda: self._scroll(-1),
                "scroll_mode":   lambda: self._enter_scroll_mode(landmarks),
                "zoom_mode":     lambda: self._enter_zoom_mode(landmarks),
                "drag":          lambda: self._do_drag(landmarks),
                "volume_up":     lambda: self._volume("up"),
                "volume_down":   lambda: self._volume("down"),
                "switch_window": lambda: self._switch_window(),
                "next_tab":      lambda: self._tab("next"),
                "prev_tab":      lambda: self._tab("prev"),
            }
            fn = dispatch.get(action)
            if fn:
                try:
                    fn()
                except pyautogui.FailSafeException:
                    self._disable_after_failsafe()

    def _disable_after_failsafe(self) -> None:
        """Latch the executor off and release any input state we can safely release."""
        self.enabled = False
        self._failsafe_latched = True
        self._drag_active = False
        self._mode = _Mode.NORMAL
        self._scroll_anchor = None
        self._zoom_anchor = None
        self._zoom_y_anchor = None

        # These calls may themselves raise while the pointer is in a fail-safe
        # corner, so cleanup must never re-enable or mask the disabled state.
        for release in (
            lambda: pyautogui.mouseUp(),
            lambda: pyautogui.keyUp("ctrl"),
            lambda: pyautogui.keyUp("shift"),
            lambda: pyautogui.keyUp("alt"),
            lambda: pyautogui.keyUp("win"),
        ):
            try:
                release()
            except Exception:
                pass

    def update_settings(self, smoothing: float = None, click_cooldown: float = None,
                        smoothing_mode: str = None):
        with self._lock:
            if smoothing_mode is not None:
                mode = self._normalise_smoothing_mode(smoothing_mode)
                if mode != self.smoothing_mode:
                    self.smoothing_mode = mode
                    self._reset_cursor_filter()
            if smoothing is not None:
                self.smoothing = float(np.clip(smoothing, 0.0, 0.95))
                # Dynamically tune Kalman measurement noise with smoothing slider
                # higher smoothing = higher measurement noise = more trajectory filtering
                meas_noise = 1e-2 + (self.smoothing * 0.15)
                self._kalman.R = np.eye(2) * meas_noise
            if click_cooldown is not None:
                self.click_cooldown = float(click_cooldown)

    # ── Mouse (Kalman-filtered + Adaptive EMA) ───────────────────────────────

    def _move_mouse(self, landmarks):
        if landmarks is None or len(landmarks) <= self._IDX_PALM:
            return

        anchor = landmarks[self._IDX_PALM]
        diag_tip = landmarks[self._IDX_TIP] if len(landmarks) > self._IDX_TIP else anchor

        # Mirror + remap from active region to screen.
        # When display is mirrored (webcam selfie mode), moving hand right moves
        # landmark X to the right in the flipped frame, so cam_x = anchor[0].
        # When unmirrored, anchor[0] moves left, so cam_x = 1.0 - anchor[0].
        cam_x = anchor[0] if getattr(self, "mirror", True) else (1.0 - anchor[0])
        cam_y = anchor[1]

        norm_x = (cam_x - self._cam_min) / self._cam_span
        norm_y = (cam_y - self._cam_min) / self._cam_span
        norm_x = float(np.clip(norm_x, 0.0, 1.0))
        norm_y = float(np.clip(norm_y, 0.0, 1.0))

        raw_x = norm_x * self._screen_w
        raw_y = norm_y * self._screen_h

        # Edge safety margin
        m = 6
        raw_x = float(np.clip(raw_x, m, self._screen_w  - m))
        raw_y = float(np.clip(raw_y, m, self._screen_h - m))

        if self.smoothing_mode == "adaptive_ema":
            # Experimental comparison mode: use raw screen coordinates as the
            # EMA input, bypassing Kalman prediction and velocity carry-over.
            kx = ky = None
            filter_x, filter_y = raw_x, raw_y
        else:
            # Original Kalman + EMA pipeline.
            if not self._kalman_initialised:
                self._kalman.reset(raw_x, raw_y)
                self._kalman_initialised = True
                self._prev_smooth_x = raw_x
                self._prev_smooth_y = raw_y

            self._kalman.predict()
            kx, ky = self._kalman.update(raw_x, raw_y)
            filter_x, filter_y = kx, ky

        if not self._kalman_initialised:
            self._kalman_initialised = True
            self._prev_smooth_x = filter_x
            self._prev_smooth_y = filter_y

        # Adaptive speed-based EMA smoothing on top of Kalman:
        if self._prev_smooth_x is None:
            self._prev_smooth_x = filter_x
            self._prev_smooth_y = filter_y

        dist = np.hypot(filter_x - self._prev_smooth_x,
                        filter_y - self._prev_smooth_y)
        # Slower motion -> high smoothing to eliminate micro-jitter for precise clicking
        # Faster motion -> responsive cursor tracking without lag
        if self.smoothing_mode == "adaptive_ema":
            speed_factor = float(np.clip(dist / 60.0, 0.0, 1.0)) ** 1.35
            alpha = 0.18 + 0.67 * speed_factor
            alpha *= 1.0 + (0.35 - self.smoothing) * 0.5
            alpha = float(np.clip(alpha, 0.05, 0.95))
        else:
            speed_factor = float(np.clip(dist / 60.0, 0.0, 1.0))
            alpha = 0.25 + 0.60 * speed_factor

        smooth_x = self._prev_smooth_x + alpha * (filter_x - self._prev_smooth_x)
        smooth_y = self._prev_smooth_y + alpha * (filter_y - self._prev_smooth_y)
        self._prev_smooth_x = smooth_x
        self._prev_smooth_y = smooth_y

        final_x = int(np.clip(smooth_x, m, self._screen_w - m))
        final_y = int(np.clip(smooth_y, m, self._screen_h - m))

        # Dead-zone check
        current = None
        try:
            current = pyautogui.position()
            dx_norm = abs(final_x - current[0]) / self._screen_w
            dy_norm = abs(final_y - current[1]) / self._screen_h
            if dx_norm < self._dead_zone and dy_norm < self._dead_zone:
                emit_diagnostic(
                    "cursor_movement",
                    frame_id=self._diagnostic_frame_id,
                    index_tip=tuple(float(value) for value in diag_tip),
                    raw_target=(raw_x, raw_y),
                    kalman_output=None if self.smoothing_mode == "adaptive_ema" else (kx, ky),
                    smoothing_mode=self.smoothing_mode,
                    ema_output=(smooth_x, smooth_y),
                    final_target=(final_x, final_y),
                    cursor_before=current,
                    cursor_after=current,
                    moved=False,
                )
                return

            pyautogui.moveTo(final_x, final_y, duration=0)
            after = pyautogui.position()
            emit_diagnostic(
                "cursor_movement",
                frame_id=self._diagnostic_frame_id,
                index_tip=tuple(float(value) for value in diag_tip),
                raw_target=(raw_x, raw_y),
                kalman_output=None if self.smoothing_mode == "adaptive_ema" else (kx, ky),
                smoothing_mode=self.smoothing_mode,
                ema_output=(smooth_x, smooth_y),
                final_target=(final_x, final_y),
                cursor_before=current,
                cursor_after=after,
                moved=True,
            )
        except pyautogui.FailSafeException:
            self._disable_after_failsafe()
        except Exception:
            pass

    def _confirm(self):
        """Select / Confirm action (e.g. OK Sign) -> Press Enter key."""
        if self._cooldown("confirm", 0.6):
            try:
                pyautogui.press("enter")
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass

    # ── Click ─────────────────────────────────────────────────────────────────

    def _click(self, button: str = "left"):
        if self._cooldown("click", self.click_cooldown):
            try:
                pyautogui.click(button=button)
                emit_diagnostic(
                    "click_execution",
                    frame_id=self._diagnostic_frame_id,
                    button=button,
                    executed=True,
                )
            except pyautogui.FailSafeException:
                emit_diagnostic(
                    "click_execution",
                    frame_id=self._diagnostic_frame_id,
                    button=button,
                    executed=False,
                    reason="failsafe",
                )
                self._disable_after_failsafe()
            except Exception:
                emit_diagnostic(
                    "click_execution",
                    frame_id=self._diagnostic_frame_id,
                    button=button,
                    executed=False,
                    reason="exception",
                )
                pass
        else:
            emit_diagnostic(
                "click_execution",
                frame_id=self._diagnostic_frame_id,
                button=button,
                executed=False,
                reason="cooldown",
            )

    def _double_click(self):
        if self._cooldown("click", self.click_cooldown):
            try:
                pyautogui.doubleClick()
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass

    # ── Scroll mode (variable speed, directional) ─────────────────────────────

    def _enter_scroll_mode(self, landmarks):
        """Relative palm-knuckle displacement controls scrolling with a neutral zone."""
        if landmarks is None or len(landmarks) <= self._IDX_PALM:
            self._scroll_anchor = None
            return

        palm_y = float(landmarks[self._IDX_PALM][1])
        if not np.isfinite(palm_y):
            self._scroll_anchor = None
            return

        if self._mode != _Mode.SCROLL or self._scroll_anchor is None:
            self._mode = _Mode.SCROLL
            self._scroll_anchor = palm_y
            return

        delta = palm_y - self._scroll_anchor
        # Neutral zone prevents stationary-hand jitter.
        if abs(delta) <= 0.03:
            return

        # Scale wheel notches properly per OS (120 per notch on Windows).
        steps = int(np.clip(1 + (abs(delta) - 0.03) * 20, 1, 5))
        direction = -1 if delta > 0 else 1
        if self._cooldown("scroll", 0.10):
            try:
                pyautogui.scroll(direction * steps * self._WHEEL_DELTA)
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
                return
            except Exception as exc:
                if self._cooldown("scroll_error", 2.0):
                    print(f"[ActionExecutor] scroll failed: {exc}")

    def _scroll(self, direction: int):
        """Basic single-step scroll (for backward compatibility)."""
        if self._cooldown("scroll", 0.12):
            try:
                pyautogui.scroll(direction * 3 * self._WHEEL_DELTA)
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass

    # ── Zoom mode (pinch distance) ────────────────────────────────────────────

    def _enter_zoom_mode(self, landmarks):
        """Zoom mode: supports both pinched hand vertical movement (up=zoom in,
        down=zoom out) and thumb-index spread distance."""
        if landmarks is None or len(landmarks) < 21:
            return

        thumb  = landmarks[self._IDX_THUMB]
        index  = landmarks[self._IDX_TIP]
        palm_y = float(landmarks[self._IDX_PALM][1])
        dist   = float(np.sqrt((thumb[0] - index[0]) ** 2 + (thumb[1] - index[1]) ** 2))

        if self._mode != _Mode.ZOOM or self._zoom_anchor is None:
            self._mode = _Mode.ZOOM
            self._zoom_anchor = dist
            self._zoom_y_anchor = palm_y
            return

        delta_dist = dist - self._zoom_anchor
        delta_y = (self._zoom_y_anchor - palm_y) if self._zoom_y_anchor is not None else 0.0

        if abs(delta_dist) > 0.02:
            direction = 1 if delta_dist > 0 else -1
        elif abs(delta_y) > 0.025:
            direction = 1 if delta_y > 0 else -1
        else:
            return

        if self._cooldown("zoom", 0.15):
            try:
                pyautogui.keyDown("ctrl")
                try:
                    pyautogui.scroll(direction * self._WHEEL_DELTA)
                finally:
                    pyautogui.keyUp("ctrl")
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
                return
            except Exception:
                pass
            self._zoom_anchor = dist
            self._zoom_y_anchor = palm_y

    # ── Drag ──────────────────────────────────────────────────────────────────

    def release_drag(self) -> None:
        """Safely release any active mouse drag immediately."""
        if not self._drag_active:
            return
        if _HAS_PYAUTOGUI:
            try:
                pyautogui.mouseUp()
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
                return
            except Exception:
                pass
        self._drag_active = False
        if self._mode == _Mode.DRAG:
            self._mode = _Mode.NORMAL

    def _do_drag(self, landmarks):
        """Drag: hold fist while moving → mouseDown + cursor tracking + mouseUp on release."""
        if landmarks is None or len(landmarks) <= self._IDX_PALM:
            if self._drag_active:
                try:
                    pyautogui.mouseUp()
                except pyautogui.FailSafeException:
                    self._disable_after_failsafe()
                except Exception:
                    pass
                self._drag_active = False
                self._mode = _Mode.NORMAL
            return

        if not self._drag_active:
            self._drag_active = True
            self._mode = _Mode.DRAG
            try:
                # If promoting straight out of a left click, nudge outside Windows'
                # double-click tolerance box (~4 px) before pressing mouseDown.
                if time.time() - self._last.get("click", 0.0) < 0.60:
                    cx, cy = pyautogui.position()
                    anchor = landmarks[self._IDX_PALM]
                    cam_x = anchor[0] if getattr(self, "mirror", True) else (1.0 - anchor[0])
                    tx = float(np.clip((cam_x - self._cam_min) / self._cam_span, 0.0, 1.0)) * self._screen_w
                    dx = 6 if tx >= cx else -6
                    m = 6
                    nx = int(np.clip(cx + dx, m, self._screen_w - m))
                    if abs(nx - cx) < 6:
                        nx = int(np.clip(cx - dx, m, self._screen_w - m))
                    pyautogui.moveTo(nx, int(np.clip(cy, m, self._screen_h - m)), duration=0)
                pyautogui.mouseDown()
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
                return
            except Exception:
                pass

        if not self.enabled:
            return

        # Move while dragging (reuse cursor mapping logic)
        self._move_mouse(landmarks)

    # ── Mode management ───────────────────────────────────────────────────────

    def _exit_modes(self):
        """Exit any active modal state when gesture returns to 'none'."""
        if self._drag_active:
            try:
                pyautogui.mouseUp()
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass
            self._drag_active = False

        self._mode          = _Mode.NORMAL
        self._scroll_anchor = None
        self._zoom_anchor   = None
        self._zoom_y_anchor = None

    # ── Volume ────────────────────────────────────────────────────────────────

    def _volume(self, direction: str):
        if self._cooldown("volume", 0.35):
            key = "volumeup" if direction == "up" else "volumedown"
            try:
                pyautogui.press(key)
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass

    # ── Window / Tab ──────────────────────────────────────────────────────────

    def _switch_window(self):
        if self._cooldown("switch_window", 1.2):
            try:
                pyautogui.hotkey("alt", "tab")
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass

    def _tab(self, direction: str):
        if self._cooldown("tab", 0.45):
            try:
                if direction == "next":
                    pyautogui.hotkey("ctrl", "tab")
                else:
                    pyautogui.hotkey("ctrl", "shift", "tab")
            except pyautogui.FailSafeException:
                self._disable_after_failsafe()
            except Exception:
                pass

    # ── Cooldown helper ───────────────────────────────────────────────────────

    def _cooldown(self, key: str, seconds: float) -> bool:
        now = time.time()
        if now - self._last.get(key, 0.0) < seconds:
            return False
        self._last[key] = now
        return True
