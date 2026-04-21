# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Node bridge
- `npm install` — install Node dependencies for the local Claude Code ↔ device bridge.
- `npm start` — start the bridge server and serial transport (`src/index.js`).
- `npm run dev` — same as `npm start`.
- `npm run install:claude-hooks` — register Claude Code hooks in `~/.claude/settings.json` so Claude events post to the local HappyBuddy server.
- `npm run mock-device` — placeholder helper for validating that the bridge starts without hardware; it does not emulate the full serial protocol.

### Python companion MVP
- `npm run companion:bootstrap` — create `.venv-companion` and install `companion/requirements.txt` into the repo-local virtualenv.
- `npm run companion:start` — launch the Windows tray companion from `.venv-companion`.
- `npm run companion:settings` — open the settings-only Tk window and exit from `.venv-companion`.
- `npm run companion:compile` — compile the Python companion package to bytecode via `.venv-companion`; this is the main lightweight validation command currently checked in.
- `.venv-companion\Scripts\python.exe -m PyInstaller companion/packaging/buddy_companion.spec` — build the packaged Windows companion executable when working on packaging.
- For PC-only development without hardware, select `mock` transport in the settings window so test sends and Telegram forwarding simulate local delivery instead of opening serial or BLE devices.

### Validation
- There is currently no dedicated lint or test script in `package.json` and no checked-in automated test suite.
- For bridge changes, validate by running `npm start`, exercising Claude hook events, and inspecting the bridge logs.
- For companion changes, at minimum run `npm run companion:compile`; on Windows, also launch either `npm run companion:start` or `npm run companion:settings` depending on the codepath you changed.

## Architecture

The repository has two related but separate runtimes:

1. **Node bridge** under `src/` restores the Claude Hardware Buddy loop for Claude Code.
2. **Windows Python companion** under `companion/` handles the Telegram → PC → device MVP and system tray UX.

### Node bridge flow
- `src/index.js` wires together the three core runtime pieces: `StateAggregator`, `PermissionBridge`, and the HTTP server plus serial transport.
- `src/hooks/install.js` modifies `~/.claude/settings.json` to register command hooks for Claude Code lifecycle/tool events and an HTTP `PermissionRequest` hook pointed at the local HappyBuddy server.
- `src/hooks/cc-hook.js` is the hook entrypoint Claude Code invokes. It maps Claude hook events to Buddy states and POSTs them to the local `/state` endpoint.
- `src/server.js` hosts the local loopback HTTP API:
  - `POST /state` ingests hook events and updates aggregate session state.
  - `POST /permission` parks Claude’s permission request response until the hardware device or terminal resolves it.
  - the server writes the selected loopback port to `~/.happybuddy/runtime.json` so hooks can find the active process.
- `src/state/aggregate.js` is the central state model. It tracks per-session Claude activity, pending approval state, session liveness, and builds the heartbeat JSON sent to the device.
- `src/bridge/permissions.js` owns the pending permission map and translates device decisions back into the JSON shape Claude hook responses expect.
- `src/transports/serial.js` is the outbound device transport. It auto-discovers a serial port, sends heartbeat/status/owner/name messages, and accepts inbound device commands such as permission decisions.
- `src/bridge/device-protocol.js` defines the newline-delimited JSON protocol helpers shared by the serial bridge.
- `src/config.js` and `src/runtime-config.js` define the fixed ports, runtime file locations, and port-selection logic. The bridge intentionally tolerates “server-only” mode when no device is connected.

### Companion flow
- `companion/app/buddy_companion/main.py` selects between tray mode and settings-only mode.
- `companion/app/buddy_companion/tray_app.py` is the main companion shell. It owns pystray lifecycle, menu actions, config reload watching, startup integration, update checks, and the long-lived Telegram bridge worker.
- `companion/app/buddy_companion/config.py` persists user configuration in `%APPDATA%/BuddyCompanion/config.json` and validates transport/update settings.
- `companion/app/buddy_companion/state.py` persists runtime state such as Telegram polling offset and last delivery/error status in `%APPDATA%/BuddyCompanion/state.json`.
- `companion/app/buddy_companion/telegram_bridge.py` runs a background polling loop against the Telegram Bot API, filters by `allowed_chat_id`, and forwards approved messages to the configured device transport.
- `companion/app/buddy_companion/transport.py` contains both hardware delivery implementations:
  - `SerialTransport` writes newline-delimited JSON and waits for an ack.
  - `BleTransport` uses Nordic UART Service UUIDs for BLE delivery.
  - `TelegramClient` is also here; it is a thin wrapper over Telegram `getUpdates` polling.
- `companion/app/buddy_companion/settings_window.py` is a small Tkinter editor for the persisted config plus a transport test button.
- `companion/app/buddy_companion/startup.py` manages the Windows Startup `.bat` file used for auto-launch.
- `companion/app/buddy_companion/updates.py` checks a remote JSON manifest for newer companion versions.

## Repository-specific notes
- The bridge is designed to keep working without hardware attached: the HTTP server still starts so Claude hook integration can be validated locally.
- Serial is the primary path in the Node bridge today; BLE support exists only in the Python companion transport layer.
- Environment variables for the Node bridge are documented in `README.md`: `HAPPYBUDDY_SERIAL_PORT`, `HAPPYBUDDY_BAUD_RATE`, `HAPPYBUDDY_OWNER`, and `HAPPYBUDDY_DEVICE_NAME`.
- The active bridge port is expected to come from `~/.happybuddy/runtime.json`; if hooks and the server disagree about ports, inspect that file and the port-selection logic in `src/runtime-config.js`.
- This repo currently includes built companion artifacts under `companion/build/` and `companion/dist/`; avoid assuming generated files are the source of truth when making code changes.
