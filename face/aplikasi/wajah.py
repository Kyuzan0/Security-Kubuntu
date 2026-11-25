#!/usr/bin/python3
"""KDE desktop manager for Howdy face models."""
from datetime import datetime
from functools import partial
import json
import math
import os
from pathlib import Path
import pwd
import sys

from PyQt5.QtCore import (
    QEasingCurve, QObject, QProcess, QPropertyAnimation, QRectF, QSize, Qt,
    QTimer, pyqtProperty, pyqtSignal,
)
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QScrollArea, QVBoxLayout, QWidget,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "fingerprint" / "aplikasi"))
from sidik_jari import STYLE, button, card, label, update_role

HELPER = "/usr/local/libexec/howdy-manager-helper"
MAX_NAME_LENGTH = 40

PHASE_HINTS = {
    "prepare": ("Preparing camera…", "active", "muted"),
    "scan": ("Look straight at the camera and hold still.", "active", "muted"),
    "dark": ("Lighting looks dim. Add more light in front of you.", "warning", "warning"),
    "closer": ("Move slightly closer to the camera.", "warning", "warning"),
    "blur": ("Hold still so the camera can focus clearly.", "warning", "warning"),
    "detected": ("Face detected. Processing…", "present", "status"),
    "save": ("Saving face model…", "active", "status"),
}


def draw_face_glyph(painter, color, stroke=4.4):
    pen = QPen(QColor(color), stroke)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    # Minimalist rounded Face ID corner brackets (0-100 coordinate space)
    for path_pts in (
        ((14, 33), (14, 14), (33, 14)),
        ((67, 14), (86, 14), (86, 33)),
        ((14, 67), (14, 86), (33, 86)),
        ((67, 86), (86, 86), (86, 67)),
    ):
        bracket = QPainterPath()
        p0, pc, p1 = path_pts
        mid1 = ((p0[0] + pc[0]) / 2, (p0[1] + pc[1]) / 2)
        mid2 = ((pc[0] + p1[0]) / 2, (pc[1] + p1[1]) / 2)
        bracket.moveTo(*p0)
        bracket.lineTo(*mid1)
        bracket.quadTo(*pc, *mid2)
        bracket.lineTo(*p1)
        painter.drawPath(bracket)

    # Minimal vertical eye strokes
    painter.drawLine(36, 36, 36, 45)
    painter.drawLine(64, 36, 64, 45)

    # Subtle nose L-curve
    nose = QPainterPath()
    nose.moveTo(50, 36)
    nose.lineTo(50, 52)
    nose.quadTo(50, 56, 45, 56)
    painter.drawPath(nose)

    # Minimal smile arc
    smile = QPainterPath()
    smile.moveTo(36, 66)
    smile.quadTo(50, 76, 64, 66)
    painter.drawPath(smile)


def face_icon(size=48):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(size * 0.08, size * 0.08)
    painter.scale(size * 0.0084, size * 0.0084)
    draw_face_glyph(painter, "#c1b9fb", 6.2)
    painter.end()
    return pixmap


class FaceArt(QWidget):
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
        self._angle = 90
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
        self._angle = (self._angle - 5) % 360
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
            if self._level > 0:
                painter.drawArc(rect, 90 * 16, -round(self._level * 360 * 16))
            elif self._active:
                painter.drawArc(rect, self._angle * 16, -105 * 16)

        painter.translate(58, 58)
        painter.scale(1.04, 1.04)
        glyph_color = "#a393e4" if self._decorative else bright_hex
        if not self._decorative and self._state == "idle":
            glyph_color = "#5d557a"
        draw_face_glyph(painter, glyph_color, 4.4)


