# Maytronics Dolphin 3-Wire Bus Reverse-Engineering Notes

## Purpose

This file documents the current state of reverse-engineering the wired communication bus between a Maytronics Dolphin power supply and robot.

The immediate goal is to use the ESP32 already embedded in the power supply to passively capture the MCU-level TX and RX signals, determine the protocol, and eventually decide whether the ESP32 can communicate directly over the wired robot bus.

Existing project:

- Repository: `https://github.com/jimparis/esphome-dolphin-plus`
- The ESP32 is already installed inside the Maytronics power supply.
- It currently obtains power from the PSU and communicates with the Maytronics power supply over BLE.
- Existing ESPHome target is a classic ESP32 using:
  - `board: esp32dev`
  - ESP-IDF framework
- Existing BLE/ESPHome functionality should remain working while wired-bus capture is added.

The existing project implements the known Maytronics BLE protocol and exposes robot controls/status through ESPHome/Home Assistant. The wired robot bus investigated here is separate from that BLE communication.

---

# Known Physical Interface

## Cable

This robot uses a **3-conductor cable**.

The third conductor is a dedicated communication conductor. This is not a 2-wire scheme with data superimposed on the motor/power conductors.

The communication conductor will be referred to in this document as:

`RX/TX`

It appears to be a bidirectional, single-wire communication bus shared between the power supply and robot.

---

# Power-Supply Isolation

The low-voltage secondary side of the Maytronics power supply appears to be fully isolated from mains.

Measured/observed:

- No continuity path from secondary GND to chassis/protective-earth GND.
- The ESP32 is powered from this isolated secondary domain.
- ESP32 GND can therefore share the Maytronics secondary GND directly.

This is useful for probing MCU-level signals and avoids needing an isolated logic analyzer for the low-voltage side.

---

# Raw RX/TX Bus Electrical Observations

With the power supply turned on and **no robot connected**:

- RX/TX sits at approximately **27 V**.
- RX/TX appears to have a **750 ohm pull-up to 27 V**.
- Pressing Start/Stop on the power supply, or issuing commands through the phone/BLE interface, did not produce obvious bus traffic while the robot was disconnected.
- Only very small dips/noise were visible, some correlating with LED activity.

The absence of traffic with the robot disconnected may mean:

1. The robot normally initiates communication.
2. The PSU waits until it detects a robot before transmitting.
3. Some other robot-presence condition enables the bus.
4. The wired communication side is currently malfunctioning.

Do not assume the lack of traffic with an open cable proves a fault.

The 750 ohm pull-up is an important physical-layer clue. If the bus is actively pulled low, static sink current would be approximately:

`27 V / 750 ohm ~= 36 mA`

There is also a 10 ohm resistor in the TX pull-down path, so actual worst-case static current is roughly:

`27 V / (750 + 10) ~= 35.5 mA`

This strongly suggests a deliberately biased high-voltage single-ended bus with low-side active pull-down.

Do not assume the protocol is LIN, CAN, RS-485, 1-Wire, UART, etc. yet.

---

# TX Path

A 5-pin device on the transmit path was initially the main unknown component.

## Package

Physical measurements indicate approximately:

- plastic body length: ~2.17 mm
- plastic body width: ~1.3 mm
- 5 pins
- 3 pins on one side, 2 pins on the other

This is consistent with:

- SC-70-5
- SOT-353
- SC-88A-class package

Treat the package identification as established.

Do **not** reconsider 6-pin DFN, SOT-23-6, etc. unless new physical evidence contradicts this.

## Marking

Visible top marking:

`R56L f`

The lowercase `f` is plain/sans-serif and appears on the same line after `R56L`.

No reliable manufacturer or part-number identification has yet been found.

Previous speculative candidates included Fairchild/onsemi, Ricoh/Nisshinbo, Rohm, RunIC, SGMICRO, etc., but no manufacturer datasheet or marking table was found that explicitly maps `R56` or `R56L` to this SC-70-5 part.

Therefore:

**Do not treat any previous manufacturer or part-number guess as established.**

The actual identity of `R56L f` remains unresolved.

---

## TX Device Pinout from Board Tracing

With the package marking upright and using conventional SC-70-5 numbering:

