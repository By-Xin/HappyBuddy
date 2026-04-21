from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import requests
from packaging.version import InvalidVersion, Version

from .config import AppConfig, get_update_manifest_url
from .state import StateStore
from . import __version__

MANIFEST_SCHEMA_VERSION = 1


class UpdateError(ValueError):
    pass


@dataclass
class UpdateInfo:
    available: bool
    latest_version: str = ""
    download_url: str = ""
    release_page_url: str = ""
    notes: str = ""
    error: str = ""

    @property
    def open_url(self) -> str:
        return self.download_url or self.release_page_url

    @property
    def source_label(self) -> str:
        if self.download_url:
            return "download"
        if self.release_page_url:
            return "release page"
        return ""


@dataclass
class ParsedManifest:
    latest_version: str
    download_url: str
    release_page_url: str
    notes: str


def _read_string(obj: dict[str, Any], key: str) -> str:
    value = obj.get(key)
    return str(value).strip() if value is not None else ""


def _read_url(obj: dict[str, Any], key: str) -> str:
    value = _read_string(obj, key)
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise UpdateError(f"manifest companion.{key} must be a valid http or https URL")
    return value


def _parse_manifest(manifest: Any) -> ParsedManifest:
    if not isinstance(manifest, dict):
        raise UpdateError("manifest root must be a JSON object")
    if manifest.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise UpdateError(f"manifest schema_version must be {MANIFEST_SCHEMA_VERSION}")
    companion = manifest.get("companion")
    if not isinstance(companion, dict):
        raise UpdateError("manifest companion section is missing")

    latest_version = _read_string(companion, "version")
    if not latest_version:
        raise UpdateError("manifest companion.version is missing")

    download_url = _read_url(companion, "url")
    release_page_url = _read_url(companion, "release_page")
    if not download_url and not release_page_url:
        raise UpdateError("manifest companion.url or companion.release_page is required")

    return ParsedManifest(
        latest_version=latest_version,
        download_url=download_url,
        release_page_url=release_page_url,
        notes=_read_string(companion, "notes"),
    )


def _format_update_error(exc: Exception) -> str:
    if isinstance(exc, UpdateError):
        return str(exc)
    if isinstance(exc, requests.RequestException):
        return f"failed to fetch manifest: {exc}"
    return f"failed to parse manifest: {exc}"


def build_update_message(info: UpdateInfo) -> str:
    if info.error:
        return f"Update check failed: {info.error}"
    if not info.available:
        return "You already have the latest companion version."
    detail = f"Open {info.source_label}." if info.source_label else ""
    notes = f" Notes: {info.notes}" if info.notes else ""
    return f"New version {info.latest_version} available.{notes} {detail}".strip()


def build_update_dialog_message(info: UpdateInfo) -> str:
    lines = [f"Buddy Companion {info.latest_version} is available."]
    if info.notes:
        lines.extend(["", info.notes])
    if info.source_label:
        lines.extend(["", f"Open {info.source_label} now?"])
    return "\n".join(lines)


def build_up_to_date_message() -> str:
    return f"You already have the latest companion version ({__version__})."


def build_update_error_message(error: str) -> str:
    return f"Update check failed: {error}"


def get_update_manifest_source(config: AppConfig) -> str:
    return get_update_manifest_url(config)


class UpdateChecker:
    def __init__(self, state_store: StateStore):
        self._state_store = state_store

    def check(self, config: AppConfig) -> UpdateInfo:
        self._state_store.update(last_update_check_at=time.time())
        manifest_url = get_update_manifest_source(config)
        try:
            response = requests.get(manifest_url, timeout=10)
            response.raise_for_status()
            parsed = _parse_manifest(response.json())
            available = self._is_newer(parsed.latest_version)
            return UpdateInfo(
                available=available,
                latest_version=parsed.latest_version,
                download_url=parsed.download_url,
                release_page_url=parsed.release_page_url,
                notes=parsed.notes,
            )
        except Exception as exc:
            return UpdateInfo(False, error=_format_update_error(exc))

    @staticmethod
    def build_available_message(info: UpdateInfo) -> str:
        return build_update_message(info)

    @staticmethod
    def build_dialog_message(info: UpdateInfo) -> str:
        return build_update_dialog_message(info)

    @staticmethod
    def build_up_to_date_message() -> str:
        return build_up_to_date_message()

    @staticmethod
    def build_error_message(error: str) -> str:
        return build_update_error_message(error)

    @staticmethod
    def _is_newer(latest: str) -> bool:
        if not latest:
            return False
        try:
            return Version(latest) > Version(__version__)
        except InvalidVersion:
            return latest != __version__
