"""Collapsible glass sidebar with app navigation."""
from __future__ import annotations

from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame, QScrollArea, QGraphicsOpacityEffect,
)

from ..core import events, theme as theme_mod
from ..core.theme import theme
from ..core.config import config

WIDTH_OPEN = 232
WIDTH_COLLAPSED = 64

NAV = [
    ("home", "\u2302", "Home", "dashboard"),
    ("files", "\U0001F5C1", "Files", "files"),
    ("calendar", "\U0001F4C5", "Calendar", "calendar"),
    ("music", "\u266A", "Music", "music"),
    ("tasks", "\u2713", "Tasks", "tasks"),
    ("ai", "\u2726", "AI", "ai"),
    ("terminal", "\u203A_", "Terminal", "terminal"),
    ("settings", "\u2699", "Settings", "settings"),
]


class NavButton(QPushButton):
    def __init__(self, text, glyph, app_id, collapsed=False, parent=None):
        super().__init__(parent)
        self.app_id = app_id
        self.glyph = glyph
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(True)
        self.setProperty("nav", True)
        self.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; border-radius: 10px;"
            f"padding: 9px 12px; text-align: left; font-size: 13px; color: {theme.TEXT_DIM.name()}; }}"
            f"QPushButton:hover {{ background: #FFFFFF10; color: {theme.TEXT.name()}; }}"
            f"QPushButton:checked {{ background: {theme.accent.name(QColor.HexRgb)}26; color: {theme.accent.name(QColor.HexRgb)}; }}")
        self.setText(self._label(text, collapsed))
        self.setToolTip(text)

    def _label(self, text, collapsed):
        if collapsed:
            return f"  {self.glyph}  "
        return f"  {self.glyph}   {text}"

    def set_collapsed(self, collapsed: bool):
        self.setText(self._label(self.toolTip(), collapsed))
        self.setToolTip("" if collapsed else self.toolTip())

    def set_active(self, active: bool):
        self.setChecked(active)


class Sidebar(QFrame):
    def __init__(self, workspace):
        super().__init__(workspace)
        self.workspace = workspace
        self._collapsed = bool(config.get("sidebar", "collapsed"))
        self.setObjectName("sidebar")
        self.setFixedWidth(WIDTH_COLLAPSED if self._collapsed else WIDTH_OPEN)
        self.setStyleSheet(
            f"#sidebar {{ background: rgba(16,16,20,190); border: 1px solid #FFFFFF1A;"
            f"border-radius: {theme.radius}px; margin: 12px 0 12px 12px; }}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 14, 10, 14)
        lay.setSpacing(6)

        # logo row
        logo_row = QHBoxLayout()
        logo = QLabel("\u25C8")
        logo.setStyleSheet(f"color: {theme.accent.name()}; font-size: 20px; font-weight: 700;")
        logo.setFixedWidth(28)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_row.addWidget(logo)
        self.brand = QLabel("Ambient")
        self.brand.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 14px; font-weight: 700;")
        logo_row.addWidget(self.brand)
        logo_row.addStretch(1)
        self.collapse_btn = QPushButton("\u2630")
        self.collapse_btn.setProperty("flat", True)
        self.collapse_btn.setFixedSize(28, 28)
        self.collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.collapse_btn.setStyleSheet(
            f"QPushButton {{ color: {theme.TEXT_FAINT.name()}; font-size: 13px; border-radius: 8px; }}"
            f"QPushButton:hover {{ background: #FFFFFF14; color: {theme.TEXT.name()}; }}")
        self.collapse_btn.clicked.connect(self.toggle)
        logo_row.addWidget(self.collapse_btn)
        lay.addLayout(logo_row)

        lay.addSpacing(8)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget(scroll)
        inner.setObjectName("navInner")
        i_lay = QVBoxLayout(inner)
        i_lay.setContentsMargins(0, 0, 4, 0)
        i_lay.setSpacing(2)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        self.nav_buttons: dict[str, NavButton] = {}
        for key, glyph, label, app_id in NAV:
            b = NavButton(label, glyph, app_id, collapsed=self._collapsed, parent=inner)
            b.clicked.connect(lambda checked=False, aid=app_id: self._launch(aid))
            i_lay.addWidget(b)
            self.nav_buttons[key] = b

        i_lay.addStretch(1)

        # bottom: focus + screenshot quick actions
        bottom = QHBoxLayout()
        for glyph, tip, handler in (
            ("\u25D8", "Focus mode", self._focus),
            ("\u2B06", "Screenshot", self._screenshot),
        ):
            b = QPushButton(glyph)
            b.setProperty("flat", True)
            b.setFixedSize(34, 34)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ color: {theme.TEXT_FAINT.name()}; font-size: 15px; border-radius: 10px; }}"
                f"QPushButton:hover {{ background: #FFFFFF14; color: {theme.TEXT.name()}; }}")
            b.clicked.connect(handler)
            bottom.addWidget(b)
        bottom.addStretch(1)
        lay.addLayout(bottom)

    def _launch(self, app_id: str):
        for b in self.nav_buttons.values():
            b.set_active(b.app_id == app_id)
        if app_id == "home":
            events.toggle_dashboard.emit()
        else:
            events.open_app.emit(app_id, {})

    def _focus(self):
        from ..apps.focus import FocusOverlay
        FocusOverlay.open(self.window())

    def _screenshot(self):
        from ..services.screenshot import take_area_screenshot
        take_area_screenshot(self.window())

    def toggle(self):
        self._collapsed = not self._collapsed
        config.set("sidebar", "collapsed", value=self._collapsed)
        target = WIDTH_COLLAPSED if self._collapsed else WIDTH_OPEN
        self.brand.setVisible(not self._collapsed)
        for b in self.nav_buttons.values():
            b.set_collapsed(self._collapsed)
        a = QPropertyAnimation(self, b"maximumWidth", self)
        a.setDuration(200)
        a.setStartValue(self.width())
        a.setEndValue(target)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.finished.connect(lambda: self.setFixedWidth(target))
        a.start()
        self._anim = a

    def update_style(self):
        self.setStyleSheet(
            f"#sidebar {{ background: rgba(16,16,20,190); border: 1px solid #FFFFFF1A;"
            f"border-radius: {theme.radius}px; margin: 12px 0 12px 12px; }}")
        for b in self.nav_buttons.values():
            b.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; border-radius: 10px;"
                f"padding: 9px 12px; text-align: left; font-size: 13px; color: {theme.TEXT_DIM.name()}; }}"
                f"QPushButton:hover {{ background: #FFFFFF10; color: {theme.TEXT.name()}; }}"
                f"QPushButton:checked {{ background: {theme.accent.name(QColor.HexRgb)}26; color: {theme.accent.name(QColor.HexRgb)}; }}")
