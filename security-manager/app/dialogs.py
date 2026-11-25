"""Enrollment and verification dialogs for Fingerprint and Face Recognition."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from backends.fprint_dbus import MAX_NAME_LENGTH as FP_MAX_NAME_LENGTH
from backends.fprint_dbus import VERIFY_MODE_IDENTIFY, VERIFY_MODE_SINGLE
from backends.howdy_runner import MAX_NAME_LENGTH as FACE_MAX_NAME_LENGTH
from ui.theme import button, label, update_role
from ui.widgets import FaceArt, FingerprintArt

FACE_PHASE_HINTS = {
    "prepare": ("Preparing camera…", "active", "muted"),
    "scan": ("Look straight at the camera and hold still.", "active", "muted"),
    "dark": ("Lighting looks dim. Add more light in front of you.", "warning", "warning"),
    "closer": ("Move slightly closer to the camera.", "warning", "warning"),
    "blur": ("Hold still so the camera can focus clearly.", "warning", "warning"),
    "detected": ("Face detected. Processing…", "present", "status"),
    "save": ("Saving face model…", "active", "status"),
}


class FingerprintEnrollmentDialog(QDialog):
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
        self.name_input.setMaxLength(FP_MAX_NAME_LENGTH)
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
            self.hint.setText(
                self._scan_hint if self._can_touch
                else "Scan accepted. Lift your finger completely and wait for the sensor."
            )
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
                self._scan_hint = (
                    "Sensor ready. Move a little closer to a position that already worked, "
                    "keeping part of that area on the sensor."
                )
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


class FingerprintVerificationDialog(QDialog):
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
        self.name_input.setMaxLength(FACE_MAX_NAME_LENGTH)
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
        valid = bool(trimmed) and len(trimmed) <= FACE_MAX_NAME_LENGTH and trimmed.isprintable() and not has_comma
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
        text, art_state, role = FACE_PHASE_HINTS.get(phase, ("Scanning face…", "active", "muted"))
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
        text, art_state, role = FACE_PHASE_HINTS.get(phase, ("Scanning face…", "active", "muted"))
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
