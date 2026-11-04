from __future__ import annotations
from dataclasses import dataclass

from .config import AppSettings
from .core import ControlFrame, LinkState, control_is_fresh


@dataclass(frozen=True)
class SafetyDecision:
    allowed: bool
    code: str
    message: str


def validate_mapping(settings: AppSettings, axis_count: int | None = None) -> SafetyDecision:
    if settings.elrs_takeover:
        if settings.link_mode not in ("telerc_udp", "elrs_serial"):
            return SafetyDecision(False, "takeover_link", "CH6 telemetry interlock requires Wi-Fi or ELRS USB MAVLink.")
        if settings.link_mode == "telerc_udp" and not settings.target_host:
            return SafetyDecision(False, "takeover_target", "Set the rover's fixed Wi-Fi target IP for takeover.")
        if 6 in (settings.steering_channel, settings.throttle_channel):
            return SafetyDecision(False, "takeover_channel", "CH6 is reserved for the receiver switch.")
    if settings.link_mode == "telerc_udp" and max(settings.steering_channel, settings.throttle_channel) > 4:
        return SafetyDecision(False, "bridge_mapping", "Wi-Fi bridge accepts control on CH1–CH4 only.")
    if settings.link_mode == "lora_usb" and (settings.steering_channel, settings.throttle_channel) != (1, 2):
        return SafetyDecision(False, "lora_mapping", "TeleRC LoRa requires CH1 steering and CH2 drive.")
    if settings.steering_channel == settings.throttle_channel:
        return SafetyDecision(False, "duplicate_rc_channel", "Steering and throttle must use different RC channels.")
    if axis_count is not None and settings.input_source == "wheel":
        mapped = [settings.steer_axis, settings.throttle_axis]
        if settings.pedal_mode == "separate":
            mapped.append(settings.brake_axis)
        invalid = [axis for axis in mapped if axis < 0 or axis >= axis_count]
        if invalid:
            return SafetyDecision(False, "axis_out_of_range", f"Mapped controller axis is unavailable: {invalid}.")
    return SafetyDecision(True, "ok", "Mapping valid.")


def can_enable_control(
    *,
    settings: AppSettings,
    link_state: LinkState,
    frame: ControlFrame | None,
    axis_count: int | None,
    now: float | None = None,
) -> SafetyDecision:
    mapping = validate_mapping(settings, axis_count)
    if not mapping.allowed:
        return mapping
    if link_state != LinkState.CONNECTED:
        return SafetyDecision(False, "link_unhealthy", "MAVLink heartbeat is not healthy.")
    if not control_is_fresh(frame, now=now, stale_after=settings.controller_timeout):
        return SafetyDecision(False, "controller_stale", "Controller input is missing or stale.")
    if settings.input_source == "keyboard" and not frame.acquisition_ready:
        return SafetyDecision(False, "keys_held", "Release all driving keys before enabling PC control or arming.")
    if settings.elrs_takeover and settings.input_source == "wheel" and not frame.acquisition_ready:
        return SafetyDecision(False, "wheel_not_neutral", "Center the wheel and release both pedals before enabling PC control.")
    if frame is None or not frame.neutral:
        return SafetyDecision(False, "throttle_not_neutral", "Release throttle/brake to neutral before enabling PC control.")
    if (settings.elrs_takeover or settings.link_mode in ("lora_usb", "telerc_udp")) and abs(frame.steering) > 0.05:
        return SafetyDecision(False, "steering_not_neutral", "Center the wheel and release pedals before enabling control.")
    return SafetyDecision(True, "ok", "PC control prerequisites satisfied.")


def can_arm(
    *,
    settings: AppSettings,
    link_state: LinkState,
    frame: ControlFrame | None,
    axis_count: int | None,
    now: float | None = None,
) -> SafetyDecision:
    decision = can_enable_control(
        settings=settings,
        link_state=link_state,
        frame=frame,
        axis_count=axis_count,
        now=now,
    )
    if not decision.allowed:
        return SafetyDecision(False, decision.code, decision.message.replace("enabling PC control", "arming"))
    return SafetyDecision(True, "ok", "Arm prerequisites satisfied.")


def can_continue_control(
    *,
    settings: AppSettings,
    link_state: LinkState,
    frame: ControlFrame | None,
    axis_count: int | None,
    now: float | None = None,
) -> SafetyDecision:
    mapping = validate_mapping(settings, axis_count)
    if not mapping.allowed:
        return mapping
    if link_state != LinkState.CONNECTED:
        return SafetyDecision(False, "link_unhealthy", "MAVLink heartbeat is not healthy.")
    if not control_is_fresh(frame, now=now, stale_after=settings.controller_timeout):
        return SafetyDecision(False, "controller_stale", "Controller input is missing or stale.")
    return SafetyDecision(True, "ok", "Active PC control prerequisites satisfied.")

