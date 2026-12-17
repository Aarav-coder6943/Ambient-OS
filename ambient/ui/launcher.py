"""Command launcher (Raycast-style): apps, files, commands, calculator, more."""
from __future__ import annotations

import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QRect, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QPainter, QIcon, QStandardItemModel
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QApplication, QMenu, QGraphicsOpacityEffect,
)

from ..core.theme import theme
from ..core.config import config, db
from ..core import events

COMMANDS = [
    ("Open Terminal", "terminal"),
    ("Open Notes", "notes"),
    ("Open Calendar", "calendar"),
    ("Open Files", "files"),
    ("Open Music", "music"),
    ("Open Tasks", "tasks"),
    ("Open AI Assistant", "ai"),
    ("Open Clipboard", "clipboard"),
    ("Open System Monitor", "monitor"),
    ("Open Settings", "settings"),
    ("Take Screenshot", "screenshot"),
    ("Focus Mode", "focus"),
    ("Toggle Sidebar", "sidebar"),
    ("New Task", "task"),
    ("Quit Ambient", "quit"),
]


def _apps():
    """Discover installed Windows apps from Start Menu shortcuts."""
    found = {}
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
    ]
    for root in roots:
        try:
            for lnk in root.rglob("*.lnk"):
                stem = lnk.stem
                if any(x in stem.lower() for x in ("uninstall", "readme", "help")):
                    continue
                found.setdefault(stem, str(lnk))
        except Exception:
            pass
    return found


