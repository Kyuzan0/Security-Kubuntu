"""Asynchronous access to the system fingerprint service."""

from dataclasses import dataclass

from gi.repository import Gio, GLib
from PyQt5.QtCore import QObject, QTimer, pyqtSignal

SERVICE = "net.reactivated.Fprint"
MANAGER = SERVICE + ".Manager"
MANAGER_PATH = "/net/reactivated/Fprint/Manager"
DEVICE = SERVICE + ".Device"
PROPERTIES = "org.freedesktop.DBus.Properties"
INTROSPECTABLE = "org.freedesktop.DBus.Introspectable"

# These names are stable fprintd storage keys. The GUI only shows user labels.
FINGER_SLOTS = (
    "right-index-finger",
    "right-thumb",
    "right-middle-finger",
    "right-ring-finger",
    "right-little-finger",
    "left-index-finger",
    "left-thumb",
    "left-middle-finger",
    "left-ring-finger",
    "left-little-finger",
)

ENROLL_ERRORS = {
    "enroll-disconnected": "Sensor disconnected during enrollment.",
    "enroll-duplicate": "This fingerprint is already enrolled. Please use a different finger.",
    "enroll-data-full": "Fingerprint storage is full.",
    "enroll-unknown-error": "Scanning stopped or timed out. Please try again.",
}
ENROLL_STALL_TIMEOUT_MS = 60_000

VERIFY_RETRIES = {
    "verify-retry-scan": "Lift your finger, then place it on the sensor again.",
    "verify-remove-and-retry": "Lift your finger completely, then place it back on the sensor.",
    "verify-finger-not-centered": "Center your finger on the sensor.",
    "verify-swipe-too-short": "Cover more of the sensor with your finger.",
    "verify-too-fast": "Hold your finger on the sensor a little longer.",
}
VERIFY_CANCELLED = "Fingerprint test cancelled."
ENROLL_CANCELLED = "Enrollment cancelled."
VERIFY_TIMEOUT_MS = 30_000
VERIFY_LIFT_PAUSE_MS = 650
VERIFY_READY_FALLBACK_MS = 35

VERIFY_MODE_IDENTIFY = "identify"
VERIFY_MODE_ANY = "any"
VERIFY_MODE_SINGLE = "single"


@dataclass(frozen=True)
class Inventory:
    path: str = ""
    name: str = ""
    stages: int = 1
    fingers: tuple = ()
    supports_identify_match: bool = False

    @property
    def available_fingers(self):
        return tuple(finger for finger in FINGER_SLOTS if finger not in self.fingers)


def remote_name(error):
    return (Gio.DBusError.get_remote_error(error) or "").rsplit(".", 1)[-1]


def error_text(error):
    messages = {
        "NoSuchDevice": "No fingerprint sensor found.",
        "NoSuchDeviceAvailable": "No fingerprint sensor found.",
        "ServiceUnknown": "The fprintd service is not available.",
        "AccessDenied": "Access to the fingerprint service was denied.",
        "PermissionDenied": "Permission to manage fingerprints was denied.",
        "NotAuthorized": "Authorization to manage fingerprints was denied.",
        "AlreadyInUse": "The sensor is currently in use. Close any other scan and try again.",
        "NoEnrolledPrints": "That fingerprint is no longer enrolled.",
        "NameHasNoOwner": "Connection to the fingerprint service was lost.",
        "NoReply": "The fingerprint service did not respond. Please try again.",
    }
    name = remote_name(error)
    if name in messages:
        return messages[name]
    if error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT):
        return "The fingerprint service timed out."
    message = error.message.split(": ", 1)
    return message[-1] if message else "An error occurred in the fingerprint service."


