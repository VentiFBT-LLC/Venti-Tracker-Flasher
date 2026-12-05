import pathlib
import shutil
import tempfile
import unittest
from venti_updater import firmware

ROOT = pathlib.Path(__file__).resolve().parent.parent


class FirmwareTests(unittest.TestCase):
    def test_bundled_files_pass(self):
        image, boot = firmware.verify_all(ROOT / "firmware")
        self.assertEqual(image.name, firmware.FIRMWARE["filename"])
        self.assertEqual(boot.name, firmware.BOOT_HEADER["filename"])

    def test_modified_firmware_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for f in (ROOT / "firmware").glob("*.bin"):
                shutil.copy2(f, tmp)
            path = pathlib.Path(tmp) / firmware.FIRMWARE["filename"]
            data = bytearray(path.read_bytes())
            data[1000] ^= 0xFF
            path.write_bytes(bytes(data))
            with self.assertRaises(ValueError):
                firmware.verify_all(tmp)


if __name__ == "__main__":
    unittest.main()
