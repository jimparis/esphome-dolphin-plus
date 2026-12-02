# ESPHome Dolphin Plus BLE

ESPHome external component and package for controlling a Maytronics Dolphin Plus
power supply over BLE.

This project runs on an ESP32 near the pool power supply. The ESP32 connects to
the power supply over BLE and exposes robot state and controls.

This is not an official Maytronics integration. It has been tested
with a Dolphin Nautilus CC Pro.

## Quick Start

You need an ESP32 board supported by ESPHome.  The quickest way to
flash via serial port is using the web installer at

https://jimparis.github.io/esphome-dolphin-plus/

Or, flash via CLI:

    uvx esphome run dolphin_ble.yaml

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

## Repository Layout

- `components/dolphin_ble/`: the ESPHome external component.
- `packages/dolphin_ble.yaml`: reusable public ESPHome package. This contains
  the ESP32/BLE setup and all Dolphin entities, but no Wi-Fi, API, OTA, or
  external-component source.
- `dolphin_ble.yaml`: ready-to-customize YAML for flashing.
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
