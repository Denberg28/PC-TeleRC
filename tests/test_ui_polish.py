"""Regression tests for streamlined UI layout, readable copy, and wheel workspace."""
import re
import time
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from pctelerc import fleet_window as fw
from pctelerc.config import AppSettings, load_settings
from pctelerc.controller import ControllerDevice, ControllerSnapshot
from pctelerc.core import ControlFrame, LinkState
from pctelerc.fleet_map import FleetMap
from pctelerc.mavlink import MavlinkSnapshot
from pctelerc.rover_map import RoverMap
from pctelerc.stored_mission_view import format_mission_row
from pctelerc.wheel_dialog import WheelDialog

SINGLE_AMPERSAND = re.compile(r"(?<!&)&(?!&)")


def _assert_no_unescaped_mnemonics(widget):
    for button in widget.findChildren(QPushButton):
        assert not SINGLE_AMPERSAND.search(button.text()), f"Unescaped '&' in button: {button.text()!r}"


def test_no_unescaped_button_mnemonics_across_active_windows(qt_application, tmp_path, monkeypatch):
    monkeypatch.setattr(fw, "load_settings", lambda: AppSettings(map_online=False))
    monkeypatch.setattr(fw, "save_settings", lambda *_: None)
    w = fw.FleetWindow(hub_factory=lambda *_: pytest.fail("No USB"), draft_root=tmp_path / "plans")
    wd = WheelDialog(w, start_services=False)
    try:
        _assert_no_unescaped_mnemonics(w)
        _assert_no_unescaped_mnemonics(wd)
        assert w.panels[1].upload_btn.text() == "Upload"
        assert wd.calibrate.text() == "Calibrate wheel"
    finally:
        wd.close()
        w.close()


def test_format_mission_row_produces_readable_summaries():
    assert format_mission_row({"seq": 0, "command": 16, "params": [0, 0, 0, 0], "x": 136218000, "y": 1231948000}) == (
        "Home", "13.621800, 123.194800"
    )
    assert format_mission_row({"seq": 1, "command": 16, "params": [0, 0, 0, 0], "x": 136222000, "y": 1231938000}) == (
        "Waypoint", "13.622200, 123.193800"
    )
    assert format_mission_row({"seq": 2, "command": 93, "params": [5, -1, -1, -1], "x": 0, "y": 0}) == ("Hold", "5 s")
    assert format_mission_row({"seq": 3, "command": 112, "params": [1, 0, 0, 0], "x": 0, "y": 0}) == ("Settle", "1 s")
    assert format_mission_row({"seq": 4, "command": 178, "params": [1, 0.5, -1, 0], "x": 0, "y": 0}) == (
        "Speed", "0.5 m/s"
    )
    assert format_mission_row({"seq": 5, "command": 183, "params": [9, 1900, 0, 0], "x": 0, "y": 0}) == (
        "Aux output", "CH9 → 1900 µs"
    )


def test_waypoint_double_click_centers_map_and_delete_removes_offline(qt_application, tmp_path, monkeypatch):
    monkeypatch.setattr(fw, "load_settings", lambda: AppSettings(map_online=False))
    monkeypatch.setattr(fw, "save_settings", lambda *_: None)
    w = fw.FleetWindow(hub_factory=lambda *_: pytest.fail("No USB"), draft_root=tmp_path / "plans")
    try:
        p = w.panels[1]
        p.map_action("go", 13.6222, 123.1938)
        p.map_action("go", 13.6230, 123.1941)
        p.rows.setCurrentRow(1)
        p._focus_selected_waypoint()
        assert w.map._center == (13.6230, 123.1941)
        assert w.hub is None

        p.rows.setFocus()
        p._remove()
        assert len(p.plan.points) == 1
        p._history_step(-1)
        assert len(p.plan.points) == 2
    finally:
        w.close()


def test_fleet_map_suppresses_single_rover_hud():
    assert RoverMap.SHOW_SINGLE_STATUS is True
    assert FleetMap.SHOW_SINGLE_STATUS is False


def test_wheel_dialog_tuning_and_readiness_feedback(qt_application, tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    wd = WheelDialog(start_services=False)
    wd.show()
    qt_application.processEvents()
    try:
        assert not wd.tuning_panel.isVisible()
        assert "USB steering wheel" in wd.readiness_status.text()

        # Simulate a connected calibrated wheel
        now = time.monotonic()
        device = ControllerDevice(index=0, name="PXN V9", guid="pxn-guid-1", axes=4, buttons=12)
        snap = ControllerSnapshot(
            connected=True, name="PXN V9", guid="pxn-guid-1",
            axes=(0.0, 1.0, 1.0, 0.0), steering=0.0, throttle=0.0,
            frame=ControlFrame(0.0, 0.0, now, session=1, acquisition_ready=True),
        )
        wd.settings = replace(wd.settings, wheel_guid="pxn-guid-1", pedal_mode="separate")
        monkeypatch.setattr(wd.wheel, "devices", lambda: [device])
        monkeypatch.setattr(wd.wheel, "snapshot", lambda: snap)
        wd._refresh()
        assert "Ready to connect" in wd.readiness_status.text()

        # Adjust tuning sliders and connect (stubbing mav.start)
        wd.tuning_toggle.setChecked(True)
        qt_application.processEvents()
        assert wd.tuning_panel.isVisible()
        wd.steer_sensitivity.setValue(65)
        wd.drive_sensitivity.setValue(80)
        wd.deadzone.setValue(6)
        monkeypatch.setattr(wd.mav, "start", lambda: True)
        monkeypatch.setattr(wd.mav, "stop", lambda: True)
        monkeypatch.setattr(wd.mav, "worker_running", lambda: True)
        wd._toggle_connection()

        saved = load_settings(wd.settings_path)
        assert saved.steering_sensitivity == pytest.approx(0.65)
        assert saved.throttle_sensitivity == pytest.approx(0.80)
        assert saved.deadzone == pytest.approx(0.06)

        # Simulate connected MAVLink rover with healthy heartbeat -> ready to enable
        mav_snap = MavlinkSnapshot(
            running=True, state=LinkState.CONNECTED, last_heartbeat=now,
            vehicle_system=1, vehicle_component=1, mode="MANUAL", armed=False,
        )
        monkeypatch.setattr(wd.mav, "snapshot", lambda: mav_snap)
        wd._refresh()
        assert "Enable PC Control" in wd.readiness_status.text()
        assert "CH1 1500 / CH2 1500" in wd.link_status.text()
        assert wd.control.isEnabled()
    finally:
        wd.close()