- Pin 1: connected to a Maytronics MCU GPIO
- Pin 2: control/timing-related node described below
- Pin 3: GND
- Pin 4: output to gate of external TX N-MOSFET
- Pin 5: 3.3 V

Thus:

```text
             +-------------------+
MCU GPIO --->| 1               5 |---- 3.3 V
control ---->| 2   R56L f      4 |---- TX MOSFET gate
GND -------->| 3                 |
             +-------------------+
```

This establishes that the chip is powered from 3.3 V and sits directly between MCU-side logic/control signals and the external high-voltage transmit transistor.

Pin 1 is now confirmed to connect to a Maytronics MCU pin, rather than merely being inferred to do so.

---

## TX MOSFET Stage

Pin 4 of `R56L f` drives the gate of an external N-channel MOSFET.

Observed:

- MOSFET gate has approximately a **2 kΩ pull-down to GND**.
- MOSFET drain connects through approximately **10 ohms** to the 27 V RX/TX communication line.
- MOSFET source is assumed/observed to be low-side/GND consistent with the circuit behavior.

Approximate topology:

```text
                        +27 V
                          |
                        750R
                          |
RX/TX --------------------+-------------------- robot cable
                          |
                         10R
                          |
                         D
                      Q_TX N-MOSFET
                         S
                          |
                         GND

R56L pin 4 -------------- Gate
                          |
                         2k
                          |
                         GND
```

Likely physical-layer behavior:

- TX MOSFET OFF -> RX/TX remains high at ~27 V
- TX MOSFET ON -> RX/TX is actively pulled low

This implies a dominant-low/open-drain-like bus at the high-voltage physical layer.

---

## TX Device Pin 2

Pin 2 of `R56L f` connects to:

- a resistor to GND
- a capacitor to GND
- probably the drain/output of another active device in a small 5-pin package

This pin therefore does not look like a completely ordinary unconditioned GPIO input.

Possible functions include:

- enable/inhibit
- transmit qualification
- timing/delay
- startup blanking
- timeout
- slew/edge-related control
- collision-related logic
- some other proprietary control function

Do not assume it is simply a second input to a 74x1Gxx logic gate.

The RC network is one reason to keep open the possibility that `R56L f` is a specialized communication/control IC rather than a generic logic gate.

---

# RX Path

A separate trace runs directly from the 27 V RX/TX communication line toward the MCU-side receive circuitry.

The receive path has now been substantially traced.

Approximate topology:

```text
27 V RX/TX
    |
   "01C"
    |
    +------------------- gate of B123 device
    |
   "22B"
    |
   GND

B123:
    source -> GND
    drain  -> pins 1 + 2 of a second 5-pin logic IC

Second 5-pin IC:
    pin 1 -> B123 drain
    pin 2 -> B123 drain
    pin 3 -> GND
    pin 4 -> Maytronics MCU GPIO
    pin 5 -> 3.3 V
```

---

## RX Divider / B123 Stage

The RX/TX bus first goes through a resistor marked:

`01C`

Measured in-circuit resistance was approximately:

`5.7 kΩ`

There is then a resistor marked:

`22B`

from the same node to GND.

Its expected/estimated resistance is approximately:

`1.5–1.65 kΩ`

The node drives the control terminal/gate of a device marked approximately:

`B123`

The device appears to be an SOT-23 transistor/MOSFET.

`B123` is plausibly a **BSS123 N-channel MOSFET**, but this is not yet confirmed from an exact package-marking source.

Observed connectivity:

- B123 source -> GND
- B123 drain -> downstream RX logic
- B123 gate/control -> resistor-divider node from 27 V RX/TX

If `01C` is actually an EIA-96 `01C`, its nominal value would normally be 10 kΩ rather than the measured 5.7 kΩ. The 5.7 kΩ reading may therefore be an in-circuit reading affected by parallel paths.

If the actual divider were approximately 10 kΩ / 1.65 kΩ:

```text
27 V * 1.65k / (10k + 1.65k) ~= 3.8 V
```

That would be a very reasonable gate voltage for a BSS123-like 100 V N-MOSFET.

Do not treat the resistor values as fully confirmed until measured out of circuit or otherwise validated.

---

# RX Logic Conditioner

