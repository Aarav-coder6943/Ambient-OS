"""Ambient OS — entry point."""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QFont
from PySide6.QtWidgets import QApplication, QWidget

from ambient.core.config import init_schema, config
from ambient.core.theme import theme
from ambient.core.hotkeys import hotkeys, apply_hotkey_prefs
from ambient.core.events import events
from ambient.ui.shell import Shell, register_app
from ambient.ui.toasts import ToastHost
from ambient.ui.launcher import create_launcher

# ---- services
from ambient.services.clipboard import ClipboardService
from ambient.services.system import SystemMonitor

# ---- apps
from ambient.apps import (
    files, notes, tasks_calendar, calculator, terminal, music, ai,
    clipboard_app, monitor, settings_app, camera, browser, focus,
)


def register_all_apps():
    register_app("files", lambda s: files.FilesApp(s).window, "Files")
    register_app("notes", lambda s: notes.NotesApp(s).window, "Notes")
    register_app("tasks", lambda s: tasks_calendar.TasksApp(s).window, "Tasks")
    register_app("calendar", lambda s: tasks_calendar.CalendarApp(s).window, "Calendar")
    register_app("calculator", lambda s: calculator.CalculatorApp(s).window, "Calculator")
    register_app("terminal", lambda s: terminal.TerminalApp(s).window, "Terminal")
    register_app("music", lambda s: music.MusicApp(s).window, "Music")
    register_app("ai", lambda s: ai.AIApp(s).window, "AI Assistant")
    register_app("clipboard", lambda s: clipboard_app.ClipboardApp(s).window, "Clipboard")
    register_app("monitor", lambda s: monitor.MonitorApp(s).window, "System Monitor")
    register_app("settings", lambda s: settings_app.SettingsApp(s).window, "Settings")
    register_app("camera", lambda s: camera.CameraApp(s).window, "Webcam")
    register_app("browser", lambda s: browser.BrowserApp(s).window, "Browser")


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("AmbientOS")
    app.setOrganizationName("AmbientOS")

    font = QFont(theme.font_family)
    font.setPointSizeF(10.2)
    app.setFont(font)
    app.setStyle("Fusion")

    init_schema()

    # seed quotes
    conn = None
    try:
        from ambient.core.config import db
        if db("notes").execute("SELECT COUNT(*) c FROM quotes").fetchone()["c"] == 0:
            quotes = [
                ("The best way to predict the future is to invent it.", "Alan Kay"),
                ("Simplicity is the ultimate sophistication.", "Leonardo da Vinci"),
                ("Design is not just what it looks like. It's how it works.", "Steve Jobs"),
                ("Stay hungry, stay foolish.", "Steve Jobs"),
                ("Good design is obvious. Great design is transparent.", "Joe Sparano"),
                ("The details are not the details. They make the design.", "Charles Eames"),
                ("Less, but better.", "Dieter Rams"),
                ("You can't connect the dots looking forward.", "Steve Jobs"),
                ("Creativity is intelligence having fun.", "Albert Einstein"),
                ("In the middle of difficulty lies opportunity.", "Albert Einstein"),
            ]
            db("notes").executemany("INSERT INTO quotes (text, author) VALUES (?, ?)", quotes)
            db("notes").commit()
    except Exception:
        pass

    register_all_apps()

    shell = Shell()
    shell.show()

    create_launcher(shell)
    toasts = ToastHost(shell)
    toasts.show()
    events.toast.connect(toasts.show_toast)

    # native global hotkeys
    hwnd = int(shell.winId())
    hotkeys.attach(hwnd)
    apply_hotkey_prefs()
    app.installNativeEventFilter(hotkeys)

    # services
    monitor = SystemMonitor()
    clip = ClipboardService(app)
    shell.monitor_service = monitor
    shell.clipboard_service = clip

    events.toast.emit(f"Ambient OS \u00B7 Ctrl+Space", "info")

    import os
    autoquit = os.environ.get("AMBIENT_AUTOQUIT_MS")
    if autoquit:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(int(autoquit), app.quit)

    code = app.exec()
    monitor.stop()
    clip.stop()
    return code


if __name__ == "__main__":
    sys.exit(main())
