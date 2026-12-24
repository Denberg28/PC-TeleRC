from __future__ import annotations

from collections import deque
from statistics import fmean
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from .calibration import CalibrationError, CalibrationResult, build_calibration
from .controller import WheelService
from .core import control_is_fresh

STEP_TEXT = {
    "neutral": "Center the steering wheel and release all pedals.",
    "left": "Turn the steering wheel full LEFT and hold.",
    "right": "Turn the steering wheel full RIGHT and hold.",
    "throttle": "Press THROTTLE fully and hold.",
    "brake": "Press BRAKE fully and hold.",
    "forward": "Press combined pedal full FORWARD and hold.",
    "reverse": "Press combined pedal full REVERSE and hold.",
}

class CalibrationDialog(QDialog):
    def __init__(self, wheel: WheelService, pedal_mode: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Wheel calibration")
        self.setModal(True)
        self.setMinimumWidth(460)
        self._wheel = wheel
        initial = wheel.snapshot()
        self._identity = (initial.guid, initial.frame.session if initial.frame else None)
        self._interrupted = False
        self._pedal_mode = pedal_mode
        self._steps = ["neutral", "left", "right"]
        self._steps += ["forward", "reverse"] if pedal_mode == "combined" else ["throttle", "brake"]
        self._index = 0
        self._captures: dict[str, tuple[float, ...]] = {}
        self._samples: deque[tuple[float, ...]] = deque(maxlen=8)
        self.result: CalibrationResult | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        title = QLabel("Wheel calibration")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.progress_label = QLabel()
        self.progress_label.setObjectName("Muted")
        self.step_label = QLabel()
        self.step_label.setWordWrap(True)
        self.axes_label = QLabel("Waiting for wheel axes…")
        self.axes_label.setObjectName("Muted")
        self.axes_label.setWordWrap(True)
        layout.addWidget(self.progress_label)
        layout.addWidget(self.step_label)
        layout.addWidget(self.axes_label)

        row = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel")
        self.capture_btn = QPushButton("Capture")
        self.capture_btn.setObjectName("Primary")
        row.addWidget(self.cancel_btn)
        row.addStretch()
        row.addWidget(self.capture_btn)
        layout.addLayout(row)

        self.cancel_btn.clicked.connect(self.reject)
        self.capture_btn.clicked.connect(self._capture)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(50)
        self._show_step()

    def _show_step(self):
        key = self._steps[self._index]
        self.step_label.setText(STEP_TEXT[key])
        self.progress_label.setText(f"Step {self._index + 1} of {len(self._steps)}")
        self.capture_btn.setText("Finish" if self._index == len(self._steps) - 1 else "Capture")

    def _poll(self):
        snapshot = self._wheel.snapshot()
        current_id = (snapshot.guid, snapshot.frame.session if snapshot.frame else None)
        if self._identity[0] and current_id != self._identity:
            self._interrupted = True
        if (self._interrupted or not snapshot.connected or not snapshot.axes
                or (snapshot.frame is not None and not control_is_fresh(snapshot.frame))):
            self._samples.clear()
            self.axes_label.setText("Wheel disconnected or stale. Cancel and retry.")
            self.capture_btn.setEnabled(False)
            return
        self._samples.append(snapshot.axes)
        self.capture_btn.setEnabled(True)
        self.axes_label.setText("Axes: " + ", ".join(f"{i}:{v:+.2f}" for i, v in enumerate(snapshot.axes[:10])))

    def _averaged_axes(self) -> tuple[float, ...]:
        if len(self._samples) < 3:
            raise CalibrationError("Hold steady for a moment, then click Capture.")
        size = len(self._samples[-1])
        compatible = [s for s in self._samples if len(s) == size]
        if len(compatible) < 3:
            raise CalibrationError("Controller axes changed. Reconnect and retry.")
        return tuple(fmean(sample[i] for sample in compatible) for i in range(size))

    def _capture(self):
        try:
            self._poll()
            if not self.capture_btn.isEnabled():
                raise CalibrationError("Wheel unavailable. Cancel and retry.")
            self._captures[self._steps[self._index]] = self._averaged_axes()
            if self._index < len(self._steps) - 1:
                self._index += 1
                self._samples.clear()
                self._show_step()
                return
            self.result = build_calibration(self._captures, self._pedal_mode)
        except CalibrationError as exc:
            QMessageBox.warning(self, "Calibration not accepted", str(exc))
            return
        self.accept()