The drain of the B123 device goes to both pins 1 and 2 of another 5-pin SC-70-5-like device.

Observed pinout:

- Pin 1: B123 drain
- Pin 2: tied directly to pin 1 / B123 drain
- Pin 3: GND
- Pin 4: Maytronics MCU GPIO
- Pin 5: 3.3 V

Approximate:

```text
                    +-------------------+
B123 drain -------->| 1               5 |---- 3.3 V
B123 drain -------->| 2              4  |---- MCU RX GPIO
GND ----------------| 3                 |
                    +-------------------+
```

This device likely performs logic conditioning and possibly inversion / Schmitt cleanup.

Pins 1 and 2 being tied together is consistent with some 2-input gates being used as a single-input function, e.g.:

```text
AND:
Y = A & A = A

NAND:
Y = !(A & A) = !A
```

However, do not assume the exact logic family or gate function until waveform behavior or markings confirm it.

The important practical result is:

**Pin 4 of this RX-side 5-pin device is very likely the clean 3.3 V digital receive signal seen by the Maytronics MCU.**

---

# Best ESP32 Tap Points

Rather than monitor the raw 27 V RX/TX bus or the TX MOSFET gate, the preferred approach is to tap the two MCU-level digital nodes.

This avoids:

- 27 V level shifting
- uncertainty about physical-layer inversion
- needing a Saleae or oscilloscope for normal long-term capture
- ambiguity over whether bus transitions came from the local transmitter

Use:

## ESP32 GPIO32

Connect to:

**Maytronics MCU TX node**

Specifically:

- the Maytronics MCU-side trace that goes to `R56L f` pin 1

This should represent the logical TX data/control signal generated by the PSU MCU before the transmit-side conditioning circuitry.

Call this:

`TX_MON`

---

## ESP32 GPIO33

Connect to:

**Maytronics MCU RX node**

Specifically:

- pin 4 of the RX-side 5-pin logic conditioner
- the same node that continues to a Maytronics MCU GPIO

This should represent the clean receive signal that the PSU MCU sees after the 27 V bus has been level-shifted and conditioned.

Call this:

`RX_MON`

---

## Ground

Connect:

`ESP32 GND -> Maytronics secondary GND`

The ESP32 is already powered from the same isolated secondary domain.

---

# Current Wiring Plan

Final intended passive-capture wiring:

```text
Maytronics MCU TX node ---------------- GPIO32
Maytronics MCU RX node ---------------- GPIO33
Maytronics secondary GND -------------- ESP32 GND
```

No external level shifting is planned because both signals are expected to be native 3.3 V MCU logic.

No 4.7 kΩ series resistors are currently planned.

Before relying on that assumption, verify with a meter/scope that:

- MCU TX LOW is near 0 V
- MCU TX HIGH is <= approximately 3.3 V
- MCU RX LOW is near 0 V
- MCU RX HIGH is <= approximately 3.3 V

Initially configure both ESP32 pins strictly as inputs.

---

# Why GPIO32 / GPIO33

The existing ESP32 breakout exposes:

- TXD
- IO27
- RXD
- 25
- 22
- 32
- 21
- 17
- 16
- 4
- 0
- 2
- 26
- 18
- 35
- 19
- 33
- 23
- 34
- 5

GPIO32 and GPIO33 were chosen because:

- both are normal bidirectional GPIOs
- neither is a primary boot-strapping pin
- both can later be repurposed for active control if desired
- both can be routed through the ESP32 GPIO matrix to peripherals
- GPIO34/35 would be excellent for passive sniffing but are input-only, which is less useful if later active bus injection is desired
- TXD/RXD are best avoided because they may be used for serial flashing/logging
- GPIO0/2/5 are less attractive due to boot-strapping behavior

Current assignment:

```text
GPIO32 = Maytronics TX
GPIO33 = Maytronics RX
```

---

# Important Warning for Future Active Injection

Passive monitoring is straightforward because GPIO32/33 are inputs.

Do **not** later configure GPIO32 as a normal push-pull output while it remains directly tied to the Maytronics MCU TX output.

That could create output contention if:

```text
Maytronics MCU drives HIGH
ESP32 drives LOW
```

or vice versa.

