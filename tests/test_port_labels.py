"""Verify Windows serial names do not duplicate COM suffixes."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from venti_updater import engine


class FriendlyPortTests(unittest.TestCase):
    def test_generic_serial_ports_are_listed_once(self):
        devices = [
            SimpleNamespace(device="COM12", description="USB Serial Device (COM12)", vid=0x1234, pid=1),
            SimpleNamespace(device="COM488", description="USB Serial Device (COM488)", vid=None, pid=None),
            SimpleNamespace(device="COM83", description="USB JTAG/serial debug unit (COM83)", vid=0x303A, pid=0x1001),
        ]
        with patch.object(engine.list_ports, "comports", return_value=devices):
            self.assertEqual(engine.friendly_ports(), [
                ("COM12", "USB Serial Device (COM12)"),
                ("COM488", "USB Serial Device (COM488)"),
                ("COM83", "Venti Tracker — ESP32-C3 (COM83)"),
            ])


if __name__ == "__main__":
    unittest.main()

