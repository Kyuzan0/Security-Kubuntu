#!/usr/bin/python3

import math
import os
import pwd
import sys
from functools import partial
from pathlib import Path

from PyQt5.QtCore import (
    QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, pyqtProperty,
)
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from finger_names import FingerNames, MAX_NAME_LENGTH
from fprint_backend import (
    FINGER_SLOTS, VERIFY_MODE_IDENTIFY, VERIFY_MODE_SINGLE,
    FingerprintService, Inventory,
)


STYLE = """
QWidget { color: #f1eff8; font: 14px "Noto Sans"; }
QMainWindow, QDialog, QMessageBox { background: #171720; }
QLabel { background: transparent; }
QLabel[role="title"] { font-size: 33px; font-weight: 700; }
QLabel[role="heading"] { font-size: 21px; font-weight: 600; }
QLabel[role="muted"] { color: #b7b3c8; }
QLabel[role="small"] { color: #b7b3c8; font-size: 12px; }
QLabel[role="status"] { color: #c1b9fb; }
QLabel[role="warning"] { color: #f9d58b; }
QLabel[role="error"] { color: #fab3bd; }
QLabel[role="success"] { color: #a8edcf; }
QLabel[role="stage"] { color: #c1b9fb; font-size: 13px; font-weight: 600; }
QLabel[role="finger"] { font-size: 16px; font-weight: 600; }
QFrame[card="true"] { background: #232332; border: 1px solid #353449; border-radius: 17px; }
QFrame[card="true"] QLabel { border: none; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QPushButton {
    background: #2c2b3d; border: 1px solid #403e56; border-radius: 11px;
    padding: 9px 15px; font-weight: 600; min-height: 20px;
}
QPushButton:hover { background: #38364c; }
QPushButton:pressed { background: #242336; }
QPushButton:focus, QLineEdit:focus { border: 1px solid #c1b9fb; }
QPushButton[variant="primary"] { background: #c1b9fb; border-color: #c1b9fb; color: #211a3a; }
QPushButton[variant="primary"]:hover { background: #d2cbff; }
QPushButton[variant="primary"]:pressed { background: #a79be7; }
QPushButton[variant="danger"] { background: #3a2937; border-color: #51394b; color: #fab3bd; }
QPushButton[variant="danger"]:hover { background: #523144; }
QPushButton:disabled { background: #242330; border-color: #353444; color: #777487; }
QLineEdit {
    background: #282738; border: 1px solid #47445b;
    border-radius: 10px; padding: 10px 13px; min-height: 18px;
}
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #504d66; border-radius: 4px; min-height: 27px; }
QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical { height: 0; }
"""


def label(text="", role="", wrap=False):
    result = QLabel(text)
    result.setTextFormat(Qt.PlainText)
    result.setWordWrap(wrap)
    if role:
        result.setProperty("role", role)
    return result


def button(text, variant=""):
    result = QPushButton(text)
    result.setCursor(Qt.PointingHandCursor)
    if variant:
        result.setProperty("variant", variant)
    return result