class HowdyRunner(QObject):
    busy_changed = pyqtSignal(bool)
    progress = pyqtSignal(str)
    models_loaded = pyqtSignal(list, str, dict)
    operation_finished = pyqtSignal(str, str, str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.operation = None
        self._buffer = b""
        self._result = None
        self._cancelled = False
        self._process = QProcess(self)
        self._process.setProgram("/usr/bin/pkexec")
        self._process.readyReadStandardOutput.connect(self._read_output)
        self._process.finished.connect(self._finished)
        self._process.errorOccurred.connect(self._error)
        self._term_timer = QTimer(self)
        self._term_timer.setSingleShot(True)
        self._term_timer.setInterval(1500)
        self._term_timer.timeout.connect(self._force_stop)
        self._kill_timer = QTimer(self)
        self._kill_timer.setSingleShot(True)
        self._kill_timer.setInterval(3500)
        self._kill_timer.timeout.connect(self._force_kill)

    @property
    def busy(self):
        return self.operation is not None

    def start(self, operation, *args):
        if self.operation is not None:
            return False
        self._term_timer.stop()
        self._kill_timer.stop()
        self.operation = operation
        self._buffer = b""
        self._result = None
        self._cancelled = False
        self.busy_changed.emit(True)
        self._process.setArguments(["--disable-internal-agent", HELPER, operation, *args])
        self._process.start()
        return True

    def cancel(self):
        if not self.operation:
            return
        self._cancelled = True
        self._process.closeWriteChannel()
        self._term_timer.start()
        self._kill_timer.start()

    def _force_stop(self):
        if self._cancelled and self._process.state() != QProcess.NotRunning:
            self._process.terminate()

    def _force_kill(self):
        if self._cancelled and self._process.state() != QProcess.NotRunning:
            self._process.kill()

    def _read_output(self):
        self._buffer += bytes(self._process.readAllStandardOutput())
        while b"\n" in self._buffer:
            line, self._buffer = self._buffer.split(b"\n", 1)
            try:
                event = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if event.get("event") == "progress":
                self.progress.emit(event.get("phase", ""))
            else:
                self._result = event

    def _error(self, error):
        if error == QProcess.FailedToStart:
            self._finished(127, QProcess.CrashExit)

    def _finished(self, code, _status):
        self._term_timer.stop()
        self._kill_timer.stop()
        self._read_output()
        self._process.readAllStandardError()
        operation, self.operation = self.operation, None
        result = self._result or {}
        event = result.get("event")

        if code == 0 and event == "models":
            entries = result.get("entries", [])
            revision = result.get("revision", "")
            info = result.get("info", {})
            n = len(entries)
            summary = f"{n} face enrolled." if n == 1 else f"{n} faces enrolled."
            self.models_loaded.emit(entries, revision, info)
            self.operation_finished.emit(operation, "success", summary, result)
        elif code == 0 and event == "match":
            self.operation_finished.emit(operation, "success", f'Face matched: {result["label"]}', result)
        elif code == 0 and event == "done":
            self.operation_finished.emit(operation, "success", "", result)
        elif self._cancelled or code == 126:
            self.operation_finished.emit(operation, "cancel", "Operation cancelled.", result)
        elif event == "error":
            self.operation_finished.emit(operation, "error", result.get("message", "Operation failed."), result)
        else:
            self.operation_finished.emit(
                operation,
                "error",
                "Howdy failed to run. Check authorization and camera availability.",
                result,
            )
        self.busy_changed.emit(False)


class FaceEnrollmentDialog(QDialog):
    def __init__(self, runner, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Add Face")
        self.setMinimumWidth(420)
        self.runner = runner
        self.state = "choose"
        self._pending_name = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 25, 28, 24)
        layout.setSpacing(12)

        self.headline = label("Add Face", "heading")
        self.caption = label("Give this face a name, then look at the camera.", "muted", True)
        layout.addWidget(self.headline)
        layout.addWidget(self.caption)

        self.form = QWidget()
        fields = QVBoxLayout(self.form)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(7)
        self.name_input = QLineEdit()
        self.name_input.setAccessibleName("Face name")
        self.name_input.setPlaceholderText("Example: Front face")
        self.name_input.setMaxLength(MAX_NAME_LENGTH)
        self.name_warning = label("Face name cannot contain commas.", "warning", True)
        self.name_warning.hide()
        fields.addWidget(label("Face name", "small"))
        fields.addWidget(self.name_input)
        fields.addWidget(self.name_warning)
        layout.addWidget(self.form)

        self.art = FaceArt(190)
        layout.addWidget(self.art, alignment=Qt.AlignHCenter)

        self.hint = label("Select Start and look straight at the camera when prompted.", "muted", True)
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
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.main_button)
        layout.addLayout(actions)

        self.name_input.textChanged.connect(self._validate_name)
        self.name_input.setFocus()
        runner.progress.connect(self.on_progress)
        runner.operation_finished.connect(self.finished_operation)

    def _validate_name(self, value):
        trimmed = value.strip()
        has_comma = "," in trimmed
        self.name_warning.setVisible(has_comma)
        valid = bool(trimmed) and len(trimmed) <= MAX_NAME_LENGTH and trimmed.isprintable() and not has_comma
        self.main_button.setEnabled(valid)

    def start(self):
        if self.state in ("done", "error"):
            self.accept()
            return
        if self.state != "choose":
            return
        name = self.name_input.text().strip()
        if not name or "," in name or not name.isprintable():
            return
        self._pending_name = name
        self.state = "scanning"
        self.form.hide()
        self.caption.setText(self._pending_name)
        self.main_button.hide()
        self.hint.setText("Approve the administrator prompt to save this face model.")
        update_role(self.hint, "muted")
        self.art.set_state("active")
        self.art.animate(True)
        self.runner.start("add", self._pending_name)

    def on_progress(self, phase):
        if self.state != "scanning":
            return
        text, art_state, role = PHASE_HINTS.get(phase, ("Scanning face…", "active", "muted"))
        self.art.set_state(art_state)
        self.hint.setText(text)
        update_role(self.hint, role)

    def finished_operation(self, kind, outcome, message, _payload):
        if kind != "add":
            return
        self.art.animate(False)
        if outcome == "cancel":
            self.state = "done"
            super().reject()
            return
        self.state = "done" if outcome == "success" else "error"
        self.art.set_state("success" if outcome == "success" else "error")
        if outcome == "success":
            self.art.progress(1.0)
            self.headline.setText("Face Saved")
            self.hint.setText(f'"{self._pending_name}" is ready for Howdy authentication.')
            update_role(self.hint, "success")
        else:
            self.headline.setText("Enrollment Stopped")
            self.hint.setText(message)
            update_role(self.hint, "error")
        self.cancel_button.hide()
        self.main_button.setText("Done" if outcome == "success" else "Close")
        self.main_button.show()
        self.main_button.setFocus()

    def reject(self):
        if self.state == "cancelling":
            return
        if self.state == "scanning":
            self.state = "cancelling"
            self.cancel_button.setEnabled(False)
            self.hint.setText("Stopping scan…")
            update_role(self.hint, "muted")
            self.runner.cancel()
            return
        super().reject()


