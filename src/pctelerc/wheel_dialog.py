"""Single-rover manual station using the existing wheel and MAVLink workers."""

from dataclasses import asdict, replace
from ipaddress import IPv4Address
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from .calibration_dialog import CalibrationDialog
from .config import data_dir, load_settings, save_settings
from .controller import WheelService
from .core import LinkState
from .field_safety import can_enable_control, validate_mapping
from .lora_setup_widget import refresh_ports
from .mavlink import MavlinkService


class WheelDialog(QDialog):
    def __init__(self, parent=None, *, start_services=True):
        super().__init__(parent)
        self.setWindowTitle("PC TeleRC · Manual wheel")
        self.setMinimumWidth(490)
        self.settings_path = data_dir() / "wheel-settings.json"
        self.settings = load_settings(self.settings_path) if self.settings_path.exists() else load_settings()
        self.wheel = WheelService()
        self.mav = MavlinkService()
        self.mav.set_control_source(self.wheel.snapshot)
        self.wheel.configure(replace(self.settings, input_source="wheel"))
        self._connected = False

        layout = QVBoxLayout(self)
        hint = QLabel("Manual control for one rover. Choose its link and calibrate the wheel before connecting.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.setup = QWidget()
        form = QFormLayout(self.setup)
        layout.addWidget(self.setup)
        self.link = QComboBox()
        for label, mode in (("TeleRC Wi-Fi", "telerc_udp"), ("Manual LoRa · Rover 1", "lora_usb"),
                            ("ELRS USB · MAVLink", "elrs_serial")):
            self.link.addItem(label, mode)
        self.link.setCurrentIndex(max(0, self.link.findData(self.settings.link_mode)))
        form.addRow("Link", self.link)
        self.target = QLineEdit(self.settings.target_host or "192.168.4.1")
        self.target.setPlaceholderText("e.g. 192.168.4.1")
        form.addRow("Rover IP", self.target)
        self.lora_port, self.elrs_port = QComboBox(), QComboBox()
        for port, saved in ((self.lora_port, self.settings.lora_port), (self.elrs_port, self.settings.elrs_port)):
            port.setEditable(True)
            refresh_ports(port)
            port.setCurrentText(saved)
        form.addRow("Manual BASE port", self.lora_port)
        form.addRow("ELRS module port", self.elrs_port)
        self.takeover = QCheckBox("Require physical CH6 permission")
        self.takeover.setChecked(self.settings.elrs_takeover)
        self.takeover.setToolTip("CH6 LOW gives control to the ELRS handset. HIGH permits manual PC enable.")
        form.addRow("ELRS takeover", self.takeover)
        self.device = QComboBox()
        form.addRow("USB wheel", self.device)
        self.pedal_mode = QComboBox()
        self.pedal_mode.addItem("Separate throttle and brake", "separate")
        self.pedal_mode.addItem("Combined forward / reverse", "combined")
        self.pedal_mode.setCurrentIndex(self.pedal_mode.findData(self.settings.pedal_mode))
        form.addRow("Pedals", self.pedal_mode)
        self.calibrate = QPushButton("Calibrate wheel & pedals")
        form.addRow(self.calibrate)
        self.limit = QSpinBox()
        self.limit.setRange(5, 100)
        self.limit.setSuffix("%")
        self.limit.setValue(round(self.settings.throttle_limit * 100))
        form.addRow("Drive limit", self.limit)

        self.input_status = QLabel()
        self.link_status = QLabel("Disconnected")
        self.message = QLabel()
        for label in (self.input_status, self.link_status, self.message):
            label.setWordWrap(True)
            layout.addWidget(label)

        actions = QHBoxLayout()
        self.connection = QPushButton("Connect")
        self.control = QPushButton("Enable PC Control")
        self.arm = QPushButton("Arm")
        self.disarm = QPushButton("Disarm")
        close = QPushButton("Close")
        for button in (self.connection, self.control, self.arm, self.disarm, close):
            actions.addWidget(button)
        layout.addLayout(actions)

        self.link.currentIndexChanged.connect(self._show_link_fields)
        self.link.currentIndexChanged.connect(lambda: self._refresh())
        self.device.activated.connect(lambda: self.wheel.select(self.device.currentData()))
        self.pedal_mode.activated.connect(lambda: self._refresh())
        self.calibrate.clicked.connect(self._calibrate)
        refresh = QPushButton("Refresh COM ports")
        form.addRow(refresh)
        refresh.clicked.connect(self._refresh_ports)
        self.link.currentIndexChanged.connect(lambda: refresh.setVisible(self.link.currentData() != "telerc_udp"))
        refresh.setVisible(self.link.currentData() != "telerc_udp")
        self.connection.clicked.connect(self._toggle_connection)
        self.control.clicked.connect(self._toggle_control)
        self.arm.clicked.connect(lambda: self._show_result(self.mav.arm()))
        self.disarm.clicked.connect(lambda: self._show_result(self.mav.disarm()))
        close.clicked.connect(self.reject)
        self._show_link_fields()
        if start_services:
            self.wheel.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(100)
        self._refresh()

    def _refresh_ports(self):
        for port in (self.lora_port, self.elrs_port):
            refresh_ports(port)

    def _show_link_fields(self):
        form = self.setup.layout()
        mode = self.link.currentData()
        for widget, visible in (
            (self.target, mode == "telerc_udp"),
            (self.lora_port, mode == "lora_usb"),
            (self.elrs_port, mode == "elrs_serial"),
            (self.takeover, mode != "lora_usb"),
        ):
            form.setRowVisible(widget, visible)

    def _calibrate(self):
        sample = self.wheel.snapshot()
        if not sample.connected or sample.frame is None:
            return
        dialog = CalibrationDialog(self.wheel, self.pedal_mode.currentData(), self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.result is None:
            return
        current = self.wheel.snapshot()
        if not current.connected or current.frame is None or current.frame.session != sample.frame.session:
            self.message.setText("Wheel changed during calibration. Calibrate again.")
            return
        candidate = replace(self.settings, wheel_guid=current.guid, input_source="wheel", **asdict(dialog.result))
        try:
            save_settings(candidate, self.settings_path)
        except OSError as exc:
            self.message.setText(f"Could not save calibration: {exc}")
            return
        self.settings = candidate
        self.wheel.configure(candidate)
        self.message.setText("Calibration saved. Check the live steering and drive values.")

    def _toggle_connection(self):
        if self._connected:
            if self.mav.stop():
                self._connected = False
                self.message.setText("Disconnected. PC Control is off.")
            else:
                self.message.setText("Link is still closing. Retry Disconnect.")
            self._refresh()
            return
        mode = self.link.currentData()
        candidate = replace(
            self.settings, input_source="wheel", link_mode=mode,
            target_host=self.target.text().strip(), lora_port=self.lora_port.currentText().strip(),
            elrs_port=self.elrs_port.currentText().strip(), throttle_limit=self.limit.value() / 100,
            elrs_takeover=self.takeover.isChecked(),
        ).validate()
        active = replace(candidate, elrs_takeover=False) if mode == "lora_usb" else candidate
        decision = validate_mapping(active)
        if not decision.allowed:
            self.message.setText(decision.message)
            return
        if (mode == "lora_usb" and not candidate.lora_port) or (mode == "elrs_serial" and not candidate.elrs_port):
            self.message.setText("Select the intended radio COM port.")
            return
        if self.device.currentData() != candidate.wheel_guid or self.pedal_mode.currentData() != candidate.pedal_mode:
            self.message.setText("Calibrate this wheel and pedal mode first.")
            return
        try:
            if candidate.elrs_takeover and mode == "telerc_udp":
                IPv4Address(candidate.target_host)
            save_settings(candidate, self.settings_path)
            self.mav.configure(active)
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        self.settings = candidate
        self.wheel.configure(candidate)
        self._connected = self.mav.start()
        self.message.clear()
        self._refresh()

    def _show_result(self, result):
        self.message.setText(result[1])
        self._refresh()

    def _toggle_control(self):
        if self.mav.snapshot().control_enabled:
            released = self.mav.disable_control()
            self.message.setText("PC Control disabled." if released is not False
                                 else "PC Control disabled locally. Verify override release at the rover.")
            self._refresh()
        else:
            self._show_result(self.mav.enable_control())

    def _refresh(self):
        if self._connected and not self.mav.worker_running():
            self._connected = False
        sample = self.wheel.snapshot()
        devices = [(d.name, d.guid) for d in self.wheel.devices()]
        listed = [(self.device.itemText(i), self.device.itemData(i)) for i in range(self.device.count())]
        if devices != listed:
            selected = self.device.currentData() or self.settings.wheel_guid or sample.guid
            self.device.clear()
            for name, guid in devices:
                self.device.addItem(name, guid)
            self.device.setCurrentIndex(self.device.findData(selected))
        self.input_status.setText(
            f"{sample.name} · Steering {sample.steering:+.2f} · Drive {sample.throttle:+.2f}"
            if sample.connected else sample.error or "Waiting for USB wheel"
        )
        self.calibrate.setEnabled(sample.connected and sample.guid == self.device.currentData())
        self.setup.setEnabled(not self._connected)
        self.connection.setText("Disconnect" if self._connected else "Connect")
        snap = self.mav.snapshot()
        now = time.monotonic()
        settings = self.settings
        if settings.link_mode == "lora_usb":
            settings = replace(settings, elrs_takeover=False)
        takeover = snap.takeover_status(now) if settings.elrs_takeover and self._connected else ""
        live = snap.state == LinkState.CONNECTED
        state = f"Rover {snap.vehicle_system} · {snap.mode} · {'Armed' if snap.armed else 'Disarmed'}" if live else snap.state.value
        if snap.awaiting_neutral_override:
            owner = "Acquiring PC control · keep wheel and pedals neutral"
        elif snap.control_enabled:
            owner = "PC Control active"
        else:
            owner = takeover or ("CH6 HIGH · PC Control off" if live and settings.elrs_takeover else "PC Control off")
        self.link_status.setText(f"{state} · {owner}" + (f"\n{snap.error}" if snap.error else ""))
        ready = not takeover and can_enable_control(
            settings=settings, link_state=snap.state, frame=sample.frame,
            axis_count=len(sample.axes), now=now,
        ).allowed
        self.control.setEnabled(snap.control_enabled or ready)
        self.control.setText("Disable PC Control" if snap.control_enabled else "Enable PC Control")
        self.arm.setEnabled(ready and not snap.armed and not snap.awaiting_neutral_override and (
            (settings.link_mode != "lora_usb" and not settings.elrs_takeover) or snap.control_enabled
        ))
        self.disarm.setEnabled(live and snap.armed and not takeover)

    def done(self, result):
        if not self.mav.stop():
            self.message.setText("Link is still closing. Retry Close.")
            return
        if not self.wheel.stop():
            self.message.setText("Wheel worker is still closing. Retry Close.")
            return
        self.timer.stop()
        super().done(result)
