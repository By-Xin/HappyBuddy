from __future__ import annotations

import time
from dataclasses import dataclass

import requests
from packaging.version import InvalidVersion, Version

from .config import AppConfig
from .state import StateStore
from . import __version__


@dataclass
class UpdateInfo:
    available: bool
    latest_version: str = ""
    download_url: str = ""
    notes: str = ""
    error: str = ""


class UpdateChecker:
    def __init__(self, state_store: StateStore):
        self._state_store = state_store

    def check(self, config: AppConfig) -> UpdateInfo:
        self._state_store.update(last_update_check_at=time.time())
        if not config.update_manifest_url:
            return UpdateInfo(False, error="manifest URL not configured")
        try:
            response = requests.get(config.update_manifest_url, timeout=10)
            response.raise_for_status()
            manifest = response.json()
            companion = manifest.get("companion") or {}
            latest = str(companion.get("version") or "")
            available = self._is_newer(latest)
            return UpdateInfo(
                available=available,
                latest_version=latest,
                download_url=str(companion.get("url") or ""),
                notes=str(companion.get("notes") or ""),
            )
        except Exception as exc:
            return UpdateInfo(False, error=str(exc))

    @staticmethod
    def _is_newer(latest: str) -> bool:
        if not latest:
            return False
        try:
            return Version(latest) > Version(__version__)
        except InvalidVersion:
            return latest != __version__
