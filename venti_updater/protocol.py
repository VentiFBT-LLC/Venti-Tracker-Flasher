"""Wi-Fi serial command helpers. Never log plaintext or base64 credentials."""
import base64

def wifi_command(ssid: str, password: str) -> bytes:
    s = ssid.encode("utf-8")
    p = password.encode("utf-8")
    if not (1 <= len(s) <= 32):
        raise ValueError("Wi-Fi SSID must be 1-32 UTF-8 bytes")
    if len(p) > 64:
        raise ValueError("Wi-Fi password exceeds 64 UTF-8 bytes")
    if p and len(p) < 8:
        raise ValueError("Wi-Fi password must be at least 8 characters for typical WPA networks")
    # Firmware: src/serial/serialcommands.cpp -> cmdSet -> SET BWIFI
    return b"SET BWIFI " + base64.b64encode(s) + b" " + base64.b64encode(p) + b"\n"

def redact_log(line: str) -> str:
    import re
    return re.sub(r"(?i)SET\s+BWIFI\s+\S+\s+\S+", "SET BWIFI [REDACTED]", line)


def parse_imu_info(line):
    """Parse the primary sensor response to GET INFO (x y z w)."""
    import re, math
    pattern = (r"Sensor\[0\]:\s*(\S+)\s*\(\s*"
               r"([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)"
               r"\s*\)\s+is working:\s*(true|false),\s*had data:\s*(true|false)")
    match = re.search(pattern, line, re.IGNORECASE)
    if not match:
        return None
    try:
        values = tuple(float(match.group(i)) for i in range(2, 6))
    except ValueError:
        return None
    magnitude = math.sqrt(sum(v * v for v in values))
    if not math.isfinite(magnitude) or magnitude < 0.1 or magnitude > 2:
        return None
    return (match.group(1), tuple(v / magnitude for v in values),
            match.group(6).lower() == "true", match.group(7).lower() == "true")

def rotate_vector(q, vector):
    """Rotate a 3D vector by normalized quaternion (x, y, z, w)."""
    x, y, z, w = q
    vx, vy, vz = vector
    tx, ty, tz = 2 * (y*vz-z*vy), 2 * (z*vx-x*vz), 2 * (x*vy-y*vx)
    return (vx+w*tx+(y*tz-z*ty), vy+w*ty+(z*tx-x*tz), vz+w*tz+(x*ty-y*tx))


def parse_battery_info(line):
    """Read firmware-reported voltage and percentage; no interpretation."""
    import re, math
    match = re.search(r"Battery voltage:\s*([-+0-9.eE]+),\s*level:\s*([-+0-9.eE]+)%", line, re.I)
    if not match:
        return None
    try:
        voltage, level = (float(match.group(1)), float(match.group(2)))
    except ValueError:
        return None
    if not (math.isfinite(voltage) and math.isfinite(level)):
        return None
    return voltage, level

