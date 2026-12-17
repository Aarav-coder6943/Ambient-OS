"""FloatingWindow: frameless, draggable, resizable glass window with snapping + docking.

Windows are children of the shell and get reparented to the shell workspace,
so they can never escape the fullscreen surface.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QRect, QPoint, QPropertyAnimation, QEasingCurve, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QLinearGradient, QBrush
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QGraphicsDropShadowEffect, QSizeGrip,
    QSizePolicy,
)

from ..core.theme import theme
from ..core.config import config
from ..core.events import events

MARGIN = 10  # resize grab margin
HEADER_H = 44
SNAP_DIST = 12
DOCK_DIST = 28


def _animate(widget: QWidget, prop, start, end, ms=170):
    a = QPropertyAnimation(widget, prop)
    a.setDuration(ms)
    a.setStartValue(start)
    a.setEndValue(end)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    a.start()
    return a


class TitleBar(QFrame):
    close_clicked = Signal()
    min_clicked = Signal()
    max_clicked = Signal()
    pin_clicked = Signal()

    def __init__(self, window: "FloatingWindow", parent=None):
        super().__init__(parent)
        self.win = window
        self.setFixedHeight(HEADER_H)
        self.setObjectName("titlebar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 8, 0)
        lay.setSpacing(6)

        self.icon = QLabel()
        self.icon.setFixedSize(18, 18)
        lay.addWidget(self.icon)

        self.title = QLabel("Window")
        self.title.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px; font-weight: 600; background: transparent;")
        lay.addWidget(self.title)
        lay.addStretch(1)

        for text, slot, tip in (
            ("\u2013", self.min_clicked.emit, "Minimize"),
            ("\u25a1", self.max_clicked.emit, "Maximize"),
            ("\u2715", self.close_clicked.emit, "Close"),
        ):
            b = QPushButton(text)
            b.setFixedSize(26, 26)
            b.setProperty("flat", True)
            b.setProperty("round", True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            b.setStyleSheet(
                f"QPushButton {{ color: {theme.TEXT_DIM.name()}; font-size: 13px; }}"
                f"QPushButton:hover {{ background: #FFFFFF1A; color: {theme.TEXT.name()}; }}"
            )
            lay.addWidget(b)
            if text == "\u2715":
                b.setStyleSheet(
                    f"QPushButton {{ color: {theme.TEXT_DIM.name()}; font-size: 13px; }}"
                    f"QPushButton:hover {{ background: #E5484D; color: white; }}"
                )

        self.pin = QPushButton("\u2022")
        self.pin.setFixedSize(26, 26)
        self.pin.setProperty("flat", True)
        self.pin.setProperty("round", True)
        self.pin.setToolTip("Pin on top")
        self.pin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pin.setStyleSheet(f"QPushButton {{ color: {theme.TEXT_FAINT.name()}; font-size: 13px; }}")
        self.pin.clicked.connect(self.pin_clicked.emit)
        lay.insertWidget(4, self.pin)

    def update_style(self):
        self.title.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px; font-weight: 600; background: transparent;")


class SnapIndicator(QWidget):
    """Shows where a dragged window will dock."""

    def __init__(self, shell):
        super().__init__(shell)
        self._rect = QRect()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def show_rect(self, r: QRect):
        self._rect = r
        self.setGeometry(r)
        self.show()
        self.raise_()

    def hide_rect(self):
        self.hide()

    def paintEvent(self, e):
        if self._rect.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a = theme.accent
        pen = QPen(QColor(a.red(), a.green(), a.blue(), 200), 2)
        p.setPen(pen)
        p.setBrush(QColor(a.red(), a.green(), a.blue(), 22))
        p.drawRoundedRect(QRect(1, 1, self.width() - 2, self.height() - 2), 10, 10)
        p.end()


class FloatingWindow(QWidget):
    moved_signal = Signal()

    def __init__(self, shell, app_id="", title="Window", width=720, height=480, x=None, y=None,
                 closable=True, icon_pm=None, min_size=(360, 240), parent=None):
        super().__init__(shell.workspace if parent is None else parent)
        self.shell = shell
        self.app_id = app_id
        self.closable = closable
        self.min_size = min_size
        self._pinned = False
        self._maximized = False
        self._prev_geom = QRect()
        self._drag_active = False
        self._drag_offset = QPoint()
        self._resize_dir = ""
        self._snap_target = None
        self._double_click_timer = QTimer(self)
        self._double_click_timer.setSingleShot(True)
        self._double_click_timer.setInterval(220)

        self.setObjectName("floatingWindow")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMouseTracking(True)
        self.setMinimumSize(*min_size)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.titlebar = TitleBar(self, self)
        self.titlebar.title.setText(title)
        if icon_pm:
            self.titlebar.icon.setPixmap(icon_pm.scaled(18, 18, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.titlebar.close_clicked.connect(self.close)
        self.titlebar.min_clicked.connect(self.minimize_to_dock)
        self.titlebar.max_clicked.connect(self.toggle_maximize)
        self.titlebar.pin_clicked.connect(self.toggle_pin)
        outer.addWidget(self.titlebar)

        self.body = QWidget(self)
        self.body.setObjectName("body")
        outer.addWidget(self.body, 1)

        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(12, 6, 12, 12)
        self.body_layout.setSpacing(8)

        # shadow
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(60)
        self.shadow.setOffset(0, 14)
        self.shadow.setColor(QColor(0, 0, 0, 160))
        self.setGraphicsEffect(self.shadow)

        # restore geometry or default
        saved = config.get("window_geometry", app_id)
        if saved:
            try:
                self.setGeometry(QRect(*saved))
            except Exception:
                pass
        if x is not None and y is not None:
            self.move(x, y)
        self._clamp_to_screen()

        self.show()

    def _clamp_to_screen(self):
        """Keep the window inside the shell workspace."""
        ws = self.shell.workspace.rect()
        geo = self.geometry()
        w, h = geo.width(), geo.height()
        x = max(ws.left() + 4, min(geo.x(), ws.right() - w - 4))
        y = max(ws.top() + 4, min(geo.y(), ws.bottom() - h - 4))
        if w > ws.width():
            w = ws.width()
        if h > ws.height():
            h = ws.height()
        self.setGeometry(x, y, w, h)

    # ------------------------------------------------------------------ paint
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        r = theme.radius + 2
        if self._pinned:
            g = QLinearGradient(rect.topLeft(), rect.bottomRight())
            a = theme.accent
            g.setColorAt(0, QColor(a.red(), a.green(), a.blue(), 26))
            g.setColorAt(1, QColor(a.red(), a.green(), a.blue(), 6))
            p.setBrush(QBrush(g))
            p.setPen(QPen(QColor(a.red(), a.green(), a.blue(), 150), 1))
        else:
            p.setBrush(QColor(17, 17, 22, 224))
            p.setPen(QPen(QColor(255, 255, 255, 24), 1))
        p.drawRoundedRect(rect, r, r)
        p.end()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._save_geometry()

    def moveEvent(self, e):
        super().moveEvent(e)
        self.moved_signal.emit()

    def _save_geometry(self):
        if self.app_id:
            config.set("window_geometry", self.app_id, value=[
                self.x(), self.y(), self.width(), self.height()])

    # ------------------------------------------------------------------ title
    def set_title(self, text: str):
        self.titlebar.title.setText(text)

    def set_title_icon(self, pixmap):
        if pixmap:
            self.titlebar.icon.setPixmap(pixmap.scaled(18, 18, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def toggle_pin(self):
        self._pinned = not self._pinned
        self.titlebar.pin.setStyleSheet(
            f"QPushButton {{ color: {theme.accent.name()}; font-size: 13px; }}"
            if self._pinned else f"QPushButton {{ color: {theme.TEXT_FAINT.name()}; font-size: 13px; }}")
        self.update()

    def toggle_maximize(self):
        if self._maximized:
            self.setGeometry(self._prev_geom)
            self._maximized = False
        else:
            self._prev_geom = self.geometry()
            self.setGeometry(self.shell.workspace.rect().adjusted(20, 20, -20, -20))
            self._maximized = True

    def minimize_to_dock(self):
        self.hide()

    def activate(self):
        self.raise_()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()

    # ------------------------------------------------------------------ mouse
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self.titlebar.geometry().contains(e.position().toPoint()) or e.modifiers() & Qt.KeyboardModifier.AltModifier:
                self._drag_active = True
                self._drag_offset = e.position().toPoint()
                self._maximized = False
                e.accept()
                return
            if not self._maximized:
                for dir_key, geom in self._edge_geoms(e.position().toPoint()).items():
                    if geom is not None:
                        self._resize_dir = dir_key
                        self._drag_offset = e.position().toPoint()
                        e.accept()
                        return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        if self._drag_active and e.buttons() & Qt.MouseButton.LeftButton:
            self._drag(pos)
            e.accept()
            return
        if self._resize_dir and e.buttons() & Qt.MouseButton.LeftButton:
            self._do_resize(pos)
            e.accept()
            return
        if not e.buttons():
            edge = self._edge_at(pos)
            cursor = {
                "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
                "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor,
                "tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
                "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor,
            }.get(edge)
            self.setCursor(cursor or Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag_active:
            self._drag_active = False
            self._finish_drag()
            e.accept()
            return
        if self._resize_dir:
            self._resize_dir = ""
            self._save_geometry()
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self.titlebar.geometry().contains(e.position().toPoint()):
            self.toggle_maximize()
            e.accept()

    def _edge_geoms(self, pos):
        w, h = self.width(), self.height()
        x, y = pos.x(), pos.y()
        d = MARGIN
        if x <= d and y <= d:
            return {"tl": QRect(0, 0, self.width(), self.height())}
        if x >= w - d and y >= h - d:
            return {"br": QRect(0, 0, self.width(), self.height())}
        if x >= w - d and y <= d:
            return {"tr": QRect(0, 0, self.width(), self.height())}
        if x <= d and y >= h - d:
            return {"bl": QRect(0, 0, self.width(), self.height())}
        if x <= d:
            return {"l": QRect(0, 0, self.width(), self.height())}
        if x >= w - d:
            return {"r": QRect(0, 0, self.width(), self.height())}
        if y <= d:
            return {"t": QRect(0, 0, self.width(), self.height())}
        if y >= h - d:
            return {"b": QRect(0, 0, self.width(), self.height())}
        return {}

    def _edge_at(self, pos):
        edges = self._edge_geoms(pos)
        return next(iter(edges), "")

    def _drag(self, pos):
        new_x = self.x() + (pos.x() - self._drag_offset.x())
        new_y = self.y() + (pos.y() - self._drag_offset.y())
        self.move(new_x, new_y)
        self._snap_target = self._find_snap_target()
        self._show_snap_indicator()

    def _find_snap_target(self):
        ws = self.shell.workspace.rect()
        sx, sy, sw, sh = self.x(), self.y(), self.width(), self.height()
        cx, cy = sx + sw / 2, sy + sh / 2
        snap = None

        # edge snapping
        if abs(sx - ws.left()) < SNAP_DIST:
            snap = QRect(ws.left() + 8, sy, sw, sh)
        if abs(sx + sw - ws.right()) < SNAP_DIST:
            snap = QRect(ws.right() - sw - 8, sy, sw, sh)
        if abs(sy - ws.top()) < SNAP_DIST:
            snap = QRect(sx, ws.top() + 8, sw, sh)
        if abs(sy + sh - ws.bottom()) < SNAP_DIST:
            snap = QRect(sx, ws.bottom() - sh - 8, sw, sh)

        # half-screen / quarter / full dock when near edges
        if abs(sx - ws.left()) < DOCK_DIST and abs(sy - ws.top()) < DOCK_DIST:
            snap = QRect(ws.left(), ws.top(), ws.width() // 2, ws.height())
        if abs(sw - ws.width()) < DOCK_DIST and abs(sy - ws.top()) < DOCK_DIST:
            snap = QRect(ws.left(), ws.top(), ws.width(), ws.height())
        if abs(sx + sw - ws.right()) < DOCK_DIST and abs(sy - ws.top()) < DOCK_DIST:
            snap = QRect(ws.center().x(), ws.top(), ws.width() // 2, ws.height())
        if abs(cx - ws.center().x()) < 6 and abs(sy - ws.top()) < DOCK_DIST:
            snap = QRect(ws.left(), ws.top(), ws.width() // 2, ws.height())
        if abs(cy - ws.center().y()) < 6 and abs(sx - ws.left()) < DOCK_DIST:
            snap = QRect(ws.left(), ws.top(), ws.width(), ws.height() // 2)
        if abs(cy - ws.center().y()) < 6 and abs(sx + sw - ws.right()) < DOCK_DIST:
            snap = QRect(ws.left(), ws.center().y(), ws.width(), ws.height() // 2)
        if abs(sy + sh - ws.bottom()) < DOCK_DIST and abs(sx - ws.left()) < DOCK_DIST:
            snap = QRect(ws.left(), ws.center().y(), ws.width() // 2, ws.height() // 2)
        return snap

    def _show_snap_indicator(self):
        if self._snap_target:
            self.shell.snap_indicator.show_rect(self._snap_target)
        else:
            self.shell.snap_indicator.hide_rect()

    def _finish_drag(self):
        self.shell.snap_indicator.hide_rect()
        if self._snap_target and config.get("window_manager", "auto_dock", default=True):
            target = self._snap_target
            if config.get("window_manager", "animate", default=True):
                _animate(self, b"geometry", self.geometry(), target, 160)
            else:
                self.setGeometry(target)
            self._snap_target = None
            self._save_geometry()

    def _do_resize(self, pos):
        d = self._drag_offset
        geo = self.geometry()
        x, y, w, h = geo.x(), geo.y(), geo.width(), geo.height()
        dx = pos.x() - d.x()
        dy = pos.y() - d.y()
        dir_key = self._resize_dir
        if "r" in dir_key:
            w = max(self.min_size[0], w + dx)
        if "b" in dir_key:
            h = max(self.min_size[1], h + dy)
        if "l" in dir_key:
            w = max(self.min_size[0], w - dx)
            x += w - max(self.min_size[0], w)
        if "t" in dir_key:
            h = max(self.min_size[1], h - dy)
            y += h - max(self.min_size[1], h)
        self.setGeometry(x, y, w, h)
        self._drag_offset = pos
