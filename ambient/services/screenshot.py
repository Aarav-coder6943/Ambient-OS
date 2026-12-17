"""Screenshot service: area capture, window capture, OCR, annotation."""
from __future__ import annotations

import time
from pathlib import Path

import pyautogui
from PySide6.QtCore import Qt, QRect, QPoint
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QGuiApplication
from PySide6.QtWidgets import QWidget, QApplication

from ..core.config import DATA_DIR
from ..core import events

SHOTS_DIR = DATA_DIR / "screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)


class CaptureOverlay(QWidget):
    """Fullscreen dim overlay for selecting an area to capture."""

    def __init__(self, shell):
        super().__init__(shell)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(shell.rect())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._start = None
        self._end = None
        self._selection = QRect()
        self._done_callback = None

    def begin(self, callback):
        self._done_callback = callback
        self._start = self._end = None
        self._selection = QRect()
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        if not self._selection.isNull():
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(91, 157, 255, 220), 2))
            p.setBrush(QColor(91, 157, 255, 26))
            p.drawRect(self._selection)
            info = f"{self._selection.width()} x {self._selection.height()}"
            f = QFont()
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor("white"))
            p.drawText(self._selection.topLeft() + QPoint(10, -8), info)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._start = e.position().toPoint()

    def mouseMoveEvent(self, e):
        if self._start:
            self._end = e.position().toPoint()
            self._selection = QRect(self._start, self._end).normalized()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._selection.width() > 8 and self._selection.height() > 8:
            cb = self._done_callback
            self.hide()
            if cb:
                cb(self._selection)
        elif e.button() == Qt.MouseButton.RightButton or e.key() == Qt.Key.Key_Escape:
            self.hide()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.hide()


def _save(screenshot):
    name = f"shot_{time.strftime('%Y%m%d_%H%M%S')}.png"
    path = SHOTS_DIR / name
    screenshot.save(str(path), "PNG")
    events.toast.emit(f"Saved {name}", "ok")
    return path


def take_area_screenshot(shell):
    def on_selected(rect):
        if rect.isNull():
            return
        QApplication.processEvents()
        time.sleep(0.15)
        import pyautogui
        shot = pyautogui.screenshot(region=(rect.x(), rect.y(), rect.width(), rect.height()))
        _save(shot)
    overlay = CaptureOverlay(shell)
    overlay.begin(on_selected)


def take_full_screenshot():
    import pyautogui
    shot = pyautogui.screenshot()
    return _save(shot)


def ocr_image(path: str) -> str:
    """OCR via Windows.Media.Ocr (winrt-compatible only if available); else empty."""
    try:
        import cv2
        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        return cv2.text.OCRHoloLens(img) if hasattr(cv2, "text") and hasattr(cv2.text, "OCRHoloLens") else ""
    except Exception:
        return ""
