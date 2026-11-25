#!/usr/bin/python3
"""Entry point for the unified Security Manager desktop application."""

import argparse
import ctypes
import resource
import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from PyQt5.QtGui import QIcon  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from app.main_window import SecurityManagerWindow  # noqa: E402
from ui.theme import STYLE  # noqa: E402
from ui.widgets import security_icon  # noqa: E402


def main(argv=None):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE=0
    except OSError:
        pass

    parser = argparse.ArgumentParser(description="Security Manager for Kubuntu")
    parser.add_argument(
        "--page",
        choices=("dashboard", "fingerprint", "face", "policy", "kwallet"),
        default="dashboard",
        help="Initial page to display",
    )
    args, qt_args = parser.parse_known_args(argv)

    app = QApplication([sys.argv[0], *qt_args])
    app.setStyle("Fusion")
    app.setApplicationName("Security Manager")
    app.setDesktopFileName("id.local.security-manager")
    svg_icon = APP_ROOT / "icons" / "id.local.security-manager.svg"
    icon = QIcon(str(svg_icon)) if svg_icon.is_file() else QIcon(security_icon())
    app.setWindowIcon(icon)
    app.setStyleSheet(STYLE)

    window = SecurityManagerWindow(initial_page=args.page)
    window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
