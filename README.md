# HappyBuddy

HappyBuddy is a local bridge that restores most of the Claude Hardware Buddy workflow even if Claude Code no longer ships the official Buddy UI.

## What this first version does

- registers Claude Code command hooks
- registers a `PermissionRequest` HTTP hook
- runs a local HTTP bridge for `/state` and `/permission`
- aggregates Claude Code events into Buddy-style heartbeat JSON
- forwards heartbeat and permission prompts over serial
- accepts device `permission` responses and writes them back to Claude Code

## Current scope

This first cut is **serial-first** and aimed at recovering the core loop:

- idle / busy / attention / sleep-ish behavior
- permission prompt display on device
- approve / deny from device buttons
- local fallback when no device is connected

BLE transport and character transfer can be added later.

## Install

```bash
npm install
npm run install:claude-hooks
npm start
```

## Companion MVP

A Windows tray-style Python companion now lives under `companion/` for the Telegram -> PC -> device message bridge MVP.

Local development entrypoints:

```bash
npm run companion:bootstrap
npm run companion:compile
npm run companion:start
```

Settings-only window:

```bash
npm run companion:settings
```

For PC-only development before hardware is available, set the companion transport to `mock` in the settings window. In `mock` mode, `Send Test` and Telegram delivery succeed locally without opening serial or BLE devices.

## Environment variables

- `HAPPYBUDDY_SERIAL_PORT` — force a serial port path
- `HAPPYBUDDY_BAUD_RATE` — defaults to `115200`
- `HAPPYBUDDY_OWNER` — owner name sent to the device
- `HAPPYBUDDY_DEVICE_NAME` — defaults to `HappyBuddy`

## Notes

- If no serial device is found, the bridge still starts its local HTTP server so hook integration can be validated on PC.
- The bridge writes runtime port info to `~/.happybuddy/runtime.json`.
