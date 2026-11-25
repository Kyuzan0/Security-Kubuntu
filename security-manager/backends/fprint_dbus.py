"""Unprivileged D-Bus fingerprint backend + XDG label migration."""

import os
from pathlib import Path
import shutil
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = Path(__file__).resolve().parents[1]
LOCAL_FP_DIR = APP_DIR / "backends"
FP_APP_DIR = ROOT_DIR / "fingerprint" / "aplikasi"
if (LOCAL_FP_DIR / "fprint_backend.py").is_file():
    if str(LOCAL_FP_DIR) not in sys.path:
        sys.path.insert(0, str(LOCAL_FP_DIR))
elif str(FP_APP_DIR) not in sys.path:
    sys.path.insert(0, str(FP_APP_DIR))

from finger_names import FingerNames, MAX_NAME_LENGTH  # noqa: E402
from fprint_backend import (  # noqa: E402
    FINGER_SLOTS,
    VERIFY_MODE_IDENTIFY,
    VERIFY_MODE_SINGLE,
    FingerprintService,
    Inventory,
)

LEGACY_LABELS_PATH = ROOT_DIR / "fingerprint" / "konfigurasi" / "nama-jari.ini"


def get_finger_labels_path() -> Path:
    xdg_config = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    target = xdg_config / "security-manager" / "finger-labels.ini"
    if not target.exists() and LEGACY_LABELS_PATH.is_file():
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(LEGACY_LABELS_PATH, target)
        except OSError:
            return LEGACY_LABELS_PATH
    return target


def create_finger_names() -> FingerNames:
    return FingerNames(get_finger_labels_path())


__all__ = [
    "FINGER_SLOTS",
    "FingerprintService",
    "Inventory",
    "MAX_NAME_LENGTH",
    "VERIFY_MODE_IDENTIFY",
    "VERIFY_MODE_SINGLE",
    "create_finger_names",
]
