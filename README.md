# ESPHome Dolphin Plus BLE

ESPHome external component and package for controlling a Maytronics Dolphin Plus
power supply over BLE.

This project runs on an ESP32 near the pool power supply. The ESP32 connects to
the power supply over BLE and exposes robot state and controls.

This is not an official Maytronics integration. See [Tested Hardware](#tested-hardware)
for the robots and boards it has run on.

## Quick Start

You need an ESP32 board supported by ESPHome.  The quickest way to
flash via serial port is using the web installer at

https://jimparis.github.io/esphome-dolphin-plus/

The web installer flashes the classic ESP32 build.

Or, flash via CLI:

    uvx esphome run dolphin_ble.yaml

For a Seeed Studio XIAO ESP32-C6:

    uvx esphome run dolphin_ble_xiao_esp32c6.yaml

Or use ESPHome Device Builder, etc.  After flashing, you can:
- connect to its AP to configure WiFi credentials
- adopt (import) the device from your ESPHome dashboard
- add it to Home Assistant
  - It should show up under "Discovered" in Settings -> Integrations
  - Or, open the ESPHome integration and click "Add device" to add manually

## Current Status

The integration is built around one known Dolphin Plus BLE protocol family. It
currently supports:

- connection to the power supply BLE service by MAC address;
- status polling every 2 seconds;
- motor-unit telemetry polling every 30 seconds;
- start, stop, pickup, cleaning-mode selection, and filter reset;
- manual drive direction and speed;
- weekly schedule controls;
- configured cycle duration and derived remaining time;
- LED on/off, brightness, and effects;
- passive BLE advertisement relay to Home Assistant.

Temperature polling is disabled by default because this robot profile has not
returned a reliable temperature response.

## Tested Hardware

| Robot | Board | Result |
|---|---|---|
| Dolphin Nautilus CC Pro | ESP32 dev board (`esp32dev`) | Reference unit for everything under Current Status. |
| Dolphin M600 (robot type 700) | Seeed Studio XIAO ESP32-C6 | Discovery, status, filter level, start, stop and cleaning-mode selection work. Schedule, LED, pickup and manual drive not exercised. Temperature request refused, see `STATUS.md`. |

## Repository Layout

- `components/dolphin_ble/`: the ESPHome external component.
- `packages/dolphin_ble.yaml`: reusable public ESPHome package. This contains
  the ESP32/BLE setup and all Dolphin entities, but no Wi-Fi, API, OTA, or
  external-component source.
- `dolphin_ble.yaml`: ready-to-customize YAML for flashing.
- `dolphin_ble_xiao_esp32c6.yaml`: the same for a Seeed Studio XIAO ESP32-C6.
- `PROTOCOL.md`: protocol notes for the implemented packet behavior.
- `secrets.example.yaml`: example local secrets file.

The BLE MAC is optional. By default, the component auto-discovers a nearby
Maytronics power supply that advertises the Dolphin BLE service and uses a known
Maytronics address range. If multiple matching power supplies are nearby, set
`dolphin_mac` explicitly. The BLE MAC can often be found on a sticker on the
power supply. It can also be found with a BLE scanner or Home Assistant's
Bluetooth diagnostics.

## Operational Notes

- Keep the ESP32 close enough to the power supply for a stable BLE connection.
- Auto-discovery matches the advertised Dolphin service UUID plus these
  Maytronics address ranges: `30:09:F9:70:00:00/28`,
  `70:B3:D5:90:E0:00/36`, and `AC:74:C4/24`.
- `Protocol Debug Logging` is exposed as a switch. Leave it off for normal use;
  enable it only when collecting packet-level diagnostics.
- ESP-IDF 5.5.3 and 5.5.4 drop some incoming BLE packets from the power supply.
  ESPHome 2026.6.5, which this repo pins, builds against 5.5.4. ESPHome
  2026.11.1 builds against 5.5.6, which has the fix. See `STATUS.md`.
- The wired-bus monitor pins are optional. Boards without a tap on the robot
  cable can leave `wired_bus_tx_pin` and `wired_bus_rx_pin` out.
- Passive BLE advertisement relay is enabled. Home Assistant active GATT proxy
  connections through this ESP32 are disabled so they do not compete with the
  Dolphin BLE session.
- The component synchronizes the power supply RTC on connection and hourly
  thereafter using the first available time source: Home Assistant time or SNTP.
