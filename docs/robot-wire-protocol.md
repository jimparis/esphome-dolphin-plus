# Dolphin Robot-Wire Protocol Investigation

## Purpose

This document is the starting context and working plan for reverse-engineering
the three-conductor link between a Maytronics Dolphin Plus power supply (PWS)
and its motor unit/robot (MU). The immediate goals are to:

1. determine the electrical role of each conductor;
2. capture and decode PWS-to-MU and MU-to-PWS communication;
3. correlate wire traffic with the BLE protocol already implemented in this
   repository;
4. use the wire link as an independent way to diagnose unreliable BLE/PWS
   behavior; and
5. assess whether an externally powered ESP32 can monitor the wire bus and,
   eventually, replace the PWS controller while retaining an appropriate
   isolated power source and protection circuitry.

This investigation is intentionally separate from the Home Assistant cleaning
schedule and alerting work.

## Reference Hardware and Current Symptoms

- Reference robot: Dolphin Nautilus CC Pro.
- Reference BLE/PWS protocol profile:
  - SM profile `SM/62/1`
  - MU profile `MU/S/1`
  - product feature package `PKF0111`
- The reference power supply advertises as `Z4868YMR` and uses the IOT BLE
  protocol described in [`../PROTOCOL.md`](../PROTOCOL.md).
- The ESP32 BLE bridge was previously powered from an internal 3.3 V PWS rail.
  It has now been physically removed, but the official mobile application is
  still unreliable over Bluetooth. This substantially weakens the theory that
  the ESP32 alone was disrupting the PWS.
- During earlier testing, the official app showed errors, disconnects, and
  settings that did not reliably persist. The ESPHome bridge also saw malformed
  traffic, missing responses, and frequent session failures.
- The robot was out of the water during one scheduled cycle. The PWS continued
  to report a logical two-hour cycle even though the physical robot should have
  stopped quickly. The BLE-level cycle countdown is derived from a reported
  start timestamp and configured duration; it is not proof of motor operation.

### Cable continuity result (2026-08-14)

The original blue three-conductor cable was disconnected and checked end to
end. All three conductors measured cleanly below 1 ohm, including while twisting
the swivel joint in the middle.

This makes a simple open conductor or obvious swivel intermittency less likely.
It does **not** rule out:

- contact resistance that appears only under load;
- connector corrosion or a weak/recessed contact;
- leakage or insulation breakdown between conductors;
- excessive capacitance, edge degradation, or noise affecting signaling; or
- a fault in the PWS line driver or the robot-side transceiver.

A known replacement cable is available for later A/B testing.

## Known Protocol Architecture

The current working model is:

```text
Official app or ESP32
        |
        | Dolphin IOT protocol over BLE
        v
Power-supply controller (PWS MCU)
        |
        | unknown electrical and wire protocol
        v
Motor-unit controller in robot (MU)
```

The BLE/application layer is partially decoded in
[`../PROTOCOL.md`](../PROTOCOL.md). Several BLE response status values explicitly
refer to a second robot link:

- `UART robot send error`
- `robot ACK timeout`
- `robot bad checksum`
- `robot ACK` and `robot NACK`
- `RobotState = notConnected`

These names are strong evidence that the PWS acts as a bridge to a separate
framed, acknowledged MU protocol. They do not prove that the external cable is
TTL UART. The PWS may translate between low-voltage MCU UART and a higher-voltage
line driver, or it may modulate communication onto one or more power conductors.

The BLE `AB 03 ...` frames may be forwarded mostly intact, encapsulated in a
second frame, or translated into a different MU command set. Simultaneous BLE
and wire captures are needed to distinguish these possibilities.

## Public Evidence, Not Yet a Pinout

No trustworthy pinout or exact wire-level specification for this three-pin
generation has been located yet.

