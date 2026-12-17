"""App-wide signal bus (decouples modules from the shell)."""
from PySide6.QtCore import QObject, Signal


class Events(QObject):
    open_app = Signal(str, dict)          # app_id, params
    close_app = Signal(str)
    toggle_app = Signal(str)
    toggle_launcher = Signal()
    toggle_sidebar = Signal()
    toggle_ai = Signal()
    toggle_dashboard = Signal()
    toggle_focus = Signal()
    toast = Signal(str, str)              # message, kind
    shortcut_pressed = Signal(str)        # canonical hotkey id
    launcher_query = Signal(str)          # open launcher with query
    open_settings_page = Signal(str)
    screenshot_area = Signal()
    screenshot_window = Signal()
    workspace_changed = Signal(str)
    settings_changed = Signal()


events = Events()
