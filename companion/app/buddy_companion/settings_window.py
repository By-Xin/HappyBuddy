from __future__ import annotations

import argparse
import tkinter as tk
from tkinter import messagebox, ttk

from .config import AppConfig, ConfigStore, validate_config
from .transport import DeviceStatusClient


class SettingsWindow:
    def __init__(self, config_store: ConfigStore | None = None):
        self._config_store = config_store or ConfigStore()

    def show(self) -> None:
        config = self._config_store.load()
        root = tk.Tk()
        root.title("Buddy Companion Settings")
        root.geometry("460x450")
        root.resizable(False, False)

        fields = {
            "bot_token": tk.StringVar(value=config.bot_token),
            "allowed_chat_id": tk.StringVar(value=config.allowed_chat_id),
            "transport": tk.StringVar(value=config.transport),
            "serial_port": tk.StringVar(value=config.serial_port),
            "serial_baud": tk.StringVar(value=str(config.serial_baud)),
            "ble_device_name": tk.StringVar(value=config.ble_device_name),
            "poll_interval_seconds": tk.StringVar(value=str(config.poll_interval_seconds)),
            "update_manifest_url": tk.StringVar(value=config.update_manifest_url),
        }
        auto_start = tk.BooleanVar(value=config.auto_start)

        frame = ttk.Frame(root, padding=12)
        frame.pack(fill="both", expand=True)

        labels = [
            ("Bot Token", "bot_token"),
            ("Allowed Chat ID", "allowed_chat_id"),
            ("Transport", "transport"),
            ("Serial Port", "serial_port"),
            ("Serial Baud", "serial_baud"),
            ("BLE Device", "ble_device_name"),
            ("Poll Seconds", "poll_interval_seconds"),
            ("Update Manifest URL", "update_manifest_url"),
        ]

        for row, (label, key) in enumerate(labels):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
            if key == "transport":
                widget = ttk.Combobox(frame, textvariable=fields[key], values=["serial", "ble", "mock"], state="readonly")
            else:
                widget = ttk.Entry(frame, textvariable=fields[key], width=40)
            widget.grid(row=row, column=1, sticky="ew", pady=4)

        ttk.Label(
            frame,
            text="Leave blank to use the built-in stable update feed.",
            wraplength=280,
            justify="left",
        ).grid(row=len(labels), column=1, sticky="w", pady=(8, 4))
        ttk.Checkbutton(frame, text="Launch at startup", variable=auto_start).grid(row=len(labels) + 1, column=1, sticky="w", pady=(4, 12))
        button_row = ttk.Frame(frame)
        button_row.grid(row=len(labels) + 2, column=0, columnspan=2, sticky="ew")

        def build_config() -> AppConfig:
            return validate_config(
                AppConfig(
                    bot_token=fields["bot_token"].get().strip(),
                    allowed_chat_id=fields["allowed_chat_id"].get().strip(),
                    transport=fields["transport"].get().strip() or "serial",
                    serial_port=fields["serial_port"].get().strip(),
                    serial_baud=int(fields["serial_baud"].get().strip() or "115200"),
                    ble_device_name=fields["ble_device_name"].get().strip(),
                    poll_interval_seconds=max(1, int(fields["poll_interval_seconds"].get().strip() or "3")),
                    auto_start=bool(auto_start.get()),
                    update_manifest_url=fields["update_manifest_url"].get().strip(),
                )
            )

        def save() -> None:
            try:
                cfg = build_config()
                self._config_store.save(cfg)
                messagebox.showinfo("Buddy Companion", "Settings saved.")
            except Exception as exc:
                messagebox.showerror("Buddy Companion", str(exc))

        def test() -> None:
            try:
                cfg = build_config()
                result = DeviceStatusClient(cfg).send_test_status_ping()
                if result.ok:
                    messagebox.showinfo("Buddy Companion", f"Device test succeeded: {result.detail}")
                else:
                    messagebox.showerror("Buddy Companion", f"Device test failed: {result.detail}")
            except Exception as exc:
                messagebox.showerror("Buddy Companion", str(exc))

        ttk.Button(button_row, text="Save", command=save).pack(side="left")
        ttk.Button(button_row, text="Send Test", command=test).pack(side="left", padx=8)
        ttk.Button(button_row, text="Close", command=root.destroy).pack(side="right")

        frame.columnconfigure(1, weight=1)
        root.mainloop()


def main() -> None:
    SettingsWindow().show()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.parse_args()
    main()
