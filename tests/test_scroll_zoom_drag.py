"""Regression tests for Windows scroll/zoom deltas, palm pinpoint stability, auto-drag, and offline assets."""

import os
import sys
import unittest
from unittest.mock import patch

import axis.actions as actions
from axis.interface import UserInterface
from axis.tracker import HandTracker


class _FakePyAutoGUI:
    class FailSafeException(Exception):
        pass

    def __init__(self):
        self.cursor = (960, 540)
        self.moves = []
        self.scrolls = []
        self.keys_down = []
        self.keys_up = []
        self.mouse_downs = 0
        self.mouse_down_positions = []
        self.mouse_ups = 0
        self.clicks = []
        self.raise_on_scroll = False

    def size(self):
        return (1920, 1080)

    def position(self):
        return self.cursor

    def moveTo(self, x, y, duration=0):
        self.cursor = (x, y)
        self.moves.append((x, y, duration))

    def scroll(self, amount):
        if self.raise_on_scroll:
            raise RuntimeError("simulated scroll error")
        self.scrolls.append(amount)

    def keyDown(self, key):
        self.keys_down.append(key)

    def keyUp(self, key):
        self.keys_up.append(key)

    def mouseDown(self):
        self.mouse_downs += 1
        self.mouse_down_positions.append(self.cursor)

    def mouseUp(self):
        self.mouse_ups += 1

    def click(self, button="left"):
        self.clicks.append((button, self.cursor))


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


class _RecordingExecutor:
    def __init__(self):
        self.enabled = True
        self.mirror = True
        self.calls = []
        self.drag_released = 0
        self._last = {}
        self.click_cooldown = 0.0

    def execute(self, action, landmarks=None):
        self.calls.append((action, landmarks))

    def release_drag(self):
        self.drag_released += 1


class _Tracker:
    def __init__(self, frame_id=0, gesture="open_palm", landmarks=None):
        self.frame_id = frame_id
        self.gesture = gesture
        self.raw_gesture = gesture
        self.landmarks = landmarks if landmarks is not None else [(0.5, 0.5, 0.0)] * 21
        self.show_landmarks = True
        self.show_bounding_box = True
        self.mirror_display = True
        self.brightness = 0
        self.contrast = 1.0

    def get_snapshot(self):
        return {
            "frame": object(),
            "gesture": self.gesture,
            "confidence": 0.95,
            "raw_gesture": self.raw_gesture,
            "raw_confidence": 0.95,
            "smoothed_gesture": self.gesture,
            "pending_gesture": self.gesture,
            "pending_count": 4,
            "fps": 30.0,
            "latency": 10.0,
            "landmarks": self.landmarks,
            "frame_id": self.frame_id,
        }


