from __future__ import annotations

import os
from pathlib import Path

STARTUP_DIR = Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
STARTUP_BAT = STARTUP_DIR / "BuddyCompanion.bat"


class StartupManager:
    def is_enabled(self) -> bool:
        return STARTUP_BAT.exists()

    def apply(self, enabled: bool, app_script: Path) -> None:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        if enabled:
            content = f'@echo off\r\nstart "" pythonw "{app_script}"\r\n'
            STARTUP_BAT.write_text(content, encoding="utf-8")
        elif STARTUP_BAT.exists():
            STARTUP_BAT.unlink()
