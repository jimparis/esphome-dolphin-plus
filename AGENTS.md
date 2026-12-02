# Agent Context

This repository contains an ESPHome integration for connecting to a Maytronics Dolphin Plus power supply over BLE.

Working assumptions:

- Target BLE peripheral:
  - Advertised service UUID: `fd5abba0-3935-11e5-85a6-0002a5d5c51b`
  - Manufacturer data: company/id `0x0600`, payload `d6b2f005f0f8`
- The ESP32 is expected on `/dev/ttyUSB0`, or flashed OTA
- Use `uv` for ESPHome Python tooling.
- `pyproject.toml`, `uv.lock` and the firmware workflow pin ESPHome 2026.6.5, which builds against ESP-IDF 5.5.4. ESP-IDF 5.5.3 and 5.5.4 drop some incoming BLE packets (`BT_HCI: ACL packet too short`); ESPHome 2026.11.1 builds against 5.5.6, which has the fix. See `STATUS.md` before treating those errors as power supply behavior.

Important repo files:

- `dolphin_ble.yaml`: ready-to-flash ESPHome config for a classic ESP32 dev board. It pulls the component and package from GitHub.
- `dolphin_ble_xiao_esp32c6.yaml`: the same for a Seeed Studio XIAO ESP32-C6.
- `packages/dolphin_ble.yaml`: shared package with the ESP32/BLE setup and every Dolphin entity.
- `components/dolphin_ble/`: local ESPHome external component.
- `PROTOCOL.md`: BLE sequence, packet formats, and UUIDs.
- `STATUS.md`: working features, known discrepancies, and tested behavior per unit.
- `Makefile`: common build, flash, and log commands.

Current implementation notes:

- `packages/dolphin_ble.yaml` exposes structured read states, cleaning controls, and other controls through ESPHome.
- All polling coordination is handled natively in the C++ component: it sequentially requests static metadata on connection (PWS features, MU stats, SM config) and then transitions to periodic polling of status (10s) and MU telemetry (30s).
- Periodically synchronizes the power supply's real-time clock (RTC) from the first available time source (Home Assistant time or SNTP) immediately upon connection and hourly thereafter.
- Manual drive is implemented as a direct `FFF7` command with direction and speed bytes. Steering commands are sent automatically whenever the direction select or speed number entities change in Home Assistant.
- The wired-bus monitor pins are optional in the component schema. The package sets GPIO32/33 for the classic ESP32; boards without a tap on the robot cable remove them.
- Temperature polling is off by default (`temperature_supported`). No tested unit has returned a temperature reading.
- USB serial logging on the XIAO ESP32-C6 is unreliable: opening the port can leave the board silent until a hard reset. Prefer network logs on that board.
- Only send the power supply commands whose payload is documented in `PROTOCOL.md`. Several `FFF9` commands write to its flash.
- `secrets.yaml` is ignored by git. `esphome config` prints resolved secret values, so keep its output out of logs, issues, and commits.
- TODO: split this into a public importable ESPHome template and a private local development overlay once the config stabilizes.

Commit hygiene:

- Commit source/docs/config changes as work progresses.
- Do not commit third-party binaries, extracted third-party output, ESPHome build output, virtual environments, or generated Python cache files.
- Keep committed protocol notes to resulting packet constants, observed BLE behavior, and project-owned implementation details.
