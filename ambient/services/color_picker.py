"""Color picker: fullscreen magnifier, click to sample, copy HEX/RGB/HSL."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, QRect
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QFont, QGuiApplication
from PySide6.QtWidgets import QWidget, QLabel, QApplication, QVBoxLayout

from ..core.theme import theme


class ColorPickerOverlay(QWidget):
    """Fullscreen overlay: magnified zoom of the screen under the cursor."""

    def __init__(self, shell):
        super().__init__(shell)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(shell.rect())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._zoom = 12
        self._picked = None

    def begin(self, on_pick):
        self._on_pick = on_pick
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update)
        self.timer.start(30)
        self._update()

    def _update(self):
        self.update()

    def _sample(self, x, y):
        shot = QGuiApplication.primaryScreen().grabWindow(0, max(0, x - 4), max(0, y - 4), 8, 8)
        img = shot.toImage()
        center = img.pixelColor(img.width() // 2, img.height() // 2)
        return center

    def paintEvent(self, e):
        pos = self.mapFromGlobal(QGuiApplication.cursor().pos())
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 60))
        x, y = pos.x(), pos.y()

        # magnifier
        half = 54
        region = QRect(x - 6, y - 6, 12, 12)
        shot = QGuiApplication.primaryScreen().grabWindow(0, region.x(), region.y(), 12, 12)
        p.drawPixmap(QRect(x - half, y - half, half * 2, half * 2), shot)
        p.setPen(QPen(QColor("white"), 2))
        p.drawRect(QRect(x - half, y - half, half * 2, half * 2))
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.drawLine(x - half, y, x + half, y)
        p.drawLine(x, y - half, x, y + half)

        # color info card
        color = self._sample(x, y)
        self._picked = color
        r, g, b = color.red(), color.green(), color.blue()
        h, s, l = color.hueF(), color.saturationF(), color.lightnessF()
        hsl_h = int(h * 360) if h >= 0 else 0
        text = f"{color.name().upper()}   \u00B7   RGB({r}, {g}, {b})   \u00B7   HSL({hsl_h}, {s * 100:.0f}%, {l * 100:.0f}%)"
        f = QFont(theme.font_family)
        f.setPixelSize(14)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        pad = 14
        tw = p.fontMetrics().horizontalAdvance(text)
        card_w = tw + pad * 2 + 30
        card_h = 44
        cx = min(max(x + 24, 10), self.width() - card_w - 10)
        cy = min(max(y + 24, 10), self.height() - card_h - 10)
        p.setBrush(QColor(18, 18, 24, 235))
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawRoundedRect(QRect(cx, cy, card_w, card_h), 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRect(cx + pad, cy + 9, 26, 26), 6, 6)
        p.setPen(QColor("white"))
        p.drawText(QRect(cx + pad + 38, cy, tw, card_h), Qt.AlignmentFlag.AlignVCenter, text)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._picked:
            cb = self._on_pick
            color = self._picked
            QApplication.clipboard().setText(color.name(QColor.HexRgb).upper())
            self.hide()
            self.timer.stop()
            if cb:
                cb(color)
        elif e.button() == Qt.MouseButton.RightButton:
            self.hide()
            self.timer.stop()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.hide()
            self.timer.stop()


def pick_color(shell, on_pick=None):
    ov = ColorPickerOverlay(shell)
    ov.begin(on_pick)
    return ov
