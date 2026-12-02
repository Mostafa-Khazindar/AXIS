"""Regression tests for raw-versus-confirmed cursor movement gating."""

import unittest
from unittest.mock import patch

import axis.diagnostics as diagnostics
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
    def __init__(self):
        self.enabled = True
        self.mirror = True
        self.calls = []

    def execute(self, action, landmarks=None):
        self.calls.append((action, landmarks))


class _Tracker:
    def __init__(self, frame_id=0, confirmed="open_palm", raw="open_palm",
                 confidence=0.95):
        self.frame_id = frame_id
        self.confirmed = confirmed
        self.raw = raw
        self.confidence = confidence
        self.landmarks = [(0.5, 0.5, 0.0)] * 21
        self.show_landmarks = True
        self.show_bounding_box = True
        self.mirror_display = True
        self.brightness = 0
        self.contrast = 1.0

    def get_snapshot(self, copy_frame=False):
        return {
            "frame": object(),
            "gesture": self.confirmed,
            "confidence": self.confidence,
            "raw_gesture": self.raw,
            "raw_confidence": 0.95,
            "smoothed_gesture": self.confirmed,
            "pending_gesture": self.raw,
            "pending_count": 1,
            "fps": 30.0,
            "latency": 10.0,
            "landmarks": self.landmarks,
            "frame_id": self.frame_id,
        }


def _make_ui(tracker, executor=None):
    ui = UserInterface.__new__(UserInterface)
    ui.is_tracking = True
    ui.tracker = tracker
    ui.executor = executor or _Executor()
    ui.config = _Config()
    ui.mappings = {
        "open_palm": "move_mouse",
        "fist": "left_click",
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


def _set_frame(tracker, frame_id, confirmed, raw, confidence=0.95):
    tracker.frame_id = frame_id
    tracker.confirmed = confirmed
    tracker.raw = raw
    tracker.confidence = confidence


class TransitionGatingTests(unittest.TestCase):
    def test_raw_fist_suppresses_confirmed_open_palm_movement(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], ["move_mouse"])

    def test_raw_thumbs_up_suppresses_confirmed_open_palm_movement(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "thumbs_up")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], ["move_mouse"])

    def test_normal_continuous_cursor_movement_is_preserved(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "open_palm")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "move_mouse",
        ])
        self.assertTrue(ui._click_armed)

    def test_cancelled_transition_resumes_movement(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "fist")
        ui._update_live()
        _set_frame(tracker, 2, "open_palm", "open_palm")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "move_mouse",
        ])

    def test_confirmed_click_executes_after_suppression(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "fist")
        ui._update_live()
        _set_frame(tracker, 2, "fist", "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click",
        ])

    def test_raw_fist_suppresses_confirmed_thumbs_up(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "thumbs_up", "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse",
        ])

    def test_raw_open_palm_suppresses_confirmed_thumbs_up(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "thumbs_up", "open_palm")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse",
        ])

    def test_zero_confidence_suppresses_discrete_action(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        _set_frame(tracker, 1, "thumbs_up", "thumbs_up", confidence=0.0)
        ui._update_live()

        self.assertEqual(ui.executor.calls, [])

    def test_stable_thumbs_up_executes(self):
        tracker = _Tracker(frame_id=1, confirmed="thumbs_up", raw="thumbs_up")
        ui = _make_ui(tracker)

        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "switch_window",
        ])

    def test_valid_fist_click_preserves_click_rearming(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "fist", "fist")
        ui._update_live()
        _set_frame(tracker, 2, "open_palm", "open_palm")
        ui._update_live()
        _set_frame(tracker, 3, "fist", "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click", "move_mouse", "left_click",
        ])

    def test_transient_click_rejection_preserves_next_valid_click(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "fist", "open_palm")
        ui._update_live()
        _set_frame(tracker, 2, "fist", "fist")
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click",
        ])

    def test_tracker_restart_clears_transition_state(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "fist")
        ui._update_live()

        restarted = _Tracker(frame_id=0, confirmed="fist", raw="fist")
        ui.tracker = restarted
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], ["move_mouse"])
        self.assertFalse(ui._click_armed)

        _set_frame(restarted, 1, "open_palm", "open_palm")
        ui._update_live()
        _set_frame(restarted, 2, "fist", "fist")
        ui._update_live()
        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "move_mouse", "left_click",
        ])

    def test_diagnostics_can_be_disabled_without_runtime_hooks(self):
        with patch.object(diagnostics, "_enabled", False), \
                patch.object(diagnostics, "_ensure_writer") as ensure_writer:
            diagnostics.emit("test_event", frame_id=1)
        ensure_writer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
