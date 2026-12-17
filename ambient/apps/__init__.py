"""Application modules. Each app is a factory returning a FloatingWindow."""
from __future__ import annotations

from ..core.theme import make_icon
from ..ui.floating_window import FloatingWindow


def app_window(shell, app_id, title, width, height, glyph=None, accent=None, **kw) -> FloatingWindow:
    """Standard window constructor with a glyph icon."""
    icon = None
    if glyph:
        try:
            from ..core.theme import theme
            icon = make_icon(glyph, accent, 48)
        except Exception:
            icon = None
    return FloatingWindow(shell, app_id=app_id, title=title, width=width, height=height,
                          icon_pm=icon, **kw)