def _make_ui(tracker, executor):
    ui = UserInterface.__new__(UserInterface)
    ui.is_tracking = True
    ui.tracker = tracker
    ui.executor = executor
    ui.config = _Config()
    ui.mappings = {
        "open_palm": "move_mouse",
        "fist": "left_click",
        "point": "right_click",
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
    ui._drag_anchor = None
    ui._fist_drag_active = False
    ui._last_rendered_fid = -1
    ui._display_frame = lambda _frame: None
    ui._draw_hud = lambda: None
    return ui


class ScrollZoomDragPinpointTests(unittest.TestCase):
    def setUp(self):
        self.gui = _FakePyAutoGUI()
        self.patch_gui = patch.multiple(
            actions, pyautogui=self.gui, _HAS_PYAUTOGUI=True,
        )
        self.patch_gui.start()
        self.addCleanup(self.patch_gui.stop)

    def test_scroll_deadzone_and_windows_wheel_delta(self):
        executor = actions.ActionExecutor(smoothing_mode="adaptive_ema")
        executor.enabled = True
        base_delta = 120 if sys.platform == "win32" else 1

        # First frame latches anchor; wobble <= 0.03 does not scroll
        executor.execute("scroll_mode", [(0.5, 0.50, 0.0)] * 21)
        executor.execute("scroll_mode", [(0.5, 0.52, 0.0)] * 21)
        self.assertEqual(self.gui.scrolls, [])

        # Move hand down -> scroll down (negative wheel delta magnitude >= base_delta)
        executor.execute("scroll_mode", [(0.5, 0.60, 0.0)] * 21)
        self.assertEqual(len(self.gui.scrolls), 1)
        self.assertLessEqual(self.gui.scrolls[0], -base_delta)
        self.assertEqual(self.gui.scrolls[0] % base_delta, 0)

        # Clear cooldown and move hand up -> scroll up (positive wheel delta)
        executor._last["scroll"] = 0.0
        executor.execute("scroll_mode", [(0.5, 0.40, 0.0)] * 21)
        self.assertEqual(len(self.gui.scrolls), 2)
        self.assertGreaterEqual(self.gui.scrolls[1], base_delta)
        self.assertEqual(self.gui.scrolls[1] % base_delta, 0)

    def test_zoom_uses_wheel_delta_and_always_releases_ctrl(self):
        executor = actions.ActionExecutor(smoothing_mode="adaptive_ema")
        executor.enabled = True
        base_delta = 120 if sys.platform == "win32" else 1

        lm_near = [(0.5, 0.5, 0.0)] * 21
        lm_near[4] = (0.45, 0.5, 0.0)
        lm_near[8] = (0.50, 0.5, 0.0)
        executor.execute("zoom_mode", lm_near)

        lm_far = [(0.5, 0.5, 0.0)] * 21
        lm_far[4] = (0.40, 0.5, 0.0)
        lm_far[8] = (0.60, 0.5, 0.0)
        executor.execute("zoom_mode", lm_far)

        self.assertEqual(self.gui.scrolls, [base_delta])
        self.assertEqual(self.gui.keys_down, ["ctrl"])
        self.assertEqual(self.gui.keys_up, ["ctrl"])

        # Simulate error inside pyautogui.scroll -> ctrl must still be released
        self.gui.raise_on_scroll = True
        executor._last["zoom"] = 0.0
        lm_far2 = [(0.5, 0.5, 0.0)] * 21
        lm_far2[4] = (0.35, 0.5, 0.0)
        lm_far2[8] = (0.65, 0.5, 0.0)
        executor.execute("zoom_mode", lm_far2)
        self.assertEqual(len(self.gui.keys_down), 2)
        self.assertEqual(len(self.gui.keys_up), 2)

    def test_palm_anchor_prevents_drift_when_curling_fingertip(self):
        executor = actions.ActionExecutor(smoothing_mode="adaptive_ema")
        executor.enabled = True

        lm_open = [(0.5, 0.5, 0.0)] * 21
        lm_open[8] = (0.5, 0.30, 0.0)  # extended index fingertip
        executor.execute("move_mouse", lm_open)
        pos_before = self.gui.cursor
        moves_before = len(self.gui.moves)

        # Simulate finger curling downward by 0.15 while palm knuckle [9] stays still
        lm_curling = [(0.5, 0.5, 0.0)] * 21
        lm_curling[8] = (0.5, 0.45, 0.0)
        executor.execute("move_mouse", lm_curling)

        self.assertEqual(self.gui.cursor, pos_before)
        self.assertEqual(len(self.gui.moves), moves_before)

    def test_hold_fist_move_auto_drag_and_immediate_release(self):
        tracker = _Tracker(frame_id=0, gesture="open_palm", landmarks=[(0.5, 0.5, 0.0)] * 21)
        executor = _RecordingExecutor()
        ui = _make_ui(tracker, executor)

        # 1. Open palm aims and arms click
        ui._update_live()
        # 2. Fist stationary -> one-shot left_click (no drag)
        tracker.frame_id = 1
        tracker.gesture = "fist"
        tracker.raw_gesture = "fist"
        ui._update_live()
        # Stationary held fist frame -> no extra click and no drag
        tracker.frame_id = 2
        ui._update_live()
        self.assertEqual([a for a, _ in executor.calls], ["move_mouse", "left_click"])

        # 3. Move held fist >= 0.035 -> promotes seamlessly into drag
        tracker.frame_id = 3
        tracker.landmarks = [(0.55, 0.50, 0.0)] * 21
        ui._update_live()
        self.assertEqual([a for a, _ in executor.calls], ["move_mouse", "left_click", "drag"])
        self.assertTrue(ui._fist_drag_active)

        # 4. Opening hand back to open_palm immediately releases drag
        tracker.frame_id = 4
        tracker.gesture = "open_palm"
        tracker.raw_gesture = "open_palm"
        ui._update_live()
        self.assertEqual(executor.drag_released, 1)
        self.assertFalse(ui._fist_drag_active)

    def test_bundled_gesture_recognizer_loaded_offline(self):
        ht = HandTracker.__new__(HandTracker)
        with patch("urllib.request.urlretrieve") as mock_download:
            resolved = ht._model_path("gesture_recognizer.task", "https://example.invalid/model.task")
        mock_download.assert_not_called()
        self.assertTrue(os.path.isfile(resolved))
        self.assertEqual(os.path.basename(resolved), "gesture_recognizer.task")
        self.assertIn(os.path.sep + "assets" + os.path.sep, resolved)

    def test_auto_drag_nudges_past_double_click_box_after_recent_click(self):
        executor = actions.ActionExecutor(smoothing_mode="adaptive_ema")
        executor.enabled = True
        self.gui.cursor = (960, 540)
        executor.execute("left_click", [(0.5, 0.5, 0.0)] * 21)
        self.assertEqual(len(self.gui.clicks), 1)
        click_pos = self.gui.clicks[0][1]

        executor.execute("drag", [(0.55, 0.5, 0.0)] * 21)
        self.assertEqual(self.gui.mouse_downs, 1)
        down_pos = self.gui.mouse_down_positions[0]
        self.assertGreaterEqual(abs(down_pos[0] - click_pos[0]), 6)

    def test_toggle_actions_off_releases_active_drag(self):
        tracker = _Tracker(frame_id=0, gesture="open_palm", landmarks=[(0.5, 0.5, 0.0)] * 21)
        executor = _RecordingExecutor()
        ui = _make_ui(tracker, executor)
        ui._fist_drag_active = True

        ui._toggle_actions()

        self.assertFalse(executor.enabled)
        self.assertEqual(executor.drag_released, 1)
        self.assertFalse(ui._fist_drag_active)
        self.assertIsNone(ui._drag_anchor)

    def test_single_frame_tracking_blink_preserves_click_arm_and_drag(self):
        tracker = _Tracker(frame_id=0, gesture="open_palm", landmarks=[(0.5, 0.5, 0.0)] * 21)
        executor = _RecordingExecutor()
        ui = _make_ui(tracker, executor)

        ui._update_live()
        self.assertTrue(ui._click_armed)

        # Single blink frame: landmarks dropped momentarily while recognizer holds gesture
        tracker.frame_id = 1
        tracker.landmarks = None
        ui._update_live()
        self.assertTrue(ui._click_armed)

        # Next frame recovers with fist -> left_click must still execute
        tracker.frame_id = 2
        tracker.gesture = "fist"
        tracker.raw_gesture = "fist"
        tracker.landmarks = [(0.5, 0.5, 0.0)] * 21
        ui._update_live()
        self.assertEqual([a for a, _ in executor.calls], ["move_mouse", "left_click"])

        # Sustained hand loss (gesture == "none") immediately releases drag and disarms
        ui._fist_drag_active = True
        tracker.frame_id = 3
        tracker.gesture = "none"
        tracker.raw_gesture = "none"
        tracker.landmarks = None
        ui._update_live()
        self.assertFalse(ui._click_armed)
        self.assertFalse(ui._fist_drag_active)
        self.assertEqual(executor.calls[-1], ("none", None))

    def test_prepare_inference_frame_preserves_aspect_ratio(self):
        import numpy as np
        from axis.tracker import HandTracker

        frame_480 = np.zeros((480, 640, 3), dtype=np.uint8)
        out_480 = HandTracker._prepare_inference_frame(frame_480)
        self.assertIs(out_480, frame_480)

        frame_720 = np.zeros((720, 1280, 3), dtype=np.uint8)
        out_720 = HandTracker._prepare_inference_frame(frame_720)
        self.assertEqual(out_720.shape, (360, 640, 3))

    def test_pinch_vertical_movement_zooms_without_unpinching(self):
        executor = actions.ActionExecutor(smoothing_mode="adaptive_ema")
        executor.enabled = True
        base_delta = 120 if sys.platform == "win32" else 1

        def pinched(y):
            lm = [(0.5, y, 0.0)] * 21
            lm[4] = (0.50, y - 0.01, 0.0)
            lm[8] = (0.505, y - 0.01, 0.0)
            lm[9] = (0.50, y, 0.0)
            return lm

        executor.execute("zoom_mode", pinched(0.50))
        executor.execute("zoom_mode", pinched(0.44))  # hand moves up -> zoom in (+delta)
        self.assertEqual(self.gui.scrolls, [base_delta])
        self.assertEqual(self.gui.keys_down, ["ctrl"])
        self.assertEqual(self.gui.keys_up, ["ctrl"])

        executor._last["zoom"] = 0.0
        executor.execute("zoom_mode", pinched(0.52))  # hand moves down -> zoom out (-delta)
        self.assertEqual(self.gui.scrolls, [base_delta, -base_delta])
        self.assertEqual(len(self.gui.keys_down), 2)
        self.assertEqual(len(self.gui.keys_up), 2)

    def test_stop_tracking_and_quit_release_active_drag(self):
        for method_name in ("_stop_tracking", "_quit"):
            tracker = _Tracker(frame_id=0, gesture="open_palm", landmarks=[(0.5, 0.5, 0.0)] * 21)
            tracker.stop = lambda: None
            executor = _RecordingExecutor()
            ui = _make_ui(tracker, executor)
            ui._fist_drag_active = True
            ui.start_btn = type("B", (), {"configure": lambda self, **kw: None})()
            ui.status_dot = type("D", (), {"configure": lambda self, **kw: None})()
            ui._reset_status = lambda: None
            ui._show_placeholder = lambda: None
            ui.root = type("R", (), {"after": lambda self, *a: None, "destroy": lambda self: None})()

            getattr(ui, method_name)()

            self.assertFalse(executor.enabled)
            self.assertEqual(executor.drag_released, 1)
            self.assertFalse(ui._fist_drag_active)

    def test_pinch_curled_index_not_fist_and_thumb_down_unmapped(self):
        from axis.classifier import FallbackRuleClassifier
        from axis.gestures import _MP_CATEGORY_MAP

        self.assertIsNone(_MP_CATEGORY_MAP["Thumb_Down"])

        lm = [(0.0, 0.0, 0.0)] * 21
        lm[9] = (0.0, -0.4, 0.0)
        lm[4] = (0.0, -0.60, 0.0)
        lm[5] = (0.0, -0.30, 0.0)
        lm[6] = (0.0, -0.45, 0.0)
        lm[8] = (0.01, -0.58, 0.0)  # pinch close to thumb, idx_ext > 0.48, tip dist < pip dist if curled
        # Make index tip closer to wrist than PIP so fingers_up_count == 0
        lm[6] = (0.0, -0.65, 0.0)
        lm[8] = (0.01, -0.60, 0.0)
        lm[10] = (0.0, -0.25, 0.0)
        lm[12] = (0.0, -0.15, 0.0)
        lm[14] = (0.0, -0.25, 0.0)
        lm[16] = (0.0, -0.15, 0.0)
        lm[18] = (0.0, -0.25, 0.0)
        lm[20] = (0.0, -0.15, 0.0)
        g, _ = FallbackRuleClassifier.classify(lm)
        self.assertEqual(g, "pinch")

    def test_open_palm_vetoes_false_mediapipe_thumbs_up(self):
        from axis.gestures import GestureRecognizer

        rec = GestureRecognizer(hold_frames=1, smoothing_frames=1)
        # 5-finger open hand where MediaPipe falsely spikes Thumb_Up
        open_lm = [(0.5, 0.5, 0.0)] * 21
        open_lm[0] = (0.5, 0.8, 0.0)
        for pip, tip, x in ((6, 8, 0.35), (10, 12, 0.45), (14, 16, 0.55), (18, 20, 0.65)):
            open_lm[pip] = (x, 0.50, 0.0)
            open_lm[tip] = (x, 0.30, 0.0)
        open_lm[2] = (0.28, 0.68, 0.0)
        open_lm[3] = (0.24, 0.60, 0.0)
        open_lm[4] = (0.20, 0.52, 0.0)
        res = rec.classify(open_lm, mp_gesture="Thumb_Up", mp_confidence=0.85)
        self.assertEqual(res.gesture, "open_palm")

        # True curled-finger thumbs up succeeds cleanly at >= 0.70
        tu_lm = [(0.5, 0.65, 0.0)] * 21
        tu_lm[0] = (0.5, 0.80, 0.0)
        for pip, tip in ((6, 8), (10, 12), (14, 16), (18, 20)):
            tu_lm[pip] = (0.5, 0.55, 0.0)
            tu_lm[tip] = (0.5, 0.70, 0.0)
        tu_lm[2] = (0.5, 0.55, 0.0)
        tu_lm[3] = (0.5, 0.42, 0.0)
        tu_lm[4] = (0.5, 0.30, 0.0)
        res_tu = rec.classify(tu_lm, mp_gesture="Thumb_Up", mp_confidence=0.74)
        self.assertEqual(res_tu.gesture, "thumbs_up")

    def test_sus_and_nasa_tlx_scoring(self):
        from evaluation.sus_questionnaire import calculate_sus, calculate_nasa_tlx

        self.assertEqual(calculate_sus([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]), 100.0)
        self.assertEqual(calculate_sus([3] * 10), 50.0)
        self.assertEqual(calculate_nasa_tlx([20, 40, 30, 50, 40, 60]), 40.0)


if __name__ == "__main__":
    unittest.main()
