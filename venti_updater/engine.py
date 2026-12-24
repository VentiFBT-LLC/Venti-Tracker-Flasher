"""esptool / serial integration, with flash safety checks."""
import hashlib
import contextlib
import re
import pathlib
import time
import serial
from serial.tools import list_ports


TRACKER_LABEL = "Venti Tracker"

def ports():
    return [(p.device, p.description) for p in list_ports.comports()]

def friendly_ports():
    """Trackers for the selector, trackers first; flashing still uses the actual COM port.

    Built-in serial ports (motherboard COM1, Bluetooth serial links) have no USB
    vendor ID and are never trackers, so they are left out of the list.
    """
    trackers, others = [], []
    for p in list_ports.comports():
        if p.vid is None:
            continue
        port = p.device
        description = p.description or "Serial device"
        # Windows often includes the COM port in its device description already.
        description = re.sub(r"\s*\(COM\d+\)\s*$", "", description, flags=re.IGNORECASE).strip()
        if p.vid == 0x303A and p.pid == 0x1001:
            trackers.append((port, f"{TRACKER_LABEL} — ESP32-C3 ({port})"))
        elif "venti" in description.lower() or "ventifbt" in description.lower():
            trackers.append((port, f"{TRACKER_LABEL} ({port})"))
        else:
            others.append((port, f"{description} ({port})"))
    return trackers + others


def friendly_error(ex):
    """Turn common USB/serial failures into steps a customer can follow."""
    text = str(ex)
    lowered = text.lower()
    port = re.search(r"'(COM\d+)'", text)
    where = port.group(1) if port else "the tracker's port"
    if isinstance(ex, PermissionError) or "access is denied" in lowered or "permissionerror" in lowered:
        return (f"Can't open {where}: another program is using the tracker.\n\n"
                "Close SlimeVR Server (also right-click its icon by the clock and choose Exit), "
                "plus any other flasher windows or browser flasher tabs. Then unplug the tracker, "
                "plug it back in, click Refresh and try again.")
    if "could not open port" in lowered or "filenotfounderror" in lowered or "cannot find the file" in lowered:
        return (f"Can't find the tracker on {where}. Unplug it, plug it back in with a data USB "
                "cable, click Refresh and pick the tracker again.")
    return text

def verify_firmware(image_path, profile):
    """Accept only the exact bundled ESP32-C3 image (type, offset, size, SHA-256)."""
    if profile.get("chip") != "esp32c3":
        raise ValueError("Only ESP32-C3 images are accepted")
    if (profile.get("image_kind"), profile.get("flash_offset")) not in (
            ("merged", "0x0"), ("application", "0x10000")):
        raise ValueError("Unsupported image type or flash offset")
    expected = profile.get("sha256")
    if not expected or len(expected) != 64:
        raise ValueError("Firmware blocked: SHA-256 missing")
    image = pathlib.Path(image_path)
    if not image.is_file() or image.stat().st_size < 64 * 1024:
        raise ValueError("Firmware image missing or too small")
    if image.stat().st_size != profile.get("candidate_size"):
        raise ValueError("Firmware image length does not match the bundled firmware")
    with image.open("rb") as f:
        if f.read(1) != bytes([0xE9]):
            raise ValueError("Not an ESP32 image (missing 0xE9 header)")
    with image.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual.lower() != expected.lower():
        raise ValueError("Firmware SHA-256 does not match the bundled firmware")
    return actual


def esptool_call(args):
    import esptool
    esptool.main(args)


