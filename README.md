# PC TeleRC — fleet mission station

Mission-planning base build: **v1.2.0rc6**, designated 25 October 2026.
Start future mission work from `baseline/mission-planning-v1.2.0rc6`.
See the [baseline setup and version lock](docs/MISSION-PLANNING-BASELINE.md).

Current release candidate: **1.2.0rc9**, with unchanged fleet BASE/ROVER **0.5.0rc1**
and PWM converter **1.0.5**. Compact dark panels retain the minimal Segoe UI type,
map-first layout and expandable settings. The new icon depicts a radio-connected rover.

[Download v1.2.0rc9](https://github.com/Denberg28/PC-TeleRC/releases/tag/v1.2.0rc9) ·
[Release notes](docs/releases/v1.2.0rc9.md) · [Feature review](docs/FEATURE-REVIEW-rc9.md) ·
[Fleet setup and limits](docs/FLEET-STATION.md)

The shipped Windows app supports per-rover planning, Connect, verified Upload,
normal Arm, one-shot Mission start, Disarm, HOLD and modeless read-only Load from FC.
Route import/export, Undo/Redo, planned home/arrival holds, raster MBTiles and
fresh/stale GPS labels remain available. The Online tiles choice is now saved.
Unreadable drafts remain intact until edited; a recovery copy preserves original bytes
before saving a replacement. A USB preference-save failure keeps the opened BASE
visible and closable. Earlier rc8, rc7 and rc6 downloads remain available for rollback. Physical RF, stopping,
RC takeover and auxiliary OFF qualification remain pending; this is a prerelease.

## Manual wheel and ELRS takeover

The v1.2.0rc10 development candidate adds **Manual wheel** to the fleet window. Close the fleet
BASE first, open the manual workspace, select a Windows USB steering wheel and
calibrate its pedals. It supports one rover over TeleRC Wi-Fi, a matching manual
LoRa BASE, or compatible ELRS USB MAVLink. Use the **CH6 permission** option with
a directly connected ELRS receiver on a Wi-Fi or ELRS USB MAVLink setup.

See [wheel and handset setup](docs/MANUAL-WHEEL.md) for ArduRover switch mapping,
link compatibility and the restrained bench test. The published v1.2.0rc9
download above predates the manual workspace.

The sections below document earlier desktop releases, including their camera and
keyboard interfaces.

# PC TeleRC v1.0.1

Windows rover controller with a spacious FPV cockpit, transparent telemetry,
green power icon, WIFI/LORA selectors and Steering Wheel/Keyboard controls.
Keyboard accepts WASD and arrow keys. Maps load before GPS and support cached
coverage, raster MBTiles, minimize and camera/map swap.

[Download v1.0.1](https://github.com/Denberg28/PC-TeleRC/releases/tag/v1.0.1) ·
[Release notes](docs/releases/v1.0.1.md) · [Start here](START-HERE.md) ·
[Firmware compatibility](docs/FIRMWARE-COMPATIBILITY-v1.0.1.md)

The release includes matching manual LoRa v1.0.1 BASE/ROVER/NODE1/NODE2 firmware
and the separate TM2 mission 0.2.0rc1 set. Mission planning supports verified
upload/readback and explicit Start, with separate saved plans for 20 rover IDs
and one active addressed session. Public mission examples require private
provisioning before RF operation. Do not mix manual and mission radio roles.

Stable identifies the Windows software channel. Physical RF, stopping, power,
auxiliary OFF and handset-takeover qualification remain unrecorded. The mission
firmware retains its rc1 designation. Read the compatibility guide before
flashing and complete restrained commissioning. Previous releases remain
available for rollback.

## Earlier desktop documentation

# PC TeleRC v0.1.3

Offline maps and a minimizable lower-left rover map, with the working 915 MHz LoRa preset. Open raster MBTiles in Settings → Camera, or reuse previously viewed online tiles offline. See [offline map guide](docs/OFFLINE-MAPS.md) and [release notes](docs/releases/v0.1.3.md).

# PC TeleRC v0.1.3rc1 — LoRa setup and USB connection candidate

Updates the v0.1.2 camera desktop with 8–32-character LoRa passwords, USB failure explanations, visible frequency guidance and stricter setup/reconnect port ownership. The stable release remains [v0.1.2](https://github.com/Denberg28/PC-TeleRC/releases/tag/v0.1.2). See [LoRa USB setup](docs/LORA-USB-SETUP.md) and [candidate changes](docs/releases/v0.1.3rc1.md).

The driving screen retains live USB/network camera, lower-left GPS map, compact controls, percentage sliders, wheel input and keyboard WASD/arrows/Space. Video needs its own USB/network source; LoRa does not carry video. Map position requires fresh rover GPS telemetry. See [camera setup](docs/CAMERA-DESKTOP.md) and [keyboard controls](docs/KEYBOARD.md).

# PC TeleRC

## Connection profiles

Select one connection profile. The radio port and pairing setup are separate from vehicle heartbeat reception. Existing firmware protocols and watchdog timings are preserved.

| Connection dropdown | PC connection | Required radio path |
| --- | --- | --- |
| ESP32-S3 · Wi-Fi | Existing MAVLink UDP, port 14550 | PC Wi-Fi → ESP32-S3 bridge → rover |
| LilyGO T3S3 SX1262 · LoRa | Native USB CDC, 115200 | PC → paired BASE → LoRa → paired ROVER → ArduRover or legacy DIRECT controller |
| HGLRC T ONE 900 MHz · ELRS | USB MAVLink, 460800 | PC → compatible ELRS TX → bound MAVLink RX → flight controller |

Choose a profile, set its endpoint, then **Apply & Reconnect**. Wi-Fi remains the default for existing a10 settings. Each radio has its own saved COM port. Changing a field disables PC Control; Apply Settings saves a connection draft without switching the live link. Disconnect cancels a pending reconnect. Every reopened session requires a fresh vehicle heartbeat and manual control enable.

**LoRa:** Use matching TeleRC SX1262 BASE/ROVER firmware, not Meshtastic or transparent serial firmware. The app verifies an active SX1262 BASE before waiting for the actual rover heartbeat. LilyGO 0.5.0 supports the ArduRover backend; legacy INFO_V1 boards remain DIRECT-only. For two boards without a relay, both must use relay count 0. Compiled-password presets connect directly and lock pairing edits; saved pairing can be configured one board at a time in LoRa setup. Passwords stay in memory and are never sent as plaintext USB setup data. Center steering, release pedals and manually enable control after a fresh heartbeat. ArduRover requires MANUAL mode. See [step-by-step USB and pairing setup](docs/LORA-USB-SETUP.md).

**ELRS:** This is a USB MAVLink transport, not CRSF output to a module bay. Both radios need compatible ExpressLRS 3.5+ firmware and MAVLink mode; the T ONE's exact USB data path must be verified physically. No RF flashing or transmitter arbitration is performed. Controls run at 5 Hz to reduce 900 MHz traffic. Select a sufficiently fast RF packet mode and keep vehicle telemetry low; a fast USB baud rate does not increase RF capacity. The [official ExpressLRS MAVLink guide](https://www.expresslrs.org/software/mavlink/) documents setup and throughput. Pocket takeover has not been validated.

ELRS safety checks run at 20 Hz independently of 5 Hz commands. USB queue stalls, excessive receive backlog, write failures, controller loss, stale heartbeat and worker suspension inhibit control. Reconnect edits cancel pending connection attempts. Monitor-only ELRS disconnect does not send RC overrides; active disable clears the local USB output queue before neutral/release. See [ELRS workflow and bench checks](docs/ELRS.md).

See [candidate notes](docs/releases/v0.1.1rc2.md) for test evidence and hardware checks.



PC TeleRC is a Windows-first rover control bridge based on TeleRC: MAVLink comes from the ESP32-S3 Wi-Fi bridge, and a PXN or compatible steering wheel provides steering/pedal input.

**Current candidate:** `0.1.3rc1`; latest stable: `0.1.2` — Android-aligned CH1 steering / CH2 drive mapping.

## Operator flow
1. Join the rover Wi-Fi or connect the intended BASE/TX module by USB.
2. Start PC TeleRC, choose the radio profile and endpoint, then Apply & Connect. Wi-Fi uses UDP 14550 by default.
3. Select the intended PXN/controller. Once a controller GUID is selected, PC TeleRC will not silently fall back to another joystick.
4. Run **Calibrate wheel & pedals**. Capture neutral, steering extremes, and pedal extremes.
5. Verify live Steer/Drive values and apply settings.
6. Confirm MAVLink heartbeat and neutral pedals.
7. Enable PC control at neutral, then ARM explicitly if needed.
8. Drive. Stale controller data or heartbeat latches PC control OFF.
9. Disable/exit sends neutral, then releases steering/throttle overrides when the link is still available.

## Included
- MAVLink UDP receive/transmit with pymavlink.
- PXN/SDL-compatible wheel discovery with pygame-ce.
- Guided calibration with automatic axis detection and inversion.
- Minimal, modeless read-only diagnostics with four live checks and a copyable support report.
- Separate/combined pedal modes, steering deadzone/expo, adjustable steering sensitivity, and throttle limiting.
- Explicit Apply Settings vs. Apply & Reconnect workflow.
- Configurable CH1 steering / CH2 drive defaults, matching Android TeleRC.
- Explicit ARM/DISARM; never auto-arm.
- RC override only while explicitly enabled: Wi-Fi 20 Hz, LoRa 10 Hz, ELRS 5 Hz.
- 350 ms controller watchdog and 3 s heartbeat watchdog.
- Session vehicle-ID lock: foreign MAVLink vehicle heartbeats are ignored.
- Fail-closed controller-axis validation and duplicate RC-channel blocking.
- Multi-attempt neutral/release sequence on control shutdown/fail-safe.
- Any live configuration edit disables PC Control and requires manual re-enable.
- 25% default throttle authority for first tests.
- Atomic local settings at `%LOCALAPPDATA%\PC-TeleRC\settings.json`.
- Windows CI, PyInstaller portable EXE, Inno Setup installer, and SHA-256 artifacts.
- Single-instance application guard to prevent duplicate UDP listeners.
- Targeted Windows socket diagnostics for UDP bind errors 10048 and 10013.
- Reconnect waits briefly for the previous UDP listener to release before rebinding.

## Database decision
No cloud/server database is used in the control path. Configuration is local JSON. If session history is added later, local SQLite is the recommended first persistence layer.

## Diagnostics
Use **Diagnostics** for four live field checks only: **Link, Controller, Mapping, Safety**. The window is modeless and refreshes every 2 seconds, so it does not block ARM/DISARM or PC Control. Detailed technical context is generated only when **Copy Report** is pressed.

## Controller sensitivity
**Steering sensitivity** adjusts steering authority from 25–100%. At 100% the configured deadzone/expo curve can command full steering; lower values proportionally reduce maximum steering command. **Steering expo** remains the independent control for center-response curvature. Throttle authority remains controlled separately by **Throttle limit**.

## Safety
The PC cannot guarantee a final neutral packet after Wi-Fi disappears. Configure ArduRover's independent GCS/telemetry fail-safe before powered testing. See `docs/ARDUPILOT.md`.

Calibration always runs with PC control disabled and does not ARM the vehicle.

## Run from source
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
python -m pctelerc
```

## Build
```powershell
pyinstaller --noconfirm --clean PC-TeleRC.spec
```
Output: `dist\PC-TeleRC\PC-TeleRC.exe`; ship the complete folder or installer.

Every push to main runs syntax checks, unit tests and the Windows build. The resulting EXE and `SHA256.txt` are uploaded as Actions artifacts. A `v*` tag publishes a GitHub Release, so tags are reserved for deliberate release publication.

## Acceptance criteria
- Windows CI installs Python 3.12 dependencies and passes tests.
- CI emits PC-TeleRC.exe + SHA256.txt.
- App stays open without hardware and reports missing wheel/link.
- Guided calibration rejects insufficient movement and saves detected axes/inversion.
- A selected controller disappearing cannot cause an unrelated joystick to take control.
- Heartbeat makes link Connected immediately after receipt.
- Control cannot enable with unapplied settings, unhealthy MAVLink, stale wheel input, or non-neutral throttle.
- Active output is bounded to 1000–2000 us, with throttle limited to 1375–1625 us by default.
- Controller >350 ms stale or heartbeat >3 s stale disables/latches PC control.
- Reconnect never resumes PC control automatically.
- Disable/exit sends neutral and releases the two RC overrides if network remains available.
- No credentials, Wi-Fi passwords, signing keys or user-specific paths are committed.

## Field-readiness status
The software workflow is simulated and CI-tested, but real field readiness is not claimed until the PXN, ESP32-S3, SpeedyBee/ArduRover, motor drivers, and Wi-Fi failure modes are physically exercised. See `docs/FIELD_READINESS.md`.

## First powered test
Raise the driven wheels so the rover cannot propel itself. Verify calibration and axis directions before motor power. Then test wheel unplug and Wi-Fi loss independently. The rover-side ArduRover fail-safe must provide the safe action even if the PC cannot send another packet.

See `AGENTS.md`, `docs/DECISIONS.md`, `docs/BUTTON_AUDIT.md`, and `docs/TESTING.md` for continuity.


## Code-review baseline
The v0.1.0a6 review verifies feature/documentation alignment, exact runtime/dev dependency pins, `pip check`, version consistency, headless Qt UI construction, equal main-card column geometry, modeless diagnostics, unit/integration tests, and the Windows PyInstaller build.


## Windows UDP troubleshooting
- **WinError 10048** is shown as: UDP port already in use. Close Mission Planner, another PC TeleRC instance, MAVProxy/QGroundControl, or another MAVLink listener.
- **WinError 10013** is shown as: Windows denied access to the UDP port. Check excluded UDP port ranges or security/network software.
- PC TeleRC now prevents a second application instance from starting.


## v0.1.0a8 networking architecture
PC TeleRC now keeps one bound UDP socket for the application session and uses that same socket for MAVLink receive/transmit. Changing only the ESP32 target IP/port updates the live socket without rebinding UDP 14550. The listener restarts only when the listen address or listen port actually changes.

The installed build now uses PyInstaller **onedir** inside the Inno Setup installer instead of one-file extraction. This removes the normal PyInstaller parent/child process pair from the installed application and gives a cleaner field deployment.


## Bridge control wire format
PC TeleRC receives MAVLink 1 or MAVLink 2 telemetry normally. All bridge-facing control traffic (GCS heartbeat, ARM/DISARM, RC override, neutral and release) is deliberately encoded as MAVLink 1 from system 255 / component 190 so it remains compatible with the TeleRC ESP32-S3 command filter and Android TeleRC control envelope.


# Keyboard driving

Select **Keyboard — WASD / arrows**, Apply Settings, then focus the keyboard driving area and enable PC Control with all keys released. W/Up moves forward, S/Down reverses, A/Left and D/Right steer, and Space commands neutral brake. Existing sensitivity and throttle-limit settings apply. Focus loss stops control; no automatic re-enable. No joystick or firmware change is required. See [keyboard instructions](docs/KEYBOARD.md).



