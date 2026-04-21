from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Callable

from .config import AppConfig
from .state import RuntimeState, StateStore
from .transport import build_transport, TelegramClient


@dataclass
class BridgeStatus:
    telegram_ok: bool = False
    device_ok: bool = False
    last_error: str = ""
    last_message_summary: str = "idle"
    transport_name: str = "serial"


class TelegramBridge:
    def __init__(self, config_supplier: Callable[[], AppConfig], logger: logging.Logger, state_store: StateStore):
        self._config_supplier = config_supplier
        self._logger = logger
        self._state_store = state_store
        self._runtime_state = self._state_store.load()
        self._status = BridgeStatus(
            last_error=self._runtime_state.last_error,
            last_message_summary=self._runtime_state.last_message_summary,
        )
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._reload = threading.Event()
        self._lock = threading.Lock()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._reload.clear()
        self._thread = threading.Thread(target=self._run, name="telegram-bridge", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._reload.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def request_reload(self) -> None:
        self._runtime_state = self._state_store.load()
        self._reload.set()

    def status(self) -> BridgeStatus:
        with self._lock:
            return BridgeStatus(**self._status.__dict__)

    def _set_status(self, **kwargs) -> None:
        with self._lock:
            for key, value in kwargs.items():
                setattr(self._status, key, value)

    def _sleep_or_reload(self, seconds: float) -> None:
        self._reload.wait(timeout=seconds)
        self._reload.clear()

    def _run(self) -> None:
        while not self._stop.is_set():
            config = self._config_supplier()
            self._set_status(transport_name=config.transport)

            if not config.bot_token or not config.allowed_chat_id:
                self._set_status(telegram_ok=False, device_ok=False, last_error="configure bot token and allowed chat id")
                self._sleep_or_reload(2)
                continue

            client = TelegramClient(config.bot_token)
            try:
                result = client.get_updates(offset=self._runtime_state.telegram_offset, timeout=max(1, config.poll_interval_seconds))
                if not result.get("ok"):
                    self._set_status(telegram_ok=False, last_error="Telegram API returned ok=false")
                    self._state_store.update(last_error="Telegram API returned ok=false")
                    self._sleep_or_reload(2)
                    continue

                self._set_status(telegram_ok=True, last_error="")
                for update in result.get("result", []):
                    self._runtime_state.telegram_offset = update["update_id"] + 1
                    self._state_store.update(telegram_offset=self._runtime_state.telegram_offset)
                    self._handle_update(config, update)
            except Exception as exc:
                if getattr(exc, "response", None) is not None and exc.response.status_code == 409:
                    message = "Telegram polling conflict: another getUpdates client is active"
                    self._logger.warning(message)
                    self._set_status(telegram_ok=False, last_error=message)
                    self._state_store.update(last_error=message)
                    self._sleep_or_reload(5)
                    continue
                self._logger.exception("Telegram polling failed")
                self._set_status(telegram_ok=False, last_error=str(exc))
                self._state_store.update(last_error=str(exc))
                self._sleep_or_reload(3)

    def _handle_update(self, config: AppConfig, update: dict) -> None:
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        text = (message.get("text") or "").strip()
        chat_id = str(chat.get("id") or "")

        if not text:
            return
        if chat_id != config.allowed_chat_id:
            self._logger.info("Ignored message from unauthorized chat %s", chat_id)
            return

        title = chat.get("title") or chat.get("username") or "Telegram"
        self._logger.info("Forwarding Telegram message to buddy")
        result = build_transport(config).send_message(title=title[:24], text=text[:180])

        if result.ok:
            now = time.time()
            self._set_status(device_ok=True, last_message_summary=text[:40], last_error="")
            self._state_store.update(last_delivery_at=now, last_error="", last_message_summary=text[:40])
            self._logger.info("Delivered message via %s", result.detail)
        else:
            self._set_status(device_ok=False, last_message_summary=text[:40], last_error=result.detail)
            self._state_store.update(last_error=result.detail, last_message_summary=text[:40])
            self._logger.error("Device delivery failed: %s", result.detail)