class _FlashProgressOutput:
    """Parse esptool's actual write percentages without exposing a terminal."""
    def __init__(self, callback, on_stage=None):
        self.callback = callback
        self.on_stage = on_stage
        self.reported_stages = set()
        self.buffer = ""
        self.last_percentage = -1

    def write(self, value):
        if not isinstance(value, str):
            value = str(value)
        self.buffer = (self.buffer + value)[-2048:]
        # Report only known messages, never arbitrary serial output.
        for marker, message in (("Connecting", "Connecting to bootloader"),
                                ("Writing at", "Writing firmware"),
                                ("Hash of data verified", "Firmware hash verified; resetting tracker"),
                                ("Hard resetting", "Resetting tracker"),
                                ("Watchdog reset", "Resetting tracker")):
            if marker in self.buffer and marker not in self.reported_stages:
                self.reported_stages.add(marker)
                if self.on_stage:
                    self.on_stage(message)
        # esptool v4 outputs e.g. 'Writing at 0x... (26 %)'.
        matches = re.findall(r"Writing at[^\r\n]*?\(\s*(\d{1,3})\s*%\s*\)", self.buffer)
        for raw in matches[-1:]:
            percentage = max(0, min(99, int(raw)))
            if percentage > self.last_percentage:
                self.last_percentage = percentage
                self.callback(percentage)
        return len(value)

    def flush(self):
        pass

    def isatty(self):
        return False


def flash(port, image, manifest, *, on_progress=None, on_stage=None,
          boot_image=None):
    verify_firmware(image, manifest)
    # Never write an application-only binary at 0x0. When boot_image (the
    # verified bootloader + partition table header) is supplied, write it at
    # 0x0 together with the application at 0x10000 so blank boards boot too.
    offset = manifest["flash_offset"]
    regions = [offset, str(image)]
    if boot_image is not None:
        if offset != "0x10000":
            raise ValueError("Bootloader header can only be combined with an application image")
        regions = ["0x0", str(boot_image)] + regions
    args = ["--chip", "esp32c3", "--port", port, "--baud", "460800",
            "--after", "watchdog_reset", "write_flash"] + regions
    if on_progress is None:
        esptool_call(args)
    else:
        # esptool's CLI writes its progress messages to stdout on v4.
        # Completion is set to 100% by the GUI only if esptool returns normally.
        output = _FlashProgressOutput(on_progress, on_stage)
        try:
            with contextlib.redirect_stdout(output):
                esptool_call(args)
        except (serial.SerialException, OSError) as exc:
            # A USB reset can invalidate the COM handle. Only continue when
            # esptool confirmed the write hash AND entered its reset stage.
            verified = "Hash of data verified" in output.reported_stages
            resetting = bool({"Hard resetting", "Watchdog reset"} & output.reported_stages)
            if not (verified and resetting):
                raise
            if on_stage:
                on_stage("Verified write; USB disconnected during reset. Waiting to reconnect.")
            # The caller still requires the same tracker and a Wi-Fi ACK.

def send_wifi(port, ssid, password, timeout=12):
    from .protocol import wifi_command
    cmd = wifi_command(ssid, password)
    # ESP32-C3 native USB CDC can re-enumerate after flashing.
    with serial.Serial(port, 115200, timeout=0.4, write_timeout=3) as ser:
        ser.reset_input_buffer()
        ser.write(cmd)
        ser.flush()
        import time
        end = time.monotonic() + timeout
        output = bytearray()
        while time.monotonic() < end:
            output.extend(ser.read(256))
            if b"CMD SET BWIFI OK" in output:
                return "Wi-Fi settings acknowledged by tracker"
            if b"CMD SET BWIFI ERROR" in output:
                raise RuntimeError("Tracker rejected Wi-Fi credentials")
        raise TimeoutError("No Wi-Fi acknowledgement received; connection not verified")


def port_identity(port):
    """Remember USB identity so credentials are never sent to a different tracker."""
    for device in list_ports.comports():
        if device.device == port:
            return (device.vid, device.pid, device.serial_number)
    raise ValueError("Selected tracker is no longer connected")

def wait_for_same_tracker(original_port, identity, timeout=30):
    """Only match a unique USB serial identity after reboot."""
    vid, pid, serial_number = identity
    if not serial_number:
        raise RuntimeError("Tracker USB identity unavailable; automatic Wi-Fi setup cannot safely identify it.")
    deadline = time.monotonic() + timeout
    time.sleep(2)
    while time.monotonic() < deadline:
        matches = [p.device for p in list_ports.comports()
                   if (p.vid, p.pid, p.serial_number) == (vid, pid, serial_number)]
        if len(matches) == 1:
            return matches[0]
        time.sleep(1)
    raise TimeoutError("The same tracker did not reconnect in time.")

