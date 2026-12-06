"""Regression test for safe Desktop zoom modifier cleanup."""

import unittest
from unittest.mock import patch

import axis.actions as actions_module
from axis.actions import ActionExecutor


class _FakePyAutoGUI:
    class FailSafeException(Exception):
        pass

    def __init__(self):
        self.keys_down = []
        self.keys_up = []

    def size(self):
        return 1920, 1080

    def keyDown(self, key):
        self.keys_down.append(key)

    def keyUp(self, key):
        self.keys_up.append(key)

    def scroll(self, _amount):
        raise RuntimeError("simulated scroll error")


class ZoomModifierCleanupTests(unittest.TestCase):
    def test_zoom_releases_ctrl_when_scroll_fails(self):
        fake = _FakePyAutoGUI()
        near = [(0.5, 0.5, 0.0)] * 21
        near[4] = (0.45, 0.5, 0.0)
        near[8] = (0.50, 0.5, 0.0)
        far = [(0.5, 0.5, 0.0)] * 21
        far[4] = (0.40, 0.5, 0.0)
        far[8] = (0.60, 0.5, 0.0)

        with patch.object(actions_module, "pyautogui", fake), patch.object(
            actions_module, "_HAS_PYAUTOGUI", True
        ):
            executor = ActionExecutor()
            executor.enabled = True
            executor.execute("zoom_mode", near)
            executor.execute("zoom_mode", far)

        self.assertEqual(fake.keys_down, ["ctrl"])
        self.assertEqual(fake.keys_up, ["ctrl"])


if __name__ == "__main__":
    unittest.main()
