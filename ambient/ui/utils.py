"""Shared UI utilities: rounded pixmaps, helpers, spring animations."""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPropertyAnimation, QEasingCurve, QPoint, Signal, QObject
from PySide6.QtGui import QPainter, QPixmap, QColor, QPainterPath, QImage
from PySide6.QtWidgets import QWidget, QGraphicsOpacityEffect


def rounded_pixmap(pix: QPixmap, radius: int) -> QPixmap:
    out = QPixmap(pix.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(out.rect()), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pix)
    p.end()
    return out


def shadow_pixmap(radius: int, size: tuple[int, int], color: QColor, blur=24) -> QPixmap:
    """Approximate soft shadow via blurred rounded rect (multiplied gradient)."""
    w, h = size
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    c.setAlpha(90)
    p.setBrush(c)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(blur, blur, w - 2 * blur, h - 2 * blur), radius, radius)
    p.end()
    # simple box-blur approximation
    from PySide6.QtGui import QImageReader
    import numpy as np
    try:
        arr = np.frombuffer(img.bits().asstring(img.sizeInBytes()), dtype=np.uint8).reshape(h, w, 4)
        arr = arr.astype(np.float32)
        for _ in range(3):
            blurred = (arr[:-2, :] + arr[2:, :]) / 2.0
            arr[1:-1, :] = blurred
        arr = arr.astype(np.uint8)
        out = QImage(arr.data, w, h, QImage.Format.Format_ARGB32_Premultiplied)
        return QPixmap.fromImage(out.copy())
    except Exception:
        return QPixmap.fromImage(img)


class Spring:
    """Physics-style spring easing (for smooth motion)."""

    def __init__(self, stiffness=220.0, damping=20.0):
        self.stiffness = stiffness
        self.damping = damping
        self.value = 0.0
        self.target = 0.0
        self.velocity = 0.0
        self.dt = 1.0 / 120.0

    def step(self) -> float:
        diff = self.target - self.value
        accel = self.stiffness * diff / 1000.0 - self.damping * self.velocity
        self.velocity += accel * self.dt
        self.value += self.velocity * self.dt
        if abs(self.target - self.value) < 0.0005 and abs(self.velocity) < 0.01:
            self.value = self.target
            self.velocity = 0.0
        return self.value

    def set_target(self, t: float):
        self.target = t

    @property
    def done(self) -> bool:
        return abs(self.target - self.value) < 0.0005 and abs(self.velocity) < 0.01


def animate_property(widget: QWidget, prop: bytes | str, start, end, duration=180, curve=QEasingCurve.Type.OutCubic, on_finished=None):
    if isinstance(prop, str):
        prop = prop.encode()
    anim = QPropertyAnimation(widget, prop, widget)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setDuration(int(duration))
    anim.setEasingCurve(curve)
    if on_finished:
        anim.finished.connect(on_finished)
    anim.start()
    widget._anim = anim
    return anim


def fade_in(widget: QWidget, duration=160):
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    effect.setOpacity(0.0)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.start()
    widget._fade = anim
    return anim


def fade_out(widget: QWidget, duration=120, on_finished=None):
    effect = widget.graphicsEffect() or QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(1.0)
    anim.setEndValue(0.0)
    anim.setEasingCurve(QEasingCurve.Type.InCubic)
    if on_finished:
        anim.finished.connect(on_finished)
    anim.start()
    widget._fade = anim
    return anim
