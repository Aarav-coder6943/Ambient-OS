"""Notes app: markdown, folders, backlinks, autosave."""
from __future__ import annotations

import re
import time

import markdown as md
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QTextCursor, QTextCharFormat, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QTextEdit, QSplitter, QLabel, QPushButton, QComboBox, QMenu, QInputDialog, QPlainTextEdit,
)

from ..core.theme import theme
from ..core.config import db
from . import app_window


class MarkdownEdit(QPlainTextEdit):
    """Lightweight markdown editor with live preview."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            f"QPlainTextEdit {{ background: rgba(12,12,16,150); border: 1px solid #FFFFFF14;"
            f"border-radius: 12px; padding: 14px; font-size: 13px; color: {theme.TEXT.name()};"
            f"font-family: Consolas, monospace; }}")
        self._last = time.time()

    def update_highlight(self):
        pass  # keep it simple: monochrome editor, colored preview


class NotesApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "notes", "Notes", 860, 560, "\u270E")
        self.win = self.window
        self._db = db("notes")
        self._current_id = None
        body = self.window.body_layout

        toolbar = QHBoxLayout()
        self.new_btn = QPushButton("\u002B  New")
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._new_note)
        toolbar.addWidget(self.new_btn)

        self.folder_combo = QComboBox()
        self.folder_combo.setFixedWidth(150)
        self.folder_combo.currentTextChanged.connect(lambda f: self._list_notes())
        toolbar.addWidget(self.folder_combo)

        self.search = QLineEdit()
        self.search.setPlaceholderText("\u2315 Search notes")
        self.search.setFixedWidth(180)
        self.search.textChanged.connect(lambda t: self._list_notes(t))
        toolbar.addWidget(self.search)

        self.toggle_btn = QPushButton("Preview")
        self.toggle_btn.setProperty("flat", True)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.clicked.connect(self._toggle_preview)
        toolbar.addWidget(self.toggle_btn)

        self.pin_btn = QPushButton("\u2605")
        self.pin_btn.setProperty("flat", True)
        self.pin_btn.setFixedSize(30, 30)
        self.pin_btn.setToolTip("Pin")
        self.pin_btn.clicked.connect(self._toggle_pin)
        toolbar.addWidget(self.pin_btn)

        self.delete_btn = QPushButton("\u232B")
        self.delete_btn.setProperty("flat", True)
        self.delete_btn.setFixedSize(30, 30)
        self.delete_btn.setToolTip("Delete note")
        self.delete_btn.clicked.connect(self._delete_note)
        toolbar.addWidget(self.delete_btn)
        toolbar.addStretch(1)
        body.addLayout(toolbar)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(2)
        split.setStyleSheet("QSplitter::handle { background: #FFFFFF14; }")

        self.list_widget = QListWidget()
        self.list_widget.setFixedWidth(200)
        self.list_widget.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14; border-radius: 12px; padding: 6px; }}"
            f"QListWidget::item {{ padding: 8px 10px; border-radius: 8px; color: {theme.TEXT_DIM.name()}; }}"
            f"QListWidget::item:selected {{ background: {theme.accent.name()}2E; color: {theme.TEXT.name()}; }}")
        self.list_widget.itemClicked.connect(lambda it: self._open_note(it.data(Qt.ItemDataRole.UserRole)))
        split.addWidget(self.list_widget)

        self.editor = MarkdownEdit()
        split.addWidget(self.editor)

        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.hide()
        self.preview.setStyleSheet(
            f"QTextEdit {{ background: rgba(12,12,16,150); border: 1px solid #FFFFFF14;"
            f"border-radius: 12px; padding: 14px; font-size: 13px; color: {theme.TEXT.name()}; }}")
        split.addWidget(self.preview)

        body.addWidget(split, 1)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; padding-left: 4px; background: transparent;")
        body.addWidget(self.status)

        # autosave
        self._save_timer = QTimer(self.window)
        self._save_timer.timeout.connect(self._save_current)
        self._save_timer.start(1500)

        self._refresh_folders()
        self._list_notes()

    # ------------------------------------------------------------------ lists
    def _refresh_folders(self):
        rows = self._db.execute("SELECT DISTINCT folder FROM notes").fetchall()
        self.folder_combo.clear()
        self.folder_combo.addItem("All")
        for r in rows:
            self.folder_combo.addItem(r["folder"])

    def _list_notes(self, q=""):
        self.list_widget.clear()
        folder = self.folder_combo.currentText()
        query = "SELECT * FROM notes WHERE 1=1"
        args = []
        if folder and folder != "All":
            query += " AND folder=?"
            args.append(folder)
        if q:
            query += " AND (title LIKE ? OR content LIKE ?)"
            args += [f"%{q}%", f"%{q}%"]
        query += " ORDER BY pinned DESC, updated DESC"
        for row in self._db.execute(query, args).fetchall():
            title = row["title"] or "Untitled"
            it = QListWidgetItem(("\u2605  " if row["pinned"] else "") + title)
            it.setData(Qt.ItemDataRole.UserRole, row["id"])
            self.list_widget.addItem(it)

    # ------------------------------------------------------------------ ops
    def _new_note(self):
        self._save_current()
        cur = time.time()
        cur_id = self._db.execute(
            "INSERT INTO notes (title, content, created, updated) VALUES ('Untitled', '', ?, ?)",
            (cur, cur)).lastrowid
        self._db.commit()
        self._current_id = cur_id
        self.editor.clear()
        self.editor.setFocus()
        self._list_notes()
        self._select_id(cur_id)

    def _open_note(self, note_id):
        self._save_current()
        row = self._db.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
        if not row:
            return
        self._current_id = note_id
        self.editor.setPlainText(row["content"])
        self.window.set_title(row["title"])
        self._update_preview()
        self._select_id(note_id)

    def _select_id(self, note_id):
        for i in range(self.list_widget.count()):
            if self.list_widget.item(i).data(Qt.ItemDataRole.UserRole) == note_id:
                self.list_widget.setCurrentRow(i)
                break

    def _save_current(self):
        if self._current_id is None:
            return
        content = self.editor.toPlainText()
        first = re.sub(r"[#>*\-\d\.\s]", "", content.splitlines()[0]) if content.strip() else ""
        title = first[:60] or "Untitled"
        self._db.execute("UPDATE notes SET content=?, title=?, updated=? WHERE id=?",
                         (content, title, time.time(), self._current_id))
        self._db.commit()
        self.window.set_title(title)
        self.status.setText(f"Saved {title}")

    def _delete_note(self):
        if self._current_id is None:
            return
        self._db.execute("DELETE FROM notes WHERE id=?", (self._current_id,))
        self._db.commit()
        self._current_id = None
        self.editor.clear()
        self._list_notes()
        self.status.setText("Note deleted")

    def _toggle_pin(self):
        if self._current_id is None:
            return
        row = self._db.execute("SELECT pinned FROM notes WHERE id=?", (self._current_id,)).fetchone()
        self._db.execute("UPDATE notes SET pinned=? WHERE id=?",
                         (0 if row["pinned"] else 1, self._current_id))
        self._db.commit()
        self._list_notes()

    def _toggle_preview(self):
        if self.preview.isVisible():
            self.preview.hide()
            self.toggle_btn.setText("Preview")
        else:
            self._update_preview()
            self.preview.show()
            self.toggle_btn.setText("Editor")

    def _update_preview(self):
        html = md.markdown(self.editor.toPlainText(), extensions=["fenced_code", "tables", "nl2br"])
        self.preview.setHtml(f"<style>body{{color:#EDEFF4;font-family:Segoe UI;}} h1{{font-size:1.6em}} code{{background:#1E1E26;padding:2px 6px;border-radius:4px}}</style>{html}")

    def apply_params(self, params: dict):
        if "id" in params:
            self._open_note(int(params["id"]))