def set_prop(widget, prop, value):
    widget.setProperty(prop, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def update_role(widget, role):
    set_prop(widget, "role", role)


def card():
    result = QFrame()
    result.setProperty("card", True)
    return result


def ridges(painter, color, width):
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    for index in range(7):
        left = 8 + index * 5.7
        top = 8 + index * 6.7
        right = 100 - left
        bottom = 96 - index * 4.7

        path = QPainterPath()
        path.moveTo(left + 1.3, bottom - 2 - (index % 3) * 3)
        path.cubicTo(left + 5, bottom - 7, left - 2, top + 28, left + 7, top + 14)
        path.cubicTo(left + 14, top + 2, 43, top - 1.5, 54, top)
        path.cubicTo(right - 8, top + 1, right + 3, top + 17, right - 1, bottom - 6)
        painter.drawPath(path)

    core = QPainterPath()
    core.moveTo(48, 63)
    core.cubicTo(49, 56, 56, 55, 57, 62)
    core.cubicTo(58, 72, 55, 82, 53, 88)
    painter.drawPath(core)


def fingerprint_icon(size=48):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(size * 0.1, size * 0.1)
    painter.scale(size * 0.008, size * 0.008)
    ridges(painter, "#c1b9fb", 2.9)
    painter.end()
    return pixmap


class FingerprintArt(QWidget):
    PALETTE = {
        "idle": ("#a38df9", "#c1b9fb", "#e1d9ff"),
        "active": ("#a38df9", "#c1b9fb", "#e1d9ff"),
        "present": ("#7bdff2", "#8be9fd", "#d6f8ff"),
        "warning": ("#f9d58b", "#f9d58b", "#fff1cc"),
        "success": ("#7bd6ae", "#a8edcf", "#dcfcef"),
        "error": ("#e58c9b", "#fab3bd", "#ffd9df"),
    }

    def __init__(self, size=220, decorative=False, parent=None):
        super().__init__(parent)
        self.setFixedSize(QSize(size, size))
        self._level = 0.0
        self._decorative = decorative
        self._active = False
        self._state = "idle"
        self._tick = 0
        self._pulse = QTimer(self)
        self._pulse.setInterval(33)
        self._pulse.timeout.connect(self._advance)
        self._animation = QPropertyAnimation(self, b"level", self)
        self._animation.setDuration(460)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)

    @pyqtProperty(float)
    def level(self):
        return self._level

    @level.setter
    def level(self, value):
        self._level = value
        self.update()

    def set_state(self, state):
        if state in self.PALETTE:
            self._state = state
            self.update()

    def progress(self, value):
        self._animation.stop()
        self._animation.setStartValue(self._level)
        self._animation.setEndValue(value)
        self._animation.start()

    def animate(self, active):
        self._active = active
        if active:
            self._pulse.start()
        else:
            self._pulse.stop()
        self.update()

    def _advance(self):
        self._tick = (self._tick + 1) % 90
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        side = float(self.width())
        painter.scale(side / 220, side / 220)

        halo_hex, accent_hex, bright_hex = self.PALETTE.get(self._state, self.PALETTE["idle"])
        rect = QRectF(17, 17, 186, 186)
        pulse = (1 + math.cos(2 * math.pi * self._tick / 90)) / 2 if self._active else 0
        halo = QColor(halo_hex)
        halo.setAlphaF(0.035 + pulse * 0.125)
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(rect.adjusted(-8 * pulse, -8 * pulse, 8 * pulse, 8 * pulse))
        painter.setBrush(QColor("#282638"))
        painter.setPen(QPen(QColor("#494263"), 1.15))
        painter.drawEllipse(rect)

        if not self._decorative:
            arc = QPen(QColor(accent_hex), 3.8)
            arc.setCapStyle(Qt.RoundCap)
            painter.setPen(arc)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(rect, 90 * 16, -round(self._level * 360 * 16))

        painter.translate(57, 55)
        painter.scale(1.06, 1.06)
        ridges(painter, "#a393e4" if self._decorative else "#5d557a", 2.4)
        if self._decorative:
            return
        painter.setClipRect(QRectF(0, 100 * (1 - self._level), 100, 100 * self._level))
        ridges(painter, bright_hex, 2.75)


