# Third-party notices

The flasher's own code is MIT-licensed (see `LICENSE`). It also includes or bundles the following.

## SlimeVR Tracker firmware

`firmware/esp32c3_auto-firmware.bin` and `firmware/esp32c3-bootloader-partitions.bin` are built from
[SlimeVR Tracker firmware](https://github.com/SlimeVR/SlimeVR-Tracker-ESP) v0.7.4 with Venti's board
configuration and changes. SlimeVR firmware is dual-licensed under the MIT License or the
Apache License 2.0. Its MIT notice:

```
MIT License

Copyright (c) 2020 Eiren Rain and SlimeVR Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

The bootloader is part of the Espressif ESP-IDF / Arduino-ESP32 framework, licensed under the
Apache License 2.0.

## Python packages bundled in the Windows app

| Package | License | Source |
|---|---|---|
| [esptool](https://github.com/espressif/esptool) | GPL-2.0-or-later | https://github.com/espressif/esptool |
| [pyserial](https://github.com/pyserial/pyserial) | BSD-3-Clause | https://github.com/pyserial/pyserial |
| [PyInstaller](https://pyinstaller.org) bootloader | GPL-2.0 with bootloader exception | https://github.com/pyinstaller/pyinstaller |
| Python | PSF License | https://www.python.org |

esptool is used unmodified. Its full source code, including the exact version used in a build
(listed in `requirements.txt`), is available at the link above.

Pillow (HPND license) is used only at build time to make the app icon and is not bundled.
