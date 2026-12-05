# Venti Tracker Flasher

Windows app to update the firmware on VentiFBT SlimeVR trackers and set up their Wi-Fi, all over USB.

It installs **SlimeVR firmware v0.7.4** (latest) and works on any VentiFBT tracker, including ones that have never been flashed.

## Download

Get the latest **VentiTrackerFlasher-Windows.zip** from the [Releases](../../releases/latest) page.

## How to use

1. Extract the whole zip, then run **VentiTrackerFlasher.exe**. Keep the `_internal` folder next to the EXE.
2. Turn the tracker on and plug it into your PC with a USB-C data cable. Click **Refresh** and pick it under **Connected tracker**.
   The app shows your tracker's sensor (LSM6DSV, ICM-45686 or BMI270). New or older trackers show it after flashing. There's nothing to choose.
3. Enter your Wi-Fi name and password (2.4 GHz network).
4. Click **Flash Firmware** and leave the tracker plugged in until it says **DONE**.
5. Optional: click **USB IMU Preview** and rotate the tracker to check that it moves.

Repeat for each tracker, then open SlimeVR. Your trackers will show up there automatically.

**Wi-Fi only:** to change the Wi-Fi network without reflashing, fill in the Wi-Fi fields and click **Send Wi-Fi only**.

## Troubleshooting

- **Tracker not in the list:** try another USB cable (some only charge), turn the tracker on, and click **Refresh**.
- **Wi-Fi setup didn't finish:** unplug and replug the tracker, then click **Send Wi-Fi only**.
- **Windows SmartScreen warning:** click **More info → Run anyway**.

Need help? Contact us at [ventifbt.store](https://ventifbt.store).

## Build from source

The app is open source. To build it yourself on Windows with Python 3.12:

```
pip install -r requirements.txt
python -m unittest discover -s tests -t .
python scripts/package_windows.py
```

The app is created in `dist/VentiTrackerFlasher`. You can also run it without building: `python -m venti_updater.app`.

| Folder | What's in it |
|---|---|
| `venti_updater/app.py` | The window and buttons |
| `venti_updater/engine.py` | USB flashing (esptool), Wi-Fi setup and sensor check |
| `venti_updater/protocol.py` | Messages sent to and read from the tracker |
| `venti_updater/firmware.py` | The bundled firmware and its SHA-256 checks |
| `firmware/` | The firmware files the app installs |

Pull requests and forks for other boards are welcome.

## License

[MIT](LICENSE) © Venti FBT LLC. The bundled SlimeVR firmware and Python packages keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
