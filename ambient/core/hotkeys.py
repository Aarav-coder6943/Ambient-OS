"""Global hotkeys via RegisterHotKey + native event filter (works while app focused)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, Qt
from PySide6.QtGui import QKeySequence, QKeyEvent, QGuiApplication

from .events import events
from .config import config

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

VK_MAP = {
    "Space": 0x20, "Enter": 0x0D, "Esc": 0x1B, "Tab": 0x09,
    "Backspace": 0x08, "Delete": 0x2E, "Insert": 0x2D, "Home": 0x24,
    "End": 0x23, "PageUp": 0x21, "PageDown": 0x22, "Up": 0x26, "Down": 0x28,
    "Left": 0x25, "Right": 0x27, "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73,
    "F5": 0x74, "F6": 0x75, "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79,
    "F11": 0x7A, "F12": 0x7B, "Oem_3": 0xC0, "Oem_1": 0xBA, "Oem_2": 0xBF,
    "Oem_4": 0xDB, "Oem_5": 0xDC, "Oem_6": 0xDD, "Oem_7": 0xDE, "Oem_comma": 0xBC,
    "Oem_period": 0xBE, "Oem_minus": 0xBD, "Oem_plus": 0xBB,
}


def _comb(key, *mods):
    """Build an int key sequence the old-fashioned way (mods<<24 | key)."""
    m = 0
    for mod in mods:
        m |= int(mod.value)
    return m | int(key.value)


# Default shortcut assignments (id -> int key sequence)
DEFAULT_SHORTCUTS = {
    "launcher": _comb(Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier),
    "terminal": _comb(Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier),
    "notes": _comb(Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier),
    "ai": _comb(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier),
    "dashboard": _comb(Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier),
    "screenshot": _comb(Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier),
    "clipboard": _comb(Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier),
}


class HotkeyFilter(QAbstractNativeEventFilter):
    """Listens for registered Windows hotkeys and routes to the signal bus."""

    def __init__(self):
        super().__init__()
        self._ids: dict[int, str] = {}
        self._next_id = 0xB000
        self.hwnd = None

    def attach(self, hwnd: int):
        self.hwnd = hwnd
        self._register_all()

    def _register_all(self):
        if self.hwnd is None:
            return
        for name, seq in DEFAULT_SHORTCUTS.items():
            self.register(name, seq)

    def register(self, name: str, seq: int):
        if self.hwnd is None or name in self._ids.values():
            return
        mods, vk = self._decompose(seq)
        if vk == 0:
            return
        self._next_id += 1
        ok = ctypes.windll.user32.RegisterHotKey(self.hwnd, self._next_id, mods, vk)
        if ok:
            self._ids[self._next_id] = name

    def unregister(self, name: str):
        for hid, nm in list(self._ids.items()):
            if nm == name:
                ctypes.windll.user32.UnregisterHotKey(self.hwnd, hid)
                del self._ids[hid]

    @staticmethod
    def _decompose(seq: int) -> tuple[int, int]:
        CTRL = int(Qt.KeyboardModifier.ControlModifier.value)
        ALT = int(Qt.KeyboardModifier.AltModifier.value)
        SHIFT = int(Qt.KeyboardModifier.ShiftModifier.value)
        META = int(Qt.KeyboardModifier.MetaModifier.value)
        mods = 0
        if seq & CTRL:
            mods |= MOD_CONTROL
        if seq & ALT:
            mods |= MOD_ALT
        if seq & SHIFT:
            mods |= MOD_SHIFT
        if seq & META:
            mods |= MOD_WIN
        key = seq & 0x01FFFFFF
        if Qt.Key.Key_A.value <= key <= Qt.Key.Key_Z.value:
            vk = key - Qt.Key.Key_A.value + ord("A")
        elif Qt.Key.Key_0.value <= key <= Qt.Key.Key_0.value + 9:
            vk = key - Qt.Key.Key_0.value + ord("0")
        else:
            name = QKeySequence(seq).toString().split("+")[-1].lower()
            vk = VK_MAP.get(name, 0)
        return mods, vk

    def nativeEventFilter(self, eventType, message):
        if self.hwnd is None:
            return False, 0
        if eventType != "windows_generic_MSG":
            return False, 0
        msg = ctypes.wintypes.MSG.from_address(int(message))
        if msg.message == 0x0312:  # WM_HOTKEY
            name = self._ids.get(int(msg.wParam))
            if name:
                events.shortcut_pressed.emit(name)
                return True, 0
        return False, 0


hotkeys = HotkeyFilter()


def apply_hotkey_prefs():
    """Re-register hotkeys from config (custom keys)."""
    for hid in list(hotkeys._ids):
        ctypes.windll.user32.UnregisterHotKey(hotkeys.hwnd, hid)
    hotkeys._ids.clear()
    for name in DEFAULT_SHORTCUTS:
        keyname = config.get("hotkeys", name) or ""
        seq = DEFAULT_SHORTCUTS[name]
        if keyname:
            try:
                seq = int(QKeySequence(keyname)[0].toCombined())
            except Exception:
                seq = DEFAULT_SHORTCUTS[name]
        hotkeys.register(name, seq)
