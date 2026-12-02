"""Regression tests for one-shot mapped click actions."""

import unittest
from unittest.mock import patch

from axis.interface import UserInterface


class _Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class _Config:
    def get(self, _key, default=None):
        return default


class _Root:
    def after(self, _delay, _callback):
        pass


class _Button:
    def configure(self, **_kwargs):
        pass


class _Executor:
    def __init__(self, fail_on=None):
        self.enabled = True
        self.mirror = True
        self.calls = []
        self.fail_on = fail_on
        self.now = 0.0
        self._last_click = -1.0e9

    def execute(self, action, landmarks=None):
        if action in ("left_click", "right_click"):
            if self.now - self._last_click < 0.5:
                return
            self._last_click = self.now
        self.calls.append((action, landmarks))
        if action == self.fail_on:
            self.enabled = False


class _Tracker:
    def __init__(self, frame_id=0, gesture="open_palm"):
        self.frame_id = frame_id
        self.gesture = gesture
        self.landmarks = [(0.5, 0.5, 0.0)] * 21
        self.show_landmarks = True
        self.show_bounding_box = True
        self.mirror_display = True
        self.brightness = 0
        self.contrast = 1.0

    def get_results(self):
        return object(), self.gesture, 0.95, 30.0, 10.0, self.landmarks


def _make_ui(tracker, executor=None):
    ui = UserInterface.__new__(UserInterface)
    ui.is_tracking = True
    ui.tracker = tracker
    ui.executor = executor or _Executor()
    ui.config = _Config()
    ui.mappings = {
        "open_palm": "move_mouse",
        "fist": "left_click",
        "point": "right_click",
        "thumbs_up": "switch_window",
    }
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


def _set_frame(tracker, frame_id, gesture):
    tracker.frame_id = frame_id
    tracker.gesture = gesture


class ClickRearmingTests(unittest.TestCase):
    def test_sustained_left_click_is_one_shot_after_cooldown_expiry(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()  # Confirmed movement arms clicking.
        _set_frame(tracker, 1, "fist")
        ui._update_live()
        ui.executor.now = 0.1  # Cooldown rejects this repeated held gesture.
        _set_frame(tracker, 2, "fist")
        ui._update_live()
        self.assertFalse(ui._click_armed)

        ui.executor.now = 1.0  # Cooldown has now expired.
        _set_frame(tracker, 3, "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls],
                         ["move_mouse", "left_click"])
        self.assertFalse(ui._click_armed)

    def test_confirmed_movement_rearms_left_and_right_clicks(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "fist")
        ui._update_live()
        _set_frame(tracker, 2, "open_palm")
        ui._update_live()
        _set_frame(tracker, 3, "fist")
        ui._update_live()
        _set_frame(tracker, 4, "open_palm")
        ui._update_live()
        # The mocked executor retains the real shared click cooldown.
        ui.executor.now = 1.0
        _set_frame(tracker, 5, "point")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click", "move_mouse", "move_mouse",
            "right_click",
        ])

    def test_hand_loss_does_not_rearm_clicking(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        tracker.landmarks = None
        _set_frame(tracker, 1, "none")
        ui._update_live()
        self.assertFalse(ui._click_armed)

        tracker.landmarks = [(0.5, 0.5, 0.0)] * 21
        _set_frame(tracker, 2, "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "none",
        ])

    def test_tracker_restart_requires_fresh_movement(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "fist")
        ui._update_live()

        ui.executor.enabled = False
        restarted = _Tracker(frame_id=0, gesture="fist")
        ui.tracker = restarted
        ui.executor.enabled = True
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click",
        ])

        _set_frame(restarted, 1, "open_palm")
        ui._update_live()
        # Rearming permits the attempt; the existing cooldown must also expire.
        ui.executor.now = 1.0
        _set_frame(restarted, 2, "fist")
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click", "move_mouse", "left_click",
        ])

    def test_reactivation_requires_fresh_movement(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        self.assertTrue(ui._click_armed)

        # Use the real UI lifecycle path to disable and explicitly reactivate.
        ui._smoothing = _Value(0.5)
        ui._click_cd = _Value(0.5)
        ui._toggle_actions()
        self.assertFalse(ui.executor.enabled)
        self.assertFalse(ui._click_armed)

        with patch("axis.interface.messagebox.askokcancel", return_value=True):
            ui._toggle_actions()
        self.assertTrue(ui.executor.enabled)
        self.assertFalse(ui._click_armed)

        _set_frame(tracker, 1, "fist")
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], ["move_mouse"])

        _set_frame(tracker, 2, "open_palm")
        ui._update_live()
        ui.executor.now = 1.0
        _set_frame(tracker, 3, "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "move_mouse", "left_click",
        ])

    def test_failsafe_disable_cannot_be_bypassed(self):
        tracker = _Tracker()
        executor = _Executor(fail_on="left_click")
        ui = _make_ui(tracker, executor)

        ui._update_live()
        _set_frame(tracker, 1, "fist")
        ui._update_live()
        _set_frame(tracker, 2, "open_palm")
        ui._update_live()
        _set_frame(tracker, 3, "fist")
        ui._update_live()

        self.assertFalse(executor.enabled)
        self.assertEqual([action for action, _ in executor.calls], [
            "move_mouse", "left_click",
        ])

    def test_stale_frames_do_not_rearm_or_trigger_clicks(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        tracker.gesture = "fist"  # Same frame: no new confirmed action event.
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], ["move_mouse"])

        _set_frame(tracker, 1, "fist")
        ui._update_live()
        ui.executor.now = 1.0  # Cooldown expiry must not bypass one-shot state.
        tracker.gesture = "open_palm"  # Same frame: cannot rearm.
        ui._update_live()
        _set_frame(tracker, 2, "fist")
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click",
        ])
        self.assertFalse(ui._click_armed)

    def test_non_click_action_remains_continuous(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        tracker.gesture = "thumbs_up"
        ui._update_live()
        _set_frame(tracker, 1, "thumbs_up")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "switch_window", "switch_window",
        ])


if __name__ == "__main__":
    unittest.main()
