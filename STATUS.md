# Project Status

Current status of the ESPHome Maytronics Dolphin BLE integration.

## Working Features

- RTC synchronization sends a four-byte big-endian Unix timestamp to `FFF9` with opcode `0x09` on connection and hourly thereafter.
- MU telemetry publishes PCB runtime, impeller runtime, boot count, incomplete cycles, software version, and packed LED state. It is refreshed every 30 seconds after connection.
- PWS capabilities are decoded from the compact three-byte reply, including in-water and cellular support.
- The cleaning-mode select no longer emits the ESPHome `Invalid option none` warning.
- Cleaning mode is exposed as a single select entity. Telemetry updates its current state and user changes send the corresponding mode command.
- Cycle duration is derived from the local `SM/62/1` cleaning-duration table, and cycle time remaining is derived from active-cycle start time plus that duration.
- Verbose protocol logging is runtime-controlled by the `Protocol Debug Logging` switch. Normal operation suppresses repetitive poll queue/send/ACK/frame logs.
- BLE advertisement relay is enabled with passive scanning and without Home Assistant active GATT proxy connections.
- The custom LED light supports on/off, brightness from 0-100%, and the `Blinking`, `Constant`, and `Disco` effects.
- Status, SM, and MU requests are coordinated by the C++ component. Temperature polling remains disabled pending a valid, non-disruptive response from this unit.
- Schedule edits use the supported bulk `FFF9/45` command, wait ten seconds for its asynchronous flash update, and then perform an independent SM readback. The current vendor app reserves `FFF9/47` for smart/regular advanced-weekly feature profiles; the reference power supply produces a malformed low-level BLE packet and no state change when it receives that command.
- The `Disable On-Device Schedule` button clears weekly-timer bits 0-2 through `FFF9/0B` while preserving unrelated quick-button features. It is available for an isolated global-disable test on the reference quick-weekly power supply, whose firmware ACKs an all-disabled `/45` program but restores every day on the next SM read.
- BLE session health checks recover connection attempts or dual-role session setup after 30 seconds, and recover an established session after 60 seconds without a valid protocol frame. Reconnect attempts use a five-second backoff.

## Protocol Layouts

All response payloads described here begin with a one-byte response ACK. The documented data offsets begin after that byte; raw ESPHome frame offsets are therefore one greater.

- `system_status`: data bytes 0-3 are robot state, PWS state, filter state, and active cleaning mode. Data bytes 4-5 are the cycle type/time field, bytes 6-9 are device uptime, bytes 10-13 are the UTC cycle start time, and bytes 30-51 contain the cleaning-duration estimate table. Multi-byte status values are big-endian.
- `get_sm_data`: timezone is at data bytes 63-64; quick features at byte 65; weekly schedule at bytes 72-107; start delay at bytes 108-113; SSID at bytes 118-150; and configured cycle times at bytes 217-236.
- `get_mu_data`: robot type is at bytes 132-133; flash counter at 134-137; cycle time at 138-139; PCB runtime at 140-142; impeller runtime at 143-145; turn-on count at 146-147; incomplete cycles at 148-149; packed LED state at data byte 155 (verified by live matrix testing; bytes 156-157 remain `0xFF`); clean mode at 167; software-version/checksum at 168-169; and climb period at 170. The multi-byte MU fields are little-endian.

## Known Discrepancies

### Configured cycle duration

The status estimate table and SM bytes 217-236 are not used by the reference protocol implementation. The component uses the `SM/62/1` cleaning-duration properties: regular 120, short 60, cove 120, floor 120, waterline 120, ultra 120, spot 120, wall 120, TicTac 600, custom 120, pickup 5, and stairs 120 minutes.

### Cleaning mode

When idle, the status frame can report active cleaning mode `0x00`. The integration does not publish `None` into the cleaning-mode select because that is not a valid command option; the select retains the last valid mode reported by telemetry or selected by the user.

### Cycle start time

The integration reads the UTC cycle start time from raw payload bytes 11-14, big-endian, with no epoch adjustment. A zero or unset field is published as `NA` when no active cycle is present. The value is a fixed start timestamp rather than the current PWS clock. If its RTC has been stale, the controller can report an old cycle start; after RTC synchronization, it recomputes the active cycle's start from the corrected clock and elapsed run time.

Cycle Time Remaining is computed locally as configured duration minus elapsed time since the active cycle start timestamp. It is published as `NA` when the cycle is inactive, the timestamp is invalid, or local time is not available.

### Quick-button configuration

Quick Features is a capability bitmask. It reports support for timer intervals, start delay, filter indication, cleaning modes, and pickup mode; it does not describe the physical power-supply button's current action. The integration does not currently expose physical-button configuration.

### Filter status

Raw filter value `0x66` is a not-available indication rather than 102 percent. The integration publishes `NA` numerically and `not_available` textually for `0x66` and `0xff`; zero represents an empty or clear filter.

### In-water status and temperature

The PWS advertises in-water support, but its temperature request has not yielded a valid response on the reference unit and coincides with malformed short-ACL traffic. Temperature polling is disabled until a valid response can be captured without disrupting status traffic.

