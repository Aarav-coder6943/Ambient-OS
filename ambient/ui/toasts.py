"""Toast notifications."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

from ..core.theme import theme

KIND_COLORS = {"ok": theme.OK, "warn": theme.WARN, "error": theme.DANGER, "info": theme.ACCENT}


class Toast(QWidget):
    def __init__(self, parent, message: str, kind: str = "info"):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedWidth(340)
        self._message = message
        self._kind = kind
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 14, 20, 14)
        self.label = QLabel(message)
        self.label.setWordWrap(True)
        self.label.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 13px; background: transparent;")
        lay.addWidget(self.label)
        self.adjustSize()
        self.setFixedHeight(self.height() + 30)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = KIND_COLORS.get(self._kind, theme.ACCENT)
        p.setBrush(QColor(18, 18, 24, 232))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRect(0, 14, 4, self.height() - 28), 2, 2)
        p.end()


class ToastHost(QWidget):
    """Stacks toasts at the top-right and auto-fades them."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 70, 24, 0)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        self._lay = lay
        self.setGeometry(parent.rect())
        self.setStyleSheet("background: transparent;")

    def show_toast(self, message: str, kind: str = "info"):
        toast = Toast(self, message, kind)
        self._lay.addWidget(toast)
        toast.setGraphicsEffect(None)
        fade = QPropertyAnimation(toast, b"windowOpacity", toast)
        fade.setDuration(220)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        fade.start()

        def dismiss():
            out = QPropertyAnimation(toast, b"windowOpacity", toast)
            out.setDuration(220)
            out.setStartValue(1.0)
            out.setEndValue(0.0)
            out.setEasingCurve(QEasingCurve.Type.InCubic)
            out.finished.connect(toast.deleteLater)
            out.start()

        QTimer.singleShot(3200, dismiss)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.setGeometry(self.parentWidget().rect() if self.parentWidget() else self.rect())
