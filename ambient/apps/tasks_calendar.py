"""Tasks app + Calendar app (agenda/month views, reminders)."""
from __future__ import annotations

import time
from datetime import datetime, timedelta

from PySide6.QtCore import Qt, QTimer, QDate, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QComboBox, QCalendarWidget, QSplitter, QDateEdit, QInputDialog,
    QTextEdit, QScrollArea, QGridLayout, QFrame, QMenu,
)

from ..core.theme import theme
from ..core.config import db
from . import app_window

PRIORITY = {"high": ("High", theme.DANGER), "medium": ("Medium", theme.WARN), "low": ("Low", theme.OK)}


class TasksApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "tasks", "Tasks", 620, 520, "\u2713")
        self.win = self.window
        self._db = db("tasks")
        body = self.window.body_layout

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Add a task\u2026")
        self.input.returnPressed.connect(self._add)
        row.addWidget(self.input, 1)
        self.priority_combo = QComboBox()
        self.priority_combo.addItems(["medium", "high", "low"])
        row.addWidget(self.priority_combo)
        add_btn = QPushButton("\u002B")
        add_btn.setProperty("accent", True)
        add_btn.setFixedSize(40, 34)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._add)
        row.addWidget(add_btn)
        body.addLayout(row)

        tabs = QHBoxLayout()
        self.open_btn = QPushButton("Open")
        self.done_btn = QPushButton("Done")
        for b, handler in ((self.open_btn, lambda: self._render(False)), (self.done_btn, lambda: self._render(True))):
            b.setProperty("flat", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(handler)
            tabs.addWidget(b)
        self.open_btn.setChecked(True)
        tabs.addStretch(1)
        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        tabs.addWidget(self.count_lbl)
        body.addLayout(tabs)

        self.list = QListWidget()
        self.list.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14; border-radius: 12px; padding: 8px; }}"
            f"QListWidget::item {{ padding: 10px 12px; margin: 2px 0; border-radius: 8px; color: {theme.TEXT_DIM.name()}; }}")
        self.list.itemClicked.connect(self._toggle_done)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        body.addWidget(self.list, 1)

        self._render(False)

    def _add(self):
        title = self.input.text().strip()
        if not title:
            return
        self._db.execute("INSERT INTO tasks (title, priority, created) VALUES (?, ?, ?)",
                         (title, self.priority_combo.currentText(), time.time()))
        self._db.commit()
        self.input.clear()
        self._render(False)

    def _render(self, done: bool):
        self.list.clear()
        rows = self._db.execute(
            "SELECT * FROM tasks WHERE done=? ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, created DESC",
            (1 if done else 0,)).fetchall()
        for r in rows:
            pname, pcolor = PRIORITY.get(r["priority"], PRIORITY["medium"])
            glyph = "\u25C9" if done else "\u25CB"
            it = QListWidgetItem(f"  {glyph}  {r['title']}   ")
            it.setData(Qt.ItemDataRole.UserRole, r["id"])
            it.setForeground(QColor(pcolor))
            it.setFont(QFont(theme.font_family, 13))
            self.list.addItem(it)
        self.count_lbl.setText(f"{len(rows)} tasks")

    def _toggle_done(self, item):
        tid = item.data(Qt.ItemDataRole.UserRole)
        row = self._db.execute("SELECT done FROM tasks WHERE id=?", (tid,)).fetchone()
        self._db.execute("UPDATE tasks SET done=? WHERE id=?", (0 if row["done"] else 1, tid))
        self._db.commit()
        self._render(self.done_btn.isChecked())

    def _menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        tid = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self.window)
        menu.addAction("Delete", lambda: self._delete(tid))
        menu.exec(self.list.mapToGlobal(pos))

    def _delete(self, tid):
        self._db.execute("DELETE FROM tasks WHERE id=?", (tid,))
        self._db.commit()
        self._render(self.done_btn.isChecked())


# ------------------------------------------------------------------ Calendar
class CalendarApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "calendar", "Calendar", 780, 560, "\U0001F4C5")
        self.win = self.window
        self._db = db("calendar")
        self._mode = "month"
        body = self.window.body_layout

        bar = QHBoxLayout()
        self.title_lbl = QLabel("")
        self.title_lbl.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 16px; font-weight: 700; background: transparent;")
        bar.addWidget(self.title_lbl)
        bar.addStretch(1)
        self.add_btn = QPushButton("\u002B  Event")
        self.add_btn.setProperty("accent", True)
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_event)
        bar.addWidget(self.add_btn)
        body.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(2)
        split.setStyleSheet("QSplitter::handle { background: #FFFFFF14; }")

        self.cal = QCalendarWidget()
        self.cal.setGridVisible(False)
        self.cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.cal.setStyleSheet(
            f"QCalendarWidget {{ background: transparent; border: none; }}"
            f"QCalendarWidget QWidget {{ background: transparent; color: {theme.TEXT.name()}; }}"
            f"QCalendarWidget QToolButton {{ color: {theme.TEXT.name()}; font-size: 13px; }}")
        self.cal.selectionChanged.connect(lambda: self._render_day())
        split.addWidget(self.cal)

        self.day_list = QListWidget()
        self.day_list.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14; border-radius: 12px; padding: 8px; }}"
            f"QListWidget::item {{ padding: 10px 12px; border-radius: 8px; color: {theme.TEXT_DIM.name()}; }}")
        split.addWidget(self.day_list)
        split.setStretchFactor(1, 1)
        body.addWidget(split, 1)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        body.addWidget(self.status)

        self._render_day()

    def _add_event(self):
        import PySide6.QtWidgets as qtw
        title, ok = qtw.QInputDialog.getText(self.window, "New Event", "Event title:")
        if not ok or not title.strip():
            return
        date = self.cal.selectedDate()
        start = datetime(date.year(), date.month(), date.day(), 9, 0)
        end = start + timedelta(hours=1)
        self._db.execute("INSERT INTO events (title, start, end) VALUES (?, ?, ?)",
                         (title.strip(), start.timestamp(), end.timestamp()))
        self._db.commit()
        self._render_day()

    def _render_day(self):
        d = self.cal.selectedDate()
        self.title_lbl.setText(d.toString("MMMM yyyy"))
        self.day_list.clear()
        start = datetime(d.year(), d.month(), d.day()).timestamp()
        end = start + 86400
        rows = self._db.execute("SELECT * FROM events WHERE start >= ? AND start < ? ORDER BY start", (start, end)).fetchall()
        for r in rows:
            t = datetime.fromtimestamp(r["start"])
            it = QListWidgetItem(f"  {t.strftime('%H:%M')}   {r['title']}")
            it.setData(Qt.ItemDataRole.UserRole, r["id"])
            self.day_list.addItem(it)
        self.status.setText(f"{len(rows)} events this day")


def create_tasks(shell): return TasksApp(shell)
def create_calendar(shell): return CalendarApp(shell)