class EnrollmentDialog(QDialog):
    FIRST_TOUCH = "Sensor ready. Place your finger as you normally would to unlock."
    COVERAGE_TOUCHES = (
        "Sensor ready. Place the same finger in your usual unlock position again.",
        "Sensor ready. Shift slightly to scan closer to the fingertip.",
        "Sensor ready. Return near the center and shift slightly to scan closer to the base of the finger.",
        "Sensor ready. Roll the same finger slightly to one side while keeping its pad on the sensor.",
        "Sensor ready. Roll the same finger slightly to the other side while keeping its pad on the sensor.",
    )
    NEXT_TOUCH = "Sensor ready. Shift the same finger slightly to capture a new area."
    INSTRUCTIONS = {
        "enroll-retry-scan": ("Sensor ready. Cover the sensor fully and try the same direction "
                              "with a slightly different placement."),
        "enroll-remove-and-retry": "Sensor ready. Place the same finger on the sensor again.",
        "enroll-finger-not-centered": "Sensor ready. Center the pad of your finger on the sensor.",
        "enroll-swipe-too-short": "Sensor ready. Cover more of the sensor with your finger.",
        "enroll-too-fast": "Sensor ready. Place your finger and hold until the scan is captured.",
    }

    def __init__(self, service, names, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Add Fingerprint")
        self.setMinimumWidth(420)
        self.service = service
        self.names = names
        self._device_name = service.inventory.name
        self._finger = ""
        self._pending_name = ""
        self.state = "choose"
        self.steps = 0
        self.total = service.inventory.stages
        self._scan_hint = self.FIRST_TOUCH
        self._can_touch = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 25, 28, 24)
        layout.setSpacing(12)
        self.headline = label("Add Fingerprint", "heading")
        self.caption = label("Give this finger a name, then scan it.", "muted", True)
        layout.addWidget(self.headline)
        layout.addWidget(self.caption)

        self.form = QWidget()
        fields = QVBoxLayout(self.form)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(7)

        self.name_input = QLineEdit()
        self.name_input.setAccessibleName("Display name")
        self.name_input.setPlaceholderText("Example: Right index")
        self.name_input.setMaxLength(MAX_NAME_LENGTH)
        fields.addWidget(label("Finger name", "small"))
        fields.addWidget(self.name_input)
        layout.addWidget(self.form)

        self.art = FingerprintArt()
        layout.addWidget(self.art, alignment=Qt.AlignHCenter)
        self.count = label("", "stage")
        self.count.setAlignment(Qt.AlignHCenter)
        layout.addWidget(self.count)

        self.hint = label("Place your finger on the sensor when prompted.", "muted", True)
        self.hint.setAlignment(Qt.AlignHCenter)
        self.hint.setMinimumHeight(42)
        layout.addWidget(self.hint)

        actions = QHBoxLayout()
        actions.addStretch()
        self.cancel_button = button("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        self.main_button = button("Start", "primary")
        self.main_button.setDefault(True)
        self.main_button.setEnabled(False)
        self.main_button.clicked.connect(self.start)
        self.name_input.textChanged.connect(lambda value: self.main_button.setEnabled(bool(value.strip())))
        self.name_input.setFocus()
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.main_button)
        layout.addLayout(actions)

        service.enroll_ready.connect(self.ready)
        service.enroll_status.connect(self.status)
        service.finger_needed.connect(self.needed)
        service.operation_finished.connect(self.finished_operation)

    def start(self):
        if self.state in ("done", "error"):
            self.accept()
            return
        if self.state != "choose":
            return
        self._pending_name = self.name_input.text().strip()
        if not self._pending_name:
            return
        self.state = "preparing"
        self.form.hide()
        self.caption.setText(self._pending_name)
        self.main_button.hide()
        self.hint.setText("Preparing sensor. Approve access if prompted by the system.")
        self.art.set_state("active")
        self.art.animate(True)
        self.service.enroll()

    def ready(self, finger):
        self._finger = finger
        if self.state == "cancelling":
            return
        self.state = "scanning"
        self.count.setText(f"0 of {self.total} scans")
        self.hint.setText(self._scan_hint if self._can_touch else "Waiting for sensor…")

    def needed(self, ready):
        self._can_touch = ready
        if self.state == "scanning" and ready:
            self.art.set_state("active")
            update_role(self.hint, "muted")
            self.hint.setText(self._scan_hint)

    def status(self, status):
        if self.state not in ("scanning", "cancelling"):
            return
        if status == "enroll-stage-passed" and self.state == "scanning":
            self.steps += 1
            shown = min(self.steps, self.total)
            self.count.setText(f"{shown} of {self.total} scans")
            self.art.set_state("active")
            self.art.progress(min(self.steps / self.total, 0.94))
            if self._device_name == "FPC Disum Fingerprint Sensor" and shown <= len(self.COVERAGE_TOUCHES):
                self._scan_hint = self.COVERAGE_TOUCHES[shown - 1]
            else:
                self._scan_hint = self.NEXT_TOUCH
            update_role(self.hint, "muted")
            self.hint.setText(self._scan_hint if self._can_touch
                              else "Scan accepted. Lift your finger completely and wait for the sensor.")
        elif status == "enroll-completed":
            self.state = "finishing"
            self.cancel_button.setEnabled(False)
            self.art.set_state("success")
            self.art.progress(1.0)
            update_role(self.hint, "muted")
            self.hint.setText("Finishing enrollment…")
        elif status in self.INSTRUCTIONS and self.state == "scanning":
            self._scan_hint = self.INSTRUCTIONS[status]
            if status in ("enroll-retry-scan", "enroll-finger-not-centered") and self.steps <= 1:
                self._scan_hint = self.FIRST_TOUCH
            elif status == "enroll-finger-not-centered" and self._device_name == "FPC Disum Fingerprint Sensor":
                self._scan_hint = ("Sensor ready. Move a little closer to a position that already worked, "
                                   "keeping part of that area on the sensor.")
            self.art.set_state("warning")
            update_role(self.hint, "warning")
            if self._can_touch:
                self.hint.setText(self._scan_hint)
            elif status == "enroll-finger-not-centered":
                self.hint.setText("Too far from earlier scans. Lift your finger, then place it closer to a previous spot.")
            elif status == "enroll-retry-scan":
                self.hint.setText("Scan unclear or too close to previous spot. Lift your finger, then press firmly slightly shifted.")
            else:
                self.hint.setText("Scan not accepted. Lift your finger completely and wait for the sensor.")

    def finished_operation(self, kind, outcome, message):
        if kind != "enroll":
            return
        self.art.animate(False)
        if outcome == "cancel":
            self.state = "done"
            super().reject()
            return
        self.state = "done" if outcome == "success" else "error"
        self.art.set_state("success" if outcome == "success" else "error")
        if outcome == "success" and self._finger:
            if not self.names.set(self._device_name, self._finger, self._pending_name):
                message += " Display name could not be saved."
        self.headline.setText("Fingerprint Saved" if outcome == "success" else "Enrollment Stopped")
        self.count.setText("Enrollment complete" if outcome == "success" else "")
        self.hint.setText(message)
        update_role(self.hint, "success" if outcome == "success" else "error")
        self.cancel_button.hide()
        self.main_button.setText("Done" if outcome == "success" else "Close")
        self.main_button.show()
        self.main_button.setFocus()

    def reject(self):
        if self.state in ("cancelling", "finishing"):
            return
        if self.state in ("preparing", "scanning"):
            self.state = "cancelling"
            self.cancel_button.setEnabled(False)
            self.hint.setText("Stopping scan…")
            self.service.cancel_enroll()
            return
        super().reject()