def configure_wifi_after_flash(port, identity, ssid, password, on_progress=None):
    """Retry while the freshly flashed tracker starts; never select another device."""
    last_error = None
    for attempt in range(1, 4):
        if on_progress:
            on_progress("Waiting for tracker and sending Wi-Fi (attempt %d of 3)" % attempt)
        try:
            target = wait_for_same_tracker(port, identity, timeout=20)
            return send_wifi(target, ssid, password, timeout=12)
        except RuntimeError:
            raise
        except (TimeoutError, serial.SerialException, OSError) as ex:
            last_error = ex
            if attempt < 3:
                time.sleep(3)
    raise TimeoutError("Tracker did not acknowledge Wi-Fi after three attempts; "
                       "its startup or USB connection may need attention. "
                       "Last error: %s" % (last_error or "none")) from last_error


def preview_imu(port, stop_event, on_sample, timeout=12, on_battery=None):
    """Poll the normal firmware's GET INFO command; no Wi-Fi changes."""
    from .protocol import parse_imu_info, parse_battery_info
    with serial.Serial(port, 115200, timeout=0.01, write_timeout=3) as ser:
        ser.reset_input_buffer()
        buffer = bytearray()
        last_sample = time.monotonic()
        next_request = 0
        request_pending = False
        while not stop_event.is_set():
            now = time.monotonic()
            if not request_pending and now >= next_request:
                ser.write(b"GET INFO\n")
                ser.flush()
                request_pending = True
                next_request = now + (1.0 / 15.0)
            buffer.extend(ser.read(512))
            if len(buffer) > 8192:
                del buffer[:-4096]
            while b"\n" in buffer:
                raw, _, remainder = buffer.partition(b"\n")
                buffer = bytearray(remainder)
                line = raw.decode("utf-8", errors="replace")
                sample = parse_imu_info(line)
                battery = parse_battery_info(line)
                if battery is not None and on_battery is not None:
                    on_battery(battery)
                if sample is not None:
                    request_pending = False
                    on_sample(sample)
                    last_sample = time.monotonic()
            if time.monotonic() - last_sample > timeout:
                raise TimeoutError("No IMU response over USB. Ensure tracker is on normally, not in flash mode.")


SENSOR_DISPLAY_NAMES = {"LSM6DSV": "LSM6DSV", "ICM45686": "ICM-45686", "BMI270": "BMI270"}


def open_without_reset(port, **kwargs):
    """Open the tracker's USB serial port without toggling DTR/RTS.

    On ESP32-C3 native USB, the default DTR/RTS changes when a port opens can
    restart the tracker, which then needs several seconds to answer.
    """
    ser = serial.Serial(baudrate=115200, **kwargs)
    ser.port = port
    ser.dtr = False
    ser.rts = False
    ser.open()
    return ser


def query_sensor(port, timeout=10):
    """Ask running tracker firmware which sensor it has (GET INFO).

    Returns the sensor name, "" when the firmware answers but found no sensor,
    or None when nothing answers (blank board, flash mode or not Venti firmware).
    """
    import re
    pattern = re.compile(r"Sensor\[0\]:\s*([A-Za-z0-9_-]+)")
    with open_without_reset(port, timeout=0.2, write_timeout=3) as ser:
        ser.reset_input_buffer()
        buffer = b""
        deadline = time.monotonic() + timeout
        next_request = 0
        while time.monotonic() < deadline:
            if time.monotonic() >= next_request:
                ser.write(b"GET INFO\n")
                ser.flush()
                next_request = time.monotonic() + 1.0
            buffer = (buffer + ser.read(512))[-8192:]
            match = pattern.search(buffer.decode("utf-8", errors="replace"))
            if match:
                name = match.group(1)
                if name.lower() in ("unknown", "empty", "none"):
                    return ""
                return SENSOR_DISPLAY_NAMES.get(name, name)
    return None

