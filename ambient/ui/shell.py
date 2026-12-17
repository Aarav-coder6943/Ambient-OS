"""Main fullscreen shell: wallpaper, workspace, app registry, status bar."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, QTime, QDate, QRect
from PySide6.QtGui import QScreen, QColor, QPainter, QPixmap, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget, QPushButton, QGraphicsOpacityEffect,
)

from ..core import events, theme as theme_mod, config
from ..core.theme import Theme, theme, Wallpaper
from ..core.effects import set_acrylic, set_corner_rounding
from .floating_window import FloatingWindow, SnapIndicator

APP_REGISTRY: dict[str, dict] = {}


def register_app(app_id: str, factory, title: str, icon_pm=None, default_size=(760, 520)):
    """Register a windowed app factory with the shell."""
    APP_REGISTRY[app_id] = {
        "factory": factory, "title": title, "icon": icon_pm, "size": default_size,
    }


class StatusBar(QWidget):
    def __init__(self, shell):
        super().__init__(shell)
        self.shell = shell
        self.setFixedHeight(44)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 4, 16, 4)
        lay.setSpacing(8)

        self.brand = QLabel("  Ambient")
        self.brand.setStyleSheet(
            f"color: {theme.TEXT.name()}; font-size: 13px; font-weight: 700; letter-spacing: 1px;")
        self.brand.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.brand)

        self.search_btn = QPushButton("  \u2318  Search anything\u2026   ")
        self.search_btn.setProperty("flat", True)
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_btn.clicked.connect(events.toggle_launcher.emit)
        self.search_btn.setStyleSheet(
            f"QPushButton {{ background: #FFFFFF10; border: 1px solid #FFFFFF1F; border-radius: 18px;"
            f"color: {theme.TEXT_FAINT.name()}; padding: 4px 12px; font-size: 12px; }}"
            f"QPushButton:hover {{ background: #FFFFFF18; color: {theme.TEXT_DIM.name()}; }}")
        lay.addWidget(self.search_btn)

        self.workspace_label = QLabel("")
        self.workspace_label.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px;")
        lay.addWidget(self.workspace_label)

        lay.addStretch(1)

        self.clock = QLabel()
        self.clock.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 12px; font-weight: 600;")
        self.clock.setAlignment(Qt.AlignmentFlag.AlignRight)
        lay.addWidget(self.clock)

        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(1000)
        self._tick()

    def _tick(self):
        fmt = config.get("clock", "format") or "%H:%M"
        self.clock.setText(QTime.currentTime().toString(fmt))


class Shell(QWidget):
    def __init__(self, screen: QScreen = None):
        super().__init__()
        self.screen = screen or (QGuiApplication.primaryScreen() if hasattr(self, "screen") else None)
        self.setWindowTitle("Ambient OS")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint if False else Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._apply_screen()
        self.setStyleSheet(theme.qss())

        # layers
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.workspace = QWidget(self)
        self.workspace.setObjectName("workspace")
        root.addWidget(self.workspace, 1)

        self.workspace_stack = QStackedWidget(self.workspace)
        self.workspace_layout = QVBoxLayout(self.workspace)
        self.workspace_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace_layout.addWidget(self.workspace_stack)

        self.workspaces: dict[str, QWidget] = {}
        self.active_workspace = config.get("workspace") or "default"
        self._make_workspace(self.active_workspace)

        self.status_bar = StatusBar(self)
        root.addWidget(self.status_bar)

        # overlay layers (on top of everything)
        self.snap_indicator = SnapIndicator(self)
        self._open_windows: dict[str, FloatingWindow] = {}

        # wire events
        events.open_app.connect(self.open_app)
        events.close_app.connect(self.close_app)
        events.toggle_app.connect(self.toggle_app)
        events.toggle_launcher.connect(self.toggle_launcher)
        events.toggle_sidebar.connect(self.toggle_sidebar)
        events.toggle_ai.connect(lambda: self.toggle_app("ai"))
        events.toggle_dashboard.connect(lambda: self.toggle_app("dashboard"))
        events.shortcut_pressed.connect(self._on_shortcut)
        theme.changed.connect(self._on_theme_changed)
        events.workspace_changed.connect(self.set_workspace)
        events.open_settings_page.connect(lambda page: self.open_app("settings", {"page": page}))
        events.settings_changed.connect(self._on_settings_changed)

        # acrylic
        self._after_show()

    # ---------------------------------------------------------------- screen
    def _apply_screen(self):
        scr = self.screen or (self.window().screen() if self.window() else None)
        g = scr.geometry() if scr else QRect(0, 0, 1920, 1080)
        self.setGeometry(g)
        self.setFixedSize(g.size())

    def _after_show(self):
        QTimer.singleShot(80, lambda: self._apply_native_effects())

    def _apply_native_effects(self):
        hwnd = int(self.winId())
        set_acrylic(hwnd, True)
        set_corner_rounding(hwnd, 1)

    # ------------------------------------------------------------ workspaces
    def _make_workspace(self, name: str) -> QWidget:
        ws = QWidget(self.workspace_stack)
        lay = QVBoxLayout(ws)
        lay.setContentsMargins(0, 0, 0, 0)
        ws_lay = QHBoxLayout()
        ws_lay.setContentsMargins(0, 0, 0, 0)
        ws_lay.setSpacing(0)
        lay.addLayout(ws_lay)

        from .sidebar import Sidebar
        sidebar = Sidebar(ws)
        ws.sidebar = sidebar
        ws_lay.addWidget(sidebar)

        content = QWidget(ws)
        content.setObjectName("workspaceContent")
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(18, 14, 18, 14)
        c_lay.setSpacing(0)
        ws_lay.addWidget(content, 1)

        from .dashboard import Dashboard
        dashboard = Dashboard(content)
        c_lay.addWidget(dashboard)
        ws.dashboard = dashboard
        ws.content = content

        self.workspace_stack.addWidget(ws)
        self.workspaces[name] = ws
        return ws

    def set_workspace(self, name: str, remember=True):
        if name not in self.workspaces:
            self._make_workspace(name)
        self.workspace_stack.setCurrentWidget(self.workspaces[name])
        self.active_workspace = name
        self.status_bar.workspace_label.setText(name.capitalize())
        if remember:
            config.set("workspace", value=name)

    def get_workspace(self, name: str) -> QWidget:
        return self.workspaces.get(name) or self.workspaces[self.active_workspace]

    # ------------------------------------------------------------- app mgmt
    def open_app(self, app_id: str, params: dict | None = None):
        if app_id in self._open_windows and self._open_windows[app_id] is not None:
            w = self._open_windows[app_id]
            if params and hasattr(w, "apply_params"):
                w.apply_params(params or {})
            w.activate()
            return
        info = APP_REGISTRY.get(app_id)
        if not info:
            return
        w = info["factory"](self)
        if not isinstance(w, FloatingWindow):
            return
        w.setParent(self.workspace_stack.currentWidget() or self.workspace)
        self._open_windows[app_id] = w
        if params and hasattr(w, "apply_params"):
            w.apply_params(params or {})
        w.moved_signal.connect(self._raise_windows)
        w.raise_()

    def close_app(self, app_id: str):
        w = self._open_windows.pop(app_id, None)
        if w:
            w.close()

    def toggle_app(self, app_id: str):
        w = self._open_windows.get(app_id)
        if w and w.isVisible():
            w.hide()
        else:
            self.open_app(app_id)

    def _raise_windows(self):
        for w in self._open_windows.values():
            if w.isVisible() and w._pinned:
                w.raise_()

    def close_floating(self, window):
        for k, v in list(self._open_windows.items()):
            if v is window:
                del self._open_windows[k]
                window.deleteLater()

    # ------------------------------------------------------------- overlays
    def toggle_launcher(self):
        from .launcher import launcher
        launcher.toggle()

    def toggle_sidebar(self):
        ws = self.workspaces[self.active_workspace]
        ws.sidebar.toggle()

    def toggle_focus(self):
        events.toast.emit("Focus mode", "info")

    # ------------------------------------------------------------- shortcuts
    def _on_shortcut(self, name: str):
        if name == "launcher":
            self.toggle_launcher()
        elif name == "terminal":
            self.open_app("terminal")
        elif name == "notes":
            self.open_app("notes")
        elif name == "ai":
            self.open_app("ai")
        elif name == "dashboard":
            self.open_app("dashboard")
        elif name == "screenshot":
            from ..services.screenshot import take_area_screenshot
            take_area_screenshot(self)
        elif name == "clipboard":
            self.open_app("clipboard")

    def _on_theme_changed(self):
        self.setStyleSheet(theme.qss())
        for ws in self.workspaces.values():
            ws.dashboard.refresh_wallpaper()
            if hasattr(ws, "sidebar"):
                ws.sidebar.update_style()
        for w in self._open_windows.values():
            w.update()

    def _on_settings_changed(self):
        for ws in self.workspaces.values():
            ws.dashboard.rebuild()
            ws.dashboard.refresh_wallpaper()

    # ---------------------------------------------------------------- events
    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            events.toggle_launcher() if hasattr(events, "_launcher_open") else None
        super().keyPressEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        self._apply_native_effects()
        self.set_workspace(self.active_workspace, remember=False)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for ws in self.workspaces.values():
            ws.dashboard.refresh_wallpaper()
