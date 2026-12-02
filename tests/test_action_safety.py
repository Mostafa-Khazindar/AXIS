"""Mocked regression tests for ActionExecutor fail-safe shutdown."""

import unittest
from unittest.mock import Mock, patch

from axis import actions as actions_module
from axis.actions import ActionExecutor, _Mode


class _FakePyAutoGUI:
    class FailSafeException(Exception):
        pass

    def __init__(self, fail_mouse_down=False):
        self.fail_mouse_down = fail_mouse_down
        self.releases = []

    def size(self):
        return 1920, 1080

    def mouseDown(self):
        if self.fail_mouse_down:
            raise self.FailSafeException("corner")

    def mouseUp(self):
        self.releases.append(("mouseUp", None))

    def keyUp(self, key):
        self.releases.append(("keyUp", key))


class ActionSafetyTests(unittest.TestCase):
    def test_failsafe_latches_off_and_interrupts_drag(self):
        fake = _FakePyAutoGUI(fail_mouse_down=True)
        landmarks = [(0.5, 0.5, 0.0)] * 21

        with patch.object(actions_module, "pyautogui", fake), patch.object(
            actions_module, "_HAS_PYAUTOGUI", True
        ):
            executor = ActionExecutor()
            executor.enabled = True
            executor._move_mouse = Mock()
            executor.execute("drag", landmarks)

        self.assertFalse(executor.enabled)
        self.assertTrue(executor._failsafe_latched)
        self.assertFalse(executor._drag_active)
        self.assertEqual(executor.mode, _Mode.NORMAL)
        self.assertIsNone(executor._scroll_anchor)
        self.assertIsNone(executor._zoom_anchor)
        executor._move_mouse.assert_not_called()
        self.assertIn(("mouseUp", None), fake.releases)
        self.assertTrue({"ctrl", "shift", "alt", "win"}.issubset(
            {key for kind, key in fake.releases if kind == "keyUp"}
        ))

    def test_disabled_executor_requires_explicit_reactivation(self):
        fake = _FakePyAutoGUI()
        landmarks = [(0.5, 0.5, 0.0)] * 21

        with patch.object(actions_module, "pyautogui", fake), patch.object(
            actions_module, "_HAS_PYAUTOGUI", True
        ):
            executor = ActionExecutor()
            executor.enabled = False
            executor._move_mouse = Mock()
            executor.execute("move_mouse", landmarks)
            executor._move_mouse.assert_not_called()

            # Only an explicit reactivation permits dispatch again.
            executor.enabled = True
            executor.execute("move_mouse", landmarks)
            executor._move_mouse.assert_called_once_with(landmarks)

    def test_cleanup_releases_active_drag_state(self):
        fake = _FakePyAutoGUI()

        with patch.object(actions_module, "pyautogui", fake), patch.object(
            actions_module, "_HAS_PYAUTOGUI", True
        ):
            executor = ActionExecutor()
            executor.enabled = True
            executor._drag_active = True
            executor._mode = _Mode.DRAG
            executor._scroll_anchor = 0.4
            executor._zoom_anchor = 0.2
            executor.execute("none", None)

        self.assertFalse(executor._drag_active)
        self.assertEqual(executor.mode, _Mode.NORMAL)
        self.assertIsNone(executor._scroll_anchor)
        self.assertIsNone(executor._zoom_anchor)
        self.assertIn(("mouseUp", None), fake.releases)


if __name__ == "__main__":
    unittest.main()