class FaceVerificationDialog(QDialog):
    def __init__(self, runner, target_entry=None, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.runner = runner
        self.target_entry = target_entry
        self.active = False

        self.setWindowTitle(self._title_text())
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 25, 28, 24)
        layout.setSpacing(12)

        self.headline = label(self._title_text(), "heading")
        layout.addWidget(self.headline)

        self.art = FaceArt(180)
        layout.addWidget(self.art, alignment=Qt.AlignHCenter)

        self.hint = label("Preparing camera…", "muted", True)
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

        runner.progress.connect(self.on_progress)
        runner.operation_finished.connect(self.finished_operation)
        runner.busy_changed.connect(self._controls)

    def _title_text(self):
        if self.target_entry:
            return f'Test {self.target_entry["label"]}'
        return "Test Face"

    def _controls(self, busy):
        self.retry_button.setEnabled(not busy)

    def start(self):
        if self.active or self.runner.busy:
            return
        self.active = True
        self.headline.setText(self._title_text())
        self.hint.setText("Preparing camera…")
        update_role(self.hint, "muted")
        self.details.hide()
        self.art.set_state("active")
        self.art.progress(0.0)
        self.art.animate(True)
        self.close_button.setText("Cancel")
        self.close_button.setEnabled(True)
        self.retry_button.hide()
        if self.target_entry:
            self.runner.start("test", str(self.target_entry["id"]))
        else:
            self.runner.start("test")

    def on_progress(self, phase):
        if not self.active or not self.close_button.isEnabled():
            return
        text, art_state, role = PHASE_HINTS.get(phase, ("Scanning face…", "active", "muted"))
        self.art.set_state(art_state)
        self.hint.setText(text)
        update_role(self.hint, role)

    def finished_operation(self, kind, outcome, message, payload):
        if kind != "test":
            return
        self.active = False
        self.art.animate(False)
        if outcome == "cancel":
            super().reject()
            return
        if outcome == "success":
            self.headline.setText("Face Matched")
            self.art.set_state("success")
            self.art.progress(1.0)
            self.hint.setText(payload.get("label", "Face recognized."))
            update_role(self.hint, "success")
            distance = payload.get("distance")
            threshold = payload.get("threshold")
            if distance is not None and threshold is not None:
                self.details.setText(f"Match distance {distance:.2f} (limit {threshold:.2f})")
                self.details.show()
            else:
                self.details.hide()
        else:
            not_matched = "did not match" in message.lower() or "no face detected" in message.lower()
            self.art.set_state("error")
            self.headline.setText("No Match" if not_matched else "Test Stopped")
            self.hint.setText(message)
            update_role(self.hint, "muted" if not_matched else "error")
            if not_matched:
                self.details.setText("Face the camera directly with enough front lighting.")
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
                update_role(self.hint, "muted")
                self.runner.cancel()
            return
        super().reject()