If active transmission is later desired, choose an appropriate isolation/injection strategy, for example:

- cut/isolate the MCU TX trace
- add a mux/analog switch
- use an open-drain or transistor-based injection point if circuit polarity allows it
- inject into an enable/control node instead of directly fighting the MCU output
- drive a downstream node only after confirming the native TX output stage can safely coexist

Do not change GPIO32 from input mode until this has been intentionally designed.

---

# What We Want to Capture

The first goal is **not** to guess a UART baud rate or protocol.

Capture raw timing first.

Useful information includes:

- initial idle state of TX
- initial idle state of RX
- every high/low edge
- edge timestamps
- pulse widths
- relationship between TX activity and RX activity
- robot-to-PSU response delays
- repeated frame patterns
- startup handshake behavior

Interesting test cases:

1. PSU boot with robot already connected
2. Robot connected after PSU is already powered
3. Idle for 10–30 seconds
4. Physical Start button
5. Physical Stop button
6. Start command through existing BLE integration
7. Stop command through existing BLE integration
8. Change cleaning mode
9. Pickup mode
10. Manual drive command
11. Other BLE commands that produce known robot behavior

The existing BLE implementation can be used to generate deterministic high-level commands while simultaneously observing the wired MCU TX/RX pair.

---

# Preferred ESP32 Capture Method

Use an ESP-IDF-capable peripheral that can capture edge/pulse timing without assuming protocol.

Preferred candidates:

- RMT receive
- another hardware edge-capture mechanism
- GPIO interrupt + high-resolution timestamps if necessary

RMT is attractive because the bus is expected to be relatively slow and pulse-oriented, and RMT can produce runs of:

```text
level, duration
level, duration
...
```

without knowing baud rate beforehand.

The capture mechanism must coexist with:

- ESPHome
- Wi-Fi
- BLE
- the existing Dolphin BLE GATT session

Avoid a design that blocks the ESPHome main loop for long periods.

---

# Desired Debug Output

Initially, raw diagnostic logging is sufficient.

Example conceptual output:

```text
TX  t=123456789 us  level=0
TX  t=123456893 us  level=1    delta=104 us
TX  t=123456997 us  level=0    delta=104 us

RX  t=123458120 us  level=0
RX  t=123458224 us  level=1    delta=104 us
```

Or grouped runs:

```text
TX:
1  idle
0  104 us
1  104 us
0  208 us
1  104 us
...

RX:
1  idle
0  104 us
1  312 us
...
```

Timestamps need to be precise enough to distinguish likely serial bit periods.

Examples of common asynchronous serial bit times, only as references:

```text
9600 baud    ~= 104.17 us/bit
19200 baud   ~= 52.08 us/bit
38400 baud   ~= 26.04 us/bit
57600 baud   ~= 17.36 us/bit
115200 baud  ~= 8.68 us/bit
```

Do not force the data into these rates unless the captures support it.

---

# Questions We Want the Capture to Answer

## 1. Is it ordinary asynchronous serial?

Look for:

- stable idle level
- apparent start bit
- fixed-width bit cells
- 8-ish data bits
- stop bit
- repeated byte-aligned timing

If yes, infer:

- baud rate
- polarity
- data bits
- parity
- stop bits

---

## 2. Which side initiates communication?

Determine whether:

- PSU sends first after robot connection
- robot sends first
- PSU periodically polls
- robot periodically heartbeats
- communication starts only after power/motor activity

---

## 3. Is communication request/response?

Measure:

- TX frame
- turnaround interval
- RX frame

Look for repeatable transaction timing.

---

## 4. Is the protocol half-duplex?

The physical bus appears to be a single shared RX/TX conductor, so half-duplex is expected.

The MCU-side signals will let us distinguish direction directly.

---

## 5. Does the PSU receive an echo of its own TX?

Compare:

- TX_MON
- RX_MON

If RX follows TX during PSU transmission, then the receive path remains active during local transmission.

That may matter for:

- collision detection
- echo verification
- bus-state monitoring

---

## 6. Are TX and RX inverted relative to each other?

Do not assume polarity.

The TX-side external MOSFET introduces at least one physical inversion between its gate and bus state.

The RX-side B123 also introduces an inversion, and the downstream 5-pin logic device may or may not invert again.

