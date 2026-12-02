"""Mocked regression tests for the reversible cursor smoothing modes."""

import unittest
from unittest.mock import patch

import axis.actions as actions


class _PyAutoGUI:
    def __init__(self):
        self.cursor = (0, 0)
        self.moves = []

    def size(self):
        return (1000, 800)

    def position(self):
        return self.cursor

    def moveTo(self, x, y, duration=0):
        self.cursor = (x, y)
        self.moves.append((x, y, duration))


def _landmarks(x, y=0.5):
    points = [(0.5, 0.5, 0.0)] * 21
    points[8] = (x, y, 0.0)
    return points


class CursorFilteringTests(unittest.TestCase):
    def setUp(self):
        self.gui = _PyAutoGUI()
        self.patch_gui = patch.multiple(
            actions, pyautogui=self.gui, _HAS_PYAUTOGUI=True,
        )
        self.patch_gui.start()
        self.addCleanup(self.patch_gui.stop)

    def _executor(self, mode="adaptive_ema"):
        executor = actions.ActionExecutor(
            smoothing=0.35,
            click_cooldown=0.5,
            smoothing_mode=mode,
        )
        executor.enabled = True
        return executor

    def test_stationary_input_converges_without_repeated_cursor_moves(self):
        executor = self._executor()
        for _ in range(20):
            executor._move_mouse(_landmarks(0.5))
        self.assertGreaterEqual(len(self.gui.moves), 1)
        self.assertLessEqual(len(self.gui.moves), 2)

    def test_abrupt_stop_does_not_use_kalman_velocity_prediction(self):
        executor = self._executor()
        executor._move_mouse(_landmarks(0.5))
        for x in (0.56, 0.62, 0.68):
            executor._move_mouse(_landmarks(x))
        before = len(self.gui.moves)
        for _ in range(10):
            executor._move_mouse(_landmarks(0.68))
        self.assertEqual(executor.smoothing_mode, "adaptive_ema")
        self.assertLessEqual(len(self.gui.moves) - before, 4)

    def test_slow_movement_remains_monotonic(self):
        executor = self._executor()
        for x in (0.50, 0.505, 0.51, 0.515, 0.52):
            executor._move_mouse(_landmarks(x))
        xs = [move[0] for move in self.gui.moves]
        self.assertEqual(xs, sorted(xs))

    def test_mode_switch_resets_internal_filter_state_without_moving_cursor(self):
        executor = self._executor("kalman_ema")
        executor._move_mouse(_landmarks(0.5))
        cursor_before = self.gui.cursor
        executor.update_settings(smoothing_mode="adaptive_ema")
        self.assertEqual(executor.smoothing_mode, "adaptive_ema")
        self.assertIsNone(executor._prev_smooth_x)
        self.assertEqual(self.gui.cursor, cursor_before)
        executor._move_mouse(_landmarks(0.52))
        self.assertTrue(self.gui.moves)

    def test_tracking_interruption_can_resume_from_fresh_input(self):
        executor = self._executor()
        executor._move_mouse(_landmarks(0.5))
        executor._reset_cursor_filter()
        self.assertIsNone(executor._prev_smooth_x)
        executor._move_mouse(_landmarks(0.6))
        self.assertTrue(self.gui.moves)


if __name__ == "__main__":
    unittest.main()