class VerificationDialog(QDialog):
    """Simple fingerprint verification dialog for auto-detect or testing one finger."""

    def __init__(self, service, display_names, ordered_fingers=None,
                 initial_mode=VERIFY_MODE_IDENTIFY, initial_finger="", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Test Fingerprint")
        self.setMinimumWidth(420)
        self.service = service
        self.display_names = display_names
        self._ordered_fingers = list(ordered_fingers) if ordered_fingers else list(display_names.keys())
        self._mode = initial_mode if initial_mode in (VERIFY_MODE_IDENTIFY, VERIFY_MODE_SINGLE) else VERIFY_MODE_IDENTIFY
        self._target_finger = initial_finger if initial_finger in self._ordered_fingers else ""
        if self._mode == VERIFY_MODE_SINGLE and not self._target_finger:
            self._mode = VERIFY_MODE_IDENTIFY

        self.active = False
        self._matched_name = ""
        self._current_slot = ""
        self._current_index = 0
        self._current_total = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 25, 28, 24)
        layout.setSpacing(12)

        self.headline = label(self._title_text(), "heading")
        layout.addWidget(self.headline)

        self.art = FingerprintArt(170)
        layout.addWidget(self.art, alignment=Qt.AlignHCenter)

        self.stage = label("", "stage")
        self.stage.setAlignment(Qt.AlignHCenter)
        self.stage.hide()
        layout.addWidget(self.stage)

        self.hint = label("", "muted", True)
        self.hint.setAlignment(Qt.AlignHCenter)
        self.hint.setMinimumHeight(42)
        layout.addWidget(self.hint)

        self.details = label("", "small", True)
        self.details.setAlignment(Qt.AlignHCenter)
        self.details.hide()
        layout.addWidget(self.details)

        actions = QHBoxLayout()
        actions.addStretch()
        self.close_button = button("Cancel")
        self.close_button.clicked.connect(self.reject)
        self.retry_button = button("Test Again", "primary")
        self.retry_button.setDefault(True)
        self.retry_button.clicked.connect(self.start)
        self.retry_button.hide()
        actions.addWidget(self.close_button)
        actions.addWidget(self.retry_button)
        layout.addLayout(actions)

        service.verify_instruction.connect(self.show_instruction)
        service.verify_matched.connect(self.matched)
        service.verify_target_changed.connect(self.target_changed)
        service.verify_retry.connect(self.retry_received)
        service.verify_lift_waiting.connect(self.lift_waiting)
        service.operation_finished.connect(self.finished_operation)
        service.busy_changed.connect(self.controls)

    def _slot_name(self, slot):
        return self.display_names.get(slot, slot) or slot

    def _title_text(self):
        if self._mode == VERIFY_MODE_SINGLE and self._target_finger:
            return f"Test {self._slot_name(self._target_finger)}"
        return "Test Fingerprint"

    def controls(self, busy):
        self.retry_button.setEnabled(not busy and bool(self.service.inventory.fingers))

    def start(self):
        if self.active or self.service.busy or not self.service.inventory.fingers:
            return
        self.active = True
        self._matched_name = ""
        self._current_slot = ""
        self._current_index = 0
        self._current_total = 0

        self.headline.setText(self._title_text())
        self.stage.hide()
        self.hint.setText("Preparing sensor…")
        update_role(self.hint, "muted")
        self.details.hide()
        self.art.set_state("active")
        self.art.progress(0.0)
        self.art.animate(True)
        self.close_button.setText("Cancel")
        self.close_button.setEnabled(True)
        self.retry_button.hide()
        self.service.verify(
            mode=self._mode,
            target_finger=self._target_finger,
            ordered_fingers=self._ordered_fingers,
        )

    def target_changed(self, slot, index, total):
        if not self.active:
            return
        self._current_slot = slot
        self._current_index = index
        self._current_total = total
        if total > 1:
            self.stage.setText(f"Checking {index} of {total}: {self._slot_name(slot)}")
            self.stage.show()
            self.art.progress(((index - 1) / total) * 0.85)
        else:
            self.stage.hide()

    def retry_received(self, _code, message):
        if self.active and self.close_button.isEnabled():
            self.art.set_state("warning")
            update_role(self.hint, "warning")
            self.hint.setText(message)

    def lift_waiting(self, prev_slot, _next_slot):
        if self.active and self.close_button.isEnabled():
            self.art.set_state("active")
            update_role(self.hint, "muted")
            self.hint.setText(f"Not {self._slot_name(prev_slot)}. Lift your finger briefly…")

    def show_instruction(self, message):
        if not (self.active and self.close_button.isEnabled()):
            return
        self.art.set_state("active")
        update_role(self.hint, "muted")
        if self._current_total > 1 and self._current_index > 1 and "same finger" in message:
            target = self._slot_name(self._current_slot)
            message = f"Lift, then place the same finger again to check {target}."
        self.hint.setText(message)

    def matched(self, slot):
        self._matched_name = self.display_names.get(slot, "")

    def finished_operation(self, kind, outcome, message):
        if kind != "verify":
            return
        self.active = False
        self.art.animate(False)
        self.stage.hide()
        if outcome == "cancel":
            super().reject()
            return

        if outcome == "success":
            self.headline.setText("Fingerprint Matched")
            self.art.set_state("success")
            self.art.progress(1.0)
            self.hint.setText(self._matched_name or "Fingerprint name unavailable.")
            update_role(self.hint, "success")
            self.details.setText(message)
            self.details.setVisible(bool(message))
        else:
            self.art.set_state("error")
            self.headline.setText("No Match" if outcome == "no-match" else "Test Stopped")
            self.hint.setText(message)
            update_role(self.hint, "muted" if outcome == "no-match" else "error")
            if outcome == "no-match":
                self.details.setText("Place the full pad of your finger on the center of the sensor for ~1 second.")
                self.details.show()
            else:
                self.details.hide()
        self.close_button.setText("Close")
        self.close_button.setEnabled(True)
        self.retry_button.show()
        self.close_button.setFocus()

    def reject(self):
        if self.active:
            if self.close_button.isEnabled():
                self.close_button.setEnabled(False)
                self.hint.setText("Stopping test…")
                self.service.cancel_verify()
            return
        super().reject()


