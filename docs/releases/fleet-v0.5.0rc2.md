# TeleRC Fleet LoRa v0.5.0rc2

Firmware for LilyGO T3S3 SX1262 BASE, NODE and ROVER, compatible with PC TeleRC
v1.2.0rc10. The package contains Arduino sketches, public example binaries, the
build report and checksums. It also includes the matching PWM converter 1.0.5.

The BASE discovers direct and relayed routes automatically after the operator
connects a rover. A route outage or rover radio-board reboot discards pending
commands. Restored telemetry stays in monitor mode until the operator reconnects
the PC session. Tests cover a two-hop route, a restarted relay, a rover reboot
and compatibility with the earlier TU2 relay firmware.

All 11 ESP32-S3 target builds passed, including BASE, multiple NODE IDs and
ROVER IDs 1, 3 and 20. Native sanitizer and encrypted network tests passed.
Physical RF range and motor stop timing remain pending bench validation.

## Flashing

The public example binaries keep RF off. Generate flashable sketches using
the package's tools/setup_profiles.py and your saved private network project.
This preserves the existing network keys and identities. The setup tool can
also create a project for a new network. Follow the package README for the
matching BASE, ROVER and relay settings. Keep private network files and generated
private sketches on your own computer.

Firmware source commit is 05046eb954d3dcef90b7218d133c934e51ae275d.
