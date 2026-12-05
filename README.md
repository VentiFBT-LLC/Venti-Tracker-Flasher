# Venti Tracker Flasher

Windows app to update the firmware on VentiFBT SlimeVR trackers and set up their Wi-Fi, all over USB.

It installs **SlimeVR firmware v0.7.4** (latest) and works on any VentiFBT tracker, including ones that have never been flashed.

## Download

Get the latest **VentiTrackerFlasher-Windows.zip** from the [Releases](../../releases/latest) page.

## How to use

1. Extract the whole zip, then run **VentiTrackerFlasher.exe**. Keep the `_internal` folder next to the EXE.
2. Plug the tracker into your PC with a USB-C data cable and turn it on. Click **Refresh** and pick it under **Connected tracker**.
3. Choose your tracker's sensor (**LSM6DSV**, **ICM-45686** or **BMI270**). If you're not sure, check your order or contact us.
4. Enter your Wi-Fi name and password (2.4 GHz network).
5. Click **Flash Firmware** and leave the tracker plugged in until it says **DONE**.
6. Optional: click **USB IMU Preview** and rotate the tracker to check that it moves.

Repeat for each tracker, then open SlimeVR. Your trackers will show up there automatically.

**Wi-Fi only:** to change the Wi-Fi network without reflashing, fill in the Wi-Fi fields and click **Send Wi-Fi only**.

## Troubleshooting

- **Tracker not in the list:** try another USB cable (some only charge), turn the tracker on, and click **Refresh**.
- **Wi-Fi setup didn't finish:** unplug and replug the tracker, then click **Send Wi-Fi only**.
- **Windows SmartScreen warning:** click **More info → Run anyway**.

Need help? Contact us at [ventifbt.store](https://ventifbt.store).
