from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import tkinter.messagebox as messagebox
import webbrowser
from pathlib import Path

from PIL import Image, ImageDraw

from . import __version__
from .config import APP_DIR, AppConfig, ConfigStore, LOG_PATH
from .logging_utils import configure_logging
from .startup import StartupManager
from .state import StateStore
from .telegram_bridge import TelegramBridge
from .transport import DeviceStatusClient
from .updates import UpdateChecker


class BuddyCompanionApp:
    def __init__(self):
        try:
            import pystray
            from pystray import MenuItem as Item
        except ImportError as exc:
            raise SystemExit("missing dependency: pip install pystray") from exc

        self._pystray = pystray
        self._Item = Item
        self._config_store = ConfigStore()
        self._config = self._config_store.load()
        self._state_store = StateStore()
        self._logger = configure_logging()
        self._startup = StartupManager()
        self._bridge = TelegramBridge(self.get_config, self._logger, self._state_store)
        self._update_checker = UpdateChecker(self._state_store)
        self._settings_process: subprocess.Popen | None = None
        self._frozen = bool(getattr(sys, "frozen", False))
        if self._frozen:
            self._app_script = Path(sys.executable).resolve()
            self._settings_args = [str(self._app_script), "--settings"]
        else:
            self._app_script = Path(sys.argv[0]).resolve().with_name("run_companion.py")
            self._settings_args = [sys.executable, str(self._app_script), "--settings"]

        self._icon = pystray.Icon("buddy-companion", self._make_icon(), "Buddy Companion", self._build_menu())
        self._watcher = threading.Thread(target=self._watch_config_loop, name="config-watcher", daemon=True)
        self._stopping = False

    def get_config(self) -> AppConfig:
        return self._config

    def reload_config(self) -> None:
        self._config = self._config_store.load()
        self._apply_startup_setting()
        self._bridge.request_reload()
        self._logger.info("Reloaded configuration")

    def run(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self._apply_startup_setting()
        self._bridge.start()
        self._watcher.start()
        self._icon.run()

    def stop(self) -> None:
        self._stopping = True
        self._bridge.stop()
        self._icon.stop()

    def _apply_startup_setting(self) -> None:
        self._startup.apply(self._config.auto_start, self._app_script)

    def _watch_config_loop(self) -> None:
        last_mtime = self._config_store.path.stat().st_mtime if self._config_store.path.exists() else 0.0
        while not self._stopping:
            try:
                current = self._config_store.path.stat().st_mtime if self._config_store.path.exists() else 0.0
                if current != last_mtime:
                    last_mtime = current
                    self.reload_config()
                    self._icon.update_menu()
            except Exception as exc:
                self._logger.error("Config watcher failed: %s", exc)
            time.sleep(1)

    def _build_menu(self):
        return self._pystray.Menu(
            self._Item(lambda item: self._status_label(), None, enabled=False),
            self._Item("Open Settings", self._open_settings),
            self._Item("Send Test Message", self._send_test_message),
            self._Item("Open Log File", self._open_log_file),
            self._Item("Check Updates", self._check_updates),
            self._Item(lambda item: self._startup_label(), self._toggle_startup),
            self._Item(f"Version {__version__}", None, enabled=False),
            self._Item("Quit", self._quit),
        )

    def _status_label(self) -> str:
        status = self._bridge.status()
        tg = "Telegram OK" if status.telegram_ok else "Telegram idle"
        dev = "Device OK" if status.device_ok else "Device idle"
        detail = status.last_error or status.last_message_summary
        return f"{tg} | {dev} | {status.transport_name} | {detail[:28]}"

    def _startup_label(self) -> str:
        return "Disable Startup" if self._startup.is_enabled() else "Enable Startup"

    def _open_settings(self, icon=None, item=None) -> None:
        if self._settings_process and self._settings_process.poll() is None:
            return
        self._settings_process = subprocess.Popen(self._settings_args)

    def _send_test_message(self, icon=None, item=None) -> None:
        result = DeviceStatusClient(self._config).send_test_status_ping()
        message = "Test message sent." if result.ok else f"Test failed: {result.detail}"
        self._notify(message)
        self._icon.update_menu()

    def _open_log_file(self, icon=None, item=None) -> None:
        if hasattr(os, "startfile"):
            os.startfile(LOG_PATH)
        else:
            webbrowser.open(LOG_PATH.as_uri())

    def _check_updates(self, icon=None, item=None) -> None:
        info = self._update_checker.check(self._config)
        if info.error:
            self._notify(self._update_checker.build_error_message(info.error))
            return
        if not info.available:
            self._notify(self._update_checker.build_up_to_date_message())
            return

        self._notify(self._update_checker.build_available_message(info))
        if not info.open_url:
            return

        should_open = True
        try:
            should_open = messagebox.askyesno(
                "Buddy Companion Update",
                self._update_checker.build_dialog_message(info),
            )
        except Exception:
            pass
        if should_open:
            webbrowser.open(info.open_url)

    def _toggle_startup(self, icon=None, item=None) -> None:
        self._config.auto_start = not self._startup.is_enabled()
        self._config_store.save(self._config)
        self._apply_startup_setting()
        self._icon.update_menu()

    def _quit(self, icon=None, item=None) -> None:
        self.stop()

    def _notify(self, message: str) -> None:
        self._logger.info(message)
        try:
            self._icon.notify(message, "Buddy Companion")
        except Exception:
            pass

    @staticmethod
    def _make_icon() -> Image.Image:
        image = Image.new("RGBA", (64, 64), (18, 18, 24, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((8, 8, 56, 56), radius=12, fill=(37, 37, 54, 255), outline=(255, 201, 102, 255), width=2)
        draw.ellipse((18, 18, 46, 46), fill=(255, 112, 166, 255))
        draw.rectangle((24, 28, 40, 44), fill=(136, 211, 255, 255))
        return image