class FingerprintService(QObject):
    inventory_changed = pyqtSignal(object)
    busy_changed = pyqtSignal(bool)
    notice = pyqtSignal(str)
    enroll_ready = pyqtSignal(str)
    enroll_status = pyqtSignal(str)
    verify_instruction = pyqtSignal(str)
    verify_matched = pyqtSignal(str)
    verify_target_changed = pyqtSignal(str, int, int)
    verify_slot_result = pyqtSignal(str, str)
    verify_finger_present = pyqtSignal(bool)
    verify_retry = pyqtSignal(str, str)
    verify_lift_waiting = pyqtSignal(str, str)
    finger_needed = pyqtSignal(bool)
    operation_finished = pyqtSignal(str, str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.inventory = Inventory()
        self.bus = None
        self.operation = ""
        self.phase = ""
        self._cancel_requested = False
        self._subscriptions = []
        self._early_status = []
        self._enroll_timer = QTimer(self)
        self._enroll_timer.setSingleShot(True)
        self._enroll_timer.timeout.connect(self._enroll_timed_out)
        self._verify_mode = VERIFY_MODE_IDENTIFY
        self._verify_target = ""
        self._verify_ordered = None
        self._verify_queue = []
        self._verify_pos = 0
        self._verify_slot = ""
        self._verify_selected = ""
        self._verify_matched_finger = ""
        self._verify_can_touch = False
        self._verify_finger_present = False
        self._verify_ready_prompt = ""
        self._verify_timer = QTimer(self)
        self._verify_timer.setSingleShot(True)
        self._verify_timer.timeout.connect(self._verify_timed_out)
        self._verify_ready_timer = QTimer(self)
        self._verify_ready_timer.setSingleShot(True)
        self._verify_ready_timer.timeout.connect(self._verify_ready_fallback)
        self._verify_lift_timer = QTimer(self)
        self._verify_lift_timer.setSingleShot(True)
        self._verify_lift_timer.timeout.connect(self._start_verification)
        self._pump = QTimer(self)
        self._pump.setInterval(250)
        self._pump.timeout.connect(self._dispatch)
        self._pump.start()

    @property
    def busy(self):
        return bool(self.operation)

    def _dispatch(self):
        # Gio dispatches in its GLib context. Bound each pump to keep Qt responsive.
        context = GLib.MainContext.default()
        for _ in range(24):
            if not context.pending():
                break
            context.iteration(False)

    def _set_operation(self, operation):
        self.operation = operation
        self._pump.setInterval(25 if self.busy else 250)
        self.busy_changed.emit(self.busy)

    def _call(self, path, interface, name, callback, *args):
        parameters = GLib.Variant("(" + "s" * len(args) + ")", args) if args else None

        def completed(connection, result, *_data):
            try:
                reply = connection.call_finish(result).unpack()
            except GLib.Error as error:
                callback(None, error)
            else:
                callback(reply, None)

        self.bus.call(
            SERVICE, path, interface, name, parameters, None,
            Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 45000,
            None, completed,
        )

    def refresh(self):
        if self.busy:
            return
        self._set_operation("refresh")
        if self.bus is None or self.bus.is_closed():
            Gio.bus_get(Gio.BusType.SYSTEM, None, self._connected)
        else:
            self._lookup_device()

    def _connected(self, _source, result, *_data):
        try:
            self.bus = Gio.bus_get_finish(result)
        except GLib.Error as error:
            self._loaded(Inventory(), error_text(error))
            return
        self._lookup_device()

    def _lookup_device(self):
        self._call(MANAGER_PATH, MANAGER, "GetDefaultDevice", self._device_found)

    def _device_found(self, result, error):
        if error:
            self._loaded(Inventory(), error_text(error))
            return
        path = result[0]
        self._call(path, PROPERTIES, "GetAll",
                   lambda reply, issue: self._device_info(path, reply, issue), DEVICE)

    def _device_info(self, path, result, error):
        if error:
            self._loaded(Inventory(), error_text(error))
            return
        values = result[0]
        name = values.get("name", "Fingerprint Sensor")
        stages = max(1, int(values.get("num-enroll-stages", 1)))

        def listed(fingers, issue):
            if issue:
                self._loaded(Inventory(), error_text(issue))
                return

            def introspected(xml_reply, xml_issue):
                supports_match = (
                    not xml_issue and bool(xml_reply) and "VerifyFingerMatched" in xml_reply[0]
                )
                self._loaded(Inventory(path, name, stages, fingers, supports_match))

            self._call(path, INTROSPECTABLE, "Introspect", introspected)

        self._read_fingers(path, listed)

    def _read_fingers(self, path, callback):
        def listed(reply, issue):
            if issue and remote_name(issue) != "NoEnrolledPrints":
                callback(None, issue)
                return
            callback(tuple(reply[0]) if reply else (), None)

        self._call(path, DEVICE, "ListEnrolledFingers", listed, "")

    def _loaded(self, inventory, message=""):
        self.inventory = inventory
        self.inventory_changed.emit(inventory)
        self._set_operation("")
        self.notice.emit(message)

    def delete(self, finger):
        if not self.busy and finger in self.inventory.fingers:
            self._claim("delete", finger)

    def enroll(self):
        if not self.busy and self.inventory.path and self.inventory.available_fingers:
            self._claim("enroll")

    def verify(self, mode=VERIFY_MODE_IDENTIFY, target_finger="", ordered_fingers=None):
        if mode not in (VERIFY_MODE_IDENTIFY, VERIFY_MODE_ANY, VERIFY_MODE_SINGLE):
            mode = VERIFY_MODE_IDENTIFY
        if not self.busy and self.inventory.path and self.inventory.fingers:
            self._verify_mode = mode
            self._verify_target = target_finger or ""
            self._verify_ordered = tuple(ordered_fingers) if ordered_fingers else None
            self._verify_queue = []
            self._verify_pos = 0
            self._verify_slot = ""
            self._verify_selected = ""
            self._verify_matched_finger = ""
            self._verify_can_touch = False
            self._verify_finger_present = False
            self._verify_ready_prompt = ""
            self._claim("verify")

    def _claim(self, operation, finger=None):
        self._set_operation(operation)
        self.phase = "claim"
        self._cancel_requested = False
        self._early_status = []
        cancelled = VERIFY_CANCELLED if operation == "verify" else ENROLL_CANCELLED

        def claimed(_reply, error):
            if error:
                if self._cancel_requested:
                    self._finish("cancel", cancelled)
                else:
                    self._finish("error", error_text(error))
            elif self._cancel_requested:
                self._release("cancel", cancelled)
            elif operation == "delete":
                self.phase = "delete"

                def deleted(_result, issue):
                    if issue:
                        self._release("error", error_text(issue))
                    else:
                        self._release("success", "Fingerprint removed.")

                self._call(self.inventory.path, DEVICE, "DeleteEnrolledFinger", deleted, finger)
            elif operation == "verify":
                self._prepare_verification()
            else:
                self._reserve_enrollment_slot()

        self._call(self.inventory.path, DEVICE, "Claim", claimed, "")

    def _reserve_enrollment_slot(self):
        self.phase = "choose-slot"

        def listed(fingers, error):
            if self._cancel_requested:
                self._release("cancel", ENROLL_CANCELLED)
            elif error:
                self._release("error", error_text(error))
            else:
                free_slot = next((slot for slot in FINGER_SLOTS if slot not in fingers), None)
                if free_slot is None:
                    self._release("error", "Fingerprint list is full. Remove one to add another.")
                else:
                    self._start_enrollment(free_slot)

        # Read the current list while holding the claim, so a stale UI cannot
        # pick a slot that another session has enrolled since the last refresh.
        self._read_fingers(self.inventory.path, listed)

    def _start_enrollment(self, finger):
        path = self.inventory.path
        self.phase = "start"
        for interface, signal, handler in (
            (DEVICE, "EnrollStatus", self._status),
            (PROPERTIES, "PropertiesChanged", self._properties),
        ):
            self._subscriptions.append(self.bus.signal_subscribe(
                SERVICE, interface, signal, path, None, Gio.DBusSignalFlags.NONE, handler,
            ))

        def started(_result, error):
            if error:
                self._release(
                    "cancel" if self._cancel_requested else "error",
                    ENROLL_CANCELLED if self._cancel_requested else error_text(error),
                )
                return
            self.phase = "scan"
            self._enroll_timer.start(ENROLL_STALL_TIMEOUT_MS)
            self.enroll_ready.emit(finger)
            for status, done in self._early_status:
                self._handle_status(status, done)
            self._early_status = []
            if self._cancel_requested and self.phase == "scan":
                self._stop_enrollment("cancel", ENROLL_CANCELLED)

        self._call(path, DEVICE, "EnrollStart", started, finger)

    def _status(self, _bus, _sender, _path, _interface, _signal, parameters, *_data):
        status, done = parameters.unpack()
        if self.phase == "start":
            self._early_status.append((status, done))
        elif self.phase in ("scan", "stop"):
            self._handle_status(status, done)

    def _properties(self, _bus, _sender, _path, _interface, _signal, parameters, *_data):
        interface, changed, _invalidated = parameters.unpack()
        if interface != DEVICE:
            return
        if self.operation == "enroll" and self.phase in ("start", "scan") and "finger-needed" in changed:
            self.finger_needed.emit(bool(changed["finger-needed"]))
        elif self.operation == "verify" and self.phase in ("start", "scan", "lift"):
            if "finger-needed" in changed:
                needed = bool(changed["finger-needed"])
                self._verify_can_touch = needed
                if self.phase == "scan":
                    self._verify_ready_timer.stop()
                    self.finger_needed.emit(needed)
                    if needed and not self._verify_finger_present:
                        self.verify_instruction.emit(self._verify_ready_prompt)
            if "finger-present" in changed:
                present = bool(changed["finger-present"])
                self._verify_finger_present = present
                self.verify_finger_present.emit(present)
                if present and self.phase == "scan":
                    self._verify_ready_timer.stop()

    def _handle_status(self, status, done):
        if self.phase == "stop":
            # A completion can cross a cancellation while EnrollStop is in flight.
            if done and status == "enroll-completed":
                self._terminal = ("success", "Fingerprint saved.")
                self.enroll_status.emit(status)
            return
        if self.phase != "scan":
            return
        if not done:
            self._enroll_timer.start(ENROLL_STALL_TIMEOUT_MS)
        self.enroll_status.emit(status)
        if status == "enroll-disconnected":
            self._finish("error", ENROLL_ERRORS[status])
        elif done:
            if status == "enroll-completed":
                self._stop_enrollment("success", "Fingerprint saved.")
            else:
                self._stop_enrollment("error", ENROLL_ERRORS.get(status, "Enrollment failed. Please try again."))

    def cancel_enroll(self):
        if self.operation != "enroll":
            return
        self._cancel_requested = True
        if self.phase == "scan":
            self._stop_enrollment("cancel", ENROLL_CANCELLED)

    def _enroll_timed_out(self):
        self._stop_enrollment(
            "error", "No new scan received for one minute. Open Add Finger again to retry.",
        )

    def _stop_enrollment(self, outcome, message):
        self._enroll_timer.stop()
        self.phase = "stop"
        self._terminal = (outcome, message)

        def stopped(_reply, error):
            final_outcome, final_message = self._terminal
            if error and final_outcome == "cancel" and remote_name(error) != "NoActionInProgress":
                final_outcome, final_message = "error", error_text(error)
            self._release(final_outcome, final_message)

        self._call(self.inventory.path, DEVICE, "EnrollStop", stopped)

    def _prepare_verification(self):
        path = self.inventory.path
        self.phase = "list"

        def listed(fingers, error):
            if self._cancel_requested:
                self._release("cancel", VERIFY_CANCELLED)
            elif error:
                self._release("error", error_text(error))
            elif set(fingers) != set(self.inventory.fingers):
                self._release("error", "Fingerprint list changed. Please try again after refreshing.")
            else:
                if self._verify_mode == VERIFY_MODE_SINGLE:
                    if self._verify_target not in fingers:
                        self._release("error", "The selected fingerprint is no longer enrolled.")
                        return
                    queue = [self._verify_target]
                elif self._verify_mode == VERIFY_MODE_ANY or self.inventory.supports_identify_match:
                    queue = ["any"]
                elif self._verify_ordered:
                    ordered = [f for f in self._verify_ordered if f in fingers]
                    remaining = [f for f in fingers if f not in self._verify_ordered]
                    queue = ordered + remaining
                else:
                    queue = list(fingers)

                self._verify_queue = queue
                self._verify_pos = 0
                for signal_name, handler in (
                    ("VerifyStatus", self._verify_status),
                    ("VerifyFingerSelected", self._verify_finger_selected),
                    ("VerifyFingerMatched", self._verify_finger_matched),
                ):
                    self._subscriptions.append(self.bus.signal_subscribe(
                        SERVICE, DEVICE, signal_name, path, None,
                        Gio.DBusSignalFlags.NONE, handler,
                    ))
                self._subscriptions.append(self.bus.signal_subscribe(
                    SERVICE, PROPERTIES, "PropertiesChanged", path, None,
                    Gio.DBusSignalFlags.NONE, self._properties,
                ))
                self._start_verification()

        self._read_fingers(path, listed)

    def _verify_finger_selected(self, _bus, _sender, _path, _interface, _signal, parameters, *_data):
        finger, = parameters.unpack()
        if finger and finger != "any":
            self._verify_selected = finger

    def _verify_finger_matched(self, _bus, _sender, _path, _interface, _signal, parameters, *_data):
        finger, = parameters.unpack()
        if finger and finger != "any":
            self._verify_matched_finger = finger

    def _verify_ready_fallback(self):
        if self.operation == "verify" and self.phase == "scan" and not self._verify_can_touch:
            self._verify_can_touch = True
            self.finger_needed.emit(True)
            if not self._verify_finger_present:
                self.verify_instruction.emit(self._verify_ready_prompt)

    def _start_verification(self):
        if self._cancel_requested:
            self._release("cancel", VERIFY_CANCELLED)
            return
        if self._verify_pos >= len(self._verify_queue):
            self._release("no-match", "Fingerprint did not match any enrolled print.")
            return

        finger = self._verify_queue[self._verify_pos]
        self._verify_pos += 1
        previous_slot = self._verify_slot
        self._verify_slot = finger
        self._verify_selected = ""
        self._verify_matched_finger = ""
        self._verify_can_touch = False
        self._verify_finger_present = False
        self._early_status.clear()
        self.phase = "start"

        if finger == "any" or self._verify_mode == VERIFY_MODE_SINGLE:
            prompt = "Place your finger on the sensor."
        elif previous_slot:
            prompt = "Lift, then place the same finger on the sensor again."
        else:
            prompt = "Place your finger on the sensor."
        self._verify_ready_prompt = prompt
        self.verify_target_changed.emit(finger, self._verify_pos, len(self._verify_queue))

        def started(_reply, error):
            if error:
                if self._cancel_requested:
                    self._release("cancel", VERIFY_CANCELLED)
                else:
                    self._release("error", error_text(error))
                return
            self.phase = "scan"
            if self._cancel_requested:
                self._stop_verification("cancel", VERIFY_CANCELLED)
                return
            self._verify_timer.start(VERIFY_TIMEOUT_MS)
            if self._verify_can_touch or self._early_status:
                self._verify_can_touch = True
                self.finger_needed.emit(True)
                self.verify_instruction.emit(self._verify_ready_prompt)
            else:
                self._verify_ready_timer.start(VERIFY_READY_FALLBACK_MS)
            for status, done in self._early_status:
                self._handle_verify_status(status, done)
            self._early_status.clear()

        # Verify "any" runs one-touch identification across all prints; individual
        # slots associate a match with a specific display name.
        self._call(self.inventory.path, DEVICE, "VerifyStart", started, finger)

    def _verify_status(self, _bus, _sender, _path, _interface, _signal, parameters, *_data):
        status, done = parameters.unpack()
        if self.phase == "start":
            self._early_status.append((status, done))
        elif self.phase == "scan":
            self._handle_verify_status(status, done)

    def _handle_verify_status(self, status, done):
        if self.phase != "scan":
            return
        if status == "verify-disconnected":
            self._verify_ready_timer.stop()
            self._finish("error", "Sensor disconnected during fingerprint test.")
        elif done:
            self._verify_ready_timer.stop()
            if status == "verify-match":
                self.verify_slot_result.emit(self._verify_slot, "match")
                self._stop_verification("success", "")
            elif status == "verify-no-match":
                self.verify_slot_result.emit(self._verify_slot, "no-match")
                self._stop_verification("next", "")
            else:
                self.verify_slot_result.emit(self._verify_slot, "error")
                self._stop_verification("error", "Scan failed. Please try again.")
        elif status in VERIFY_RETRIES:
            self._verify_ready_timer.stop()
            self._verify_can_touch = True
            self._verify_timer.start(VERIFY_TIMEOUT_MS)
            message = VERIFY_RETRIES[status]
            self.verify_retry.emit(status, message)
            self.verify_instruction.emit(message)

    def cancel_verify(self):
        if self.operation != "verify":
            return
        self._cancel_requested = True
        if self.phase == "lift":
            self._verify_lift_timer.stop()
            self._release("cancel", VERIFY_CANCELLED)
        elif self.phase == "scan":
            self._stop_verification("cancel", VERIFY_CANCELLED)

    def _verify_timed_out(self):
        self._stop_verification("error", "Scan timed out. Please try again.")

    def _stop_verification(self, outcome, message):
        self._verify_timer.stop()
        self._verify_ready_timer.stop()
        self.phase = "stop"

        def stopped(_reply, error):
            if error and remote_name(error) != "NoActionInProgress":
                self._release("error", error_text(error))
            elif self._cancel_requested:
                self._release("cancel", VERIFY_CANCELLED)
            elif outcome == "next":
                if self._verify_pos >= len(self._verify_queue):
                    self._release("no-match", "Fingerprint did not match any enrolled print.")
                else:
                    self.phase = "lift"
                    self.finger_needed.emit(False)
                    next_slot = self._verify_queue[self._verify_pos]
                    self.verify_lift_waiting.emit(self._verify_slot, next_slot)
                    self._verify_lift_timer.start(VERIFY_LIFT_PAUSE_MS)
            else:
                self._release(outcome, message)

        self._call(self.inventory.path, DEVICE, "VerifyStop", stopped)

    def _release(self, outcome, message):
        self.phase = "release"

        def released(_reply, error):
            if error and outcome == "success":
                message_with_warning = f"{message} Sensor reported an issue while closing the session.".strip()
                self._finish(outcome, message_with_warning)
            else:
                self._finish(outcome, message)

        self._call(self.inventory.path, DEVICE, "Release", released)

    def _finish(self, outcome, message):
        operation = self.operation
        if operation == "enroll":
            self._enroll_timer.stop()
        if operation == "verify":
            self._verify_timer.stop()
            self._verify_ready_timer.stop()
            self._verify_lift_timer.stop()
            if outcome == "success":
                matched = (
                    (self._verify_matched_finger or self._verify_selected or "any")
                    if self._verify_slot == "any"
                    else self._verify_slot
                )
                self.verify_matched.emit(matched)
        for subscription in self._subscriptions:
            self.bus.signal_unsubscribe(subscription)
        self._subscriptions.clear()
        self.phase = ""
        self._set_operation("")
        self.operation_finished.emit(operation, outcome, message)
        self.refresh()
