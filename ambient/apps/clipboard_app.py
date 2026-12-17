"""Clipboard manager: history, search, pin, images, code snippets."""
from __future__ import annotations

import base64
import time

from PySide6.QtCore import Qt, QBuffer, QTimer
from PySide6.QtGui import QColor, QPixmap, QImage
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QApplication, QMenu, QSplitter,
)

from ..core.theme import theme
from ..core.config import db
from ..core.events import events
from . import app_window


class ClipboardApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "clipboard", "Clipboard", 560, 520, "\u2398")
        self.win = self.window
        self._db = db("clipboard")
        body = self.window.body_layout

        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("\u2315 Search history")
        self.search.textChanged.connect(lambda t: self._render())
        row.addWidget(self.search, 1)
        clear_btn = QPushButton("Clear")
        clear_btn.setProperty("flat", True)
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear)
        row.addWidget(clear_btn)
        body.addLayout(row)

        self.list = QListWidget()
        self.list.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14;"
            f"border-radius: 12px; padding: 8px; }}"
            f"QListWidget::item {{ padding: 8px 12px; margin: 2px 0; border-radius: 8px;"
            f"color: {theme.TEXT_DIM.name()}; font-size: 12px; }}"
            f"QListWidget::item:selected {{ background: {theme.accent.name()}2E; color: {theme.TEXT.name()}; }}")
        self.list.itemClicked.connect(self._copy_item)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        body.addWidget(self.list, 1)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        body.addWidget(self.status)

        t = QTimer(self.window)
        t.timeout.connect(self._render)
        t.start(4000)
        self._render()

    def _render(self):
        q = self.search.text().strip()
        self.list.clear()
        query = "SELECT * FROM clipboard WHERE content LIKE ? OR kind='image'"
        args = [f"%{q}%"]
        if not q:
            query = "SELECT * FROM clipboard"
            args = []
        rows = self._db.execute(query + " ORDER BY pinned DESC, created DESC LIMIT 200", args).fetchall()
        for r in rows:
            if r["kind"] == "image":
                try:
                    data = base64.b64decode(r["content"])
                    img = QImage.fromData(data)
                    pm = QPixmap.fromImage(img).scaled(160, 90, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    it = QListWidgetItem()
                    it.setIcon(pm)
                    it.setText(f"  Image ({img.width()}x{img.height()})")
                except Exception:
                    it = QListWidgetItem("  [image]")
            else:
                preview = r["content"].replace("\n", " \u00B7 ")
                it = QListWidgetItem((f"\u2605  " if r["pinned"] else "") + preview[:90])
            it.setData(Qt.ItemDataRole.UserRole, r["id"])
            it.setData(Qt.ItemDataRole.ToolTipRole, r["content"][:500])
            self.list.addItem(it)
        self.status.setText(f"{len(rows)} items")

    def _copy_item(self, item):
        rid = item.data(Qt.ItemDataRole.UserRole)
        row = self._db.execute("SELECT * FROM clipboard WHERE id=?", (rid,)).fetchone()
        if not row:
            return
        cb = QApplication.clipboard()
        if row["kind"] == "image":
            try:
                data = base64.b64decode(row["content"])
                cb.setImage(QImage.fromData(data))
            except Exception:
                pass
        else:
            cb.setText(row["content"])
        self.status.setText("Copied to clipboard \u2713")

    def _menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        rid = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self.window)
        row = self._db.execute("SELECT pinned FROM clipboard WHERE id=?", (rid,)).fetchone()
        menu.addAction("Unpin" if row and row["pinned"] else "Pin", lambda: self._pin(rid))
        menu.addAction("Delete", lambda: self._delete(rid))
        menu.exec(self.list.mapToGlobal(pos))

    def _pin(self, rid):
        row = self._db.execute("SELECT pinned FROM clipboard WHERE id=?", (rid,)).fetchone()
        self._db.execute("UPDATE clipboard SET pinned=? WHERE id=?", (0 if row["pinned"] else 1, rid))
        self._db.commit()
        self._render()

    def _delete(self, rid):
        self._db.execute("DELETE FROM clipboard WHERE id=?", (rid,))
        self._db.commit()
        self._render()

    def _clear(self):
        self._db.execute("DELETE FROM clipboard WHERE pinned=0")
        self._db.commit()
        self._render()
