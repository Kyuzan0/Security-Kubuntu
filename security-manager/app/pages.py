"""Feature pages for Security Manager."""

from datetime import datetime
from functools import partial
import os
import pwd

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QScrollArea, QVBoxLayout, QWidget,
)

from app.dialogs import (
    FaceEnrollmentDialog,
    FaceVerificationDialog,
    FingerprintEnrollmentDialog,
    FingerprintVerificationDialog,
)
from backends.fprint_dbus import FINGER_SLOTS, Inventory, MAX_NAME_LENGTH as FP_MAX_NAME
from backends.howdy_runner import MAX_NAME_LENGTH as FACE_MAX_NAME
from backends.kwallet_runner import KWalletRunner
from ui.theme import badge_label, button, card, label, update_badge, update_role
from ui.widgets import FaceArt, FingerprintArt, face_icon, fingerprint_icon, security_icon


class DashboardPage(QWidget):
    def __init__(self, navigate_cb, parent=None):
        super().__init__(parent)
        self._navigate = navigate_cb

        page = QVBoxLayout(self)
        page.setContentsMargins(28, 24, 28, 24)
        page.setSpacing(16)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Security Overview", "title"))
        titles.addWidget(label("Unified biometric hardware, authentication policies, and wallet status.", "muted"))
        header.addLayout(titles, 1)
        self.refresh_button = button("Refresh All")
        header.addWidget(self.refresh_button, alignment=Qt.AlignVCenter)
        page.addLayout(header)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)

        # Fingerprint card
        fp_card = card()
        fp_box = QVBoxLayout(fp_card)
        fp_box.setContentsMargins(18, 16, 18, 16)
        fp_box.setSpacing(8)
        fp_top = QHBoxLayout()
        fp_top.addWidget(label("Touch ID", "heading"), 1)
        self.fp_badge = badge_label("Checking…", "muted")
        fp_top.addWidget(self.fp_badge)
        fp_box.addLayout(fp_top)
        self.fp_detail = label("Loading fingerprint sensor…", "muted", True)
        fp_box.addWidget(self.fp_detail, 1)
        fp_btn = button("Manage Fingerprints")
        fp_btn.clicked.connect(lambda: self._navigate("fingerprint"))
        fp_box.addWidget(fp_btn)
        cards_row.addWidget(fp_card, 1)

        # Face card
        face_card = card()
        face_box = QVBoxLayout(face_card)
        face_box.setContentsMargins(18, 16, 18, 16)
        face_box.setSpacing(8)
        face_top = QHBoxLayout()
        face_top.addWidget(label("Face ID", "heading"), 1)
        self.face_badge = badge_label("Checking…", "muted")
        face_top.addWidget(self.face_badge)
        face_box.addLayout(face_top)
        self.face_detail = label("Loading Howdy camera…", "muted", True)
        face_box.addWidget(self.face_detail, 1)
        face_btn = button("Manage Faces")
        face_btn.clicked.connect(lambda: self._navigate("face"))
        face_box.addWidget(face_btn)
        cards_row.addWidget(face_card, 1)

        # KWallet card
        kw_card = card()
        kw_box = QVBoxLayout(kw_card)
        kw_box.setContentsMargins(18, 16, 18, 16)
        kw_box.setSpacing(8)
        kw_top = QHBoxLayout()
        kw_top.addWidget(label("KWallet TPM", "heading"), 1)
        self.kw_badge = badge_label("Checking…", "muted")
        kw_top.addWidget(self.kw_badge)
        kw_box.addLayout(kw_top)
        self.kw_detail = label("Checking kdewallet…", "muted", True)
        kw_box.addWidget(self.kw_detail, 1)
        kw_btn = button("Open KWallet Unlock")
        kw_btn.clicked.connect(lambda: self._navigate("kwallet"))
        kw_box.addWidget(kw_btn)
        cards_row.addWidget(kw_card, 1)

        page.addLayout(cards_row)

        # Policy summary card
        pol_card = card()
        pol_box = QVBoxLayout(pol_card)
        pol_box.setContentsMargins(20, 16, 20, 16)
        pol_box.setSpacing(10)
        pol_top = QHBoxLayout()
        pol_top.addWidget(label("Active Authentication Policies", "heading"), 1)
        pol_btn = button("Configure Policies", "primary")
        pol_btn.clicked.connect(lambda: self._navigate("policy"))
        pol_top.addWidget(pol_btn)
        pol_box.addLayout(pol_top)

        self.policy_summary = label("Loading PAM policies…", "muted", True)
        pol_box.addWidget(self.policy_summary)
        page.addWidget(pol_card)

        acct_card = card()
        acct_box = QHBoxLayout(acct_card)
        acct_box.setContentsMargins(20, 14, 20, 14)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(security_icon(36))
        acct_box.addWidget(icon_lbl)
        acct_box.addWidget(
            label(f"Desktop account: {pwd.getpwuid(os.geteuid()).pw_name}  •  Emergency TTY2 recovery: /usr/local/sbin/security-manager-recover", "muted", True),
            1,
        )
        page.addWidget(acct_card)
        page.addStretch()

    def update_fingerprint(self, inventory: Inventory):
        if inventory.path:
            n = len(inventory.fingers)
            self.fp_badge.setText("Ready" if n else "No Prints")
            update_badge(self.fp_badge, "ok" if n else "warn")
            self.fp_detail.setText(f"{inventory.name}\n{n} enrolled finger(s)")
        else:
            self.fp_badge.setText("Unavailable")
            update_badge(self.fp_badge, "error")
            self.fp_detail.setText("No fingerprint device or fprintd service unavailable.")

    def update_face(self, entries: list, info: dict):
        if not info:
            self.face_badge.setText("Unknown")
            update_badge(self.face_badge, "muted")
            self.face_detail.setText("Waiting for Howdy status…")
            return
        avail = info.get("camera_available", False)
        disabled = info.get("disabled", False)
        n = len(entries)
        if not avail:
            self.face_badge.setText("No Camera")
            update_badge(self.face_badge, "error")
        elif disabled:
            self.face_badge.setText("Disabled")
            update_badge(self.face_badge, "warn")
        else:
            self.face_badge.setText("Ready" if n else "No Faces")
            update_badge(self.face_badge, "ok" if n else "warn")
        cam_name = info.get("camera_name") or "Howdy Camera"
        self.face_detail.setText(f"{cam_name}\n{n} enrolled face(s)")

    def update_face_error(self, message: str, cancelled: bool = False):
        self.face_badge.setText("Cancelled" if cancelled else "Unavailable")
        update_badge(self.face_badge, "muted" if cancelled else "error")
        self.face_detail.setText(message)

    def update_kwallet(self, wallet_ok: bool, wallet_msg: str, fp_ready: bool):
        if not wallet_ok:
            self.kw_badge.setText("Unsupported")
            update_badge(self.kw_badge, "warn")
            self.kw_detail.setText(wallet_msg)
        elif not fp_ready:
            self.kw_badge.setText("Needs Finger")
            update_badge(self.kw_badge, "warn")
            self.kw_detail.setText("Enroll a fingerprint first to unlock kdewallet.")
        else:
            self.kw_badge.setText("Available")
            update_badge(self.kw_badge, "ok")
            self.kw_detail.setText(wallet_msg)

    def update_policies(self, state: dict):
        services = state.get("services", {})
        labels = {
            "sddm": "Login (SDDM)",
            "kde": "Lockscreen (KDE)",
            "sudo": "sudo",
            "polkit-1": "Polkit",
        }
        lines = []
        for svc, title in labels.items():
            pol = services.get(svc, {})
            methods = ["Password"]
            if pol.get("fingerprint"):
                methods.append("Touch ID")
            if pol.get("face"):
                methods.append("Face ID")
            lines.append(f"• {title}: {' + '.join(methods)}")
        howdy = state.get("howdy", {})
        if howdy.get("disabled") or howdy.get("disabled_login"):
            lines.append("• Warning: /etc/howdy/config.ini currently has disabled/disabled-login set to true.")
        self.policy_summary.setText("\n".join(lines))


