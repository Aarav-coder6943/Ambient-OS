"""Modern file explorer: tabs, favorites, previews, search, drag & drop."""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap, QImageReader, QPainter, QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTabWidget,
    QTreeWidget, QTreeWidgetItem, QSplitter, QStackedWidget, QScrollArea, QFileIconProvider,
    QMenu, QApplication, QProgressBar,
)

from ..core.theme import theme
from . import app_window

PREVIEW_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".svg"}
CODE_TYPES = {".py", ".js", ".ts", ".json", ".md", ".txt", ".html", ".css", ".cpp", ".h", ".c",
              ".rs", ".go", ".java", ".yaml", ".yml", ".toml", ".ini", ".xml", ".sh", ".bat", ".sql"}
VIDEO_TYPES = {".mp4", ".webm", ".mkv", ".mov", ".avi"}


class PreviewPane(QStackedWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.image_lbl = QLabel("No preview")
        self.image_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 13px; background: transparent;")
        self.code_view = QLabel("")
        self.code_view.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.code_view.setWordWrap(False)
        self.code_view.setStyleSheet(
            f"color: {theme.TEXT_DIM.name()}; font-size: 12px; background: rgba(10,10,14,150);"
            f"padding: 10px; border-radius: 10px; font-family: Consolas;")
        self.placeholder = QLabel("Select a file to preview")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; background: transparent;")
        self.addWidget(self.placeholder)
        self.addWidget(self.image_lbl)
        self.addWidget(self.code_view)
        self.setStyleSheet("background: transparent;")

    def show_file(self, path: Path):
        suffix = path.suffix.lower()
        if suffix in PREVIEW_TYPES:
            pm = QPixmap(str(path))
            if not pm.isNull():
                scaled = pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.image_lbl.setPixmap(scaled)
                self.setCurrentWidget(self.image_lbl)
                return
        if suffix in CODE_TYPES:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
                self.code_view.setText(f"// {path.name}  ({len(text.splitlines())} lines)\n\n" + text[:20000])
                self.setCurrentWidget(self.code_view)
                return
            except Exception:
                pass
        self.setCurrentWidget(self.placeholder)


class FilesApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "files", "Files", 900, 580, "\U0001F5C1")
        self.win = self.window
        body = self.window.body_layout
        self._favorites = [str(Path.home() / "Desktop"), str(Path.home() / "Documents"),
                           str(Path.home() / "Downloads"), str(Path.home() / "Pictures")]
        self._history: list[Path] = []

        # toolbar
        bar = QHBoxLayout()
        self.back_btn = QPushButton("\u2190")
        self.fwd_btn = QPushButton("\u2192")
        for b in (self.back_btn, self.fwd_btn):
            b.setProperty("flat", True)
            b.setFixedSize(30, 30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self._back)
        self.fwd_btn.clicked.connect(self._forward)
        bar.addWidget(self.back_btn)
        bar.addWidget(self.fwd_btn)

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Path\u2026")
        self.path_edit.returnPressed.connect(lambda: self.navigate(Path(self.path_edit.text())))
        bar.addWidget(self.path_edit, 1)

        self.search = QLineEdit()
        self.search.setPlaceholderText("\u2315 Search")
        self.search.setFixedWidth(200)
        self.search.textChanged.connect(self._on_search)
        bar.addWidget(self.search)

        self.home_btn = QPushButton("\u2302")
        self.home_btn.setProperty("flat", True)
        self.home_btn.setFixedSize(30, 30)
        self.home_btn.clicked.connect(lambda: self.navigate(Path.home()))
        bar.addWidget(self.home_btn)
        body.addLayout(bar)

        # main split
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(2)
        split.setStyleSheet("QSplitter::handle { background: #FFFFFF14; }")

        # favorites sidebar
        fav_widget = QWidget()
        fav_lay = QVBoxLayout(fav_widget)
        fav_lay.setContentsMargins(0, 4, 0, 0)
        fav_lay.setSpacing(2)
        fav_title = QLabel("FAVORITES")
        fav_title.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 10px; font-weight: 700; padding: 4px 10px; background: transparent;")
        fav_lay.addWidget(fav_title)
        self.fav_list = QTreeWidget()
        self.fav_list.setHeaderHidden(True)
        self.fav_list.setFixedWidth(170)
        self.fav_list.setIndentation(0)
        self.fav_list.setStyleSheet("QTreeWidget { background: transparent; border: none; }")
        self._rebuild_favorites()
        self.fav_list.itemClicked.connect(self._fav_clicked)
        fav_lay.addWidget(self.fav_list)
        fav_lay.addStretch(1)

        # file tree
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Size", "Modified"])
        self.tree.setColumnWidth(0, 360)
        self.tree.setColumnWidth(1, 80)
        self.tree.setColumnWidth(2, 150)
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(False)
        self.tree.setStyleSheet(
            f"QTreeWidget {{ background: rgba(14,14,18,170); border: 1px solid #FFFFFF14; border-radius: 12px; }}"
            f"QTreeWidget::item {{ padding: 4px 6px; border-radius: 6px; }}"
            f"QTreeWidget::item:selected {{ background: {theme.accent.name()}2E; }}")
        self.tree.itemDoubleClicked.connect(self._item_double)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDropIndicatorShown(True)

        split.addWidget(fav_widget)
        split.addWidget(self.tree)
        split.addWidget(PreviewPane())

        body.addWidget(split, 1)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; padding-left: 4px; background: transparent;")
        body.addWidget(self.status)

        self.navigate(Path.home())
        self.path_edit.setFocus()

    # ------------------------------------------------------------------ nav
    def navigate(self, path: Path):
        path = path.expanduser()
        if not path.exists():
            self.status.setText("Path not found")
            return
        self._history.append(path)
        self._render_dir(path)
        self.path_edit.setText(str(path))

    def _render_dir(self, path: Path):
        self.tree.clear()
        try:
            entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            entries = []
        for p in entries:
            try:
                name = p.name or str(p)
                if p.is_dir():
                    item = QTreeWidgetItem(["📁 " + name, "", time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))])
                    item.setData(0, Qt.ItemDataRole.UserRole, str(p))
                    item.setData(0, Qt.ItemDataRole.ForegroundRole, QColor(theme.TEXT))
                else:
                    sz = p.stat().st_size
                    item = QTreeWidgetItem(["📄 " + name, _human(sz), time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))])
                    item.setData(0, Qt.ItemDataRole.UserRole, str(p))
                    item.setData(0, Qt.ItemDataRole.ForegroundRole, QColor(theme.TEXT_DIM))
                self.tree.addTopLevelItem(item)
            except Exception:
                continue
        self.status.setText(f"{len(entries)} items \u00B7 {path}")

    def _item_double(self, item, col):
        p = Path(item.data(0, Qt.ItemDataRole.UserRole))
        if p.is_dir():
            self.navigate(p)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def _fav_clicked(self, item):
        p = item.data(0, Qt.ItemDataRole.UserRole)
        if p:
            self.navigate(Path(p))

    def _rebuild_favorites(self):
        self.fav_list.clear()
        for fav in self._favorites:
            it = QTreeWidgetItem([Path(fav).name if Path(fav) != Path.home() else "Home"])
            it.setData(0, Qt.ItemDataRole.UserRole, fav)
            it.setData(0, Qt.ItemDataRole.ForegroundRole, QColor(theme.TEXT_DIM))
            self.fav_list.addTopLevelItem(it)

    def _back(self):
        if len(self._history) > 1:
            self._history.pop()
            self._render_dir(self._history[-1])
            self.path_edit.setText(str(self._history[-1]))

    def _forward(self):
        pass

    def _on_search(self, text: str):
        q = text.strip().lower()
        if not q:
            if self._history:
                self._render_dir(self._history[-1])
            return
        root = self._history[-1] if self._history else Path.home()
        self.tree.clear()
        count = 0
        for p in root.rglob("*"):
            if count > 200:
                break
            try:
                if q in p.name.lower():
                    it = QTreeWidgetItem(["📄 " + p.name])
                    it.setData(0, Qt.ItemDataRole.UserRole, str(p))
                    it.setData(0, Qt.ItemDataRole.ForegroundRole, QColor(theme.TEXT_DIM))
                    self.tree.addTopLevelItem(it)
                    count += 1
            except Exception:
                continue
        self.status.setText(f"{count} results")

    def _context_menu(self, pos):
        item = self.tree.itemAt(pos)
        menu = QMenu(self.window)
        if item:
            path = Path(item.data(0, Qt.ItemDataRole.UserRole))
            menu.addAction("Open", lambda: self._item_double(item, 0))
            menu.addAction("Open in Explorer", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))))
            menu.addAction("Copy path", lambda: QApplication.clipboard().setText(str(path)))
            menu.addAction("Rename\u2026", lambda: self._rename(path))
            menu.addAction("Delete", lambda: self._delete(path))
            if path.is_file():
                menu.addAction("Add to Favorites", lambda: self._add_fav(str(path.parent)))
        else:
            menu.addAction("New folder", lambda: self._new_folder())
            menu.addAction("Refresh", lambda: self._refresh())
        menu.exec(self.tree.mapToGlobal(pos))

    def _rename(self, path: Path):
        import PySide6.QtWidgets as qtw
        new, ok = qtw.QInputDialog.getText(self.window, "Rename", "New name:", text=path.name)
        if ok and new:
            path.rename(path.parent / new)
            self._refresh()

    def _delete(self, path: Path):
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            self._refresh()
        except Exception:
            pass

    def _new_folder(self):
        root = self._history[-1] if self._history else Path.home()
        (root / "New Folder").mkdir(exist_ok=True)
        self._refresh()

    def _refresh(self):
        if self._history:
            self._render_dir(self._history[-1])

    def _add_fav(self, path: str):
        if path not in self._favorites:
            self._favorites.append(path)
            self._rebuild_favorites()


def _human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def create(shell) -> FilesApp:
    return FilesApp(shell)
