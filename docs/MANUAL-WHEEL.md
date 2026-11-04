# Manual wheel and ELRS takeover

## USB wheel

1. Close the fleet BASE and its rover sessions. Open **Manual wheel** from the
   fleet window.
2. Select the USB wheel and pedal mode. Run **Calibrate wheel & pedals** and
   verify that the live steering and drive values are centered with the controls
   released. The default mapping is CH1 steering and CH2 drive.
3. Choose the link and a low drive limit. Connect, wait for a fresh rover
   heartbeat, center the controls, then select **Enable PC Control**. Arm only
   when ready. Opening the workspace, calibration and reconnecting leave
   control off. If the link fails to open or the worker exits, select the radio
   port again and reconnect manually. **Refresh COM ports** updates the USB list.

| Link | Setup |
| --- | --- |
| TeleRC Wi-Fi | Use the rover bridge IP, usually `192.168.4.1`. The CH6 interlock also requires this fixed endpoint. |
| Manual LoRa | Use a matching manual BASE/ROVER firmware pair for Rover 1. This profile carries wheel input. The PC CH6 interlock requires a link that forwards `RC_CHANNELS`. |
| ELRS USB MAVLink | Use a compatible TX module and receiver in MAVLink mode. Validate the exact module's USB data path. See [ELRS module setup](ELRS.md). |

Fleet TF3 mission links are a separate firmware protocol. To take over an AUTO
mission with the handset, use the FC's configured RC mode switch to select MANUAL.
The CH6 override switch alone does not change the FC mode. Resume a mission
deliberately through the fleet mission workflow.

## Physical switch

The primary setup is a Windows USB wheel over TeleRC Wi-Fi and a separate ELRS
handset with its receiver wired to ArduRover. Configure a two-position handset
switch on CH6 and set `RC6_OPTION=46` on the FC. Verify actual PWM direction and
keep CH6 independent of steering, drive and the mode channel. Configure and test
the FC's RC and GCS failsafes, including a finite `RC_OVERRIDE_TIME`, and ensure
`RC_OPTIONS` accepts the receiver, overrides and receiver failsafe indications.
The app leaves all FC parameters under operator control. See [ArduPilot override
setup](https://ardupilot.org/rover/docs/common-joystick.html) and [Rover failsafes](https://ardupilot.org/rover/docs/rover-failsafes.html).

Enable **Require physical CH6 permission** in the manual workspace. Configure
the FC's MAVLink output on the telemetry link to stream `RC_CHANNELS` several
times per second. The PC requires an addressed CH6 sample no more than one second
old. This telemetry reports the FC's channel value. Use the FC's receiver
failsafe to handle handset RF loss.

| Reported switch state | PC behavior |
| --- | --- |
| LOW, below 1200 µs | Latches PC control off and releases any owned steering and drive overrides. The FC permits handset control in MANUAL. |
| HIGH, above 1800 µs | Permits explicit PC enable in MANUAL with centered steering and released pedals. The first override is neutral, and ARM is available after that write. The switch alone leaves control off. |
| Middle, invalid or stale | Latches PC control off. Recovery requires valid telemetry and manual re-enable. |

With wheels raised and an independent motor cutoff within reach, test steering
and drive direction at low output. Switch LOW during PC drive with neutral
handset sticks, confirm the handset has control, then switch HIGH and confirm
the wheel stays inactive until manually enabled. Repeat with wheel USB,
telemetry and handset RF removed separately. Record the FC mode and actual stop
response. Software loopback verifies the PC's gating and release messages.
Physical takeover and stop timing require this bench test.