A Maytronics patent says that a three-wire cable can be used for full-duplex
communication between the PWS and robot. The same patent describes an
alternative two-wire system that communicates by pulsing the robot's DC power.
It uses 48 VDC and 10-microsecond pulses as illustrative values, not necessarily
values for this reference unit:

- <https://patents.justia.com/patent/20160281380>

Maytronics manuals for related units describe PWS outputs below 30 VDC:

- <https://brand.maytronics.com/m/48c6ce8d370653ba/original/UM-8152080.pdf>

Therefore, no conductor should be treated as ground, TTL UART, or ESP32-safe
until measured. Plausible topologies include, but are not limited to:

- power, return, and one half-duplex data conductor;
- common plus separate transmit and receive conductors, with power combined on
  one of them;
- two driven supply/signal conductors relative to a common conductor; or
- signaling superimposed on a nominally 30 V supply or return.

## Safety Constraints

- Never connect an ESP32 GPIO, USB logic analyzer, or ordinary UART adapter
  directly to any robot-wire conductor.
- Do not attach the earth-referenced ground clip of a normal bench oscilloscope
  to an unknown output conductor. The PWS output may be floating; grounding one
  side can short part of the output or defeat isolation.
- Use a suitably rated differential probe, a genuinely isolated acquisition
  instrument, or a purpose-built isolated front end.
- Begin on at least a +/-50 V or 100 V input range and reduce it only after the
  actual common-mode and differential voltages are known.
- Keep the breakout, scope, and operators dry. Conduct powered robot tests with
  the robot in the pool and nobody in the water. Maytronics documentation says
  not to energize the cleaner before placing it in the water and to unplug the
  PWS before service.
- Do not open the sealed robot motor unit merely to obtain a test point unless
  the sealing and subsequent pressure/waterproof testing consequences are
  accepted.
- A future replacement controller must preserve isolation, overcurrent and
  thermal protection, fault shutdown, and safe power sequencing. Replacing a
  protocol MCU is a different risk category from replacing the complete
  certified power stage.

## Phase 1: Identify the Electrical Interface

### 1. Establish pin naming and connector orientation

Before measuring, photograph both mating connectors and record the indexing
key. Assign neutral names `A`, `B`, and `C`; do not call any pin ground, power,
TX, or RX yet. Record wire colors at any accessible internal termination.

Build or obtain an inline dry-side breakout so measurements do not depend on
hand-held probes touching recessed connector contacts. The breakout should keep
the original shielding, spacing, and current path intact.

### 2. Passive unpowered checks

For both original and replacement cables:

- measure end-to-end resistance of A, B, and C;
- wiggle both strain reliefs, the full cable, and the swivel;
- measure resistance between every conductor pair;
- inspect pin insertion depth, spring force, corrosion, and discoloration; and
- if suitable equipment is available, perform an insulation-resistance test at
  a voltage that is safe for the disconnected cable and connectors.

Do not megger the PWS or motor unit.

### 3. DC characterization

With the cable disconnected from the robot, measure all pair combinations at
the PWS output:

- A-B
- A-C
- B-C

Record polarity and voltage while the PWS is idle, during startup, and after it
returns to standby. Repeat with the robot connected through the breakout, if the
measurement setup is safe under load.

Some supplies may not energize normally without detecting the robot, so an
unloaded reading is only one data point. Do not add a dummy load until the
topology and required power are understood.

### 4. Oscilloscope survey

Capture each pair with DC coupling during:

1. PWS power-up with the robot connected;
2. BLE session establishment;
3. `system_status` (`FFF8/07`);
4. `get_mu_data` (`FFFD/01`);
5. start cleaning (`FFF8/06`);
6. stop cleaning (`FFF8/05`);
7. an LED change (`FFF7/10`);
8. a manual-drive command (`FFF7/03`); and
9. a period when the official app or BLE bridge becomes unreliable.

Use several time scales. Start at milliseconds per division to locate bursts,
then inspect individual edges and symbols at microsecond resolution. Save raw
waveforms rather than screenshots alone. Record scope sample rate, bandwidth
limit, probe ratio, coupling, voltage range, and exact command time.

