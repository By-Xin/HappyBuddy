from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse

APP_DIR = Path.home() / "AppData" / "Roaming" / "BuddyCompanion"
CONFIG_PATH = APP_DIR / "config.json"
LOG_PATH = APP_DIR / "buddy-companion.log"
DEFAULT_UPDATE_MANIFEST_URL = "https://raw.githubusercontent.com/By-Xin/HappyBuddy/main/companion/updates.json"


@dataclass
class AppConfig:
    bot_token: str = ""
    allowed_chat_id: str = ""
    transport: str = "serial"
    serial_port: str = ""
    serial_baud: int = 115200
    ble_device_name: str = ""
    poll_interval_seconds: int = 3
    auto_start: bool = False
    update_manifest_url: str = ""


def validate_config(config: AppConfig) -> AppConfig:
    if config.transport not in {"serial", "ble", "mock"}:
        raise ValueError("transport must be serial, ble, or mock")
    if config.serial_baud <= 0:
        raise ValueError("serial baud must be positive")
    if config.poll_interval_seconds <= 0:
        raise ValueError("poll interval must be positive")
    if config.update_manifest_url:
        parsed = urlparse(config.update_manifest_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("manifest URL must be a valid http or https URL")
    return config


def get_update_manifest_url(config: AppConfig) -> str:
    return config.update_manifest_url.strip() or DEFAULT_UPDATE_MANIFEST_URL


class ConfigStore:
    def __init__(self, path: Path = CONFIG_PATH):
        self.path = path

    def load(self) -> AppConfig:
        if not self.path.exists():
            return AppConfig()
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return validate_config(AppConfig(**{**asdict(AppConfig()), **data}))

    def save(self, config: AppConfig) -> None:
        config = validate_config(config)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def reload_if_changed(self, config: AppConfig) -> AppConfig:
        if not self.path.exists():
            return config
        current = self.load()
        return current