class Launcher(QWidget):
    def __init__(self, shell):
        super().__init__(shell)
        self.shell = shell
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(720, 560)
        self._apps = None
        self._file_cache: list[tuple[str, str]] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)

        search_row = QHBoxLayout()
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("Search apps, files, commands\u2026")
        self.search.setStyleSheet(
            f"QLineEdit {{ background: rgba(24,24,32,240); border: 1px solid #FFFFFF2A;"
            f"border-radius: 14px; padding: 13px 18px; font-size: 16px; color: {theme.TEXT.name()}; }}"
            f"QLineEdit:focus {{ border: 1px solid {theme.accent.name()}; }}")
        self.search.setFixedHeight(48)
        search_row.addWidget(self.search, 1)
        self.esc_hint = QLabel("ESC")
        self.esc_hint.setStyleSheet(
            f"background: #FFFFFF14; color: {theme.TEXT_FAINT.name()}; border-radius: 6px;"
            f"padding: 4px 8px; font-size: 11px;")
        search_row.addWidget(self.esc_hint)
        lay.addLayout(search_row)

        self.results = QListWidget(self)
        self.results.setStyleSheet(
            f"QListWidget {{ background: rgba(18,18,24,220); border: 1px solid #FFFFFF1A;"
            f"border-radius: 16px; padding: 8px; outline: none; }}"
            f"QListWidget::item {{ border-radius: 10px; padding: 10px 14px; margin: 1px 2px; color: {theme.TEXT_DIM.name()}; }}"
            f"QListWidget::item:hover {{ background: #FFFFFF10; }}"
            f"QListWidget::item:selected {{ background: {theme.accent.name()}2E; color: {theme.TEXT.name()}; }}")
        self.results.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.results.currentRowChanged.connect(lambda i: self._update_footer())
        lay.addWidget(self.results, 1)

        self.footer = QLabel("")
        self.footer.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; padding-left: 4px;")
        lay.addWidget(self.footer)

        self.search.textChanged.connect(self._on_query)
        self.results.itemActivated.connect(lambda it: self._run(it))
        self.results.itemClicked.connect(lambda it: self._run(it))

        self.hide()
        events.launcher_query.connect(lambda q: self.open(q))

    # ------------------------------------------------------------------ open
    def open(self, query: str = ""):
        self.search.setText(query)
        self.search.setFocus()
        self._on_query(query)
        self.show()
        self.raise_()
        self._center()
        self._animate_in()

    def toggle(self):
        if self.isVisible():
            self.close()
        else:
            self.open()

    def close(self):
        if self.isVisible():
            self._animate_out()
        return True

    def _center(self):
        s = self.shell.rect()
        self.move(s.center().x() - self.width() // 2, int(s.height() * 0.16))

    def _animate_in(self):
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        a = QPropertyAnimation(effect, b"opacity", self)
        a.setDuration(150)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.start()
        self._anim = a

    def _animate_out(self):
        effect = self.graphicsEffect() or QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        a = QPropertyAnimation(effect, b"opacity", self)
        a.setDuration(100)
        a.setStartValue(1.0)
        a.setEndValue(0.0)
        a.setEasingCurve(QEasingCurve.Type.InCubic)
        a.start()
        a.finished.connect(self.hide)
        self._anim = a

    # ------------------------------------------------------------------ query
    def _on_query(self, text: str):
        q = text.strip().lower()
        self.results.clear()
        if not q:
            self._fill_defaults()
            return

        # calculator first
        calc = _eval_math(text.strip())
        if calc is not None:
            self._add("Calculate", f"= {calc}", kind="calc", sub="Calculator", value=calc)

        matches = self._match_apps(q)
        for name, path in matches[:8]:
            self._add(name, "", kind="app", sub="App", value=str(path))

        if len(q) >= 2:
            for name, path in self._match_files(q)[:8]:
                self._add(name, "", kind="file", sub=path.parent.name, value=str(path))

        for cmd, action in COMMANDS:
            if q in cmd.lower() or q in action:
                self._add(cmd, "", kind="command", sub="Command", value=action)

        for row in self._match_notes(q):
            self._add(row["title"], "", kind="note", sub="Note", value=row["id"])

        for row in self._match_clip(q):
            preview = row["content"][:60].replace("\n", " ")
            self._add(preview, "", kind="clip", sub="Clipboard", value=row["id"])

        for row in self._match_bookmarks(q):
            self._add(row["title"], row["url"], kind="bookmark", sub="Bookmark", value=row["url"])

        if self.results.count() == 0:
            self._add("No results for \u201C%s\u201D" % q, "", kind="none", sub="", value="")

    def _fill_defaults(self):
        self._add("Take screenshot", "", kind="command", sub="Command", value="screenshot")
        self._add("Open AI Assistant", "", kind="command", sub="Command", value="ai")
        self._add("Open Terminal", "", kind="command", sub="Command", value="terminal")
        for name in list(self._apps_scan())[:6]:
            self._add(name, "", kind="app", sub="App", value=self._apps_scan()[name])

    def _add(self, title, body, kind="", sub="", value=""):
        item = QListWidgetItem(f"{title}\n{body}" if body else title)
        item.setData(Qt.ItemDataRole.UserRole, (kind, value))
        item.setData(Qt.ItemDataRole.ToolTipRole, sub)
        if kind == "calc":
            item.setText(f"{title}  \u2192  {body}")
        item.setSizeHint(QRect(0, 0, 600, 44).size())
        self.results.addItem(item)

    def _update_footer(self):
        item = self.results.currentItem()
        if item and item.data(Qt.ItemDataRole.ToolTipRole):
            self.footer.setText(f"Category: {item.data(Qt.ItemDataRole.ToolTipRole)}  \u00B7  Enter to open")
        else:
            self.footer.setText("")

    # ------------------------------------------------------------------ data
    def _apps_scan(self):
        if self._apps is None:
            self._apps = _apps()
        return self._apps

    def _match_apps(self, q: str):
        apps = self._apps_scan()
        return [(name, path) for name, path in apps.items() if q in name.lower()][:12]

    def _match_files(self, q: str):
        if not self._file_cache:
            self._file_cache = []
            roots = [Path.home() / "Desktop", Path.home() / "Documents", Path.home() / "Downloads"]
            for root in roots:
                try:
                    for f in root.rglob("*"):
                        try:
                            if f.is_file() and f.stat().st_size < 64 * 1024 * 1024:
                                self._file_cache.append((f.name, f))
                        except Exception:
                            pass
                        if len(self._file_cache) > 4000:
                            break
                except Exception:
                    pass
        return [(name, path) for name, path in self._file_cache if q in name.lower()][:12]

    def _match_notes(self, q: str):
        try:
            return db("notes").execute(
                "SELECT * FROM notes WHERE title LIKE ? OR content LIKE ? LIMIT 8",
                (f"%{q}%", f"%{q}%")).fetchall()
        except Exception:
            return []

    def _match_clip(self, q: str):
        try:
            return db("clipboard").execute(
                "SELECT * FROM items WHERE content LIKE ? ORDER BY created DESC LIMIT 8",
                (f"%{q}%",)).fetchall()
        except Exception:
            return []

    def _match_bookmarks(self, q: str):
        try:
            return db("browser").execute(
                "SELECT * FROM bookmarks WHERE title LIKE ? OR url LIKE ? LIMIT 8",
                (f"%{q}%", f"%{q}%")).fetchall()
        except Exception:
            return []

    # ------------------------------------------------------------------ run
    def _run(self, item):
        kind, value = item.data(Qt.ItemDataRole.UserRole)
        if kind == "app":
            self.close()
            os.startfile(value)
        elif kind == "file":
            self.close()
            os.startfile(value)
        elif kind == "command":
            self.close()
            if value == "screenshot":
                from ..services.screenshot import take_area_screenshot
                take_area_screenshot(self.shell)
            elif value == "sidebar":
                events.toggle_sidebar.emit()
            elif value == "focus":
                from ..apps.focus import FocusOverlay
                FocusOverlay.open(self.shell)
            elif value == "task":
                events.open_app.emit("tasks", {})
            elif value == "quit":
                QApplication.instance().quit()
            else:
                events.open_app.emit(value, {})
        elif kind == "note":
            self.close()
            events.open_app.emit("notes", {"id": int(value)})
        elif kind == "clip":
            self.close()
            events.open_app.emit("clipboard", {})
        elif kind == "bookmark":
            self.close()
            events.open_app.emit("browser", {"url": value})
        elif kind == "calc":
            self.close()
            QApplication.clipboard().setText(value)
            events.toast.emit(f"Copied {value}", "ok")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()
        elif e.key() == Qt.Key.Key_Return:
            it = self.results.currentItem() or self.results.item(0)
            if it:
                self._run(it)
        else:
            super().keyPressEvent(e)


launcher: Launcher = None


def create_launcher(shell) -> Launcher:
    global launcher
    launcher = Launcher(shell)
    return launcher


# ---------------------------------------------------------------- calculator
import re

def _eval_math(expr: str):
    expr = expr.replace("\u00d7", "*").replace("\u00f7", "/").replace("\u2212", "-").replace(",", ".")
    expr = re.sub(r"[^\d\.\+\-\*/\(\)%\s]", "", expr)
    if not expr or not re.search(r"\d", expr):
        return None
    if expr.count("(") != expr.count(")"):
        return None
    try:
        result = eval(expr, {"__builtins__": {}}, {})
        if isinstance(result, (int, float)):
            return round(result, 6)
    except Exception:
        return None
    return None
