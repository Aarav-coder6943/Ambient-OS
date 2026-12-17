"""Clipboard history service (poll-based, no global hooks needed)."""
from __future__ import annotations

import time
import threading

from PySide6.QtCore import QTimer, QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from ..core.config import config, db
from ..core.events import events


class ClipboardService(QObject):
    def __init__(self, app: QApplication):
        super().__init__(app)
        self._last = ""
        self._enabled = bool(config.get("clipboard", "enabled", default=True))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(600)
        events.settings_changed.connect(self._on_settings)

    def _on_settings(self):
        self._enabled = bool(config.get("clipboard", "enabled", default=True))

    def _poll(self):
        if not self._enabled:
            return
        try:
            cb = QGuiApplication.clipboard()
            mime = cb.mimeData()
            if mime.hasImage():
                img = cb.image()
                if not img.isNull():
                    key = f"img:{img.width()}x{img.height()}"
                    if key != self._last:
                        self._last = key
                        self._save_image(img)
                return
            if mime.hasText():
                text = cb.text().strip()
                if text and text != self._last:
                    self._last = text
                    self._save_text(text)
        except Exception:
            pass

    def _save_text(self, text: str):
        conn = db("clipboard")
        conn.execute("INSERT INTO clipboard (kind, content, created) VALUES ('text', ?, ?)",
                     (text, time.time()))
        conn.commit()
        self._trim()

    def _save_image(self, img):
        import base64, io
        from PySide6.QtCore import QBuffer
        buf = QBuffer()
        buf.open(QBuffer.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        conn = db("clipboard")
        conn.execute("INSERT INTO clipboard (kind, content, created) VALUES ('image', ?, ?)",
                     (bytes(buf.data().toBase64()).decode(), time.time()))
        conn.commit()
        self._trim()

    def _trim(self):
        max_items = int(config.get("clipboard", "max_items", default=100))
        conn = db("clipboard")
        conn.execute(
            "DELETE FROM clipboard WHERE id NOT IN (SELECT id FROM clipboard ORDER BY created DESC LIMIT ?) AND pinned=0",
            (max_items,))
        conn.commit()

    def stop(self):
        self._timer.stop()
