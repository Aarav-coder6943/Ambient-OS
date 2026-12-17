"""Theme system: design tokens, wallpaper generation, global stylesheet."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QObject
from PySide6.QtGui import (
    QColor, QLinearGradient, QRadialGradient, QPainter, QFont, QFontDatabase,
    QPixmap, QImage, QBrush, QPen,
)

from .config import config
from .events import events

ACCENTS = {
    "Soft Blue": "#5B9DFF",
    "Ice": "#7FD1FF",
    "Violet": "#8B8CF8",
    "Mint": "#5EE6C8",
    "Amber": "#FFB454",
    "Rose": "#FF7A9E",
    "White": "#F2F5F9",
    "Lime": "#B6E36B",
}


class Theme(QObject):
    changed = Signal()

    BG = QColor("#0D0D0F")
    BG_ELEV = QColor("#121216")
    BG_GLASS = QColor(20, 20, 26, 178)
    BG_SOFT = QColor(30, 30, 38, 120)
    STROKE = QColor(255, 255, 255, 26)
    STROKE_STRONG = QColor(255, 255, 255, 46)
    TEXT = QColor("#EDEFF4")
    TEXT_DIM = QColor("#9BA0AC")
    TEXT_FAINT = QColor("#5C616C")
    ACCENT = QColor("#5B9DFF")
    OK = QColor("#4ADE80")
    WARN = QColor("#FBBF24")
    DANGER = QColor("#F87171")

    def __init__(self):
        super().__init__()
        self.apply_config()

    def apply_config(self):
        self.dark = bool(config.get("theme", "dark"))
        self.accent = QColor(config.get("theme", "accent") or "#5B9DFF")
        self.radius = int(config.get("theme", "rounded") or 14)
        self.font_family = config.get("theme", "font") or "Segoe UI Variable Display"
        self.blur = float(config.get("theme", "blur") or 1.0)
        if not self.font_family.startswith("Segoe UI"):
            QFontDatabase.addApplicationFont(f"C:/Windows/Fonts/{self.font_family}.ttf")
        self.changed.emit()

    # ---- token accessors (usable from stylesheets via dynamic QSS rebuild)
    def qss(self) -> str:
        a = self.accent.name(QColor.HexRgb)
        bg = self.BG.name(QColor.HexRgb)
        fg = self.TEXT.name(QColor.HexRgb)
        dim = self.TEXT_DIM.name(QColor.HexRgb)
        faint = self.TEXT_FAINT.name(QColor.HexRgb)
        glass = self._rgba(self.BG_GLASS)
        soft = self._rgba(self.BG_SOFT)
        stroke = self._rgba(self.STROKE)
        stroke2 = self._rgba(self.STROKE_STRONG)
        r = self.radius
        return f"""
* {{ font-family: "{self.font_family}"; outline: none; }}
QWidget {{ color: {fg}; background: transparent; font-size: 13px; }}
QToolTip {{ background: {glass}; color: {fg}; border: 1px solid {stroke2}; border-radius: {max(6, r-4)}px; padding: 6px 10px; }}

/* ---------- Glass cards ---------- */
.Card {{
    background: {glass};
    border: 1px solid {stroke};
    border-radius: {r}px;
}}
.CardHover {{ border-color: {stroke2}; }}
.CardFocused {{
    border: 1px solid {a}66;
    background: {soft};
}}

