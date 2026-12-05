"""Build the portable Windows app (dist/VentiTrackerFlasher) with PyInstaller.

Run from the repository root on Windows:  python scripts/package_windows.py
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from venti_updater import firmware

NAME = "VentiTrackerFlasher"


def main():
    if pathlib.Path.cwd() != ROOT:
        raise SystemExit("Run from the repository root")
    image, boot = firmware.verify_all(ROOT / "firmware")
    subprocess.run([sys.executable, "scripts/build_icon.py"], check=True)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
        "--noupx", "--windowed", "--name", NAME,
        "--icon", "build/venti_frog.ico", "--collect-all", "esptool",
        "--collect-all", "serial", "--paths", ".",
        "--hidden-import", "venti_updater.engine", "--hidden-import", "venti_updater.protocol",
        "--hidden-import", "venti_updater.firmware",
        "--add-data", f"{image.relative_to(ROOT).as_posix()};firmware",
        "--add-data", f"{boot.relative_to(ROOT).as_posix()};firmware",
        "--add-data", "build/venti_frog_header.png;assets",
        "--add-data", "build/venti_frog.ico;assets",
        "--add-data", "LICENSE;.",
        "--add-data", "THIRD_PARTY_NOTICES.md;.",
        "venti_updater/app.py",
    ], check=True)
    destination = ROOT / "dist" / NAME
    firmware.verify_all(destination / "_internal" / "firmware")
    print("Packaged:", destination)


if __name__ == "__main__":
    main()
