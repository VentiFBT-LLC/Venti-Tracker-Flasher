"""Firmware bundled with the flasher, pinned by size and SHA-256."""
import hashlib
from pathlib import Path
from venti_updater import engine

FIRMWARE_LABEL = "SlimeVR firmware v0.7.4 (latest)"

# One image for every Venti tracker: the sensor (BMI270, LSM6DSV or
# ICM-45686) is detected automatically when the tracker starts.
FIRMWARE = {
    "filename": "esp32c3_auto-firmware.bin",
    "candidate_size": 1297712,
    "sha256": "3e5ab49e83936659d1148b72682b47240f462fdb87f955ed9efe8023fa9fab58",
    "chip": "esp32c3", "image_kind": "application", "flash_offset": "0x10000",
    "firmware_version": FIRMWARE_LABEL,
}

# First 64 KiB of flash: ESP32-C3 bootloader (0x0), default 4 MB partition
# table (0x8000), blank NVS (0x9000) and OTA data selecting app0 (0xE000).
# Writing it together with the firmware lets brand-new (blank) boards start
# and clears old Wi-Fi settings.
BOOT_HEADER = {
    "filename": "esp32c3-bootloader-partitions.bin",
    "size": 0x10000,
    "sha256": "9e5bdb140e3400de5d7aa1398f60dfe57e5fa6d89ab2da431e679d62c3b7502c",
    "app_partition_size": 0x140000,
}


def boot_header(directory):
    """Return the bundled bootloader/partition header after size and hash pass."""
    image = Path(directory) / BOOT_HEADER["filename"]
    if not image.is_file():
        raise ValueError("Bootloader/partition file missing from firmware folder")
    data = image.read_bytes()
    if len(data) != BOOT_HEADER["size"] or data[0] != 0xE9:
        raise ValueError("Bootloader/partition file is the wrong size or not an ESP32 image")
    if hashlib.sha256(data).hexdigest() != BOOT_HEADER["sha256"]:
        raise ValueError("Bootloader/partition file SHA-256 does not match")
    return image


def firmware_image(directory):
    """Return the firmware image only after its exact size and hash pass."""
    image = Path(directory) / FIRMWARE["filename"]
    engine.verify_firmware(image, FIRMWARE)
    if FIRMWARE["candidate_size"] > BOOT_HEADER["app_partition_size"]:
        raise ValueError("Firmware is larger than the app partition")
    return image


def verify_all(directory):
    """Fail packaging or startup checks if a bundled file is missing or wrong."""
    return firmware_image(directory), boot_header(directory)
