"""Native Windows effects: acrylic blur (DWM), rounded corners, click-through helpers."""
from __future__ import annotations

import ctypes
import sys

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWM_SYSTEMBACKDROP_TYPE = {1: "AUTO", 2: "MAINWINDOW", 3: "TRANSIENT", 4: "TABBEDWINDOW"}
# 2 = Mica, 3 = Acrylic, 4 = Tabbed (Mica Alt)


def set_corner_rounding(hwnd: int, rounded: int = 2):
    """rounded: 0 default, 1 don't round, 2 round."""
    try:
        val = ctypes.c_int(rounded)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(val), 4)
    except Exception:
        pass


def set_acrylic(hwnd: int, enabled: bool = True):
    """Best-effort acrylic via DWM system backdrop. Falls back silently."""
    if sys.platform != "win32":
        return False
    try:
        if hasattr(dwmapi, "DwmSetWindowAttribute"):
            value = ctypes.c_int(DWM_SYSTEMBACKDROP_TYPE["TRANSIENT"] if enabled else DWM_SYSTEMBACKDROP_TYPE["AUTO"])
            hr = dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(value), 4)
            if hr == 0:
                return True
    except Exception:
        pass
    try:  # legacy fallback (Windows 10 acrylic)
        class WCA_ACCENT:
            pass
        ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
        class ACCENTPOLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_uint), ("AccentFlags", ctypes.c_uint),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_uint)]
        class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]
        accent = ACCENTPOLICY()
        accent.AccentState = ACCENT_ENABLE_ACRYLICBLURBEHIND
        accent.AccentFlags = 2
        accent.GradientColor = 0xCC0D0D0F
        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = 19
        data.SizeOfData = ctypes.sizeof(accent)
        data.Data = ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p)
        user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
        return True
    except Exception:
        return False


def set_mica(hwnd: int, enabled: bool = True):
    try:
        value = ctypes.c_int(DWM_SYSTEMBACKDROP_TYPE["MAINWINDOW"] if enabled else DWM_SYSTEMBACKDROP_TYPE["AUTO"])
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(value), 4)
    except Exception:
        pass


def is_on_main_display(x: int, y: int, w: int, h: int, max_w: int, max_h: int) -> bool:
    return 0 <= x < max_w and 0 <= y < max_h and w <= max_w and h <= max_h