By tapping the MCU-level nodes we largely avoid caring about physical-layer inversion, but comparing idle states and loopback behavior will establish logical polarity.

---

# Current Working Physical-Layer Model

The current best model is:

```text
                         POWER SUPPLY

                         +27 V
                           |
                          750R
                           |
                           +------------------------- RX/TX cable
                           |
                           |
TX side                    10R
                           |
                         Q_TX
                           |
                          GND
                           ^
                           |
                    TX 5-pin IC
                     "R56L f"
                           ^
                           |
                        MCU TX


RX/TX cable
    |
 resistor divider
    |
 B123 / BSS123-like
 high-voltage N-MOSFET
    |
 3.3 V logic conditioner
    |
   MCU RX
```

Thus the likely overall architecture is:

```text
MCU TX
   |
TX conditioning/control
   |
low-side MOSFET
   |
27 V shared communication conductor
   |
high-voltage receive level shifting
   |
logic conditioning
   |
MCU RX
```

This is a coherent architecture for a rugged single-ended half-duplex communication channel.

---

# Things That Are Established

Treat the following as reasonably well established unless new measurements contradict them:

- Cable is 3-conductor.
- Third conductor is dedicated RX/TX communication.
- RX/TX idle voltage with no robot attached is ~27 V.
- RX/TX has approximately a 750 ohm pull-up to 27 V.
- TX uses an external low-side MOSFET.
- TX MOSFET drain reaches RX/TX through ~10 ohms.
- TX MOSFET gate has ~2 kΩ pulldown.
- Mystery TX chip is 5-pin SC-70-5/SOT-353-class.
- Mystery TX chip marking is `R56L f`.
- TX chip pin 3 = GND.
- TX chip pin 4 = TX MOSFET gate.
- TX chip pin 5 = 3.3 V.
- TX chip pin 1 connects to Maytronics MCU GPIO.
- RX bus goes through a resistive divider into a B123-marked transistor/MOSFET.
- B123 source = GND.
- B123 drain feeds pins 1+2 tied together on a second 5-pin device.
- RX-side 5-pin device pin 3 = GND.
- RX-side 5-pin device pin 4 = Maytronics MCU GPIO.
- RX-side 5-pin device pin 5 = 3.3 V.
- GPIO32 and GPIO33 on the embedded ESP32 are available.
- ESP32 shares the isolated Maytronics secondary power domain.

---

# Things That Are NOT Established

Do not silently promote any of these to facts:

- Exact identity/manufacturer of `R56L f`
- Exact identity of the RX-side 5-pin logic device
- Exact identity of `B123`
- Whether `B123` is definitely BSS123
- Exact resistance of `01C`
- Whether the bus protocol is UART
- Baud rate
- Frame format
- CRC/checksum
- Whether the protocol is a known industry standard
- Whether the robot or PSU initiates communication
- Whether the PSU should transmit anything with no robot attached
- Whether wired communication is presently functioning correctly
- Whether TX chip pin 2 is enable, timing, analog, or something else

If proposing one of these, label it explicitly as a hypothesis.

---

# Context From Previous Identification Attempts

Previous attempts to identify `R56L f` from the top marking produced many unsupported guesses.

Examples included:

- Fairchild/onsemi TinyLogic
- Ricoh/Nisshinbo
- Rohm
- SGMICRO
- RunIC
- generic 74x1Gxx gates
- voltage supervisors
- LDOs
- battery-protection ICs

Most of those guesses were based on package-marking pattern matching rather than an actual matching datasheet.

The original investigation repeatedly found no datasheet explicitly showing:

- SC-70-5 / SOT-353 package
- marking `R56`
- or marking `R56L`
- with a pinout matching the observed board

Therefore, do not spend time reasserting those candidates unless an actual primary-source marking table can be produced.

The hardware topology is currently more useful than top-mark guessing.

---

# Existing ESPHome Project Context

The repository already contains:

- a Maytronics BLE client
- BLE protocol implementation
- status polling
- motor-unit telemetry
- start/stop
- cleaning-mode control
- pickup mode
- manual drive
- weekly schedule controls
- LED controls
- protocol debug logging

The ESP32 configuration currently uses a reusable ESPHome package with:

