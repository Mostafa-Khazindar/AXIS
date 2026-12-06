"""Regression tests for geometric early closing-intent movement gating."""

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
    def __init__(self):
        self.enabled = True
        self.mirror = True
        self.calls = []

    def execute(self, action, landmarks=None):
        self.calls.append((action, landmarks))


def _landmarks(curled=False, offset=(0.0, 0.0)):
    """Create deterministic 21-point landmarks with optional translation."""
    ox, oy = offset
    points = [(0.5 + ox, 0.5 + oy, 0.0)] * 21
    points[0] = (0.5 + ox, 0.5 + oy, 0.0)
    for x, (mcp, pip, tip) in zip(
        (0.43, 0.47, 0.51, 0.55),
        ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20)),
    ):
        points[mcp] = (x + ox, 0.40 + oy, 0.0)
        points[pip] = (x + ox, 0.32 + oy, 0.0)
        if curled:
            points[tip] = (x + 0.05 + ox, 0.36 + oy, 0.0)
        else:
            points[tip] = (x + ox, 0.24 + oy, 0.0)
    return points


class _Tracker:
    def __init__(self, frame_id=0, gesture="open_palm", raw="open_palm",
                 landmarks=None):
        self.frame_id = frame_id
        self.gesture = gesture
        self.raw = raw
        self.landmarks = landmarks or _landmarks()
        self.show_landmarks = True
        self.show_bounding_box = True
        self.mirror_display = True
        self.brightness = 0
        self.contrast = 1.0

    def get_snapshot(self, copy_frame=False):
        return {
            "frame": object(),
            "gesture": self.gesture,
            "confidence": 0.95,
            "raw_gesture": self.raw,
            "raw_confidence": 0.95,
            "smoothed_gesture": self.gesture,
            "pending_gesture": self.raw,
            "pending_count": 1,
            "fps": 30.0,
            "latency": 10.0,
            "landmarks": self.landmarks,
            "frame_id": self.frame_id,
        }


def _make_ui(tracker):
    ui = UserInterface.__new__(UserInterface)
    ui.is_tracking = True
    ui.tracker = tracker
    ui.executor = _Executor()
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
    ui._reset_closing_intent()
    return ui


def _set_frame(tracker, frame_id, gesture, raw, landmarks):
    tracker.frame_id = frame_id
    tracker.gesture = gesture
    tracker.raw = raw
    tracker.landmarks = landmarks


class EarlyIntentTests(unittest.TestCase):
    def test_translation_without_curl_preserves_movement(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "open_palm",
                   _landmarks(offset=(0.05, 0.03)))
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "move_mouse",
        ])
        self.assertFalse(ui._closing_intent_latched)

    def test_early_curl_suppresses_movement_before_raw_fist(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "open_palm",
                   _landmarks(curled=True, offset=(0.05, 0.03)))
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse",
        ])
        self.assertTrue(ui._closing_intent_latched)
        self.assertTrue(ui._click_armed)

    def test_stable_fist_after_suppression_clicks_once(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "open_palm",
                   _landmarks(curled=True))
        ui._update_live()
        _set_frame(tracker, 2, "fist", "fist", _landmarks(curled=True))
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "left_click",
        ])

    def test_cancelled_curl_resumes_after_hysteresis(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "open_palm",
                   _landmarks(curled=True))
        ui._update_live()
        _set_frame(tracker, 2, "open_palm", "open_palm", _landmarks())
        ui._update_live()
        self.assertTrue(ui._closing_intent_latched)
        _set_frame(tracker, 3, "open_palm", "open_palm", _landmarks())
        ui._update_live()

        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse", "move_mouse",
        ])
        self.assertFalse(ui._closing_intent_latched)

    def test_hand_loss_clears_intent_state(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        _set_frame(tracker, 1, "open_palm", "open_palm",
                   _landmarks(curled=True))
        ui._update_live()
        tracker.landmarks = None
        _set_frame(tracker, 2, "none", "none", None)
        ui._update_live()

        self.assertFalse(ui._closing_intent_latched)
        self.assertFalse(ui._click_armed)

    def test_stale_frame_does_not_update_intent(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        ui._update_live()
        tracker.landmarks = _landmarks(curled=True)
        ui._update_live()

        self.assertFalse(ui._closing_intent_latched)
        self.assertEqual([action for action, _ in ui.executor.calls], [
            "move_mouse",
        ])

    def test_diagnostics_include_intent_state_when_enabled(self):
        tracker = _Tracker()
        ui = _make_ui(tracker)

        with patch("axis.interface.emit_diagnostic") as emit:
            ui._update_live()

        emit.assert_called_once()
        self.assertEqual(emit.call_args.args[0], "closing_intent")
        self.assertIn("curl_angles", emit.call_args.kwargs)
        self.assertIn("reason", emit.call_args.kwargs)

    def test_release_requires_relaxed_fingers_not_missing_entry_condition(self):
        ui = _make_ui(_Tracker())

        with patch.object(ui, "_finger_curl_angles", side_effect=[
            (0.764, 0.80, 0.10, 0.10),
            (0.636, 0.10, 0.10, 0.10),
            (0.767, 0.10, 0.10, 0.10),
            (0.10, 0.10, 0.10, 0.10),
            (0.10, 0.10, 0.10, 0.10),
        ]):
            self.assertTrue(ui._update_closing_intent([])[0])
            self.assertTrue(ui._update_closing_intent([])[0])
            self.assertTrue(ui._update_closing_intent([])[0])
            self.assertTrue(ui._update_closing_intent([])[0])
            self.assertFalse(ui._update_closing_intent([])[0])

    def test_discrete_decision_diagnostics_include_click_state(self):
        tracker = _Tracker(frame_id=1, gesture="fist", raw="fist")
        ui = _make_ui(tracker)

        with patch("axis.interface.emit_diagnostic") as emit:
            ui._update_live()

        decisions = [call for call in emit.call_args_list
                     if call.args and call.args[0] == "discrete_action_decision"]
        self.assertEqual(len(decisions), 1)
        fields = decisions[0].kwargs
        self.assertIn("click_armed", fields)
        self.assertIn("mapping_agrees", fields)
        self.assertIn("confidence", fields)
        self.assertIn("cooldown_eligible", fields)
        self.assertIn("rejection_reason", fields)
        self.assertEqual(fields["rejection_reason"], "not_armed")

    def test_natural_open_palm_releases_closing_intent_latch(self):
        ui = _make_ui(_Tracker())
        with patch.object(ui, "_finger_curl_angles", side_effect=[
            (0.80, 0.85, 0.70, 0.65),  # curls -> latches closing intent
            (0.44, 0.38, 0.33, 0.52),  # natural relaxed open palm frame 1
            (0.44, 0.38, 0.33, 0.52),  # natural relaxed open palm frame 2 -> releases
        ]):
            self.assertTrue(ui._update_closing_intent([])[0])
            self.assertTrue(ui._update_closing_intent([])[0])
            self.assertFalse(ui._update_closing_intent([])[0])


if __name__ == "__main__":
    unittest.main()
