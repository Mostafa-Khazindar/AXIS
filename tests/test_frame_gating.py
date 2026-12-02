"""Regression tests for frame-gated action dispatch.

These tests use only fakes.  They do not open Tk, access a camera, or call
pyautogui.
"""

import unittest

from axis.interface import UserInterface


class _Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class _Config:
    def get(self, key, default=None):
        return default


class _Root:
    def after(self, _delay, _callback):
        pass


class _Button:
    def configure(self, **_kwargs):
        pass


class _Executor:
    def __init__(self):
        self.enabled = True
        self.mirror = True
        self.calls = []

    def execute(self, action, landmarks=None):
        self.calls.append((action, landmarks))


class _Tracker:
    def __init__(self, frame_id=0, gesture="open_palm", landmarks=None):
        self.frame_id = frame_id
        self.gesture = gesture
        self.landmarks = landmarks if landmarks is not None else [(0.5, 0.5, 0.0)] * 21
        self.show_landmarks = True
        self.show_bounding_box = True
        self.mirror_display = True
        self.brightness = 0
        self.contrast = 1.0

    def get_results(self):
        return object(), self.gesture, 0.95, 30.0, 10.0, self.landmarks


def _make_ui(tracker):
    ui = UserInterface.__new__(UserInterface)
    ui.is_tracking = True
    ui.tracker = tracker
    ui.executor = _Executor()
    ui.config = _Config()
    ui.mappings = {"open_palm": "move_mouse"}
    ui._show_lm = _Value(True)
    ui._show_bbox = _Value(True)
    ui._mirror = _Value(True)
    ui._logging = False
    ui._logger = None
    ui.actions_btn = _Button()
    ui.root = _Root()
    ui._last_action_tracker = tracker
    ui._last_action_frame_id = None
    ui._click_armed = False
    ui._last_rendered_fid = -1
    ui._display_frame = lambda _frame: None
    ui._draw_hud = lambda: None
    return ui


class FrameGatingTests(unittest.TestCase):
    def test_repeated_new_restart_stale_and_hand_loss(self):
        tracker = _Tracker(frame_id=10)
        ui = _make_ui(tracker)

        # Repeated frame IDs dispatch only once, while a new frame dispatches.
        ui._update_live()
        ui._update_live()
        self.assertEqual(len(ui.executor.calls), 1)

        tracker.frame_id = 11
        ui._update_live()
        self.assertEqual(len(ui.executor.calls), 2)

        # A restarted tracker has an independent frame-id sequence.
        restarted = _Tracker(frame_id=0)
        ui.tracker = restarted
        ui._update_live()
        self.assertEqual(len(ui.executor.calls), 3)

        # Repeated stale valid frames cannot execute indefinitely.
        for _ in range(10):
            ui._update_live()
        self.assertEqual(len(ui.executor.calls), 3)

        # Hand loss is not blocked by the valid-frame gate and releases state.
        restarted.gesture = "none"
        restarted.landmarks = None
        ui._update_live()
        self.assertEqual(ui.executor.calls[-1], ("none", None))


if __name__ == "__main__":
    unittest.main()