class FingerprintPage(QWidget):
    def __init__(self, service, names, sensor_mutex, parent=None):
        super().__init__(parent)
        self.service = service
        self.names = names
        self.sensor_mutex = sensor_mutex
        self.inventory = Inventory()
        self.dialog = None
        self._pending_delete = None
        self._row_buttons = []
        self._display_names = {}
        self._ordered_fingers = []
        self._result_message = ""
        self._result_role = "status"

        page = QVBoxLayout(self)
        page.setContentsMargins(28, 24, 28, 24)
        page.setSpacing(16)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Fingerprints", "title"))
        titles.addWidget(label("Manage fingerprints for unlocking your screen, login, and sudo.", "muted"))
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
        self.service.busy_changed.connect(lambda _b: self.controls())
        self.service.notice.connect(self.notice)
        self.service.operation_finished.connect(self.finished_operation)
        self.render(self.inventory)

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
                rows.addWidget(label("Select Add Finger to get started.", "muted", True), alignment=Qt.AlignHCenter)
            else:
                rows.addWidget(label("Fingerprint sensor unavailable", "muted", True), alignment=Qt.AlignHCenter)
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
        self.controls()

    def controls(self):
        busy = self.service.busy or self.sensor_mutex.is_locked()
        self.refresh_button.setEnabled(not busy)
        can_add = bool(self.inventory.path and self.inventory.available_fingers)
        self.add_button.setEnabled(not busy and can_add)
        self.add_button.setToolTip(
            "Maximum number of fingerprints reached. Remove one to add another."
            if self.inventory.path and not self.inventory.available_fingers
            else ("" if self.inventory.path else "Fingerprint sensor unavailable.")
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
        editor.setMaxLength(FP_MAX_NAME)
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
        popup.exec()
        if popup.clickedButton() is remove:
            self._pending_delete = (device, finger, target)
            self._result_message = f"Removing {target}…"
            self._result_role = "status"
            self.notice("")
            self.service.delete_finger(finger)

    def open_enrollment(self):
        if self.dialog is not None or self.service.busy or self.sensor_mutex.is_locked() or not self.inventory.available_fingers:
            return
        self.sensor_mutex.lock("fingerprint-enroll")
        dialog = FingerprintEnrollmentDialog(self.service, self.names, self)
        self.dialog = dialog
        dialog.finished.connect(self._clear_dialog)
        dialog.show()

    def open_verification(self, finger=""):
        if self.dialog is not None or self.service.busy or self.sensor_mutex.is_locked() or not self.inventory.fingers:
            return
        self.sensor_mutex.lock("fingerprint-verify")
        mode = "single" if finger else "identify"
        dialog = FingerprintVerificationDialog(
            self.service,
            self._display_names,
            ordered_fingers=self._ordered_fingers,
            initial_mode=mode,
            initial_finger=finger,
            parent=self,
        )
        self.dialog = dialog
        dialog.finished.connect(self._clear_dialog)
        dialog.show()
        QTimer.singleShot(0, dialog.start)

    def _clear_dialog(self):
        self.dialog = None
        self.sensor_mutex.unlock()
        self.controls()

    def finished_operation(self, kind, outcome, message):
        if kind != "delete":
            return
        device, finger, target = self._pending_delete or ("", "", "")
        self._pending_delete = None
        if outcome == "success" and device and finger:
            self.names.clear(device, finger)
            self._result_message = f"Removed {target}."
            self._result_role = "success"
        elif outcome == "cancel":
            self._result_message = message or "Removal cancelled."
            self._result_role = "status"
        else:
            self._result_message = message or f"Could not remove {target}."
            self._result_role = "error"
        self.notice("")


class FacePage(QWidget):
    def __init__(self, runner, parent=None):
        super().__init__(parent)
        self.runner = runner
        self.revision = ""
        self.entries = []
        self.info = {}
        self.dialog = None
        self._row_buttons = []
        self._pending_delete_label = ""
        self._pending_rename_label = ""
        self._result_message = ""
        self._result_role = "muted"

        page = QVBoxLayout(self)
        page.setContentsMargins(28, 24, 28, 24)
        page.setSpacing(16)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Face Recognition", "title"))
        titles.addWidget(label("Manage Howdy face models for unlocking your screen and signing in.", "muted"))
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
            self.camera_status.setText("Camera unavailable")
            update_role(self.camera_status, "warning")
            self.camera_detail.hide()
            return

        name = self.info.get("camera_name") or "Howdy Camera"
        available = self.info.get("camera_available", False)
        self.camera_status.setText(name if available else f"{name} (Unavailable)")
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
        state = "Disabled in config" if self.info.get("disabled") else "Active"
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
            rows.addWidget(label("Select Add Face when a camera is connected.", "muted", True), alignment=Qt.AlignHCenter)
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
        cam_ok = bool(self.info.get("camera_available", False))
        self.refresh_button.setEnabled(not busy)
        self.add_button.setEnabled(not busy and cam_ok)
        self.add_button.setToolTip("" if cam_ok else "Camera is unavailable.")
        self.verify_button.setEnabled(not busy and cam_ok and bool(self.entries))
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
        editor.setMaxLength(FACE_MAX_NAME)
        editor.selectAll()
        if popup.exec() != QDialog.Accepted:
            return

        new_name = popup.textValue().strip()
        if not 1 <= len(new_name) <= FACE_MAX_NAME or not new_name.isprintable() or "," in new_name:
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
        popup.exec()
        if popup.clickedButton() is remove:
            self._pending_delete_label = entry["label"]
            self.set_notice(f'Removing "{entry["label"]}"…', "status")
            self.runner.start("delete", str(entry["id"]), self.revision)

    def open_enrollment(self):
        if self.dialog is not None or self.runner.busy or not self.info.get("camera_available", False):
            return
        dialog = FaceEnrollmentDialog(self.runner, self)
        self.dialog = dialog
        dialog.finished.connect(self._clear_dialog)
        dialog.show()

    def open_verification(self, entry=None):
        if self.dialog is not None or self.runner.busy or not self.entries:
            return
        dialog = FaceVerificationDialog(self.runner, entry, self)
        self.dialog = dialog
        dialog.finished.connect(self._clear_dialog)
        dialog.show()
        QTimer.singleShot(0, dialog.start)

    def _clear_dialog(self):
        self.dialog = None
        if not self.runner.busy:
            self.reload()

    def finished_operation(self, kind, outcome, message, _payload):
        if kind == "list":
            if outcome == "success":
                self.set_notice(message, "status")
            elif outcome == "cancel":
                self.set_notice("Authorization cancelled.", "muted")
            else:
                self.set_notice(message, "error")
        elif kind == "rename":
            if outcome == "success":
                self.set_notice(f'Renamed to "{self._pending_rename_label}".', "success")
                self.runner.start("list")
            elif outcome != "cancel":
                self.set_notice(message, "error")
            self._pending_rename_label = ""
        elif kind == "delete":
            if outcome == "success":
                self.set_notice(f'Removed "{self._pending_delete_label}".', "success")
                self.runner.start("list")
            elif outcome != "cancel":
                self.set_notice(message, "error")
            self._pending_delete_label = ""


class PolicyPage(QWidget):
    SERVICE_META = (
        ("sddm", "Login (SDDM)", "Controls SDDM login screen authentication and Touch ID / Face ID pills."),
        ("kde", "Lockscreen (KDE)", "Controls KDE Plasma lockscreen PAM stack and lockscreen biometric pills."),
        ("sudo", "sudo (Terminal)", "Controls biometric authentication for sudo / sudo-i."),
        ("polkit-1", "Polkit Prompts", "Controls system administrator prompts (password fallback always kept)."),
    )

    def __init__(self, policy_client, parent=None):
        super().__init__(parent)
        self.client = policy_client
        self._controls = {}
        self._modules = {"fprintd": True, "howdy": True, "route": True}
        self._pending_sudo_sync = None

        page = QVBoxLayout(self)
        page.setContentsMargins(28, 24, 28, 24)
        page.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Authentication Policies", "title"))
        titles.addWidget(label("Configure biometric methods per service safely with automatic PAM backup.", "muted"))
        header.addLayout(titles, 1)
        self.refresh_button = button("Reload")
        self.refresh_button.clicked.connect(self.reload)
        self.recover_button = button("Reset to Password-Only", "danger")
        self.recover_button.clicked.connect(self.confirm_recover)
        header.addWidget(self.refresh_button, alignment=Qt.AlignVCenter)
        header.addWidget(self.recover_button, alignment=Qt.AlignVCenter)
        page.addLayout(header)

        self.howdy_banner = card()
        hb_layout = QHBoxLayout(self.howdy_banner)
        hb_layout.setContentsMargins(16, 12, 16, 12)
        self.howdy_banner_label = label("", "warning", True)
        hb_layout.addWidget(self.howdy_banner_label, 1)
        self.enable_howdy_btn = button("Enable Howdy Config")
        self.enable_howdy_btn.clicked.connect(self.client.enable_howdy)
        hb_layout.addWidget(self.enable_howdy_btn)
        self.howdy_banner.hide()
        page.addWidget(self.howdy_banner)

        scroll = QScrollArea()
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidgetResizable(True)
        body = QWidget()
        rows = QVBoxLayout(body)
        rows.setContentsMargins(0, 2, 2, 0)
        rows.setSpacing(12)

        for svc, title, desc in self.SERVICE_META:
            c = card()
            c_box = QVBoxLayout(c)
            c_box.setContentsMargins(18, 14, 18, 14)
            c_box.setSpacing(8)
            top = QHBoxLayout()
            top.addWidget(label(title, "heading"), 1)
            apply_btn = button("Apply", "primary")
            apply_btn.clicked.connect(partial(self.apply_service, svc))
            top.addWidget(apply_btn)
            c_box.addLayout(top)
            c_box.addWidget(label(desc, "small", True))

            toggles = QHBoxLayout()
            toggles.setSpacing(18)
            pw_cb = QCheckBox("Password (Required)")
            pw_cb.setChecked(True)
            pw_cb.setEnabled(False)
            fp_cb = QCheckBox("Touch ID (Fingerprint)")
            face_cb = QCheckBox("Face ID (Howdy)")
            toggles.addWidget(pw_cb)
            toggles.addWidget(fp_cb)
            toggles.addWidget(face_cb)
            toggles.addStretch()
            c_box.addLayout(toggles)

            rows.addWidget(c)
            self._controls[svc] = (fp_cb, face_cb, apply_btn)

        rows.addStretch()
        scroll.setWidget(body)
        page.addWidget(scroll, 1)

        self.message = label("", "muted", True)
        self.message.hide()
        page.addWidget(self.message)

        self.client.busy_changed.connect(self._set_busy)
        self.client.operation_finished.connect(self._on_finished)
        self.reload()

    def reload(self):
        state = self.client.read_state()
        self._modules = state.get("modules", self._modules)
        services = state.get("services", {})
        howdy = state.get("howdy", {})

        for svc, (fp_cb, face_cb, _btn) in self._controls.items():
            pol = services.get(svc, {})
            fp_cb.setChecked(bool(pol.get("fingerprint", False)))
            face_cb.setChecked(bool(pol.get("face", False)))
            fp_cb.setEnabled(bool(self._modules.get("fprintd", False)))
            face_cb.setEnabled(bool(self._modules.get("howdy", False)))

        if howdy.get("disabled") or howdy.get("disabled_login"):
            self.howdy_banner_label.setText(
                "Howdy config (/etc/howdy/config.ini) has disabled or disabled-login enabled, "
                "which overrides PAM Face ID."
            )
            self.howdy_banner.show()
        else:
            self.howdy_banner.hide()
        self._set_busy(self.client.busy)

    def _set_busy(self, busy):
        self.refresh_button.setEnabled(not busy)
        self.recover_button.setEnabled(not busy)
        self.enable_howdy_btn.setEnabled(not busy)
        for _svc, (fp_cb, face_cb, apply_btn) in self._controls.items():
            apply_btn.setEnabled(not busy)
            fp_cb.setEnabled(not busy and bool(self._modules.get("fprintd", False)))
            face_cb.setEnabled(not busy and bool(self._modules.get("howdy", False)))

    def apply_service(self, svc):
        fp_cb, face_cb, _ = self._controls[svc]
        fp = fp_cb.isChecked()
        face = face_cb.isChecked()
        self.set_notice(f"Updating {svc} PAM policy…", "status")
        self.client.set_policy(svc, fp, face)

    def confirm_recover(self):
        popup = QMessageBox(self)
        popup.setWindowTitle("Reset to Password-Only")
        popup.setTextFormat(Qt.PlainText)
        popup.setText("Reset all managed PAM services (SDDM, Lockscreen, sudo, Polkit) to password-only?")
        popup.setInformativeText("You can re-enable Touch ID and Face ID at any time.")
        cancel = popup.addButton("Cancel", QMessageBox.RejectRole)
        confirm = popup.addButton("Reset", QMessageBox.DestructiveRole)
        popup.setDefaultButton(cancel)
        popup.exec()
        if popup.clickedButton() is confirm:
            self._pending_sudo_sync = None
            self.set_notice("Restoring baseline password-only PAM policies…", "status")
            self.client.recover_baseline()

    def set_notice(self, text, role="muted"):
        self.message.setText(text)
        self.message.setVisible(bool(text))
        update_role(self.message, role)

    def _on_finished(self, ok, message, _payload):
        self._pending_sudo_sync = None
        self.set_notice(message, "success" if ok else "error")
        self.reload()


class KWalletPage(QWidget):
    def __init__(self, runner, sensor_mutex, parent=None):
        super().__init__(parent)
        self.runner = runner
        self.sensor_mutex = sensor_mutex
        self._fp_ready = False
        self._wallet_ok = False

        page = QVBoxLayout(self)
        page.setContentsMargins(28, 24, 28, 24)
        page.setSpacing(16)

        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("KWallet TPM Unlock", "title"))
        titles.addWidget(label("Seal your kdewallet key in TPM2 and unlock it with your fingerprint.", "muted"))
        page.addLayout(titles)

        c = card()
        box = QVBoxLayout(c)
        box.setContentsMargins(22, 20, 22, 20)
        box.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(label("kdewallet Integration", "heading"), 1)
        self.badge = badge_label("Checking…", "muted")
        top.addWidget(self.badge)
        box.addLayout(top)

        self.status_label = label("Checking kdewallet and fingerprint sensor…", "muted", True)
        box.addWidget(self.status_label)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.enable_button = button("Enable / Re-seal Key")
        self.enable_button.clicked.connect(self.configure)
        self.unlock_button = button("Unlock with Fingerprint", "primary")
        self.unlock_button.clicked.connect(self.unlock)
        actions.addWidget(self.enable_button)
        actions.addWidget(self.unlock_button)
        actions.addStretch()
        box.addLayout(actions)

        self.result_label = label("", "muted", True)
        self.result_label.hide()
        box.addWidget(self.result_label)
        page.addWidget(c)
        page.addStretch()

        self.runner.busy_changed.connect(self._on_busy)
        self.runner.finished_operation.connect(self._on_finished)

    def refresh_state(self, fp_ready: bool):
        self._fp_ready = fp_ready
        self._wallet_ok, msg = KWalletRunner.wallet_status()
        if not self._wallet_ok:
            self.badge.setText("Unsupported")
            update_badge(self.badge, "warn")
            self.status_label.setText(msg)
        elif not fp_ready:
            self.badge.setText("Needs Fingerprint")
            update_badge(self.badge, "warn")
            self.status_label.setText("Enroll at least one fingerprint before using KWallet fingerprint unlock.")
        else:
            self.badge.setText("Ready")
            update_badge(self.badge, "ok")
            self.status_label.setText(msg)
        self._update_buttons()

    def _update_buttons(self):
        busy = self.runner.busy or self.sensor_mutex.is_locked()
        can_use = self._wallet_ok and self._fp_ready and not busy
        self.enable_button.setEnabled(can_use)
        self.unlock_button.setEnabled(can_use)

    def _on_busy(self, busy):
        if not busy and self.sensor_mutex.owner == "kwallet":
            self.sensor_mutex.unlock()
        self._update_buttons()

    def configure(self):
        if self.runner.busy or self.sensor_mutex.is_locked():
            return
        self.sensor_mutex.lock("kwallet")
        self._update_buttons()
        password, accepted = QInputDialog.getText(
            self,
            "Enable Fingerprint Unlock",
            "kdewallet password",
            QLineEdit.Password,
        )
        if not accepted or not password:
            self.sensor_mutex.unlock()
            self._update_buttons()
            return
        try:
            key = KWalletRunner.derive_key(password)
        except Exception as exc:
            self.sensor_mutex.unlock()
            self._update_buttons()
            self.result_label.setText(str(exc))
            update_role(self.result_label, "error")
            self.result_label.show()
            return
        finally:
            del password
        self.result_label.setText("Approve administrator authorization to seal the key…")
        update_role(self.result_label, "status")
        self.result_label.show()
        if not self.runner.start_configure(key):
            self.sensor_mutex.unlock()
            self._update_buttons()

    def unlock(self):
        if self.runner.busy or self.sensor_mutex.is_locked():
            return
        self.sensor_mutex.lock("kwallet")
        self._update_buttons()
        self.result_label.setText("Place an enrolled finger on the sensor…")
        update_role(self.result_label, "status")
        self.result_label.show()
        if not self.runner.start_unlock():
            self.sensor_mutex.unlock()
            self._update_buttons()

    def _on_finished(self, _op, ok, message):
        if self.sensor_mutex.owner == "kwallet":
            self.sensor_mutex.unlock()
        self._update_buttons()
        self.result_label.setText(message)
        update_role(self.result_label, "success" if ok else "error")
        self.result_label.show()
