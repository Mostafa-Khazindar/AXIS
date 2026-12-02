"""Regression tests for cursor-filter settings propagation."""

import unittest
from unittest.mock import patch

import axis.actions as actions
import axis.interface as interface


class _Executor:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.smoothing_mode = kwargs.get("smoothing_mode")
        self.enabled = False
        self.smoothing = kwargs.get("smoothing")
        self.click_cooldown = kwargs.get("click_cooldown")
        self.updates = []

    def update_settings(self, **kwargs):
        self.updates.append(kwargs)
        if "smoothing_mode" in kwargs:
            self.smoothing_mode = kwargs["smoothing_mode"]


class _Config:
    def __init__(self, mode="adaptive_ema"):
        self.values = {
            "mouse_smoothing": 0.35,
            "click_cooldown": 0.5,
            "cursor_smoothing_mode": mode,
        }

    def load_settings(self):
        pass

    def get(self, key, default=None):
        return self.values.get(key, default)

    def get_mappings(self):
        return {}

    def set(self, key, value):
        self.values[key] = value


class _Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class _Button:
    def configure(self, **_kwargs):
        pass


class _Tracker:
    def start(self):
        return True

    def stop(self):
        pass


class _PyAutoGUI:
    def __init__(self):
        self.cursor = (0, 0)

    def size(self):
        return (1000, 800)

    def position(self):
        return self.cursor

    def moveTo(self, x, y, duration=0):
        self.cursor = (x, y)


class FilterIntegrationTests(unittest.TestCase):
    def test_startup_uses_configured_adaptive_mode(self):
        config = _Config("adaptive_ema")
        with patch.object(interface, "ConfigurationManager", return_value=config), \
             patch.object(interface, "ActionExecutor", _Executor), \
             patch.object(interface.UserInterface, "_build_gui"), \
             patch.object(interface.UserInterface, "_show_placeholder"):
            ui = interface.UserInterface()

        self.assertEqual(ui.executor.smoothing_mode, "adaptive_ema")
        self.assertEqual(ui.executor.kwargs["smoothing"], 0.35)

    def test_settings_callback_switches_executor_mode(self):
        ui = interface.UserInterface.__new__(interface.UserInterface)
        ui.config = _Config("kalman_ema")
        ui.executor = _Executor(smoothing_mode="kalman_ema")
        ui._cam_idx = _Value(0)
        ui._det_conf = _Value(0.7)
        ui._trk_conf = _Value(0.5)
        ui._gest_conf = _Value(0.72)
        ui._hold_frames = _Value(4)
        ui._mouse_en = _Value(True)
        ui._smoothing = _Value(0.35)
        ui._smoothing_mode = _Value("adaptive_ema")
        ui._click_cd = _Value(0.5)
        ui._show_lm = _Value(True)
        ui._show_fps = _Value(True)
        ui._show_bbox = _Value(True)
        ui._mirror = _Value(True)
        ui._set_badge_visible = lambda _visible: None
        ui.tracker = None

        with patch.object(interface.messagebox, "showinfo"):
            ui._apply_settings()

        self.assertEqual(ui.executor.smoothing_mode, "adaptive_ema")
        self.assertEqual(ui.executor.updates[-1]["smoothing_mode"], "adaptive_ema")

    def test_track_and_actions_lifecycle_preserves_selected_mode(self):
        ui = interface.UserInterface.__new__(interface.UserInterface)
        ui.config = _Config("adaptive_ema")
        ui.executor = _Executor(smoothing_mode="adaptive_ema")
        ui.is_tracking = False
        ui._last_action_tracker = None
        ui._last_action_frame_id = None
        ui._last_rendered_fid = -1
        ui._click_armed = False
        ui.start_btn = _Button()
        ui.status_dot = _Button()
        ui.actions_btn = _Button()
        # _toggle_actions reads these controls when re-enabling ACTIONS.
        ui._smoothing = _Value(0.35)
        ui._click_cd = _Value(0.5)
        ui._stop_idle = lambda: None
        ui._update_live = lambda: None

        with patch.object(interface, "_HAS_TRACKER", True), \
             patch.object(interface, "HandTracker", return_value=_Tracker()):
            ui._start_tracking()

        self.assertTrue(ui.is_tracking)
        self.assertEqual(ui.executor.smoothing_mode, "adaptive_ema")

        with patch.object(interface.messagebox, "askokcancel", return_value=True):
            ui._toggle_actions()
        self.assertTrue(ui.executor.enabled)
        self.assertEqual(ui.executor.smoothing_mode, "adaptive_ema")

    def test_diagnostic_mode_matches_active_executor(self):
        gui = _PyAutoGUI()
        landmarks = [(0.5, 0.5, 0.0)] * 21
        records = []

        def capture(event, **fields):
            if event == "cursor_movement":
                records.append(fields)

        with patch.multiple(actions, pyautogui=gui, _HAS_PYAUTOGUI=True), \
             patch.object(actions, "emit_diagnostic", side_effect=capture):
            executor = actions.ActionExecutor(smoothing_mode="adaptive_ema")
            executor.enabled = True
            executor.set_diagnostic_frame(17)
            executor._move_mouse(landmarks)

        self.assertTrue(records)
        self.assertEqual(records[-1]["frame_id"], 17)
        self.assertEqual(records[-1]["smoothing_mode"], "adaptive_ema")


if __name__ == "__main__":
    unittest.main()