```yaml
esp32:
  board: esp32dev
  framework:
    type: esp-idf
```

The wired-bus capture should ideally be implemented as an addition to the existing external component rather than as a completely separate firmware image, unless there is a strong technical reason not to.

The first implementation can be experimental/debug-only.

---

# Suggested Initial Software Task

Implement a passive wired-bus sniffer in the existing ESPHome project.

Requirements:

1. GPIO32 = TX monitor
2. GPIO33 = RX monitor
3. Configure both as inputs
4. Do not drive either line
5. Capture raw edge/pulse timing
6. Preserve the existing BLE connection and ESPHome behavior
7. Provide useful logs that can be copied out for analysis
8. Avoid flooding logs continuously during idle periods
9. Include enough timing precision to infer baud/protocol
10. Make capture easy to enable/disable during experiments

A useful implementation might expose an ESPHome diagnostic switch such as:

`Wired Bus Debug Logging`

When disabled:

- no high-volume bus logging

When enabled:

- collect and emit TX/RX activity in grouped transactions or bursts

Existing `Protocol Debug Logging` is currently used for BLE packet diagnostics, so avoid confusing the two unless intentionally integrating them.

---

# Suggested Capture Framing

Rather than printing every edge immediately, consider collecting bursts.

For example:

- define a bus idle gap such as 2–10 ms initially
- start a capture when the first edge occurs
- append transitions until no edge has occurred for the idle-gap threshold
- emit the complete burst

Conceptual log:

```text
WIRED TX burst start=123456789 us
  0: 0 104
  1: 1 104
  2: 0 208
  3: 1 104
WIRED TX end duration=520 us

WIRED RX burst start=123458002 us
  0: 0 104
  1: 1 104
  ...
```

If TX and RX overlap or interleave, include absolute timestamps so directionality remains reconstructable.

It may ultimately be better to combine both channels into one time-ordered event stream:

```text
123456789 TX=0
123456893 TX=1
123458002 RX=0
123458106 RX=1
```

Either representation is acceptable as long as timing is preserved accurately.

---

# Longer-Term Goal

Once the bus protocol is understood, possible future goals include:

1. Decode wired robot status directly.
2. Compare BLE commands to the exact wired transactions they cause.
3. Determine whether some richer motor-unit data is available only over the wire.
4. Send robot commands directly without using Maytronics BLE.
5. Potentially use the ESP32 as a replacement/interposer for the PSU MCU communication path.
6. Diagnose whether the existing wired communication circuit is healthy.
7. Build a standalone interface to the robot if useful.

Do not implement active injection until the passive protocol capture is understood and an electrically safe TX-injection design is chosen.

---

# Immediate Next Step

The hardware should be connected as:

```text
GPIO32 <- Maytronics MCU TX signal
GPIO33 <- Maytronics MCU RX signal
GND    <- Maytronics secondary GND
```

Then modify the existing ESPHome project to capture both signals passively.

The initial passive monitor is now implemented in the `dolphin_ble` component.
It configures GPIO32 and GPIO33 through ESPHome's input-only pin schema, records
both-edge interrupts into a bounded in-memory ring, and emits combined,
microsecond-timestamped `WIRED` bursts after a 5 ms idle gap. The independent
`Wired Bus Debug Logging` switch controls capture without changing BLE protocol
logging. The `wired_bus_capture_at_boot` substitution can be set to `true` in a
device overlay when the power-up handshake itself must be captured. Boot-time
events are retained in a bounded RAM buffer rather than logged before the
network is ready; after attaching a log subscriber, turning the switch off
dumps the retained capture and reports any dropped edges.

## First live passive capture (2026-08-14)

The first deployed capture established the following while the robot cable was
plugged into the powered PWS:

- `TX_MON` (GPIO32) and `RX_MON` (GPIO33) both read HIGH at idle.
- Neither input produced an edge during a 35-second idle capture.
- BLE `system_status`, `get_sm_data`, and `get_mu_data` requests all received
  checksum-valid responses, but produced no captured wire edges.
- Changing LED intensity from 100 to 99 and restoring it to 100 also produced
  no captured wire edges. A subsequent MU-data response changed its packed LED
  telemetry byte from `0xA0` to `0x98`, but this does not establish that the
  response was freshly read from the robot rather than cached or synthesized by
  the PWS.
