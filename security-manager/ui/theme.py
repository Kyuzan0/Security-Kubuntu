"""Unified QSS theme and widget factory helpers for Security Manager."""

from pathlib import Path
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QLabel, QPushButton

_CHECK_ICON = (Path(__file__).resolve().parents[1] / "icons" / "check.svg").as_posix()

_STYLE_TEMPLATE = """
QWidget { color: #f1eff8; font: 14px "Noto Sans"; }
QMainWindow, QDialog, QMessageBox { background: #171720; }
QLabel { background: transparent; }
QLabel[role="title"] { font-size: 28px; font-weight: 700; }
QLabel[role="heading"] { font-size: 19px; font-weight: 600; }
QLabel[role="muted"] { color: #b7b3c8; }
QLabel[role="small"] { color: #b7b3c8; font-size: 12px; }
QLabel[role="status"] { color: #c1b9fb; }
QLabel[role="warning"] { color: #f9d58b; }
QLabel[role="error"] { color: #fab3bd; }
QLabel[role="success"] { color: #a8edcf; }
QLabel[role="stage"] { color: #c1b9fb; font-size: 13px; font-weight: 600; }
QLabel[role="finger"] { font-size: 16px; font-weight: 600; }
QLabel[badge="ok"] {
    background: #1f3b32; border: 1px solid #326452; color: #a8edcf;
    border-radius: 9px; padding: 3px 9px; font-size: 12px; font-weight: 600;
}
QLabel[badge="warn"] {
    background: #3d3321; border: 1px solid #6b5835; color: #f9d58b;
    border-radius: 9px; padding: 3px 9px; font-size: 12px; font-weight: 600;
}
QLabel[badge="error"] {
    background: #3e252e; border: 1px solid #6d3a49; color: #fab3bd;
    border-radius: 9px; padding: 3px 9px; font-size: 12px; font-weight: 600;
}
QLabel[badge="muted"] {
    background: #2b2a3c; border: 1px solid #3f3d56; color: #b7b3c8;
    border-radius: 9px; padding: 3px 9px; font-size: 12px; font-weight: 600;
}
QFrame[card="true"] { background: #232332; border: 1px solid #353449; border-radius: 17px; }
QFrame[card="true"] QLabel { border: none; }
QFrame[navrail="true"] { background: #1d1c28; border-right: 1px solid #2e2d40; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QPushButton {
    background: #2c2b3d; border: 1px solid #403e56; border-radius: 11px;
    padding: 9px 15px; font-weight: 600; min-height: 20px;
}
QPushButton:hover { background: #38364c; }
QPushButton:pressed { background: #242336; }
QPushButton:focus, QLineEdit:focus { border: 1px solid #c1b9fb; }
QPushButton[variant="primary"] { background: #c1b9fb; border-color: #c1b9fb; color: #211a3a; }
QPushButton[variant="primary"]:hover { background: #d2cbff; }
QPushButton[variant="primary"]:pressed { background: #a79be7; }
QPushButton[variant="danger"] { background: #3a2937; border-color: #51394b; color: #fab3bd; }
QPushButton[variant="danger"]:hover { background: #523144; }
QPushButton:disabled { background: #242330; border-color: #353444; color: #777487; }
QPushButton[nav="true"] {
    background: transparent; border: 1px solid transparent; border-radius: 12px;
    padding: 10px 14px; text-align: left; color: #b7b3c8; font-weight: 600;
}
QPushButton[nav="true"]:hover { background: #282738; color: #f1eff8; }
QPushButton[nav="true"][active="true"] {
    background: #302d48; border: 1px solid #4d4772; color: #f1eff8;
}
QCheckBox { spacing: 10px; font-weight: 600; }
QCheckBox::indicator {
    width: 18px; height: 18px; border-radius: 6px;
    border: 1px solid #4d4966; background: #282738;
}
QCheckBox::indicator:checked {
    background: #c1b9fb; border-color: #c1b9fb; image: url("__CHECK_ICON__");
}
QCheckBox::indicator:disabled {
    background: #22212e; border-color: #353444;
}
QLineEdit {
    background: #282738; border: 1px solid #47445b;
    border-radius: 10px; padding: 10px 13px; min-height: 18px;
}
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #504d66; border-radius: 4px; min-height: 27px; }
QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical { height: 0; }
"""


def build_style() -> str:
    return _STYLE_TEMPLATE.replace("__CHECK_ICON__", _CHECK_ICON)


STYLE = build_style()


def set_prop(widget, prop, value):
    widget.setProperty(prop, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def update_role(widget, role):
    set_prop(widget, "role", role)


def update_badge(widget, state):
    set_prop(widget, "badge", state)


def label(text="", role="", wrap=False):
    result = QLabel(text)
    result.setTextFormat(Qt.PlainText)
    result.setWordWrap(wrap)
    if role:
        result.setProperty("role", role)
    return result


def badge_label(text="", state="muted"):
    result = QLabel(text)
    result.setTextFormat(Qt.PlainText)
    result.setProperty("badge", state)
    return result


def button(text, variant=""):
    result = QPushButton(text)
    result.setCursor(Qt.PointingHandCursor)
    if variant:
        result.setProperty("variant", variant)
    return result


def card():
    result = QFrame()
    result.setProperty("card", True)
    return result
