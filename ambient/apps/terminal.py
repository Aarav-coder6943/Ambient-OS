"""Terminal app: embedded PowerShell/cmd with tabs and history."""
from __future__ import annotations

import os
import shlex

from PySide6.QtCore import Qt, QProcess, QTimer
from PySide6.QtGui import QColor, QFont, QTextCursor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTabWidget, QPlainTextEdit, QLabel,
)

from ..core.theme import theme
from . import app_window


class TerminalPane(QPlainTextEdit):
    def __init__(self, shell):
        super().__init__()
        self.shell = shell
        self.history: list[str] = []
        self._hist_idx = -1
        self._buf = ""
        self.setStyleSheet(
            f"QPlainTextEdit {{ background: rgba(10,10,14,160); border: 1px solid #FFFFFF14;"
            f"border-radius: 12px; font-family: Consolas, 'Cascadia Mono', monospace;"
            f"font-size: 13px; color: {theme.TEXT.name()}; padding: 10px; }}")
        self.setFont(QFont("Consolas", 11))
        self.setUndoRedoEnabled(False)

        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.proc.start("powershell.exe", ["-NoLogo", "-NoExit"])

        self._write("Ambient Terminal  \u00B7  PowerShell\n")

    def _read(self):
        data = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        self._write(data)

    def _write(self, text: str):
        self.moveCursor(QTextCursor.MoveOperation.End)
        self.insertPlainText(text)
        self.ensureCursorVisible()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Return:
            self._buf = self._buf.rstrip("\n")
            self._write("\n")
            if self._buf.strip():
                self.history.append(self._buf)
                self._hist_idx = len(self.history)
                self.proc.write((self._buf + "\n").encode())
            self._buf = ""
            return
        if e.key() == Qt.Key.Key_Up:
            if self.history and self._hist_idx > 0:
                self._hist_idx -= 1
                self._replace_input(self.history[self._hist_idx])
            return
        if e.key() == Qt.Key.Key_Down:
            if self.history and self._hist_idx < len(self.history) - 1:
                self._hist_idx += 1
                self._replace_input(self.history[self._hist_idx])
            else:
                self._replace_input("")
            return
        if e.key() == Qt.Key.Key_Backspace:
            self._buf = self._buf[:-1]
            super().keyPressEvent(e)
            return
        if e.key() == Qt.Key.Key_Left or e.key() == Qt.Key.Key_Right or e.key() == Qt.Key.Key_Home or e.key() == Qt.Key.Key_End:
            super().keyPressEvent(e)
            return
        if e.key() == Qt.Key.Key_C and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.copy()
            return
        if e.key() == Qt.Key.Key_V and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.paste()
            return
        if e.text():
            self._buf += e.text()
        super().keyPressEvent(e)

    def _replace_input(self, text: str):
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        self._buf = text
        cursor.insertText(text)
        self.setTextCursor(cursor)

    def _finished(self):
        self._write("\n[process ended]")

    def closeEvent(self, e):
        try:
            self.proc.terminate()
            if not self.proc.waitForFinished(1000):
                self.proc.kill()
        except Exception:
            pass
        super().closeEvent(e)


class TerminalApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "terminal", "Terminal", 820, 540, "\u203A_")
        self.win = self.window
        body = self.window.body_layout
        body.setContentsMargins(12, 4, 12, 12)

        bar = QHBoxLayout()
        self.new_btn = QPushButton("\u002B")
        self.new_btn.setProperty("flat", True)
        self.new_btn.setFixedSize(30, 30)
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._new_tab)
        bar.addWidget(self.new_btn)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(lambda i: self._close_tab(i))
        bar.addWidget(self.tabs, 1)
        body.addLayout(bar)
        self._new_tab()

    def _new_tab(self):
        pane = TerminalPane(self.window)
        self.tabs.addTab(pane, f"Terminal {self.tabs.count() + 1}")
        self.tabs.setCurrentWidget(pane)

    def _close_tab(self, idx):
        w = self.tabs.widget(idx)
        if hasattr(w, "proc"):
            try:
                w.proc.terminate()
            except Exception:
                pass
        self.tabs.removeTab(idx)
