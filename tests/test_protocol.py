import base64
import unittest
from venti_updater.protocol import wifi_command, redact_log

class ProtocolTests(unittest.TestCase):
    def test_command(self):
        self.assertEqual(wifi_command("Test", "12345678"), b"SET BWIFI VGVzdA== MTIzNDU2Nzg=\n")
    def test_limit(self):
        with self.assertRaises(ValueError): wifi_command("X"*33, "12345678")
    def test_redaction(self):
        self.assertNotIn("VGVzdA==", redact_log("SET BWIFI VGVzdA== MTIz"))
if __name__ == "__main__": unittest.main()

