"""Single-rover manual station using the existing wheel and MAVLink workers."""

from dataclasses import asdict, replace
from ipaddress import IPv4Address
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from .calibration_dialog import CalibrationDialog
from .config import data_dir, load_settings, save_settings
from .controller import WheelService
from .core import LinkState
from .field_safety import can_enable_control, validate_mapping
from .lora_setup_widget import refresh_ports
from .mavlink import MavlinkService
from .percent_slider import PercentSlider


def _repolish(widget: QWidget, object_name: str):
    if widget.objectName() != object_name:
        widget.setObjectName(object_name)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


class WheelDialog(QDialog):
    def __init__(self, parent=None, *, start_services=True):
        super().__init__(parent)
        self.setWindowTitle("PC TeleRC · Manual wheel")
        self.setMinimumWidth(520)
        self.settings_path = data_dir() / "wheel-settings.json"
        self.settings = load_settings(self.settings_path) if self.settings_path.exists() else load_settings()
        self.wheel = WheelService()
        self.mav = MavlinkService()
        self.mav.set_control_source(self.wheel.snapshot)
        self.wheel.configure(replace(self.settings, input_source="wheel"))
        self._connected = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QVBoxLayout()
        header.setSpacing(2)
        title = QLabel("Manual wheel")
        title.setObjectName("SectionTitle")
        hint = QLabel("Single-rover drive · calibrate wheel, connect, then enable control.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        header.addWidget(title)
        header.addWidget(hint)
        layout.addLayout(header)

        setup_frame = QFrame()
        setup_frame.setObjectName("Panel")
        setup_box = QVBoxLayout(setup_frame)
        setup_box.setContentsMargins(12, 12, 12, 12)
        setup_box.setSpacing(8)
        self.setup = setup_frame
        form = QFormLayout()
        form.setSpacing(8)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self._form = form
        setup_box.addLayout(form)
        layout.addWidget(setup_frame)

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
            try:
                refresh_ports(port)
            except OSError:
                pass
            port.setCurrentText(saved)
        self._lora_row = self._port_row(self.lora_port)
        self._elrs_row = self._port_row(self.elrs_port)
        form.addRow("Manual BASE port", self._lora_row)
        form.addRow("ELRS module port", self._elrs_row)

        self.takeover = QCheckBox("Require physical CH6 permission")
        self.takeover.setChecked(self.settings.elrs_takeover)
        self.takeover.setToolTip("CH6 LOW gives control to the ELRS handset; HIGH permits manual PC enable.")
        form.addRow("ELRS takeover", self.takeover)

        self.device = QComboBox()
        form.addRow("USB wheel", self.device)

        pedal_row = QWidget()
        pedal_layout = QHBoxLayout(pedal_row)
        pedal_layout.setContentsMargins(0, 0, 0, 0)
        pedal_layout.setSpacing(6)
        self.pedal_mode = QComboBox()
        self.pedal_mode.addItem("Separate throttle / brake", "separate")
        self.pedal_mode.addItem("Combined forward / reverse", "combined")
        self.pedal_mode.setCurrentIndex(max(0, self.pedal_mode.findData(self.settings.pedal_mode)))
        self.calibrate = QPushButton("Calibrate wheel")
        self.calibrate.setToolTip("Capture wheel center, steering extremes, and pedal extremes")
        pedal_layout.addWidget(self.pedal_mode, 1)
        pedal_layout.addWidget(self.calibrate)
        form.addRow("Pedals", pedal_row)

        self.limit = QSpinBox()
        self.limit.setRange(5, 100)
        self.limit.setSuffix("%")
        self.limit.setValue(round(self.settings.throttle_limit * 100))
        form.addRow("Drive limit", self.limit)

        self.tuning_toggle = QPushButton("▸ Wheel tuning")
        self.tuning_toggle.setObjectName("Disclosure")
        self.tuning_toggle.setCheckable(True)
        setup_box.addWidget(self.tuning_toggle)

        self.tuning_panel = QWidget()
        tuning_form = QFormLayout(self.tuning_panel)
        tuning_form.setContentsMargins(0, 4, 0, 0)
        tuning_form.setSpacing(6)
        self.steer_sensitivity = PercentSlider(25, 100)
        self.steer_sensitivity.setValue(round(self.settings.steering_sensitivity * 100))
        self.drive_sensitivity = PercentSlider(25, 100)
        self.drive_sensitivity.setValue(round(self.settings.throttle_sensitivity * 100))
        self.deadzone = PercentSlider(0, 30)
        self.deadzone.setValue(round(self.settings.deadzone * 100))
        tuning_form.addRow("Steering gain", self.steer_sensitivity)
        tuning_form.addRow("Drive gain", self.drive_sensitivity)
        tuning_form.addRow("Deadzone", self.deadzone)
        self.tuning_panel.hide()
        setup_box.addWidget(self.tuning_panel)
        self.tuning_toggle.toggled.connect(self.tuning_panel.setVisible)
        self.tuning_toggle.toggled.connect(
            lambda expanded: self.tuning_toggle.setText(("▾ " if expanded else "▸ ") + "Wheel tuning")
        )

        status_frame = QFrame()
        status_frame.setObjectName("SubPanel")
        status_box = QVBoxLayout(status_frame)
        status_box.setContentsMargins(12, 10, 12, 10)
        status_box.setSpacing(4)
        self.input_status = QLabel("Waiting for USB wheel")
        self.link_status = QLabel("Disconnected")
        self.readiness_status = QLabel()
        self.readiness_status.setObjectName("Muted")
        for label in (self.input_status, self.link_status, self.readiness_status):
            label.setWordWrap(True)
            status_box.addWidget(label)
        layout.addWidget(status_frame)

        self.message = QLabel()
        self.message.setObjectName("Warn")
        self.message.setWordWrap(True)
        self.message.hide()
        layout.addWidget(self.message)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.connection = QPushButton("Connect")
        self.connection.setObjectName("Primary")
        self.control = QPushButton("Enable PC Control")
        self.arm = QPushButton("Arm")
        self.disarm = QPushButton("Disarm")
        self.disarm.setObjectName("Danger")
        close = QPushButton("Close")
        for button in (self.connection, self.control, self.arm, self.disarm, close):
            actions.addWidget(button)
        layout.addLayout(actions)

        self.link.currentIndexChanged.connect(self._show_link_fields)
        self.link.currentIndexChanged.connect(lambda: self._refresh())
        self.device.activated.connect(lambda: self.wheel.select(self.device.currentData()))
        self.pedal_mode.activated.connect(lambda: self._refresh())
        self.calibrate.clicked.connect(self._calibrate)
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

    def _port_row(self, combo: QComboBox) -> QWidget:
        row = QWidget()
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        refresh = QPushButton("↻")
        refresh.setFixedWidth(32)
        refresh.setToolTip("Refresh COM ports")
        refresh.setAccessibleName("Refresh COM ports")
        refresh.clicked.connect(self._refresh_ports)
        box.addWidget(combo, 1)
        box.addWidget(refresh)
        return row

    def _set_message(self, text: str):
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _refresh_ports(self):
        try:
            for port in (self.lora_port, self.elrs_port):
                refresh_ports(port)
        except OSError:
            self._set_message("Could not list USB ports. Enter the COM port manually.")

    def _show_link_fields(self):
        mode = self.link.currentData()
        for widget, visible in (
            (self.target, mode == "telerc_udp"),
            (self._lora_row, mode == "lora_usb"),
            (self._elrs_row, mode == "elrs_serial"),
            (self.takeover, mode != "lora_usb"),
        ):
            self._form.setRowVisible(widget, visible)

    def _tuning_updates(self) -> dict:
        return dict(
            steering_sensitivity=self.steer_sensitivity.value() / 100,
            throttle_sensitivity=self.drive_sensitivity.value() / 100,
            deadzone=self.deadzone.value() / 100,
        )

    def _calibrate(self):
        sample = self.wheel.snapshot()
        if not sample.connected or sample.frame is None:
            return
        dialog = CalibrationDialog(self.wheel, self.pedal_mode.currentData(), self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.result is None:
            return
        current = self.wheel.snapshot()
        if not current.connected or current.frame is None or current.frame.session != sample.frame.session:
            self._set_message("Wheel changed during calibration. Calibrate again.")
            return
        candidate = replace(
            self.settings, wheel_guid=current.guid, input_source="wheel",
            **self._tuning_updates(), **asdict(dialog.result),
        ).validate()
        try:
            save_settings(candidate, self.settings_path)
        except OSError as exc:
            self._set_message(f"Could not save calibration: {exc}")
            return
        self.settings = candidate
        self.wheel.configure(candidate)
        self._set_message("Calibration saved. Verify centered Steer/Drive values.")

    def _toggle_connection(self):
        if self._connected:
            if self.mav.stop():
                self._connected = False
                self._set_message("Disconnected. PC Control is off.")
            else:
                self._set_message("Link is still closing. Retry Disconnect.")
            self._refresh()
            return
        mode = self.link.currentData()
        candidate = replace(
            self.settings, input_source="wheel", link_mode=mode,
            target_host=self.target.text().strip(), lora_port=self.lora_port.currentText().strip(),
            elrs_port=self.elrs_port.currentText().strip(), throttle_limit=self.limit.value() / 100,
            elrs_takeover=self.takeover.isChecked(), **self._tuning_updates(),
        ).validate()
        active = replace(candidate, elrs_takeover=False) if mode == "lora_usb" else candidate
        decision = validate_mapping(active)
        if not decision.allowed:
            self._set_message(decision.message)
            return
        if (mode == "lora_usb" and not candidate.lora_port) or (mode == "elrs_serial" and not candidate.elrs_port):
            self._set_message("Select the radio COM port first.")
            return
        if self.device.currentData() != candidate.wheel_guid or self.pedal_mode.currentData() != candidate.pedal_mode:
            self._set_message("Calibrate this wheel and pedal mode first.")
            return
        try:
            if candidate.elrs_takeover and mode == "telerc_udp":
                IPv4Address(candidate.target_host)
            save_settings(candidate, self.settings_path)
            self.mav.configure(active)
        except (OSError, ValueError) as exc:
            self._set_message(str(exc))
            return
        self.settings = candidate
        self.wheel.configure(candidate)
        self._connected = self.mav.start()
        self._set_message("")
        self._refresh()

    def _show_result(self, result):
        self._set_message(result[1])
        self._refresh()

    def _toggle_control(self):
        if self.mav.snapshot().control_enabled:
            released = self.mav.disable_control()
            self._set_message(
                "PC Control disabled." if released is not False
                else "PC Control disabled locally. Verify override release at the rover."
            )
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
            f"{sample.name} · Steer {sample.steering:+.2f} · Drive {sample.throttle:+.2f}"
            if sample.connected else (sample.error or "Waiting for USB wheel")
        )
        self.calibrate.setEnabled(sample.connected and sample.guid == self.device.currentData())
        self.setup.setEnabled(not self._connected)
        self.connection.setText("Disconnect" if self._connected else "Connect")
        _repolish(self.connection, "" if self._connected else "Primary")

        snap = self.mav.snapshot()
        now = time.monotonic()
        settings = self.settings
        if settings.link_mode == "lora_usb":
            settings = replace(settings, elrs_takeover=False)
        takeover = snap.takeover_status(now) if settings.elrs_takeover and self._connected else ""
        live = snap.state == LinkState.CONNECTED
        state = f"Rover {snap.vehicle_system} · {snap.mode} · {'Armed' if snap.armed else 'Disarmed'}" if live else snap.state.value.capitalize()
        pwm = f" · CH{settings.steering_channel} {snap.steer_pwm} / CH{settings.throttle_channel} {snap.throttle_pwm}" if live else ""
        if snap.awaiting_neutral_override:
            owner = "Acquiring control · keep wheel and pedals neutral"
            link_style = "Warn"
        elif snap.control_enabled:
            owner = "PC Control ACTIVE"
            link_style = "Good"
        else:
            owner = takeover or ("CH6 HIGH · PC Control off" if live and settings.elrs_takeover else "PC Control off")
            link_style = "Bad" if snap.error else "Warn" if takeover else "Muted"
        _repolish(self.link_status, link_style)
        self.link_status.setText(f"{state} · {owner}{pwm}" + (f"\n{snap.error}" if snap.error else ""))

        decision = can_enable_control(
            settings=settings, link_state=snap.state, frame=sample.frame,
            axis_count=len(sample.axes), now=now,
        )
        ready = not takeover and decision.allowed

        if not self._connected:
            if not sample.connected:
                readiness = "Connect a USB steering wheel to begin."
            elif self.device.currentData() != self.settings.wheel_guid or self.pedal_mode.currentData() != self.settings.pedal_mode:
                readiness = "Calibrate wheel before connecting."
            else:
                readiness = "Ready to connect."
        elif snap.awaiting_neutral_override:
            readiness = "Hold wheel centered and pedals released until neutral override is written."
        elif snap.control_enabled:
            readiness = "Driving active." if snap.armed else "PC Control active · click Arm when ready."
        elif takeover:
            readiness = takeover
        elif not ready:
            readiness = decision.message
        else:
            readiness = "Ready · click Enable PC Control."
        self.readiness_status.setText(readiness)

        self.control.setEnabled(snap.control_enabled or ready)
        self.control.setText("Disable PC Control" if snap.control_enabled else "Enable PC Control")
        _repolish(self.control, "Hold" if snap.control_enabled else ("Primary" if ready else ""))
        self.arm.setEnabled(ready and not snap.armed and not snap.awaiting_neutral_override and (
            (settings.link_mode != "lora_usb" and not settings.elrs_takeover) or snap.control_enabled
        ))
        self.disarm.setEnabled(live and snap.armed and not takeover)

    def done(self, result):
        if not self.mav.stop():
            self._set_message("Link is still closing. Retry Close.")
            return
        if not self.wheel.stop():
            self._set_message("Wheel worker is still closing. Retry Close.")
            return
        self.timer.stop()
        super().done(result)
