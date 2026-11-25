"""Shared vector art and animated biometric widgets."""

import math
from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, pyqtProperty
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import QWidget


def ridges(painter, color, width):
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    for index in range(7):
        left = 8 + index * 5.7
        top = 8 + index * 6.7
        right = 100 - left
        bottom = 96 - index * 4.7

        path = QPainterPath()
        path.moveTo(left + 1.3, bottom - 2 - (index % 3) * 3)
        path.cubicTo(left + 5, bottom - 7, left - 2, top + 28, left + 7, top + 14)
        path.cubicTo(left + 14, top + 2, 43, top - 1.5, 54, top)
        path.cubicTo(right - 8, top + 1, right + 3, top + 17, right - 1, bottom - 6)
        painter.drawPath(path)

    core = QPainterPath()
    core.moveTo(48, 63)
    core.cubicTo(49, 56, 56, 55, 57, 62)
    core.cubicTo(58, 72, 55, 82, 53, 88)
    painter.drawPath(core)


def draw_face_glyph(painter, color, stroke=4.4):
    pen = QPen(QColor(color), stroke)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    for path_pts in (
        ((14, 33), (14, 14), (33, 14)),
        ((67, 14), (86, 14), (86, 33)),
        ((14, 67), (14, 86), (33, 86)),
        ((67, 86), (86, 86), (86, 67)),
    ):
        bracket = QPainterPath()
        p0, pc, p1 = path_pts
        mid1 = ((p0[0] + pc[0]) / 2, (p0[1] + pc[1]) / 2)
        mid2 = ((pc[0] + p1[0]) / 2, (pc[1] + p1[1]) / 2)
        bracket.moveTo(*p0)
        bracket.lineTo(*mid1)
        bracket.quadTo(*pc, *mid2)
        bracket.lineTo(*p1)
        painter.drawPath(bracket)

    painter.drawLine(36, 36, 36, 45)
    painter.drawLine(64, 36, 64, 45)

    nose = QPainterPath()
    nose.moveTo(50, 36)
    nose.lineTo(50, 52)
    nose.quadTo(50, 56, 45, 56)
    painter.drawPath(nose)

    smile = QPainterPath()
    smile.moveTo(36, 66)
    smile.quadTo(50, 76, 64, 66)
    painter.drawPath(smile)


def fingerprint_icon(size=48):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(size * 0.1, size * 0.1)
    painter.scale(size * 0.008, size * 0.008)
    ridges(painter, "#c1b9fb", 2.9)
    painter.end()
    return pixmap


def face_icon(size=48):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(size * 0.08, size * 0.08)
    painter.scale(size * 0.0084, size * 0.0084)
    draw_face_glyph(painter, "#c1b9fb", 6.2)
    painter.end()
    return pixmap


def security_icon(size=48):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 100.0, size / 100.0)
    pen = QPen(QColor("#c1b9fb"), 6.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(QColor("#232332"))
    shield = QPainterPath()
    shield.moveTo(50, 10)
    shield.lineTo(84, 23)
    shield.lineTo(84, 49)
    shield.cubicTo(84, 72, 68, 84, 50, 91)
    shield.cubicTo(32, 84, 16, 72, 16, 49)
    shield.lineTo(16, 23)
    shield.closeSubpath()
    painter.drawPath(shield)
    painter.drawLine(36, 51, 46, 61)
    painter.drawLine(46, 61, 66, 39)
    painter.end()
    return pixmap


class BiometricArtBase(QWidget):
    PALETTE = {
        "idle": ("#a38df9", "#c1b9fb", "#e1d9ff"),
        "active": ("#a38df9", "#c1b9fb", "#e1d9ff"),
        "present": ("#7bdff2", "#8be9fd", "#d6f8ff"),
        "warning": ("#f9d58b", "#f9d58b", "#fff1cc"),
        "success": ("#7bd6ae", "#a8edcf", "#dcfcef"),
        "error": ("#e58c9b", "#fab3bd", "#ffd9df"),
    }

    def __init__(self, size=220, decorative=False, parent=None):
        super().__init__(parent)
        self.setFixedSize(QSize(size, size))
        self._level = 0.0
        self._decorative = decorative
        self._active = False
        self._state = "idle"
        self._tick = 0
        self._angle = 90
        self._pulse = QTimer(self)
        self._pulse.setInterval(33)
        self._pulse.timeout.connect(self._advance)
        self._animation = QPropertyAnimation(self, b"level", self)
        self._animation.setDuration(460)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)

    @pyqtProperty(float)
    def level(self):
        return self._level

    @level.setter
    def level(self, value):
        self._level = value
        self.update()

    def set_state(self, state):
        if state in self.PALETTE:
            self._state = state
            self.update()

    def progress(self, value):
        self._animation.stop()
        self._animation.setStartValue(self._level)
        self._animation.setEndValue(value)
        self._animation.start()

    def animate(self, active):
        self._active = active
        if active:
            self._pulse.start()
        else:
            self._pulse.stop()
        self.update()

    def _advance(self):
        self._tick = (self._tick + 1) % 90
        self._angle = (self._angle - 5) % 360
        self.update()

    def _paint_halo_and_ring(self, painter):
        side = float(self.width())
        painter.scale(side / 220, side / 220)
        halo_hex, accent_hex, bright_hex = self.PALETTE.get(self._state, self.PALETTE["idle"])
        rect = QRectF(17, 17, 186, 186)
        pulse = (1 + math.cos(2 * math.pi * self._tick / 90)) / 2 if self._active else 0

        halo = QColor(halo_hex)
        halo.setAlphaF(0.035 + pulse * 0.125)
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(rect.adjusted(-8 * pulse, -8 * pulse, 8 * pulse, 8 * pulse))

        painter.setBrush(QColor("#282638"))
        painter.setPen(QPen(QColor("#494263"), 1.15))
        painter.drawEllipse(rect)
        return rect, accent_hex, bright_hex


class FingerprintArt(BiometricArtBase):
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect, accent_hex, bright_hex = self._paint_halo_and_ring(painter)

        if not self._decorative:
            arc = QPen(QColor(accent_hex), 3.8)
            arc.setCapStyle(Qt.RoundCap)
            painter.setPen(arc)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(rect, 90 * 16, -round(self._level * 360 * 16))

        painter.translate(57, 55)
        painter.scale(1.06, 1.06)
        ridges(painter, "#a393e4" if self._decorative else "#5d557a", 2.4)
        if self._decorative:
            return
        painter.setClipRect(QRectF(0, 100 * (1 - self._level), 100, 100 * self._level))
        ridges(painter, bright_hex, 2.75)


class FaceArt(BiometricArtBase):
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect, accent_hex, bright_hex = self._paint_halo_and_ring(painter)

        if not self._decorative:
            arc = QPen(QColor(accent_hex), 3.8)
            arc.setCapStyle(Qt.RoundCap)
            painter.setPen(arc)
            painter.setBrush(Qt.NoBrush)
            if self._level > 0:
                painter.drawArc(rect, 90 * 16, -round(self._level * 360 * 16))
            elif self._active:
                painter.drawArc(rect, self._angle * 16, -105 * 16)

        painter.translate(58, 58)
        painter.scale(1.04, 1.04)
        glyph_color = "#a393e4" if self._decorative else bright_hex
        if not self._decorative and self._state == "idle":
            glyph_color = "#5d557a"
        draw_face_glyph(painter, glyph_color, 4.4)
