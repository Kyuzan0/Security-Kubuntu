"""Howdy face-recognition runner via pkexec + howdy-manager-helper."""

import json
from pathlib import Path
from PyQt5.QtCore import QObject, QProcess, QTimer, pyqtSignal

HELPER = "/usr/local/libexec/howdy-manager-helper"
MAX_NAME_LENGTH = 40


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
        if not Path("/usr/bin/pkexec").exists():
            self.operation_finished.emit(operation, "error", "pkexec is not available.", {})
            return False
        if not Path(HELPER).exists():
            self.operation_finished.emit(
                operation,
                "error",
                "howdy-manager-helper is not installed. Run sudo ./scripts/deploy.sh --system.",
                {},
            )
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
        stderr = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace").strip()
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
            msg = result.get("message", "Operation failed.")
            if "busy" in msg.lower() or "in use" in msg.lower():
                msg = "Camera is busy in another application. Close it and try again."
            self.operation_finished.emit(operation, "error", msg, result)
        else:
            if "howdy" in stderr.lower() and "no module" in stderr.lower():
                msg = "Howdy Python modules (/usr/lib/howdy) are missing."
            else:
                msg = "Howdy failed to run. Check authorization and camera availability."
            self.operation_finished.emit(operation, "error", msg, result)
        self.busy_changed.emit(False)
