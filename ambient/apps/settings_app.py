"""Settings: theme, accent, wallpaper, dashboard, hotkeys, workspaces."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem,
    QSplitter, QComboBox, QSpinBox, QSlider, QCheckBox, QFileDialog, QLineEdit, QScrollArea,
    QFrame, QGridLayout, QMessageBox,
)

from ..core.theme import theme, ACCENTS
from ..core.config import config, db
from ..core.events import events
from ..core import hotkeys as hk_mod
from . import app_window

PAGES = [
    ("Appearance", "\u25C8"), ("Wallpaper", "\U0001F5BC"), ("Dashboard", "\u2302"),
    ("Workspaces", "\u25A6"), ("Keyboard", "\u2328"), ("Clock", "\u23F0"),
    ("Weather", "\u2601"), ("Clipboard", "\u2398"), ("Music", "\u266A"), ("About", "\u2139"),
]


class KeyCaptureEdit(QLineEdit):
    """Records a key combination instead of text (avoids QKeySequenceEdit crash with QSS)."""

    def __init__(self, initial="", parent=None):
        super().__init__(parent)
        self._capturing = False
        self.setReadOnly(True)
        self.setFixedWidth(150)
        self.setPlaceholderText("Click to record")
        self.setText(initial)
        self.textChanged.connect(self._changed)
        self.setToolTip("Click, then press the new key combination")

    def _changed(self):
        if self.text():
            self.setStyleSheet(f"QLineEdit {{ color: {theme.accent.name()}; }}")

    def mousePressEvent(self, e):
        self._capturing = True
        self.setPlaceholderText("Press keys\u2026")
        e.accept()

    def focusOutEvent(self, e):
        if self._capturing:
            self._capturing = False
            self.setPlaceholderText("Click to record")
            self.parent().focusWidget()
        super().focusOutEvent(e)

    def keyPressEvent(self, e):
        if not self._capturing:
            return
        mods = e.modifiers()
        key = e.key()
        if key in (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            return
        parts = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("Ctrl")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("Shift")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("Alt")
        if mods & Qt.KeyboardModifier.MetaModifier:
            parts.append("Win")
        parts.append(QKeySequence(key).toString() or chr(key).upper())
        self.setText("+".join(parts))
        self._capturing = False
        self.setPlaceholderText("Click to record")
        self.editingFinished.emit()
        e.accept()


class SettingsApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "settings", "Settings", 780, 560, "\u2699")
        self.win = self.window
        body = self.window.body_layout

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(2)
        split.setStyleSheet("QSplitter::handle { background: #FFFFFF14; }")

        self.nav = QListWidget()
        self.nav.setFixedWidth(170)
        self.nav.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14; border-radius: 12px; padding: 6px; }}"
            f"QListWidget::item {{ padding: 9px 12px; border-radius: 8px; color: {theme.TEXT_DIM.name()}; }}"
            f"QListWidget::item:selected {{ background: {theme.accent.name()}2E; color: {theme.TEXT.name()}; }}")
        for name, glyph in PAGES:
            self.nav.addItem(f"  {glyph}  {name}")
        self.nav.currentRowChanged.connect(self._show_page)
        split.addWidget(self.nav)

        self.pages = QScrollArea()
        self.pages.setWidgetResizable(True)
        self.pages.setFrameShape(QFrame.Shape.NoFrame)
        self.page_box = QWidget()
        self.page_box.setStyleSheet("background: transparent;")
        self.page_lay = QVBoxLayout(self.page_box)
        self.page_lay.setContentsMargins(16, 4, 16, 16)
        self.page_lay.setSpacing(12)
        self.pages.setWidget(self.page_box)
        split.addWidget(self.pages)
        body.addWidget(split, 1)

        self._build_pages()
        self.nav.setCurrentRow(0)

    # ------------------------------------------------------------ builders
    def _header(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; font-weight: 700;"
                          f"letter-spacing: 1.5px; background: transparent;")
        self.page_lay.addWidget(lbl)

    def _row(self, text, widget):
        row = QHBoxLayout()
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 13px; background: transparent;")
        row.addWidget(lbl)
        row.addStretch(1)
        row.addWidget(widget)
        self.page_lay.addLayout(row)

    def _build_pages(self):
        # ---- Appearance
        self._header("APPEARANCE")
        self._row("Accent color", self._accent_buttons())
        self._row("Rounded corners", self._spin(4, 26, "theme", "rounded"))
        self._row("Glass blur intensity", self._slider(0, 100, "theme", "blur"))
        self._row("Font", self._font_combo())

        # ---- Wallpaper
        wp_row = QHBoxLayout()
        self.wp_lbl = QLabel("Gradient (generated)")
        self.wp_lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 13px; background: transparent;")
        wp_row.addWidget(self.wp_lbl)
        wp_row.addStretch(1)
        self.wp_btn = QPushButton("Choose image\u2026")
        self.wp_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.wp_btn.clicked.connect(self._choose_wallpaper)
        wp_row.addWidget(self.wp_btn)
        reset_btn = QPushButton("Reset")
        reset_btn.setProperty("flat", True)
        reset_btn.clicked.connect(self._reset_wallpaper)
        wp_row.addWidget(reset_btn)
        self.page_lay.addLayout(wp_row)

        # ---- Dashboard
        self._header("DASHBOARD WIDGETS")
        for key, label in (("clock", "Large clock"), ("worldclock", "World clock"), ("system", "System stats"),
                           ("weather", "Weather"), ("tasks", "Tasks"), ("notes", "Notes"),
                           ("quotes", "Quote"), ("quicklaunch", "Quick launch")):
            cb = QCheckBox(label)
            cb.setChecked(key in (config.get("dashboard", "widgets") or []))
            cb.toggled.connect(lambda on, k=key: self._toggle_widget(k, on))
            self._row("", cb)
        self._row("Grid columns", self._spin(2, 5, "dashboard", "columns"))

        # ---- Workspaces
        self._header("WORKSPACES")
        hint = QLabel("Workspaces remember window positions, widgets and theme per layout.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 12px; background: transparent;")
        self.page_lay.addWidget(hint)
        for name in ("Coding", "Studying", "Gaming", "Editing", "Writing", "Browsing"):
            b = QPushButton(f"Create \u201C{name}\u201D workspace")
            b.setProperty("flat", True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked=False, n=name.lower(): self._create_workspace(n))
            self.page_lay.addWidget(b)

        # ---- Keyboard
        self._header("KEYBOARD SHORTCUTS")
        for key, label in (("launcher", "Launcher"), ("terminal", "Terminal"), ("notes", "Notes"),
                           ("ai", "AI Assistant"), ("dashboard", "Dashboard"), ("screenshot", "Screenshot"),
                           ("clipboard", "Clipboard")):
            edit = KeyCaptureEdit(config.get("hotkeys", key) or "")
            edit.editingFinished.connect(lambda e=edit, k=key: self._set_hotkey(k, e.text()))
            self._row(label, edit)

        # ---- Clock
        self._header("CLOCK")
        self._row("24-hour format", self._check("clock", "24h"))
        self._row("Show seconds", self._check("clock", "seconds"))

        # ---- Weather
        self._header("WEATHER")
        city = QLineEdit(config.get("weather", "city") or "")
        city.setPlaceholderText("City name (empty = auto)")
        city.editingFinished.connect(lambda: config.set("weather", "city", value=city.text()))
        self._row("City", city)
        self._row("Units", self._combo("weather", "units", ["metric", "imperial"]))

        # ---- Clipboard
        self._header("CLIPBOARD")
        self._row("Track clipboard", self._check("clipboard", "enabled"))
        self._row("History size", self._spin(10, 500, "clipboard", "max_items"))

        # ---- Music
        self._header("MUSIC")
        self._row("Default volume", self._slider(0, 100, "music", "volume"))

        # ---- About
        self._header("ABOUT AMBIENT OS")
        about = QLabel(
            "Ambient OS \u2014 a premium command center for Windows.\n\n"
            "Built with PySide6 \u00B7 Python \u00B7 OpenCV \u00B7 pyqtgraph \u00B7 psutil\n\n"
            "Press Ctrl+Space to open the launcher from anywhere.")
        about.setWordWrap(True)
        about.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 13px; background: transparent;")
        self.page_lay.addWidget(about)

        self.page_lay.addStretch(1)

    # ------------------------------------------------------------ controls
    def _accent_buttons(self):
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        for name, hexc in ACCENTS.items():
            b = QPushButton()
            b.setFixedSize(30, 30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(name)
            b.setStyleSheet(
                f"QPushButton {{ background: {hexc}; border-radius: 15px; border: 2px solid #FFFFFF22; }}"
                f"QPushButton:hover {{ border: 2px solid #FFFFFFCC; }}")
            b.clicked.connect(lambda checked=False, c=hexc: self._set_accent(c))
            lay.addWidget(b)
        return box

    def _spin(self, lo, hi, *path):
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(int(config.get(*path, default=lo)))
        sp.setFixedWidth(90)
        sp.valueChanged.connect(lambda v, p=path: (config.set(*p, value=v), events.settings_changed.emit()))
        return sp

    def _slider(self, lo, hi, *path):
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(lo, hi)
        sl.setValue(int(float(config.get(*path, default=lo)) * (hi / 100 if hi > lo + 50 else 1)))
        sl.setFixedWidth(160)
        sl.valueChanged.connect(lambda v, p=path: self._slider_save(p, v, hi))
        return sl

    def _slider_save(self, path, v, hi):
        config.set(*path, value=(v / 100.0 if hi > 50 else v))
        events.settings_changed.emit()

    def _check(self, *path):
        cb = QCheckBox()
        cb.setChecked(bool(config.get(*path, default=True)))
        cb.toggled.connect(lambda on, p=path: (config.set(*p, value=on), events.settings_changed.emit()))
        return cb

    def _combo(self, *path, items=None):
        if items is None:
            return QComboBox()
        co = QComboBox()
        co.addItems(items)
        co.setCurrentText(config.get(*path, default=items[0]))
        co.currentTextChanged.connect(lambda t, p=path: config.set(*p, value=t))
        return co

    def _font_combo(self):
        co = QComboBox()
        fonts = ["Segoe UI Variable Display", "Segoe UI", "Cascadia Code", "Consolas", "Arial", "Georgia", "Tahoma"]
        co.addItems(fonts)
        co.setCurrentText(config.get("theme", "font"))
        co.currentTextChanged.connect(self._set_font)
        return co

    # ------------------------------------------------------------ actions
    def _set_accent(self, hexc: str):
        config.set("theme", "accent", value=hexc)
        theme.apply_config()

    def _set_font(self, name: str):
        config.set("theme", "font", value=name)
        theme.apply_config()

    def _set_hotkey(self, key: str, seq: str):
        config.set("hotkeys", key, value=seq)
        hk_mod.apply_hotkey_prefs()

    def _toggle_widget(self, key: str, on: bool):
        widgets = list(config.get("dashboard", "widgets") or [])
        if on and key not in widgets:
            widgets.append(key)
        elif not on and key in widgets:
            widgets.remove(key)
        config.set("dashboard", "widgets", value=widgets)
        events.settings_changed.emit()

    def _choose_wallpaper(self):
        path, _ = QFileDialog.getOpenFileName(self.window, "Choose wallpaper",
                                              str(Path.home() / "Pictures"), "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            config.set("theme", "wallpaper", value=path)
            self.wp_lbl.setText(Path(path).name)
            events.settings_changed.emit()

    def _reset_wallpaper(self):
        config.set("theme", "wallpaper", value="")
        self.wp_lbl.setText("Gradient (generated)")
        events.settings_changed.emit()

    def _create_workspace(self, name: str):
        events.workspace_changed.emit(name)

    def _show_page(self, row):
        self.page_box = QWidget()
        self.page_box.setStyleSheet("background: transparent;")
        self.page_lay = QVBoxLayout(self.page_box)
        self.page_lay.setContentsMargins(16, 4, 16, 16)
        self.page_lay.setSpacing(12)
        self.pages.setWidget(self.page_box)
        self._build_pages()

    def apply_params(self, params: dict):
        if "page" in params:
            for i, (name, _) in enumerate(PAGES):
                if name.lower() == params["page"].lower():
                    self.nav.setCurrentRow(i)
                    break
