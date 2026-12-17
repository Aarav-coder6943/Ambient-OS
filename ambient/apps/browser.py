"""Browser panel: QtWebEngine if available, else a simple internal fallback."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QTabWidget, QLabel,
)

from ..core.theme import theme
from ..core.config import db
from . import app_window

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEngineSettings
    HAS_WEB = True
except Exception:
    HAS_WEB = False


class BrowserApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "browser", "Browser", 960, 620, "\u25C6", accent=QColor("#7FD1FF"))
        self.win = self.window
        body = self.window.body_layout
        self._db = db("browser")

        bar = QHBoxLayout()
        self.back = QPushButton("\u2190")
        self.fwd = QPushButton("\u2192")
        for b in (self.back, self.fwd):
            b.setProperty("flat", True)
            b.setFixedSize(30, 30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back.clicked.connect(self._go_back)
        self.fwd.clicked.connect(self._go_forward)
        bar.addWidget(self.back)
        bar.addWidget(self.fwd)

        self.url = QLineEdit()
        self.url.setPlaceholderText("Enter address\u2026")
        self.url.returnPressed.connect(self._navigate)
        bar.addWidget(self.url, 1)

        self.bookmark_btn = QPushButton("\u2606")
        self.bookmark_btn.setProperty("flat", True)
        self.bookmark_btn.setFixedSize(30, 30)
        self.bookmark_btn.setToolTip("Bookmark")
        self.bookmark_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bookmark_btn.clicked.connect(self._bookmark)
        bar.addWidget(self.bookmark_btn)
        body.addLayout(bar)

        if HAS_WEB:
            self.tabs = QTabWidget()
            self.tabs.setDocumentMode(True)
            self.tabs.setTabsClosable(True)
            self.tabs.tabCloseRequested.connect(lambda i: self.tabs.removeTab(i))
            self.tabs.currentChanged.connect(self._sync_url)
            body.addWidget(self.tabs, 1)
            self._new_tab("https://www.bing.com")
        else:
            lbl = QLabel(
                "QtWebEngine is not available in this PySide6 build.\n\n"
                "Install the full PySide6 (including QtWebEngine) for an embedded browser.\n"
                "`pip install PySide6 PySide6-Addons`")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 14px; background: transparent;")
            body.addWidget(lbl, 1)

    def _new_tab(self, url: str = "https://www.bing.com"):
        view = QWebEngineView()
        view.setUrl(QUrl(url))
        i = self.tabs.addTab(view, "New tab")
        self.tabs.setCurrentIndex(i)
        self.url.setText(url)
        return view

    def _navigate(self):
        text = self.url.text().strip()
        if not text:
            return
        if " " in text and "." not in text:
            text = "https://www.bing.com/search?q=" + text.replace(" ", "+")
        elif "." not in text:
            text = "https://www." + text
        elif not text.startswith("http"):
            text = "https://" + text
        view = self.tabs.currentWidget()
        view.setUrl(QUrl(text))
        self._db.execute("INSERT OR IGNORE INTO history (title, url, visited) VALUES (?, ?, ?)",
                         (text, text, time.time()))
        self._db.execute("UPDATE history SET visited=? WHERE url=?", (time.time(), text))
        self._db.commit()

    def _sync_url(self):
        view = self.tabs.currentWidget()
        if view:
            self.url.setText(view.url().toString())

    def _go_back(self):
        view = self.tabs.currentWidget()
        if view:
            view.back()

    def _go_forward(self):
        view = self.tabs.currentWidget()
        if view:
            view.forward()

    def _bookmark(self):
        view = self.tabs.currentWidget()
        if view:
            title = view.title() or "Untitled"
            url = view.url().toString()
            self._db.execute("INSERT OR IGNORE INTO bookmarks (title, url, created) VALUES (?, ?, ?)",
                             (title, url, time.time()))
            self._db.commit()

    def apply_params(self, params: dict):
        if "url" in params and HAS_WEB:
            self._new_tab(params["url"])
