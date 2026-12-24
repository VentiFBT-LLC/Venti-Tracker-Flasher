"""Tracker list: built-in ports hidden, trackers first, no doubled COM suffixes."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from venti_updater import engine


class FriendlyPortTests(unittest.TestCase):
    def test_trackers_first_and_built_in_ports_hidden(self):
        devices = [
            SimpleNamespace(device="COM1", description="Communications Port (COM1)", vid=None, pid=None),
            SimpleNamespace(device="COM12", description="USB Serial Device (COM12)", vid=0x1234, pid=1),
            SimpleNamespace(device="COM83", description="USB JTAG/serial debug unit (COM83)", vid=0x303A, pid=0x1001),
        ]
        with patch.object(engine.list_ports, "comports", return_value=devices):
            self.assertEqual(engine.friendly_ports(), [
                ("COM83", "Venti Tracker — ESP32-C3 (COM83)"),
                ("COM12", "USB Serial Device (COM12)"),
            ])

    def test_port_in_use_message(self):
        message = engine.friendly_error(
            Exception("could not open port 'COM5': PermissionError(13, 'Access is denied.', None, 5)"))
        self.assertIn("COM5", message)
        self.assertIn("SlimeVR Server", message)

    def test_other_errors_unchanged(self):
        self.assertEqual(engine.friendly_error(ValueError("Wi-Fi password too short")),
                         "Wi-Fi password too short")


if __name__ == "__main__":
    unittest.main()