If available, a galvanically isolated current probe on the cable may reveal
robot replies or power interruption without altering the circuit.

### 5. Compare both ends and both cables

Once the signaling pair or pairs are known, compare captures:

- at the PWS output with the original cable;
- at the robot end of the original cable, using a safe inline fixture;
- at the PWS output with the replacement cable; and
- at the robot end of the replacement cable.

Look for under-load voltage drop, reduced amplitude, slow or rounded edges,
ringing, reflections, noise, missing reply bursts, and checksum failures.

## Phase 2: Find a Low-Voltage Logic-Side Tap

Before designing an external high-voltage receiver, inspect the PWS PCB and
trace the three output conductors backward. Likely interface components include:

- power MOSFETs or bipolar transistors;
- current-sense resistors and amplifiers;
- resistor dividers and clamps;
- comparators or Schmitt buffers;
- optocouplers or digital isolators; and
- MCU UART-capable pins.

The MCU side of a line driver may expose ordinary 3.3 V or 5 V TX/RX signals.
That is the preferred passive capture point if it can be accessed without
compromising mains isolation. Photograph board markings and identify ICs before
probing. Confirm voltage levels with a scope before connecting a logic analyzer.

A logic-side capture and a simultaneous cable-side differential capture will
also reveal inversion, level translation, direction control, and whether power
is modulated.

## Phase 3: Decode and Correlate Traffic

### Capture both layers simultaneously

The most useful experiment correlates four events on one timeline:

```text
BLE request -> PWS-to-MU wire frame -> MU-to-PWS reply -> BLE response
```

Use the existing ESP32 protocol-debug logging to record complete BLE frames.
Record a monotonic timestamp for every BLE transmit, BLE receive, wire-bus edge
or decoded byte, session failure, and PWS state change.

The official app and ESP32 bridge should both be used as BLE initiators in
separate runs. Repeating the same operation through each client will show
whether unreliability originates in the app/BLE session, the PWS command bridge,
or the MU link.

### Begin with high-information commands

Prioritize commands with recognizable payload sizes or physical effects:

- `system_status`: short request and 53-byte BLE response;
- `get_mu_data`: known 256-byte MU telemetry response;
- start and stop: unmistakable physical state change;
- LED mode/intensity: recognizable payload and visible effect; and
- manual drive: direction and speed fields can be varied systematically.

For every wire frame candidate, determine:

- idle polarity and bus direction;
- symbol rate or baud rate;
- start/stop/parity format if asynchronous serial;
- preamble and frame boundaries;
- source/destination or command identifiers;
- payload length encoding;
- byte order;
- checksum or CRC; and
- request-to-reply timing and retry behavior.

Vary exactly one BLE field at a time and diff the corresponding wire captures.
Repeated identical commands are useful for separating counters, timestamps,
and checksums from command data.

### Preserve evidence without polluting the repository

Keep large raw scope captures, app extractions, and generated decoder output
outside Git. Commit only project-owned tools, concise derived packet examples,
field mappings, checksums, and reproducible findings. Update
[`../PROTOCOL.md`](../PROTOCOL.md) once wire behavior is verified rather than
recording guesses as facts.

## Phase 4: Passive ESP32 Wire Monitor

Do not design this interface until Phase 1 establishes the electrical levels
and signaling topology. A likely safe architecture is:

```text
Unknown robot-wire conductor(s)
        |
high-impedance divider / current limiting
        |
surge clamp and protected comparator/receiver
        |
galvanic isolation where required
        |
ESP32 receive-only input
```

The receiver may ultimately use:

- hardware UART for conventional asynchronous serial;
- ESP-IDF RMT receive channels for pulse-width or power-line signaling;
- GPIO edge capture with a hardware timer for initial characterization; or
- ADC capture only if amplitude carries information that a comparator would
  discard.

