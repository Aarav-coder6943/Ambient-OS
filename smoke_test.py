"""Smoke test: build every app without crashing, then exit."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ambient.core.config import init_schema
from ambient.core.theme import theme
from ambient.ui.shell import Shell, register_app
from ambient.ui.launcher import create_launcher
from ambient.ui.toasts import ToastHost

from ambient.apps import files, notes, tasks_calendar, calculator, terminal, music, ai, clipboard_app, monitor, settings_app, camera, browser

errors = []


def tryit(name, fn):
    try:
        fn()
        print(f"  OK   {name}")
    except Exception as e:
        import traceback
        errors.append((name, e))
        traceback.print_exc()


app = QApplication(sys.argv)
app.setStyle("Fusion")
init_schema()

register_app("files", lambda s: files.FilesApp(s).window, "Files")
register_app("notes", lambda s: notes.NotesApp(s).window, "Notes")
register_app("tasks", lambda s: tasks_calendar.TasksApp(s).window, "Tasks")
register_app("calendar", lambda s: tasks_calendar.CalendarApp(s).window, "Calendar")
register_app("calculator", lambda s: calculator.CalculatorApp(s).window, "Calculator")
register_app("terminal", lambda s: terminal.TerminalApp(s).window, "Terminal")
register_app("music", lambda s: music.MusicApp(s).window, "Music")
register_app("ai", lambda s: ai.AIApp(s).window, "AI")
register_app("clipboard", lambda s: clipboard_app.ClipboardApp(s).window, "Clipboard")
register_app("monitor", lambda s: monitor.MonitorApp(s).window, "Monitor")
register_app("settings", lambda s: settings_app.SettingsApp(s).window, "Settings")
register_app("camera", lambda s: camera.CameraApp(s).window, "Camera")
register_app("browser", lambda s: browser.BrowserApp(s).window, "Browser")

shell = Shell()
shell.show()
create_launcher(shell)
ToastHost(shell).show()

tryit("shell", lambda: None)


def build_all():
    tryit("files", lambda: shell.open_app("files", {}))
    tryit("notes", lambda: shell.open_app("notes", {}))
    tryit("tasks", lambda: shell.open_app("tasks", {}))
    tryit("calendar", lambda: shell.open_app("calendar", {}))
    tryit("calculator", lambda: shell.open_app("calculator", {}))
    tryit("terminal", lambda: shell.open_app("terminal", {}))
    tryit("music", lambda: shell.open_app("music", {}))
    tryit("ai", lambda: shell.open_app("ai", {}))
    tryit("clipboard", lambda: shell.open_app("clipboard", {}))
    tryit("monitor", lambda: shell.open_app("monitor", {}))
    tryit("settings", lambda: shell.open_app("settings", {}))
    tryit("camera", lambda: shell.open_app("camera", {}))
    tryit("browser", lambda: shell.open_app("browser", {}))
    tryit("launcher", lambda: shell.toggle_launcher())
    tryit("focus", lambda: __import__("ambient.apps.focus", fromlist=["FocusOverlay"]).FocusOverlay.open(shell))
    tryit("sidebar", lambda: shell.toggle_sidebar())
    print("\nDONE, errors:", len(errors))
    if errors:
        sys.exit(1)
    sys.exit(0)


QTimer.singleShot(600, build_all)
QTimer.singleShot(6000, lambda: sys.exit(1))
sys.exit(app.exec())
