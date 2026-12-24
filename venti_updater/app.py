"""Venti Tracker Flasher - Windows GUI."""
import os
import pathlib
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

# Import via explicit package path so PyInstaller reliably collects engine and protocol.
from venti_updater import engine
from venti_updater import firmware
from venti_updater.branding import ICON_PNG_BASE64

FIRMWARE_LABEL = firmware.FIRMWARE_LABEL
ROOT = pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).resolve().parent.parent))
FIRMWARE_DIRECTORY = ROOT / "firmware"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Venti Tracker Flasher")
        self.frog_icon_full = tk.PhotoImage(data=ICON_PNG_BASE64)
        # Header artwork is Lanczos-scaled during the Windows build.
        header_png = ROOT / "assets" / "venti_frog_header.png"
        self.frog_icon = (tk.PhotoImage(file=str(header_png))
                          if header_png.is_file()
                          else self.frog_icon_full.subsample(2, 2))
        # Never use a fully transparent PhotoImage as a Windows title icon:
        # Windows renders it as a black square, including on the taskbar.
        icon_path = ROOT / "assets" / "venti_frog.ico"
        if sys.platform == "win32" and icon_path.is_file():
            self.iconbitmap(str(icon_path))
            self.after(0, self.hide_windows_titlebar_icon)
        else:
            self.iconphoto(True, self.frog_icon_full)
        self.geometry("740x760")
        self.minsize(660, 640)
        self.port = tk.StringVar()
        self.device_label = tk.StringVar()
        self.device_ports = {}
        self.ssid = tk.StringVar()
        self.password = tk.StringVar()
        self.include_wifi = tk.BooleanVar(value=True)
        self.detected_sensor = tk.StringVar(value="Tracker sensor: select a tracker")
        self.sensor_query_running = False
        self.busy = False
        self.flash_active = False
        self.flash_percent = tk.IntVar(value=0)
        self.flash_result = tk.StringVar(value="Ready to flash")
        self.events = queue.Queue()
        self.make_widgets()
        self.refresh_ports()
        self.after(40, self.drain_events)

    def hide_windows_titlebar_icon(self):
        """Hide the title-bar icon without altering the EXE's taskbar icon."""
        if sys.platform != "win32":
            return
        import ctypes
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.winfo_id()) or self.winfo_id()
            GWL_EXSTYLE = -20
            WS_EX_DLGMODALFRAME = 0x00000001
            SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_FRAMECHANGED = 0x1, 0x2, 0x4, 0x20
            flags = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, flags | WS_EX_DLGMODALFRAME)
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0,
                                SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_FRAMECHANGED)
        except OSError:
            pass

    # ----- layout -------------------------------------------------------
    def make_widgets(self):
        header = ttk.Frame(self)
        header.pack(fill="x", padx=14, pady=(12, 1))
        ttk.Label(header, image=self.frog_icon).pack(side="left", padx=(0, 10))
        heading = ttk.Frame(header)
        heading.pack(side="left", fill="x", expand=True)
        ttk.Label(heading, text="Venti Tracker Flasher",
                  font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(heading, text=FIRMWARE_LABEL + " • Wi-Fi setup").pack(anchor="w")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=14, pady=(8, 4))

        ports_row = ttk.Frame(body)
        ports_row.pack(fill="x", pady=5)
        ttk.Label(ports_row, text="Connected tracker:").pack(side="left")
        self.combobox = ttk.Combobox(ports_row, textvariable=self.device_label, state="readonly")
        self.combobox.pack(side="left", fill="x", expand=True, padx=8)
        self.combobox.bind("<<ComboboxSelected>>", lambda _e: self.query_selected_sensor())
        ttk.Button(ports_row, text="Refresh", command=self.refresh_ports).pack(side="left")
        ttk.Label(body, textvariable=self.detected_sensor,
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 3))

        wifi = ttk.LabelFrame(body, text="Wi-Fi setup")
        wifi.pack(fill="x", pady=(5, 5))
        ttk.Checkbutton(wifi, text="Send Wi-Fi after flashing", variable=self.include_wifi
                        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=3)
        ttk.Label(wifi, text="Network name").grid(row=1, column=0, sticky="w", padx=8)
        ttk.Entry(wifi, textvariable=self.ssid).grid(row=1, column=1, sticky="ew", padx=8, pady=3)
        ttk.Label(wifi, text="Password").grid(row=2, column=0, sticky="w", padx=8)
        ttk.Entry(wifi, textvariable=self.password, show="•"
                  ).grid(row=2, column=1, sticky="ew", padx=8, pady=3)
        wifi.columnconfigure(1, weight=1)
        self.wifi_btn = ttk.Button(wifi, text="Send Wi-Fi only", command=self.wifi)
        self.wifi_btn.grid(row=3, column=0, columnspan=2, sticky="ew", padx=8, pady=4)

        self.preview_btn = ttk.Button(body, text="USB IMU Preview", command=self.start_imu_preview)
        self.preview_btn.pack(fill="x", pady=(2, 5))

        firmware_frame = ttk.LabelFrame(body, text="Firmware")
        firmware_frame.pack(fill="x", pady=7)
        ttk.Label(firmware_frame, text=FIRMWARE_LABEL + " — works with every Venti tracker",
                  wraplength=640).pack(anchor="w", padx=9, pady=(8, 8))

        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=6)
        self.flash_btn = ttk.Button(buttons, text="Flash Firmware", command=self.flash)
        self.flash_btn.pack(side="left", padx=(0, 8))

        progress_frame = ttk.LabelFrame(body, text="Firmware flashing progress")
        progress_frame.pack(fill="x", pady=(5, 7))
        self.progress_bar = ttk.Progressbar(
            progress_frame, orient="horizontal", mode="indeterminate", maximum=100,
            variable=self.flash_percent)
        self.progress_bar.pack(fill="x", padx=9, pady=(8, 4))
        self.disconnect_warning = ttk.Label(
            progress_frame,
            text="WARNING: FLASHING IN PROGRESS. DO NOT TOUCH THE TRACKER. "
                 "UNPLUGGING THE TRACKER COULD RENDER IT PERMANENTLY UNUSABLE!",
            font=("Segoe UI", 10, "bold"), foreground="#C00000",
            wraplength=620, justify="center")
        # The warning is shown only while a firmware write is in progress.
        self.progress_text = ttk.Label(progress_frame, textvariable=self.flash_result)
        self.progress_text.pack(anchor="w", padx=9, pady=(0, 8))

        self.status = tk.StringVar(value="Ready — connect your tracker using USB.")
        ttk.Label(self, textvariable=self.status).pack(anchor="w", padx=14, pady=(2, 4))
        log_frame = ttk.LabelFrame(self, text="Activity log")
        log_frame.pack(fill="both", padx=14, pady=(3, 10))
        self.logbox = tk.Text(log_frame, wrap="word", state="disabled", height=5)
        self.logbox.pack(fill="both", expand=True, padx=6, pady=6)
        self.log("Select a tracker, flash firmware, then open USB IMU Preview.")

    @property
    def action_buttons(self):
        return (self.flash_btn, self.preview_btn, self.wifi_btn)

    def set_buttons(self, state):
        for button in self.action_buttons:
            button.configure(state=state)

    def log(self, msg):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", f"[{datetime.now():%H:%M:%S}] {msg}\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    # ----- tracker selection --------------------------------------------
    def refresh_ports(self):
        items = engine.friendly_ports()
        self.device_ports = {label: port for port, label in items}
        self.combobox["values"] = [label for _, label in items]
        previous_port = self.port.get()
        selected_label = next((label for port, label in items if port == previous_port), None)
        if selected_label is None and items:
            selected_label = items[0][1]
        self.device_label.set(selected_label or "")
        self.port.set(self.device_ports.get(selected_label, ""))
        self.log("Detected devices: " + (", ".join(label for _, label in items) if items else "none"))
        self.query_selected_sensor()

    def query_selected_sensor(self):
        """Ask the selected tracker which sensor it has and show it."""
        port = self.device_ports.get(self.device_label.get())
        if not port:
            self.detected_sensor.set("Tracker sensor: no tracker connected")
            return
        if self.busy or self.sensor_query_running:
            return
        self.sensor_query_running = True
        self.detected_sensor.set("Tracker sensor: checking (a few seconds)...")

        def worker():
            try:
                name = engine.query_sensor(port)
            except Exception:
                name = None
            self.events.put(("sensor_info", "Sensor", name))
        threading.Thread(target=worker, daemon=True).start()

    def selected_port(self):
        """Resolve the friendly selection to the actual COM port."""
        port = self.device_ports.get(self.device_label.get())
        if not port:
            raise ValueError("Connect a tracker, refresh the list and select it.")
        self.port.set(port)
        return port

    def still_checking(self):
        if self.sensor_query_running:
            messagebox.showinfo("One moment", "Still checking the tracker. Try again in a few seconds.")
            return True
        return False

    # ----- USB IMU preview ----------------------------------------------
    def start_imu_preview(self):
        if self.busy or self.still_checking():
            return
        try:
            port = self.selected_port()
        except ValueError as ex:
            return messagebox.showerror("Select tracker", str(ex))
        self.busy = True
        self.set_buttons("disabled")
        self.imu_stop = threading.Event()
        self.imu_window = tk.Toplevel(self)
        self.imu_window.title("USB IMU Preview")
        self.imu_window.geometry("400x405")
        self.imu_window.protocol("WM_DELETE_WINDOW", self.close_imu_preview)
        self.imu_status = tk.StringVar(value="Waiting for tracker response. Turn it on normally.")
        ttk.Label(self.imu_window, text="Move and rotate the tracker",
                  font=("Segoe UI", 12, "bold")).pack(pady=(10, 4))
        ttk.Label(self.imu_window, textvariable=self.imu_status, wraplength=350).pack(pady=3)
        self.imu_canvas = tk.Canvas(self.imu_window, width=320, height=240,
                                    background="#f3f5f0", highlightthickness=0)
        self.imu_canvas.pack(pady=4)
        ttk.Label(self.imu_window, text="Arrows show the reported X, Y and Z orientation axes.",
                  wraplength=350).pack()
        self.imu_details = tk.StringVar(value="Waiting for tracker data...")
        self.battery_text = "Battery: waiting for data"
        self.last_sample = None
        self.details_frame = ttk.Frame(self.imu_window)
        self.details_open = False
        self.details_btn = ttk.Button(self.imu_window, text="Show tracker data ▼",
                                      command=self.toggle_imu_details)
        self.details_btn.pack(pady=3)
        ttk.Label(self.details_frame, textvariable=self.imu_details,
                  justify="left", wraplength=370).pack(anchor="w", padx=8, pady=5)
        ttk.Button(self.imu_window, text="Stop preview", command=self.close_imu_preview).pack(pady=5)

        def worker():
            try:
                engine.preview_imu(
                    port, self.imu_stop,
                    lambda sample: self.events.put(("imu_sample", "IMU preview", sample)),
                    on_battery=lambda data: self.events.put(("imu_battery", "IMU preview", data)))
                result = "Preview stopped."
            except Exception as ex:
                result = "Preview stopped: " + engine.friendly_error(ex)
            self.events.put(("imu_stopped", "IMU preview", result))
        threading.Thread(target=worker, daemon=True).start()

    def toggle_imu_details(self):
        self.details_open = not self.details_open
        if self.details_open:
            self.details_frame.pack(before=self.details_btn, fill="x", padx=12)
            self.details_btn.configure(text="Hide tracker data ▲")
            self.imu_window.geometry("400x540")
        else:
            self.details_frame.pack_forget()
            self.details_btn.configure(text="Show tracker data ▼")
            self.imu_window.geometry("400x405")

    def refresh_imu_details(self):
        if not self.last_sample:
            self.imu_details.set(self.battery_text)
            return
        sensor, q, working, has_data = self.last_sample
        x, y, z, w = q
        self.imu_details.set(
            f"Sensor: {sensor}\nWorking: {working}   |   Data received: {has_data}\n"
            f"{self.battery_text}\nRotation quaternion (x, y, z, w):\n"
            f"{x:.3f}, {y:.3f}, {z:.3f}, {w:.3f}")

    def close_imu_preview(self):
        self.imu_stop.set()
        self.imu_status.set("Stopping preview...")
        if self.imu_window.winfo_exists():
            self.imu_window.withdraw()

    def update_imu_preview(self, sample):
        if not self.imu_window.winfo_exists() or self.imu_stop.is_set():
            return
        from venti_updater.protocol import rotate_vector
        sensor, q, working, has_data = sample
        self.last_sample = sample
        self.refresh_imu_details()
        if not working or not has_data:
            self.imu_status.set(sensor + ": no working sensor data yet.")
            self.imu_canvas.delete("all")
            return
        self.imu_status.set(sensor + " responding — rotate tracker to test.")
        verts = [(-1, -0.65, -0.22), (1, -0.65, -0.22), (1, 0.65, -0.22), (-1, 0.65, -0.22),
                 (-1, -0.65, 0.22), (1, -0.65, 0.22), (1, 0.65, 0.22), (-1, 0.65, 0.22)]
        points = [rotate_vector(q, v) for v in verts]
        faces = [((0, 1, 2, 3), "#527839"), ((4, 5, 6, 7), "#9dd77e"),
                 ((0, 1, 5, 4), "#6a9f48"), ((1, 2, 6, 5), "#85bb5f"),
                 ((2, 3, 7, 6), "#6d9f4c"), ((3, 0, 4, 7), "#80b25a")]
        self.imu_canvas.delete("all")
        for ids, color in sorted(faces, key=lambda f: sum(points[i][2] for i in f[0])):
            coords = []
            for i in ids:
                x, y, z = points[i]
                coords.extend((160 + 75 * x + 20 * z, 120 - 75 * y + 12 * z))
            self.imu_canvas.create_polygon(*coords, fill=color, outline="#294c22", width=2)
        origin_x, origin_y = 48, 190
        for name, axis, color in (("X", (1, 0, 0), "#c43131"),
                                  ("Y", (0, 1, 0), "#368142"),
                                  ("Z", (0, 0, 1), "#285fb5")):
            x, y, z = rotate_vector(q, axis)
            end_x = origin_x + 32 * x + 9 * z
            end_y = origin_y - 32 * y + 5 * z
            self.imu_canvas.create_line(origin_x, origin_y, end_x, end_y,
                                        fill=color, width=2, arrow="last")
            self.imu_canvas.create_text(end_x, end_y - 7, text=name, fill=color,
                                        font=("Segoe UI", 9, "bold"))

    # ----- Wi-Fi and flashing -------------------------------------------
    def check_wifi(self):
        from venti_updater.protocol import wifi_command
        wifi_command(self.ssid.get(), self.password.get())

    def wifi(self):
        try:
            self.selected_port()
            self.check_wifi()
        except Exception as ex:
            return messagebox.showerror("Input", str(ex))
        port, ssid, password = self.port.get(), self.ssid.get(), self.password.get()
        self.run_job("Send Wi-Fi", lambda: engine.send_wifi(port, ssid, password))

    def flash(self):
        try:
            self.selected_port()
            if self.include_wifi.get():
                self.check_wifi()
            image, boot_image = firmware.verify_all(FIRMWARE_DIRECTORY)
        except Exception as e:
            return messagebox.showerror("Flash blocked", str(e))
        if not messagebox.askyesno(
                "Confirm firmware flash",
                f"Flash {FIRMWARE_LABEL} to this tracker?\n\n"
                "Keep the tracker plugged in until flashing finishes. Wi-Fi settings saved "
                "on the tracker are cleared and sent again if Wi-Fi setup is filled in."):
            return
        port = self.port.get()
        use_wifi = self.include_wifi.get()
        ssid, password = self.ssid.get(), self.password.get()
        label = "Flash Firmware"

        def job():
            identity = engine.port_identity(port) if use_wifi else None
            self.events.put(("progress", label, "Opening selected COM port and connecting to bootloader."))
            engine.flash(port, image, firmware.FIRMWARE, boot_image=boot_image,
                         on_progress=lambda pct: self.events.put(("flash_pct", label, pct)),
                         on_stage=lambda msg: self.events.put(("progress", label, msg)))
            if use_wifi:
                self.events.put(("flash_wifi_stage", label, "Firmware verified. Configuring Wi-Fi..."))
                try:
                    wifi_result = engine.configure_wifi_after_flash(
                        port, identity, ssid, password,
                        on_progress=lambda msg: self.events.put(("progress", label, msg)))
                except Exception as ex:
                    raise RuntimeError("Firmware was flashed, but Wi-Fi setup did not complete. "
                                       "Reconnect the tracker and use Send Wi-Fi only. " + str(ex)) from ex
                return "Firmware verified; " + wifi_result
            return "Firmware written and verified. Open USB IMU Preview to test movement."
        self.run_job(label, job)

    def run_job(self, label, job):
        if self.busy or self.still_checking():
            return
        self.busy = True
        self.flash_active = (label == "Flash Firmware")
        if self.flash_active:
            self.disconnect_warning.pack(fill="x", padx=9, pady=(3, 5), before=self.progress_text)
            self.progress_bar.stop()
            self.progress_bar.configure(mode="indeterminate")
            self.flash_percent.set(0)
            self.progress_text.configure(foreground="#333333")
            self.flash_result.set("⏳ Preparing tracker — connecting to bootloader...")
            self.progress_bar.start(12)
        self.set_buttons("disabled")
        self.status.set(label + "...")

        def worker():
            try:
                self.events.put(("done", label, job()))
            except Exception as ex:
                self.events.put(("error", label, engine.friendly_error(ex)))
        threading.Thread(target=worker, daemon=True).start()

    # ----- events from worker threads -----------------------------------
    def drain_events(self):
        try:
            while True:
                kind, label, result = self.events.get_nowait()
                self.handle_event(kind, label, result)
        except queue.Empty:
            pass
        self.after(40, self.drain_events)

    def handle_event(self, kind, label, result):
        if kind == "sensor_info":
            self.sensor_query_running = False
            if result:
                self.detected_sensor.set(f"Tracker sensor: {result}")
            elif result == "":
                self.detected_sensor.set("Tracker sensor: not detected — check the tracker hardware")
            else:
                self.detected_sensor.set("Tracker sensor: will be detected after flashing")
            return
        if kind == "imu_sample":
            return self.update_imu_preview(result)
        if kind == "imu_battery":
            voltage, level = result
            self.battery_text = f"Battery: {level:.1f}% ({voltage:.3f} V), as reported"
            return self.refresh_imu_details()
        if kind == "imu_stopped":
            self.busy = False
            self.set_buttons("normal")
            self.imu_status.set(result)
            if self.imu_window.winfo_exists() and self.imu_stop.is_set():
                self.imu_window.destroy()
            return self.log("USB IMU preview: " + result)
        if kind == "flash_wifi_stage":
            self.disconnect_warning.pack_forget()
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            self.flash_percent.set(100)
            self.flash_result.set("Firmware verified. Configuring Wi-Fi...")
            return self.status.set(result)
        if kind == "flash_pct":
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            self.flash_percent.set(result)
            self.flash_result.set(f"Flashing firmware: {result}%")
            return self.status.set(f"Firmware write: {result}%")
        if kind == "progress":
            self.log(result)
            return self.status.set(label + ": " + result[:80])
        # "done" or "error"
        if self.flash_active:
            self.disconnect_warning.pack_forget()
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            if kind == "done":
                message = "✔ DONE — " + ("Firmware and Wi-Fi configured" if "acknowledged" in str(result)
                                         else "Firmware flashed and verified")
                self.flash_percent.set(100)
                self.progress_text.configure(foreground="#137333")
                self.flash_result.set(message)
                self.log(message)
            else:
                self.progress_text.configure(foreground="#b3261e")
                self.flash_result.set("✖ Operation incomplete — see error details below")
            self.flash_active = False
        self.busy = False
        self.set_buttons("normal")
        if kind == "done":
            self.status.set(label + ": complete")
            self.log(label + ": " + str(result))
            if label == "Flash Firmware":
                # Re-check the sensor after the tracker restarts with its new firmware.
                self.after(2500, self.refresh_ports)
        else:
            self.status.set(label + ": failed")
            self.log(label + ": FAILED: " + str(result))
            messagebox.showerror("Venti Tracker Flasher", str(result))


def main():
    # PyInstaller --windowed sets stdout/stderr to None on Windows, and esptool
    # calls .flush(); give it writable streams before any USB operation.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        # Checks imports and bundled firmware without opening a window.
        from venti_updater.protocol import wifi_command
        firmware.verify_all(FIRMWARE_DIRECTORY)
        engine.ports()
        if not wifi_command("TestSSID", "12345678").startswith(b"SET BWIFI "):
            raise RuntimeError("Wi-Fi module did not load")
        pathlib.Path(sys.argv[2]).write_text("OK", encoding="utf-8")
        return
    App().mainloop()


if __name__ == "__main__":
    main()
