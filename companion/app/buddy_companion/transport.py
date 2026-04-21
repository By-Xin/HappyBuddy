from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from typing import Protocol

import requests

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    BleakClient = None
    BleakScanner = None

from .config import AppConfig

NUS_SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_RX_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
NUS_TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"


@dataclass
class TransportResult:
    ok: bool
    detail: str


class DeviceTransport(Protocol):
    def send_message(self, title: str, text: str) -> TransportResult: ...


class SerialTransport:
    def __init__(self, config: AppConfig):
        self.config = config

    def _pick_port(self) -> str | None:
        if self.config.serial_port:
            return self.config.serial_port
        if list_ports is None:
            return None
        ports = list(list_ports.comports())
        return ports[0].device if ports else None

    def send_message(self, title: str, text: str) -> TransportResult:
        if serial is None:
            return TransportResult(False, "missing dependency: pip install pyserial")

        port = self._pick_port()
        if not port:
            return TransportResult(False, "no serial port found")

        payload = {"cmd": "message", "title": title, "text": text}
        ser = None
        try:
            ser = serial.Serial(port, self.config.serial_baud, timeout=2)
            ser.dtr = True
            ser.rts = False
            time.sleep(2)
            ser.reset_input_buffer()
            ser.write((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))

            deadline = time.time() + 5
            while time.time() < deadline:
                line = ser.readline().decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("{"):
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("ack") == "message":
                    ok = bool(obj.get("ok"))
                    return TransportResult(ok, f"serial {port}")
            return TransportResult(False, f"timed out waiting for serial ack on {port}")
        except Exception as exc:
            return TransportResult(False, str(exc))
        finally:
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass


class MockTransport:
    def __init__(self, config: AppConfig):
        self.config = config

    def send_message(self, title: str, text: str) -> TransportResult:
        summary = f"mock delivery {title[:24]}"
        if text:
            summary = f"{summary}: {text[:40]}"
        return TransportResult(True, summary)


class BleTransport:
    def __init__(self, config: AppConfig):
        self.config = config

    async def _pick_device(self):
        if BleakScanner is None:
            return None
        devices = await BleakScanner.discover(timeout=5.0)
        for device in devices:
            name = device.name or ""
            uuids = [u.lower() for u in (device.metadata.get("uuids") or [])]
            if self.config.ble_device_name:
                if name == self.config.ble_device_name:
                    return device
            elif name.startswith("Claude") and (NUS_SERVICE_UUID in uuids or not uuids):
                return device
        return None

    async def _send_async(self, title: str, text: str) -> TransportResult:
        if BleakClient is None or BleakScanner is None:
            return TransportResult(False, "missing dependency: pip install bleak")

        device = await self._pick_device()
        if not device:
            return TransportResult(False, "no matching BLE device found")

        ack_seen = asyncio.Event()

        def on_notify(_, data: bytearray):
            decoded = data.decode("utf-8", errors="replace")
            for line in decoded.splitlines():
                if not line.startswith("{"):
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("ack") == "message" and obj.get("ok"):
                    ack_seen.set()

        payload = json.dumps({"cmd": "message", "title": title, "text": text}, ensure_ascii=False) + "\n"
        client = None
        try:
            async with BleakClient(device) as client:
                await client.start_notify(NUS_TX_UUID, on_notify)
                await client.write_gatt_char(NUS_RX_UUID, payload.encode("utf-8"), response=True)
                await asyncio.wait_for(ack_seen.wait(), timeout=5.0)
                await client.stop_notify(NUS_TX_UUID)
            return TransportResult(True, f"ble {device.name}")
        except Exception as exc:
            return TransportResult(False, str(exc))

    def send_message(self, title: str, text: str) -> TransportResult:
        return asyncio.run(self._send_async(title, text))


class DeviceStatusClient:
    def __init__(self, config: AppConfig):
        self.config = config

    def send_test_status_ping(self) -> TransportResult:
        transport = build_transport(self.config)
        return transport.send_message("Buddy Test", "Companion connected.")


def build_transport(config: AppConfig) -> DeviceTransport:
    if config.transport == "mock":
        return MockTransport(config)
    if config.transport == "ble":
        return BleTransport(config)
    return SerialTransport(config)


class TelegramClient:
    def __init__(self, token: str):
        self.base_url = f"https://api.telegram.org/bot{token}"

    def get_updates(self, offset: int | None, timeout: int = 20) -> dict:
        params = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        response = requests.get(f"{self.base_url}/getUpdates", params=params, timeout=timeout + 5)
        response.raise_for_status()
        return response.json()
