import unittest
from unittest.mock import MagicMock, patch
from venti_updater import engine


def fake_serial(lines):
    ser = MagicMock()
    ser.__enter__.return_value = ser
    pending = list(lines)
    ser.read.side_effect = lambda _size: pending.pop(0) if pending else b""
    return ser


class QuerySensorTests(unittest.TestCase):
    def run_query(self, *chunks):
        with patch.object(engine, "open_without_reset", return_value=fake_serial(chunks)):
            return engine.query_sensor("COM3", timeout=0.5)

    def test_reports_detected_sensor_with_display_name(self):
        line = b"[INFO] Sensor[0]: ICM45686 (0.000 0.000 0.000 1.000) is working: true, had data: true\n"
        self.assertEqual(self.run_query(line), "ICM-45686")
        self.assertEqual(self.run_query(line.replace(b"ICM45686", b"LSM6DSV")), "LSM6DSV")
        self.assertEqual(self.run_query(line.replace(b"ICM45686", b"BMI270")), "BMI270")

    def test_no_sensor_found(self):
        line = b"Sensor[0]: Unknown (0 0 0 1) is working: false, had data: false\n"
        self.assertEqual(self.run_query(line), "")

    def test_no_answer(self):
        self.assertIsNone(self.run_query())
