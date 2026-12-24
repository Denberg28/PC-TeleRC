"""Regression tests for connection reinforcement, unplug-safe teardown, and Windows compatibility."""
from pathlib import Path
from types import SimpleNamespace
import threading

import pytest
from PySide6.QtWidgets import QComboBox

from pctelerc import fleet_window as fw
from pctelerc.config import AppSettings, load_settings, save_settings
from pctelerc.fleet_transport import FleetHub, FleetPort
from pctelerc.lora_setup_widget import refresh_ports
from pctelerc.transport import VehicleSerial, VehicleUDP


def test_fleet_hub_classifies_usb_permission_error_without_leaking_driver_text():
    class BusySerial:
        def __init__(self, **_):
            self.port = None
            self.dtr = False
            self.rts = False
        def open(self):
            raise PermissionError(13, "private-driver-buffer Access is denied", None, 5)
        def close(self):
            raise OSError("already closed")

    with pytest.raises(OSError) as exc:
        FleetHub("COM7", BusySerial)
    text = str(exc.value)
    assert "COM7" in text and "Access denied" in text
    assert "private-driver-buffer" not in text


def test_fleet_hub_and_port_close_survive_unplugged_usb():
    hub = object.__new__(FleetHub)
    hub.stopped = threading.Event()
    hub.error = None
    hub.lock = threading.RLock()
    hub.send_lock = threading.Lock()
    hub.channels = {}

    class UnpluggedPort:
        is_open = True
        def reset_output_buffer(self):
            raise OSError("ClearCommError: device removed")
        def close(self):
            raise OSError("device handle invalid")

    hub.port = UnpluggedPort()
    port = FleetPort(hub, 1)
    hub.channels[1] = port
    hub._write = lambda _data: (_ for _ in ()).throw(OSError("USB unplugged"))

    port.close()
    assert port.closed and 1 not in hub.channels
    hub.close()
    assert hub.stopped.is_set()


def test_vehicle_serial_close_survives_unplugged_usb():
    link = object.__new__(VehicleSerial)

    class UnpluggedPort:
        is_open = True
        def reset_output_buffer(self):
            raise OSError("device disconnected")
        def close(self):
            raise OSError("handle closed")

    link.port = UnpluggedPort()
    link.close()


def test_vehicle_udp_recv_handles_windows_wouldblock_and_connreset():
    udp = object.__new__(VehicleUDP)
    udp.fixed_destination = None
    udp.vehicle_peer = None
    udp.received_peer = None

    for winerror in (10035, 10054):
        err = OSError("windows socket transient")
        err.winerror = winerror
        udp.port = SimpleNamespace(recvfrom=lambda _n, e=err: (_ for _ in ()).throw(e))
        assert udp.recv() == b""


def test_refresh_ports_natural_numeric_order(qt_application, monkeypatch):
    from serial.tools import list_ports
    fake_ports = [
        SimpleNamespace(device="COM10", description="USB Serial 10"),
        SimpleNamespace(device="COM2", description="USB Serial 2"),
        SimpleNamespace(device="COM1", description="USB Serial 1"),
        SimpleNamespace(device="COM11", description="USB Serial 11"),
        SimpleNamespace(device="COM3", description="USB Serial 3"),
    ]
    monkeypatch.setattr(list_ports, "comports", lambda: fake_ports)
    combo = QComboBox()
    combo.setEditable(True)
    combo.setCurrentText("COM10")
    refresh_ports(combo)
    items = [combo.itemText(i) for i in range(combo.count())]
    assert items == ["COM1", "COM2", "COM3", "COM10", "COM11"]
    assert combo.currentText() == "COM10"


def test_save_settings_retries_transient_windows_permission_error(tmp_path, monkeypatch):
    target = tmp_path / "settings.json"
    real_replace = Path.replace
    attempts = {"count": 0}

    def flaky_replace(self, dst):
        attempts["count"] += 1
        if attempts["count"] < 2:
            raise PermissionError("Antivirus transient lock")
        return real_replace(self, dst)

    monkeypatch.setattr(Path, "replace", flaky_replace)
    save_settings(AppSettings(throttle_limit=0.4), target)
    assert attempts["count"] == 2
    assert load_settings(target).throttle_limit == pytest.approx(0.4)
    assert not target.with_suffix(".tmp").exists()


def test_fleet_window_surfaces_hub_fault_and_guards_port_refresh(qt_application, tmp_path, monkeypatch):
    monkeypatch.setattr(fw, "load_settings", lambda: AppSettings(map_online=False))
    monkeypatch.setattr(fw, "save_settings", lambda *_: None)

    class FaultHub:
        def __init__(self, _):
            self.operation = threading.Lock()
            self.stopped = threading.Event()
            self.error = None
        def close(self):
            self.stopped.set()

    w = fw.FleetWindow(hub_factory=FaultHub, draft_root=tmp_path / "plans")
    try:
        monkeypatch.setattr(fw, "refresh_ports", lambda *_: (_ for _ in ()).throw(OSError("WMI busy")))
        w._refresh_ports()
        assert "Could not list USB ports" in w.status.text()

        w.port.setCurrentText("COM9")
        w.toggle_base()
        assert w.hub is not None
        w.hub.error = "Fleet BASE disconnected"
        w.hub.stopped.set()
        w.tick()
        assert "Fleet BASE disconnected" in w.status.text()
        assert "reconnect manually" in w.status.text()
        assert w.base_button.text() == "Close BASE"
    finally:
        w.close()
