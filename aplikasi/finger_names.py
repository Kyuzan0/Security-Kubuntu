"""User labels for fingerprint slots managed by fprintd."""

from hashlib import sha256
from PyQt5.QtCore import QSettings

MAX_NAME_LENGTH = 40


class FingerNames:
    def __init__(self, path):
        self._settings = QSettings(str(path), QSettings.IniFormat)

    @staticmethod
    def _key(device, finger):
        scope = sha256(device.encode("utf-8")).hexdigest()
        return f"names/{scope}/{finger}"

    def get(self, device, finger):
        return self._settings.value(self._key(device, finger), "", type=str)

    def set(self, device, finger, name):
        key = self._key(device, finger)
        name = name.strip()[:MAX_NAME_LENGTH]
        if name:
            self._settings.setValue(key, name)
        else:
            self._settings.remove(key)
        self._settings.sync()
        return self._settings.status() == QSettings.NoError
