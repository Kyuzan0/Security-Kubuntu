"""Unprivileged policy reader + pkexec client for security-policy-helper."""

import json
from pathlib import Path
import sys
from PyQt5.QtCore import QObject, QProcess, pyqtSignal

ROOT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = Path(__file__).resolve().parents[1]
LOCAL_HELPER_DIR = APP_DIR / "policy-helper"
HELPER_DIR = ROOT_DIR / "security-manager" / "policy-helper"
if (LOCAL_HELPER_DIR / "pam_generator.py").is_file():
    if str(LOCAL_HELPER_DIR) not in sys.path:
        sys.path.insert(0, str(LOCAL_HELPER_DIR))
elif str(HELPER_DIR) not in sys.path:
    sys.path.insert(0, str(HELPER_DIR))

import pam_generator as pg  # noqa: E402

HELPER = "/usr/local/libexec/security-policy-helper"


class PolicyClient(QObject):
    busy_changed = pyqtSignal(bool)
    operation_finished = pyqtSignal(bool, str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._busy = False
        self._buffer = b""
        self._process = QProcess(self)
        self._process.readyReadStandardOutput.connect(self._read_stdout)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

    @property
    def busy(self) -> bool:
        return self._busy

    @staticmethod
    def read_state() -> dict:
        return pg.read_current_policies()

    def set_policy(self, service: str, fingerprint: bool, face: bool) -> bool:
        return self._run("set-policy", service, "1" if fingerprint else "0", "1" if face else "0")

    def set_howdy_flag(self, flag: str, value: bool) -> bool:
        return self._run("set-howdy-flag", flag, "1" if value else "0")

    def enable_howdy(self) -> bool:
        return self._run("enable-howdy")

    def recover_baseline(self) -> bool:
        return self._run("recover-baseline")

    def _run(self, *args) -> bool:
        if self._busy:
            return False
        if not Path(HELPER).exists():
            self.operation_finished.emit(
                False,
                "security-policy-helper is not installed. Run sudo ./scripts/deploy.sh --app.",
                {},
            )
            return False
        self._busy = True
        self._buffer = b""
        self.busy_changed.emit(True)
        self._process.start("/usr/bin/pkexec", ["--disable-internal-agent", HELPER, *args])
        return True

    def _read_stdout(self):
        self._buffer += bytes(self._process.readAllStandardOutput())

    def _on_error(self, error):
        if error == QProcess.FailedToStart:
            self._on_finished(127, QProcess.NormalExit)

    def _on_finished(self, code, _status):
        self._read_stdout()
        self._busy = False
        payload = {}
        for line in self._buffer.splitlines():
            try:
                payload = json.loads(line)
            except (ValueError, UnicodeError):
                continue
        if code == 0 and payload.get("event") == "done":
            self.operation_finished.emit(True, "Policy updated safely.", payload)
        elif code == 126:
            self.operation_finished.emit(False, "Administrator authorization cancelled.", payload)
        else:
            msg = payload.get("message") or "Failed to update system policy."
            self.operation_finished.emit(False, msg, payload)
        self.busy_changed.emit(False)