/* ---------- Buttons ---------- */
.QPushButton {{
    background: {soft}; border: 1px solid {stroke}; border-radius: {max(7, r-7)}px;
    padding: 7px 16px; color: {fg}; font-weight: 500;
}}
.QPushButton:hover {{ background: #3A3A44E6; border-color: {stroke2}; }}
.QPushButton:pressed {{ background: #2C2C33; }}
.QPushButton:disabled {{ color: {faint}; }}
.QPushButton[accent="true"] {{
    background: {a}; border: none; color: #FFFFFF;
}}
.QPushButton[accent="true"]:hover {{ background: {a}CC; }}
.QPushButton[accent="true"]:pressed {{ background: {a}99; }}
.QPushButton[flat="true"] {{ background: transparent; border: none; }}
.QPushButton[flat="true"]:hover {{ background: {soft}; }}
.QPushButton[round="true"] {{ border-radius: 16px; padding: 6px; min-width: 32px; min-height: 32px; }}

/* ---------- Inputs ---------- */
.QLineEdit, .QTextEdit, .QPlainTextEdit, .QSpinBox, .QComboBox, .QDoubleSpinBox {{
    background: #1A1A21E8; border: 1px solid {stroke}; border-radius: {max(7, r-7)}px;
    padding: 7px 12px; selection-background-color: {a}55;
}}
.QLineEdit:focus, .QTextEdit:focus, .QPlainTextEdit:focus, .QSpinBox:focus, .QComboBox:focus {{
    border: 1px solid {a};
    background: #1D1D26;
}}
.QComboBox::drop-down {{ border: none; width: 26px; }}
.QComboBox::down-arrow {{
    image: none; border-left: 4px solid transparent; border-right: 4px solid transparent;
    border-top: 5px solid {dim}; margin-right: 10px;
}}
.QComboBox QAbstractItemView {{
    background: {glass}; border: 1px solid {stroke2}; border-radius: {r}px;
    padding: 6px; selection-background-color: {a}40; outline: none;
}}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #FFFFFF1F; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #FFFFFF38; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #FFFFFF1F; border-radius: 5px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: #FFFFFF38; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* ---------- Lists / trees ---------- */
.QListWidget, QTreeWidget, QTableView {{
    background: transparent; border: none; outline: none;
}}
.QListWidget::item, QTreeWidget::item {{
    border-radius: {max(7, r-7)}px; padding: 7px 12px; margin: 1px 4px;
}}
.QListWidget::item:hover, QTreeWidget::item:hover {{ background: #FFFFFF12; }}
.QListWidget::item:selected, QTreeWidget::item:selected {{
    background: {a}33; color: {fg}; border-left: 2px solid {a};
}}
QHeaderView::section {{
    background: transparent; color: {dim}; border: none; border-bottom: 1px solid {stroke};
    padding: 6px 10px; font-weight: 600;
}}

/* ---------- Tabs ---------- */
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent; color: {dim}; padding: 8px 16px; margin: 2px 2px;
    border-radius: {max(7, r-7)}px; border: 1px solid transparent;
}}
QTabBar::tab:selected {{ color: {fg}; background: #FFFFFF14; border-color: {stroke}; }}
QTabBar::tab:hover {{ color: {fg}; }}

/* ---------- Sliders ---------- */
QSlider::groove:horizontal {{ height: 4px; background: #FFFFFF1F; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {a}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #FFFFFF;
    border: 2px solid {a};
}}
QSlider::groove:vertical {{ width: 4px; background: #FFFFFF1F; border-radius: 2px; }}
QSlider::sub-page:vertical {{ background: {a}; border-radius: 2px; }}
QSlider::handle:vertical {{
    width: 14px; height: 14px; margin: 0 -5px; border-radius: 7px; background: #FFFFFF;
    border: 2px solid {a};
}}

/* ---------- Checkboxes / radio ---------- */
QCheckBox::indicator {{ width: 17px; height: 17px; border-radius: 5px; border: 1px solid {stroke2}; background: transparent; }}
QCheckBox::indicator:checked {{ background: {a}; border-color: {a}; }}
QCheckBox {{ spacing: 8px; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border-radius: 8px; border: 1px solid {stroke2}; }}
QRadioButton::indicator:checked {{ background: {a}; border: 4px solid #1A1A21E8; }}

/* ---------- Menus ---------- */
QMenu {{
    background: {glass}; border: 1px solid {stroke2}; border-radius: {r}px; padding: 6px;
}}
QMenu::item {{ border-radius: {max(7, r-7)}px; padding: 7px 24px 7px 14px; }}
QMenu::item:selected {{ background: {a}33; }}
QMenu::separator {{ height: 1px; background: {stroke}; margin: 5px 8px; }}

/* ---------- Progress ---------- */
QProgressBar {{
    background: #FFFFFF14; border: none; border-radius: 4px; height: 8px; text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{ background: {a}; border-radius: 4px; }}
QProgressBar::chunk[color="ok"] {{ background: {self.OK.name()}; }}
QProgressBar::chunk[color="warn"] {{ background: {self.WARN.name()}; }}
QProgressBar::chunk[color="danger"] {{ background: {self.DANGER.name()}; }}
"""

    @staticmethod
    def _rgba(c: QColor) -> str:
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"


theme = Theme()


def accent_qcolor() -> QColor:
    return theme.accent


def hsv(a, s, v):
    return QColor.fromHsv(a, s, v)


class Wallpaper:
    """Generates the ambient dark wallpaper (gradient + soft glow)."""

    @staticmethod
    def render(size: tuple[int, int], accent: QColor = None, seed: int = None) -> QPixmap:
        w, h = size
        accent = accent or theme.accent
        img = QImage(w, h, QImage.Format.Format_RGB32)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        g = QLinearGradient(0, 0, w * 0.4, h)
        g.setColorAt(0.0, QColor("#0A0A0C"))
        g.setColorAt(0.55, QColor("#0D0D12"))
        g.setColorAt(1.0, QColor("#111118"))

        rng = random.Random(seed)
        for i in range(3):
            cx = rng.uniform(0.15, 0.85) * w
            cy = rng.uniform(0.15, 0.85) * h
            rad = rng.uniform(0.35, 0.6) * max(w, h)
            alpha = rng.uniform(18, 42)
            col = accent.darker(150) if i > 0 else accent
            col.setAlpha(int(alpha))
            g2 = QRadialGradient(cx, cy, rad)
            g2.setColorAt(0.0, col)
            g2.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(QRectF(0, 0, w, h), QBrush(g2))

        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
        p.end()
        return QPixmap.fromImage(img)


def make_icon(char: str, accent: QColor = None, size: int = 48) -> QPixmap:
    """Material-symbol style glyph icon rendered as rounded tile."""
    accent = accent or theme.accent
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(0, 0, size, size)
    p.setBrush(QBrush(QColor(accent.red(), accent.green(), accent.blue(), 40)))
    p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 110), 1))
    p.drawRoundedRect(rect, size * 0.28, size * 0.28)
    f = QFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.TitleFont))
    f.setPixelSize(int(size * 0.56))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(accent))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, char)
    p.end()
    return pm
