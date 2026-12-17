"""AI assistant: floating chat panel with actions; Ollama-backed when available."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QLineEdit, QPushButton,
    QScrollArea, QFrame, QComboBox, QApplication,
)

from ..core.theme import theme
from ..services import ai_engine
from . import app_window


class Bubble(QWidget):
    """A chat message bubble."""

    def __init__(self, text: str, kind: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 3, 2, 3)
        lay.setSpacing(2)
        who = "You" if kind == "user" else "Ambient AI"
        role = QLabel(who)
        role.setStyleSheet(
            f"color: {theme.accent.name() if kind == 'ai' else theme.TEXT_FAINT.name()}; font-size: 10px;"
            f"font-weight: 700; letter-spacing: 1px; background: transparent; padding-left: 6px;")
        lay.addWidget(role)
        bubble = QLabel(text)
        bubble.setWordWrap(True)
        bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bubble.setStyleSheet(
            f"background: {'#20202A' if kind == 'user' else theme.accent.name() + '22'};"
            f"border: 1px solid {theme.accent.name() + '55' if kind == 'user' else '#FFFFFF14'};"
            f"border-radius: 12px; padding: 10px 14px; font-size: 13px; color: {theme.TEXT.name()}; background-color: transparent;")
        bubble.setStyleSheet(
            f"QLabel {{ background: {'#23232E' if kind == 'user' else '#1B2233'};"
            f"border: 1px solid {'#FFFFFF1F' if kind == 'user' else theme.accent.name() + '44'};"
            f"border-radius: 12px; padding: 10px 14px; font-size: 13px; color: {theme.TEXT.name()}; }}")
        lay.addWidget(bubble)


class AIApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "ai", "AI Assistant", 480, 620, "\u2726", accent=QColor("#8B8CF8"), min_size=(380, 400))
        self.win = self.window
        body = self.window.body_layout

        # model row
        row = QHBoxLayout()
        self.model_combo = QComboBox()
        self.model_combo.setFixedWidth(220)
        row.addWidget(self.model_combo)
        self.online_lbl = QLabel("")
        self.online_lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        row.addWidget(self.online_lbl)
        row.addStretch(1)
        body.addLayout(row)

        # messages
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.msg_box = QWidget()
        self.msg_box.setStyleSheet("background: transparent;")
        self.msg_lay = QVBoxLayout(self.msg_box)
        self.msg_lay.setContentsMargins(6, 6, 6, 6)
        self.msg_lay.setSpacing(6)
        self.msg_lay.addStretch(1)
        self.scroll.setWidget(self.msg_box)
        body.addWidget(self.scroll, 1)

        # actions
        actions = QHBoxLayout()
        actions.setSpacing(6)
        for label in ai_engine.ACTIONS:
            b = QPushButton(label)
            b.setProperty("flat", True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ font-size: 11px; padding: 5px 10px; border-radius: 9px;"
                f"background: #FFFFFF0A; color: {theme.TEXT_DIM.name()}; }}"
                f"QPushButton:hover {{ background: {theme.accent.name()}26; color: {theme.TEXT.name()}; }}")
            b.clicked.connect(lambda checked=False, a=label: self._run_action(a))
            actions.addWidget(b)
        actions.addStretch(1)
        body.addLayout(actions)

        # input
        input_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask anything\u2026")
        self.input.returnPressed.connect(self._send)
        input_row.addWidget(self.input, 1)
        send_btn = QPushButton("\u2191")
        send_btn.setProperty("accent", True)
        send_btn.setFixedSize(36, 36)
        send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        send_btn.clicked.connect(self._send)
        input_row.addWidget(send_btn)
        body.addLayout(input_row)

        self._context: list[dict] = []
        self._check_backend()

        # seed message
        self._add_msg("Hi! I'm your ambient assistant. Ask me anything, summarize a page, or pick a quick action below.", "ai")

    def _check_backend(self):
        if ai_engine.ollama_available():
            models = ai_engine.list_models()
            self.model_combo.addItems(models if models else ["llama3.2"])
            self.online_lbl.setText("\u25CF Local AI")
            self.online_lbl.setStyleSheet(f"color: {theme.OK.name()}; font-size: 11px; background: transparent;")
            self._backend = "ollama"
        else:
            self.model_combo.addItem("Local tools")
            self.online_lbl.setText("Built-in tools")
            self.online_lbl.setStyleSheet(f"color: {theme.WARN.name()}; font-size: 11px; background: transparent;")
            self._backend = "local"

    def _add_msg(self, text: str, kind: str):
        self.msg_lay.insertWidget(self.msg_lay.count() - 1, Bubble(text, kind))
        QTimer.singleShot(10, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))

    def _send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._add_msg(text, "user")
        self._context.append({"role": "user", "content": text})
        if self._backend == "ollama":
            ai_engine.ollama_chat(self.model_combo.currentText(), self._context, self._on_reply)
        else:
            self._local_reply(text)

    def _on_reply(self, reply: str):
        self._add_msg(reply, "ai")
        self._context.append({"role": "assistant", "content": reply})

    def _local_reply(self, text: str):
        lower = text.lower()
        reply = ""
        if any(k in lower for k in ("hello", "hi", "hey")):
            reply = "Hello! How can I help you today?"
        elif "summar" in lower:
            reply = ai_engine.local_summarize(_strip_command(text))
        elif "translate" in lower:
            reply = ("Translation needs an AI model. Install Ollama (ollama.com) and pull a model "
                     "to enable full chat, summarization and translation.")
        elif "note" in lower:
            from ..core.config import db
            import time
            db("notes").execute("INSERT INTO notes (title, content, created, updated) VALUES (?, ?, ?, ?)",
                                ("AI note", _strip_command(text), time.time(), time.time()))
            db("notes").commit()
            reply = "Saved as a note \u2705"
        elif any(k in lower for k in ("code", "script", "python")):
            reply = ai_engine.local_explain_code(text)
        elif any(k in lower for k in ("task", "todo", "add")):
            from ..core.config import db
            import time
            title = _strip_command(text) or "New task"
            db("tasks").execute("INSERT INTO tasks (title, created) VALUES (?, ?)", (title, time.time()))
            db("tasks").commit()
            reply = f"Task added: {title}"
        elif any(k in lower for k in ("who are you", "what can you")):
            reply = ("I'm Ambient AI. I can summarize, rewrite, check grammar, explain code, "
                     "create notes and tasks, and answer questions when a local model (Ollama) is running.")
        else:
            reply = ("I don't have a language model connected right now. Install Ollama and pull "
                     "a model (e.g. `ollama pull llama3.2`) for full answers. I can still help with "
                     "the quick actions above.")
        self._on_reply(reply)

    def _run_action(self, action: str):
        if action not in ai_engine.ACTIONS:
            return
        cb = QApplication.clipboard().text() if hasattr(QApplication, "clipboard") else ""
        import PySide6.QtWidgets as qtw
        text, ok = qtw.QInputDialog.getMultiLineText(self.window, action, "Input text:", cb or "Paste or type text here\u2026")
        if not ok or not text.strip():
            return
        self._add_msg(f"{action}: {text[:120]}{'…' if len(text) > 120 else ''}", "user")
        result = ai_engine.ACTIONS[action](text)
        QTimer.singleShot(120, lambda: self._on_reply(str(result)))


def _strip_command(text: str) -> str:
    for prefix in ("summarize ", "summarise ", "translate ", "note ", "code ", "task "):
        if text.lower().startswith(prefix):
            return text[len(prefix):].strip()
    return text.strip()