class Window(QMainWindow):
    def __init__(self, runner=None):
        super().__init__()
        self.runner = runner or HowdyRunner(self)
        self.revision = ""
        self.entries = []
        self.info = {}
        self.dialog = None
        self._row_buttons = []
        self._pending_delete_label = ""
        self._pending_rename_label = ""
        self._result_message = ""
        self._result_role = "muted"

        self.setWindowTitle("Face Manager")
        self.setWindowIcon(QIcon(face_icon()))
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
        titles.addWidget(label("Faces", "title"))
        titles.addWidget(label("Manage faces for unlocking your screen, signing in, and sudo.", "muted"))
        header.addLayout(titles, 1)
        self.refresh_button = button("Refresh")
        self.refresh_button.clicked.connect(self.reload)
        self.add_button = button("+  Add Face", "primary")
        self.add_button.clicked.connect(self.open_enrollment)
        header.addWidget(self.refresh_button, alignment=Qt.AlignVCenter)
        header.addWidget(self.add_button, alignment=Qt.AlignVCenter)
        page.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(17)

        summary = card()
        summary.setFixedWidth(245)
        sidebar = QVBoxLayout(summary)
        sidebar.setContentsMargins(18, 18, 18, 20)
        sidebar.setSpacing(9)
        sidebar.addWidget(label("Camera", "heading"))
        self.camera_status = label("Loading camera…", "status", True)
        self.camera_detail = label("", "small", True)
        self.camera_detail.hide()
        sidebar.addWidget(self.camera_status)
        sidebar.addWidget(self.camera_detail)
        sidebar.addStretch()
        sidebar.addWidget(FaceArt(167, decorative=True), alignment=Qt.AlignHCenter)
        sidebar.addStretch()
        sidebar.addWidget(label("Account", "small"))
        sidebar.addWidget(label(pwd.getpwuid(os.geteuid()).pw_name, "finger"))
        content.addWidget(summary)

        listing = card()
        list_layout = QVBoxLayout(listing)
        list_layout.setContentsMargins(20, 16, 20, 16)
        list_layout.setSpacing(9)
        list_header = QHBoxLayout()
        list_header.addWidget(label("Enrolled Faces", "heading"), 1)
        self.count = label("", "small")
        list_header.addWidget(self.count)
        self.verify_button = button("Test Face")
        self.verify_button.clicked.connect(lambda: self.open_verification())
        list_header.addWidget(self.verify_button)
        list_layout.addLayout(list_header)

        self.scroll = QScrollArea()
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidgetResizable(True)
        list_layout.addWidget(self.scroll, 1)

        self.message = label("", "muted", True)
        self.message.hide()
        list_layout.addWidget(self.message)
        content.addWidget(listing, 1)
        page.addLayout(content, 1)

        self.runner.models_loaded.connect(self.on_models_loaded)
        self.runner.busy_changed.connect(self.controls)
        self.runner.operation_finished.connect(self.finished_operation)
        self.render()
        QTimer.singleShot(0, self.reload)

    def reload(self):
        if not self.runner.busy:
            self.set_notice("Loading enrolled faces…", "muted")
            self.runner.start("list")

    def set_notice(self, text, role="muted"):
        self._result_message = text
        self._result_role = role
        self.message.setText(text)
        self.message.setVisible(bool(text))
        update_role(self.message, role)

    def on_models_loaded(self, entries, revision, info):
        self.entries = entries
        self.revision = revision
        self.info = info or {}
        self.render()

    def _render_camera_info(self):
        if not self.info:
            self.camera_status.setText("Loading camera…")
            update_role(self.camera_status, "status")
            self.camera_detail.hide()
            return

        name = self.info.get("camera_name") or "Howdy Camera"
        available = self.info.get("camera_available", False)
        self.camera_status.setText(name)
        update_role(self.camera_status, "status" if available else "warning")

        parts = []
        resolution = self.info.get("resolution")
        if resolution:
            parts.append(resolution)
        fps = self.info.get("fps")
        if fps:
            parts.append(f"{fps} FPS")
        if self.info.get("mjpeg"):
            parts.append("MJPEG")
        line1 = " • ".join(parts)

        certainty = self.info.get("certainty")
        state = "Disabled in PAM" if self.info.get("disabled") else "Active"
        line2 = f"Threshold: {certainty:.1f} • {state}" if certainty is not None else state

        detail_text = "\n".join(item for item in (line1, line2) if item)
        self.camera_detail.setText(detail_text)
        self.camera_detail.setVisible(bool(detail_text))

    def render(self):
        self._render_camera_info()
        total = len(self.entries)
        self.count.setText(f"{total} face" if total == 1 else (f"{total} faces" if total else ""))
        self._row_buttons.clear()

        widget = QWidget()
        rows = QVBoxLayout(widget)
        rows.setContentsMargins(0, 4, 2, 0)
        rows.setSpacing(9)

        if not self.entries:
            rows.addWidget(label("No faces enrolled", "finger"), alignment=Qt.AlignHCenter)
            rows.addWidget(label("Select Add Face to get started.", "muted", True),
                           alignment=Qt.AlignHCenter)
        else:
            for entry in self.entries:
                row = card()
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(12, 10, 11, 10)
                icon = QLabel()
                icon.setPixmap(face_icon(42))
                row_layout.addWidget(icon)

                detail = QVBoxLayout()
                detail.setSpacing(2)
                detail.addWidget(label(entry["label"], "finger", True))
                try:
                    date = datetime.fromtimestamp(entry["time"]).strftime("%Y-%m-%d %H:%M")
                except (ValueError, OSError, OverflowError):
                    date = ""
                if date:
                    detail.addWidget(label(date, "small"))
                row_layout.addLayout(detail, 1)

                test = button("Test")
                test.setAccessibleName(f'Test {entry["label"]}')
                test.clicked.connect(partial(self.open_verification, entry))
                row_layout.addWidget(test)

                rename = button("Rename")
                rename.setAccessibleName(f'Rename {entry["label"]}')
                rename.clicked.connect(partial(self.rename_face, entry))
                row_layout.addWidget(rename)

                remove = button("Remove", "danger")
                remove.setAccessibleName(f'Remove {entry["label"]}')
                remove.clicked.connect(partial(self.confirm_delete, entry))
                row_layout.addWidget(remove)

                self._row_buttons.extend((test, rename, remove))
                rows.addWidget(row)

        rows.addStretch()
        self.scroll.setWidget(widget)
        self.controls(self.runner.busy)

    def controls(self, busy):
        self.refresh_button.setEnabled(not busy)
        self.add_button.setEnabled(not busy)
        self.verify_button.setEnabled(not busy and bool(self.entries))
        for control in self._row_buttons:
            control.setEnabled(not busy)

    def rename_face(self, entry):
        if self.runner.busy:
            return
        popup = QInputDialog(self)
        popup.setWindowTitle("Rename Face")
        popup.setLabelText("Enter a face name (1–40 characters, no commas):")
        popup.setTextValue(entry["label"])
        popup.setOkButtonText("Save")
        popup.setCancelButtonText("Cancel")
        editor = popup.findChild(QLineEdit)
        editor.setMaxLength(MAX_NAME_LENGTH)
        editor.selectAll()
        if popup.exec() != QDialog.Accepted:
            return

        new_name = popup.textValue().strip()
        if not 1 <= len(new_name) <= MAX_NAME_LENGTH or not new_name.isprintable() or "," in new_name:
            self.set_notice("Enter a face name between 1 and 40 characters without commas.", "error")
            return
        if new_name == entry["label"]:
            return
        self._pending_rename_label = new_name
        self.set_notice("Saving new name…", "muted")
        self.runner.start("rename", str(entry["id"]), self.revision, new_name)

    def confirm_delete(self, entry):
        if self.runner.busy:
            return
        popup = QMessageBox(self)
        popup.setWindowTitle("Remove Face")
        popup.setTextFormat(Qt.PlainText)
        popup.setText(f'Remove "{entry["label"]}" from enrolled faces?')
        popup.setInformativeText("To use it again, you will need to enroll this face again.")
        cancel = popup.addButton("Cancel", QMessageBox.RejectRole)
        remove = popup.addButton("Remove", QMessageBox.DestructiveRole)
        popup.setDefaultButton(cancel)
        popup.setEscapeButton(cancel)
        popup.exec()
        if popup.clickedButton() is remove and not self.runner.busy:
            self._pending_delete_label = entry["label"]
            self.set_notice("Removing face…", "muted")
            self.runner.start("delete", str(entry["id"]), self.revision)

    def open_enrollment(self):
        if self.dialog or not self.add_button.isEnabled():
            return
        self.set_notice("")
        self.dialog = FaceEnrollmentDialog(self.runner, self)
        self.dialog.finished.connect(self.dialog_closed)
        self.dialog.open()

    def open_verification(self, target_entry=None):
        if not isinstance(target_entry, dict):
            target_entry = None
        if self.dialog or not self.verify_button.isEnabled():
            return
        self.dialog = FaceVerificationDialog(self.runner, target_entry, self)
        self.dialog.finished.connect(self.dialog_closed)
        self.dialog.open()
        self.dialog.start()

    def dialog_closed(self, _result):
        self.dialog = None

    def finished_operation(self, kind, outcome, message, _payload):
        if kind == "list":
            if outcome == "success":
                self.set_notice(message, "muted")
            elif outcome != "cancel":
                self.set_notice(message, "error")
            return
        if kind == "add":
            if outcome == "success":
                self.set_notice("Face saved.", "success")
                QTimer.singleShot(0, self.reload)
            return
        if kind == "test":
            if outcome == "success":
                self.set_notice(message, "success")
            return
        if kind in ("delete", "rename"):
            if outcome == "success":
                if kind == "delete":
                    target = self._pending_delete_label or "Face model"
                    self._pending_delete_label = ""
                    self.set_notice(f'"{target}" was removed.', "success")
                else:
                    target = self._pending_rename_label or "Face model"
                    self._pending_rename_label = ""
                    self.set_notice(f'Renamed to "{target}".', "success")
                QTimer.singleShot(0, self.reload)
            elif outcome == "cancel":
                self._pending_delete_label = ""
                self._pending_rename_label = ""
                self.set_notice("Operation cancelled.", "muted")
            else:
                self._pending_delete_label = ""
                self._pending_rename_label = ""
                self.set_notice(message, "error")

    def closeEvent(self, event):
        if self.runner.busy:
            event.ignore()
            if self.dialog:
                self.dialog.reject()
            else:
                self.runner.cancel()
            return
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Face Manager")
    app.setDesktopFileName("id.local.howdy-manager")
    app.setWindowIcon(QIcon(face_icon()))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