A Dolphin M600 (robot type 700) answers the same request, on ESP-IDF 5.5.2 and 5.5.6 with no short-ACL errors, with a checksum-valid frame carrying one status byte and no data: `ab0dfff80900010102ba`. Status `0x01` is not in the vendor app's status table for `FFF8`, which lists only `00`. Its PWS also advertises in-water support. The reply was the same on every poll while the robot was cleaning; other robot states have not been captured. Whether this model has the sensor is unclear: Maytronics describes a water temperature indicator on the refreshed M600, while retailers and the cloud integrations list temperature as M700 only.

### Short-ACL traffic on ESP-IDF 5.5.3 and 5.5.4

The `BT_HCI: ACL packet too short (len=5)` errors, followed by `reassemble_and_dispatch found unfinished packet for handle with start packet. Dropping old.`, come from the Bluedroid host in ESP-IDF 5.5.3 and 5.5.4, not from the power supply. `reassemble_and_dispatch()` in `components/bt/host/bluedroid/hci/packet_fragmenter.c` rejects every incoming ACL packet shorter than the 4-byte preamble plus the 2-byte L2CAP length before it checks the boundary flag. A continuation fragment has no L2CAP header, so one that carries a single byte is 5 bytes long and is freed, and the rest of that PDU is discarded when the next start packet arrives.

ESP-IDF 5.5.2 has no such check. ESP-IDF 5.5.5 and 5.5.6 require the L2CAP header only on start packets, which fixes it. ESPHome 2026.6.5 builds against 5.5.4 and does not accept 5.5.5; ESPHome 2026.11.1 builds against 5.5.6. The fix is therefore to build with a current ESPHome rather than to pin a framework version. This repo still pins ESPHome 2026.6.5 in `pyproject.toml`, `uv.lock` and the firmware workflow. Moving the pin is not a one-line change: `uv lock` with `esphome==2026.11.1` fails to resolve for Intel macOS (conflicting `cryptography` requirements), so it needs `tool.uv.environments` or a different release.

Measured on a XIAO ESP32-C6 with a Dolphin M600:

| Build | `BT_HCI` errors |
|---|---|
| ESPHome 2026.6.5, ESP-IDF 5.5.4 | Several during each captured session start, then about one per 150 seconds. |
| ESPHome 2026.6.5, ESP-IDF pinned to 5.5.2 | None in 440 seconds of logs, session start included. |
| ESPHome 2026.11.1, ESP-IDF 5.5.6 | None in 300 seconds of steady-state logs. Session start not captured. |

The classic ESP32 build compiles on ESPHome 2026.11.1 but has not been run on hardware with it. On that release the component compiles with one deprecation warning: `ESPBTDevice::address_str()` is removed in ESPHome 2027.2.0 in favour of `address_str_to()`.

Which frames were lost has not been captured. A text frame with an empty payload is 21 characters, which makes a 28-byte L2CAP PDU and splits 27 + 1 at the default link-layer payload size, so empty-payload replies are the likely casualties. The short-ACL observations in the temperature and LED sections may share this cause and are worth retesting on a fixed ESP-IDF.

### LED readback

Live matrix testing with the official app and ESPHome verified that data byte 155 is the active packed LED byte (e.g. `0xA2` for Constant, `0xA3` for Disco, `0x42` for 40% Constant), while bytes 156 and 157 remain `0xFF`. 

Although the PWS processes LED control writes (`FFF7/10`) and manual drive writes (`FFF7/03`), it does not return a clean ACK response on this unit (often causing link-layer BLE aborts/short-ACL warnings). To prevent command queue blockage, these `FFF7` commands are now treated as write-only (`expects_response = false`) and popped immediately after transmission, resolving the 4-second command queue timeouts. The integration now defaults `mu_led_data_offset` to `155`.

The PWS can also reject a valid control frame when it follows the preceding
request too quickly. This became frequent after system-status polling moved to
a two-second cadence because an interactive LED write could be transmitted on
the loop pass immediately after a poll response. The command queue enforces a
two-second gap between every transmission, matching the official app's
serialized request behavior. Routine status polling now runs every ten seconds,
while controls still queue an immediate refresh through the paced command queue.

Start and stop cleaning commands are also treated as write-only on the reference unit: they can take effect physically without producing the expected clean response frame. After control writes, the component queues an immediate `system_status` refresh and then continues the normal 10-second status polling cadence.

### Dual-role session recovery

The Dolphin protocol requires both an ESP32 GATT-client connection to the power
supply and a reverse connection from the power supply to the ESP32's local GATT
server. Either half can disappear without the other immediately reporting a
disconnect. The component treats loss of the reverse connection as a failed
session and closes the remaining client side before reconnecting. It also
bounds connection and session setup at 30 seconds and requires at least one
valid protocol frame every 60 seconds once ready. A five-second reconnect
backoff prevents a nonresponsive power supply from being hammered.

Timezone, RTC sync, and cloud-connection-status writes are treated as write-only. The reference unit applies or accepts them without returning clean response frames, so waiting for ACKs only delays initialization. Command timeout warnings are hidden unless `Protocol Debug Logging` is enabled.

## Future Work

- Add validated start-delay write controls.
- Separate the public importable ESPHome template from the local development configuration.