- During these tests the BLE status consistently reported `Robot State: Not
  Connected`, `PWS State: Off`, and `Active Fault: OK`.

These results do not yet distinguish between two leading explanations: the PWS
does not attempt wired communication while it considers the robot disconnected,
or the selected/tapped MCU nodes are not the expected live TX and RX signals.
The successful BLE read responses alone cannot be treated as proof of live MU
communication.

### Start/Stop capture

With the robot confirmed safely in the water, a later capture covered an
ESPHome Start command, approximately 20 seconds of operation, and an ESPHome
Stop command. Both monitor inputs remained HIGH and captured zero edges for the
entire test.

The BLE status sequence reproduced the operational failure:

1. Before Start: robot `Not Connected`, PWS `Off`.
2. Immediately after Start: robot `Idle`, PWS `Active`, cleaning true.
3. Shortly afterward: robot `Not Connected`, PWS `Off`, cleaning false.
4. The PWS briefly reported active/cleaning again and then returned to robot
   `Not Connected`.
5. Stop completed and the final state was PWS `Off`, cleaning false, with no
   active fault.

Because Start should cause the PWS to attempt robot communication even when
ordinary BLE reads can be answered from cache, the complete absence of TX_MON
activity materially increases the likelihood that GPIO32 is not electrically
connected to the intended live MCU TX node, or that the assumed node function
is wrong. RX_MON remaining inactive is consistent with either the same tap
problem or the robot not replying. The next hardware inspection should verify
continuity from each ESP32 pad to the precise IC/MCU-side probe point and scope
those points directly during Start before changing the capture firmware.

### Adjacent breakout-pin A/B test

The installed ESP32 carrier is a `LIVE MINI KIT ESP32` board with two distinct
header columns on each side. In the product pinout, GPIO32/GPIO33 are the
board-edge holes and GPIO21/GPIO19 are the immediately adjacent inner holes.
To test a possible systematic header-column mistake without disturbing the
hardware, a temporary firmware build moved the two passive monitors from
GPIO32/GPIO33 to GPIO21/GPIO19 and repeated Start/Stop.

GPIO21 and GPIO19 both idled LOW and captured zero edges. The PWS repeated the
same brief Active/Idle transition followed by Not Connected. The deployed
firmware was then restored to GPIO32/GPIO33, which both idle HIGH. This does not
prove continuity from GPIO32/GPIO33 to the intended PWS nodes, but it makes the
specific adjacent-column mix-up less likely and is consistent with GPIO21/19
being unused inputs.

### Replacement robot cable A/B test

The complete Start/Stop capture was repeated after installing a replacement
robot cable. The boot-capture buffer contained no edges, and GPIO32/GPIO33
again remained HIGH with zero captured edges during Start, approximately 20
seconds of operation, and Stop.

The BLE state sequence was materially unchanged: Start briefly reported robot
Idle, PWS Active, and cleaning true; the PWS then returned to robot Not
Connected, PWS Off, and cleaning false, with one brief repeat of the active
state. Stop left the PWS Off with no active fault.

This strongly de-prioritizes the original cable body and swivel as the cause,
but does not rule out either mating connector, connector contacts, the robot,
or the PWS. Combined with the absence of even PWS-to-robot TX activity at the
monitor, the next measurements should focus on whether the PWS applies robot
power and attempts signaling during Start:

1. Measure the robot supply voltage at the PWS and robot ends during Start.
2. Scope the suspected MCU TX node directly during Start.
3. Scope R56L pin 1, R56L pin 4 (MOSFET gate), and the raw 27 V bus during
   Start, using the established secondary-ground reference.

If robot power collapses under load, investigate the PWS power stage and a
robot-side overload. If power remains present but the directly probed MCU TX
node never toggles, re-check the node identification and any PWS-side presence
or interlock condition. If the PWS bus waveform is present but no reply reaches
the PWS, the remaining fault domain is primarily the connectors or robot side.

Start by obtaining raw captures for:

1. power-up with robot attached
2. robot connection
3. idle
4. Start
5. Stop

Do not assume protocol details before examining those traces.
