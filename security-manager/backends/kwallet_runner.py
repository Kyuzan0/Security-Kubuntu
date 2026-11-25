"""KWallet TPM2 + fingerprint unlock runner."""

import hashlib
from pathlib import Path
from PyQt5.QtCore import QObject, QProcess, pyqtSignal

HELPER = "/usr/local/libexec/kwallet-fingerprint"

ERRORS = {
    2: "Run this tool from a standard desktop user session.",
    3: "Select Enable to set up KWallet fingerprint unlock.",
    4: "Fingerprint did not match or timed out. Please try again.",
    5: "TPM failed to seal or unseal the key (e.g. after firmware/Secure Boot update). Select Enable again or use your KWallet password.",
    6: "The stored key did not unlock kdewallet. Check your wallet password and select Enable again.",
    7: "Operation did not complete. You can still unlock KWallet with your password.",
    9: "Another KWallet fingerprint request is already in progress.",
    126: "Authorization request was cancelled.",
    127: "Authorization failed or kwallet-fingerprint helper is not installed.",
}


class KWalletRunner(QObject):
    busy_changed = pyqtSignal(bool)
    finished_operation = pyqtSignal(str, bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._operation = ""
        self._process = QProcess(self)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

    @property
    def busy(self) -> bool:
        return bool(self._operation)

    @staticmethod
    def wallet_status() -> tuple[bool, str]:
        wallet_dir = Path.home() / ".local/share/kwalletd"
        kwl = wallet_dir / "kdewallet.kwl"
        salt = wallet_dir / "kdewallet.salt"
        if not kwl.is_file() or not salt.is_file():
            return False, "Default Blowfish kdewallet (kdewallet.kwl / kdewallet.salt) not found."
        try:
            with kwl.open("rb") as f:
                header = f.read(16)
            with salt.open("rb") as f:
                salt_bytes = f.read(57)
            if not header.startswith(b"KWALLET") or len(salt_bytes) != 56:
                return False, "Unsupported wallet format (GPG wallets are not supported)."
        except OSError:
            return False, "Could not read kdewallet files."
        return True, "Blowfish kdewallet ready."

    @staticmethod
    def derive_key(password: str) -> bytes:
        salt_path = Path.home() / ".local/share/kwalletd/kdewallet.salt"
        salt = salt_path.read_bytes()[:56]
        if len(salt) != 56:
            raise ValueError("Invalid kdewallet.salt length")
        return hashlib.pbkdf2_hmac("sha512", password.encode(), salt, 50000, 56)

    def start_unlock(self) -> bool:
        return self._start("unlock")

    def start_configure(self, key: bytes) -> bool:
        return self._start("configure", key)

    def _start(self, operation: str, data: bytes = b"") -> bool:
        if self._operation:
            return False
        if not Path(HELPER).exists():
            self.finished_operation.emit(operation, False, ERRORS[127])
            return False
        self._operation = operation
        self.busy_changed.emit(True)
        self._process.start("/usr/bin/pkexec", ["--disable-internal-agent", HELPER, operation])
        if data:
            self._process.write(data)
        self._process.closeWriteChannel()
        return True

    def _on_error(self, error):
        if error == QProcess.FailedToStart:
            self._on_finished(127, QProcess.NormalExit)

    def _on_finished(self, code, exit_status):
        if exit_status != QProcess.NormalExit:
            code = 7
        op, self._operation = self._operation, ""
        if code == 0:
            msg = (
                "Fingerprint unlock is enabled. Your KWallet password remains valid."
                if op == "configure"
                else "kdewallet is now open."
            )
            self.finished_operation.emit(op, True, msg)
        else:
            self.finished_operation.emit(op, False, ERRORS.get(code, ERRORS[7]))
        self.busy_changed.emit(False)