class Window(QMainWindow):
    def __init__(self, service, names):
        super().__init__()
        self.service = service
        self.names = names
        self.inventory = Inventory()
        self.dialog = None
        self._pending_delete = None
        self._row_buttons = []
        self._display_names = {}
        self._ordered_fingers = []
        self._result_message = ""
        self._result_role = "status"
        self.setWindowTitle("Fingerprint Manager")
        self.setWindowIcon(QIcon(fingerprint_icon()))
        self.resize(895, 590)
        self.setMinimumSize(700, 490)

        central = QWidget()
        self.setCentralWidget(central)
        page = QVBoxLayout(central)
        page.setContentsMargins(29, 24, 29, 25)
        page.setSpacing(18)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Fingerprints", "title"))
        titles.addWidget(label("Manage fingerprints for unlocking your screen and signing in.", "muted"))
        header.addLayout(titles, 1)
        self.refresh_button = button("Refresh")
        self.refresh_button.clicked.connect(self.service.refresh)
        self.add_button = button("+  Add Finger", "primary")
        self.add_button.clicked.connect(self.open_enrollment)
        header.addWidget(self.refresh_button, alignment=Qt.AlignVCenter)
        header.addWidget(self.add_button, alignment=Qt.AlignVCenter)
        page.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(17)
        summary = card()
        summary.setFixedWidth(233)
        sidebar = QVBoxLayout(summary)
        sidebar.setContentsMargins(18, 18, 18, 20)
        sidebar.setSpacing(9)
        sidebar.addWidget(label("Sensor", "heading"))
        self.sensor_status = label("Loading sensor…", "status", True)
        sidebar.addWidget(self.sensor_status)
        sidebar.addStretch()
        sidebar.addWidget(FingerprintArt(167, decorative=True), alignment=Qt.AlignHCenter)
        sidebar.addStretch()
        sidebar.addWidget(label("Account", "small"))
        sidebar.addWidget(label(pwd.getpwuid(os.geteuid()).pw_name, "finger"))
        content.addWidget(summary)

        listing = card()
        list_layout = QVBoxLayout(listing)
        list_layout.setContentsMargins(20, 16, 20, 16)
        list_layout.setSpacing(9)
        list_header = QHBoxLayout()
        list_header.addWidget(label("Enrolled Fingers", "heading"), 1)
        self.count = label("", "small")
        list_header.addWidget(self.count)
        self.verify_button = button("Test Fingerprint")
        self.verify_button.clicked.connect(lambda: self.open_verification())
        list_header.addWidget(self.verify_button)
        list_layout.addLayout(list_header)

        self.scroll = QScrollArea()
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidgetResizable(True)
        list_layout.addWidget(self.scroll, 1)
        self.message = label("", "status", True)
        self.message.hide()
        list_layout.addWidget(self.message)
        content.addWidget(listing, 1)
        page.addLayout(content, 1)

        self.service.inventory_changed.connect(self.render)
        self.service.busy_changed.connect(self.controls)
        self.service.notice.connect(self.notice)
        self.service.operation_finished.connect(self.finished_operation)
        self.render(self.inventory)
        QTimer.singleShot(0, self.service.refresh)

    def render(self, inventory):
        self.inventory = inventory
        self.sensor_status.setText(inventory.name or "Sensor unavailable")
        if inventory.path:
            total = len(inventory.fingers)
            self.count.setText(f"{total} finger" if total == 1 else f"{total} fingers")
        else:
            self.count.setText("")
        self._row_buttons.clear()
        self._display_names.clear()
        widget = QWidget()
        rows = QVBoxLayout(widget)
        rows.setContentsMargins(0, 4, 2, 0)
        rows.setSpacing(9)
        positions = {finger: index for index, finger in enumerate(FINGER_SLOTS)}
        fingers = sorted(inventory.fingers, key=lambda finger: (positions.get(finger, 99), finger))

        if not fingers:
            if inventory.path:
                rows.addWidget(label("No fingerprints enrolled", "finger"), alignment=Qt.AlignHCenter)
                rows.addWidget(label("Select Add Finger to get started.", "muted", True),
                               alignment=Qt.AlignHCenter)
            else:
                rows.addWidget(label("List unavailable", "muted", True),
                               alignment=Qt.AlignHCenter)
        self._ordered_fingers = fingers
        for number, finger in enumerate(fingers, start=1):
            row = card()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 10, 11, 10)
            icon = QLabel()
            icon.setPixmap(fingerprint_icon(42))
            row_layout.addWidget(icon)
            display_name = self.names.get(inventory.name, finger) or f"Finger {number}"
            self._display_names[finger] = display_name
            row_layout.addWidget(label(display_name, "finger", True), 1)

            test = button("Test")
            test.setAccessibleName(f"Test {display_name}")
            test.clicked.connect(partial(self.open_verification, finger))
            row_layout.addWidget(test)

            rename = button("Rename")
            rename.setAccessibleName(f"Rename {display_name}")
            rename.clicked.connect(partial(self.rename_finger, finger))
            row_layout.addWidget(rename)

            remove = button("Remove", "danger")
            remove.setAccessibleName(f"Remove {display_name}")
            remove.clicked.connect(partial(self.confirm_delete, finger))
            row_layout.addWidget(remove)
            self._row_buttons.extend((test, rename, remove))
            rows.addWidget(row)
        rows.addStretch()
        self.scroll.setWidget(widget)
        self.controls(self.service.busy)

    def controls(self, busy):
        self.refresh_button.setEnabled(not busy)
        can_add = bool(self.inventory.path and self.inventory.available_fingers)
        self.add_button.setEnabled(not busy and can_add)
        self.add_button.setToolTip(
            "Maximum number of fingerprints reached. Remove one to add another."
            if self.inventory.path and not self.inventory.available_fingers
            else ""
        )
        self.verify_button.setEnabled(not busy and bool(self.inventory.path and self.inventory.fingers))
        for control in self._row_buttons:
            control.setEnabled(not busy)

    def notice(self, message):
        shown = message or self._result_message
        self.message.setText(shown)
        self.message.setVisible(bool(shown))
        update_role(self.message, "error" if message else self._result_role)

    def rename_finger(self, finger):
        device = self.inventory.name
        popup = QInputDialog(self)
        popup.setWindowTitle("Rename Finger")
        popup.setLabelText("Finger name. Leave blank to use the default name.")
        popup.setTextValue(self.names.get(device, finger))
        popup.setOkButtonText("Save")
        popup.setCancelButtonText("Cancel")
        editor = popup.findChild(QLineEdit)
        editor.setMaxLength(MAX_NAME_LENGTH)
        editor.selectAll()
        if popup.exec() != QDialog.Accepted:
            return

        saved = self.names.set(device, finger, popup.textValue())
        self._result_message = "Display name updated." if saved else "Could not save display name."
        self._result_role = "success" if saved else "error"
        self.render(self.inventory)
        self.notice("")

    def confirm_delete(self, finger):
        device = self.inventory.name
        target = self._display_names[finger]
        popup = QMessageBox(self)
        popup.setWindowTitle("Remove Fingerprint")
        popup.setTextFormat(Qt.PlainText)
        popup.setText(f"Remove {target} from enrolled fingerprints?")
        popup.setInformativeText("To use it again, you will need to enroll this finger again.")
        cancel = popup.addButton("Cancel", QMessageBox.RejectRole)
        remove = popup.addButton("Remove", QMessageBox.DestructiveRole)
        popup.setDefaultButton(cancel)
        popup.setEscapeButton(cancel)
        popup.exec()
        if popup.clickedButton() is remove and not self.service.busy:
            self._result_message = ""
            self._pending_delete = (device, finger, target)
            self.service.delete(finger)

    def open_enrollment(self):
        if self.dialog or not self.add_button.isEnabled():
            return
        self._result_message = ""
        self.notice("")
        self.dialog = EnrollmentDialog(self.service, self.names, self)
        self.dialog.finished.connect(self.dialog_closed)
        self.dialog.open()

    def open_verification(self, target_finger=""):
        if not isinstance(target_finger, str):
            target_finger = ""
        if self.dialog or not self.verify_button.isEnabled():
            return
        ordered = getattr(self, "_ordered_fingers", list(self._display_names.keys()))
        mode = VERIFY_MODE_SINGLE if target_finger else VERIFY_MODE_IDENTIFY
        self.dialog = VerificationDialog(
            self.service, dict(self._display_names), ordered, mode, target_finger, self,
        )
        self.dialog.finished.connect(self.dialog_closed)
        self.dialog.open()
        self.dialog.start()

    def dialog_closed(self, _result):
        self.dialog = None

    def finished_operation(self, kind, outcome, message):
        if kind == "verify":
            return
        if kind == "delete" and self._pending_delete:
            device, finger, target = self._pending_delete
            self._pending_delete = None
            if outcome == "success":
                suffix = message.replace("Fingerprint removed.", "", 1).strip()
                message = f"{target} was removed." + (f" {suffix}" if suffix else "")
                if not self.names.set(device, finger, ""):
                    message += " Could not clear the previous display name."
        self._result_message = message
        self._result_role = {"error": "error", "success": "success"}.get(outcome, "status")
        self.notice("")

    def closeEvent(self, event):
        if self.service.operation in ("enroll", "delete", "verify"):
            event.ignore()
            if self.dialog:
                self.dialog.reject()
            return
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Fingerprint Manager")
    app.setDesktopFileName("id.local.pengelola-sidik-jari")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    config = Path(__file__).resolve().parent.parent / "konfigurasi" / "nama-jari.ini"
    window = Window(FingerprintService(app), FingerNames(config))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
