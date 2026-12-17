"""Calculator app."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QPushButton, QLabel, QLineEdit,
)

from ..core.theme import theme
from . import app_window

KEYS = [
    "C", "\u00B1", "%", "\u00F7",
    "7", "8", "9", "\u00D7",
    "4", "5", "6", "\u2212",
    "1", "2", "3", "\u002B",
    "0", ".", "\u232B", "=",
]

ACTIONS = {"\u00D7": "*", "\u00F7": "/", "\u2212": "-", "\u002B": "+", "\u00B1": "neg"}


class CalculatorApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "calculator", "Calculator", 340, 480, "\u2211", min_size=(300, 400))
        self.win = self.window
        body = self.window.body_layout
        body.setContentsMargins(12, 6, 12, 12)

        self.display = QLabel("0")
        self.display.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.display.setStyleSheet(
            f"color: {theme.TEXT.name()}; font-size: 40px; font-weight: 300; background: transparent;")
        self.display.setMinimumHeight(80)
        body.addWidget(self.display)

        grid = QGridLayout()
        grid.setSpacing(8)
        for i, key in enumerate(KEYS):
            btn = QPushButton(key)
            btn.setFixedSize(64, 52)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if key == "=":
                btn.setProperty("accent", True)
            elif key in ("C", "\u00B1", "%", "\u00F7", "\u00D7", "\u2212", "\u002B", "\u232B"):
                btn.setProperty("flat", True)
            btn.setStyleSheet(
                f"QPushButton {{ font-size: 18px; border-radius: 12px; }}"
                f"QPushButton[accent='true'] {{ background: {theme.accent.name()}; color: white; }}")
            btn.clicked.connect(lambda checked=False, k=key: self._press(k))
            grid.addWidget(btn, i // 4, i % 4)
        body.addLayout(grid)
        self._expr = ""

    def _press(self, key: str):
        if key == "C":
            self._expr = ""
        elif key == "\u232B":
            self._expr = self._expr[:-1]
        elif key == "=":
            try:
                result = eval(self._expr.replace("\u00D7", "*").replace("\u00F7", "/").replace("\u2212", "-").replace("\u002B", "+"), {"__builtins__": {}}, {})
                self.display.setText(str(round(result, 8)))
                self._expr = str(result)
            except Exception:
                self.display.setText("Error")
                self._expr = ""
            return
        elif key == "\u00B1":
            if self._expr.startswith("-"):
                self._expr = self._expr[1:]
            else:
                self._expr = "-" + self._expr
        elif key == "%":
            try:
                val = eval(self._expr, {"__builtins__": {}}, {}) / 100
                self._expr = str(val)
            except Exception:
                pass
        else:
            self._expr += ACTIONS.get(key, key)
        self.display.setText(self._expr or "0")