The existing ESP32 can plausibly run both the Dolphin BLE component and a
wire-bus monitor. Whether that is reliable depends on bus speed, capture method,
interrupt load, and ESP32 BLE timing. Prefer hardware UART/RMT/DMA over dense
GPIO interrupts. Power the ESP32 independently from a known stable isolated
supply during these experiments.

Initial firmware must be electrically incapable of driving the robot bus. Only
after passive decoding is reliable should a separately enabled transmit path be
added. A hardware direction/enable gate that defaults off is preferable to
relying solely on firmware.

Useful ESPHome diagnostics would include:

- decoded PWS-to-MU and MU-to-PWS frame counters;
- checksum-error and timeout counters;
- last valid MU response timestamp;
- observed robot state independent of the BLE report;
- BLE request correlated with wire request/reply outcome; and
- a bounded raw-frame debug log switch.

This would immediately improve diagnosis even if the original PWS controller is
never replaced.

## Phase 5: Active Testing and Controller Replacement

Proceed from least invasive to most invasive:

1. Replay a previously captured, harmless read request through a protected
   transmitter while the original PWS controller is electrically prevented
   from driving the bus.
2. Verify the MU reply against the earlier capture.
3. Implement framing, checksum, retry, timeout, and direction control.
4. Reproduce read-only status and MU-data operations.
5. Reproduce start/stop with current limiting and immediate shutdown available.
6. Add mode, LED, and drive controls only after state handling is understood.
7. Characterize boot, reset, brownout, disconnected-robot, stalled-motor, and
   malformed-frame behavior.

Replacing the entire mains PWS is not the preferred first target. A safer
controller-replacement design would retain a suitable isolated DC converter and
the necessary output protection, while replacing or bypassing only the PWS MCU
and protocol bridge. It must still provide:

- safe robot-power enable and disable;
- inrush and steady-state current handling;
- short-circuit, overload, and thermal protection;
- watchdog and fail-off behavior;
- isolation appropriate for equipment used near a pool;
- deterministic bus ownership so two transmitters never contend; and
- a physical emergency power disconnect independent of ESP32 firmware.

Do not assume the robot begins cleaning merely when DC power is applied. The MU
may require a boot handshake, configuration download, clock/state setup, or
periodic keepalive before accepting commands.

## Immediate Next Steps

1. Photograph and label the connector pins `A`, `B`, and `C` consistently.
2. Record the exact PWS part number, PCB identifiers, connector part number,
   and accessible IC markings.
3. Build an inline dry-side breakout rated for the robot's voltage and current.
4. Measure unloaded DC voltage across all three pin pairs.
5. Measure loaded DC behavior with the robot in the water.
6. Make differential scope captures of power-up, status, MU data, start, stop,
   and LED commands.
7. Repeat at least the start/status sequence using the replacement cable.
8. Trace the connector to the PWS line-driver circuitry and locate possible
   low-voltage TX, RX, and direction-enable nodes.
9. Correlate scope captures with verbose BLE protocol logs.
10. Only then select or design the protected ESP32 receive interface.

## Questions the Investigation Must Answer

- Which conductor supplies power, and what are the idle and loaded voltages?
- Is there a shared reference, and is the PWS output floating?
- Is signaling single-ended, differential, current-modulated, or
  power-modulated?
- Is communication half-duplex or full-duplex on this exact model?
- Are wire frames UART-like, and at what rate and format?
- Does the PWS forward BLE low-level frames or translate them?
- Which status and telemetry fields originate in the MU rather than the PWS?
- Does a robot communication failure correlate with the official app becoming
  unreliable?
- Does the original cable measurably degrade signal integrity relative to the
  replacement cable despite passing continuity tests?
- Can the existing ESP32 monitor BLE and wire traffic simultaneously without
  perturbing either side?
- What minimum handshake and safety behavior is required to operate the MU
  without the original PWS MCU?

