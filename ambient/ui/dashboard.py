"""Dashboard widgets: glass cards rendered on the workspace."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, QTime, QDateTime, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QBrush, QLinearGradient, QPainterPath, QPolygonF
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QGridLayout, QSizePolicy

from ..core.theme import theme
from ..core.config import config
from ..core.events import events

from ..services.system import SystemMonitor


class Card(QFrame):
    """Base glass card."""

    def __init__(self, parent=None, title=""):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setProperty("class", "Card")
        self.title = title
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 18)
        lay.setSpacing(10)
        if title:
            lbl = QLabel(title.upper())
            lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 10px; font-weight: 700; letter-spacing: 1.5px; background: transparent;")
            lay.addWidget(lbl)
        self.content = QWidget(self)
        self.content.setStyleSheet("background: transparent;")
        lay.addWidget(self.content, 1)
        self.lay = lay


# ---------------------------------------------------------------- Clock
class ClockWidget(Card):
    def __init__(self, parent=None):
        super().__init__(parent, "Clock")
        self.time_label = QLabel("--:--")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setStyleSheet(
            f"color: {theme.TEXT.name()}; font-size: 54px; font-weight: 300; background: transparent; letter-spacing: 2px;")
        self.date_label = QLabel("")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_label.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 14px; background: transparent;")
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.addWidget(self.time_label)
        c.addWidget(self.date_label)
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(1000)
        self._tick()

    def _tick(self):
        now = QDateTime.currentDateTime()
        fmt = "%H:%M" if config.get("clock", "24h") else "%I:%M %p"
        if config.get("clock", "seconds"):
            fmt = fmt.replace("%M", "%M:%S")
        self.time_label.setText(now.toString(fmt))
        self.date_label.setText(now.toString("dddd, MMMM d"))


# ---------------------------------------------------------------- World clock
class WorldClockWidget(Card):
    CITIES = [("Local", "localtime"), ("New York", "America/New_York"), ("London", "Europe/London"),
              ("Tokyo", "Asia/Tokyo"), ("Sydney", "Australia/Sydney"), ("Berlin", "Europe/Berlin")]

    def __init__(self, parent=None):
        super().__init__(parent, "World Clock")
        self.rows: dict[str, QLabel] = {}
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(6)
        for city, tz in self.CITIES:
            row = QHBoxLayout()
            city_lbl = QLabel(city)
            city_lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px; background: transparent;")
            time_lbl = QLabel("--:--")
            time_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
            time_lbl.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 12px; font-weight: 600; background: transparent;")
            row.addWidget(city_lbl)
            row.addStretch(1)
            row.addWidget(time_lbl)
            c.addLayout(row)
            self.rows[city] = time_lbl
        self._ticker = QTimer(self)
        self._ticker.timeout.connect(self._tick)
        self._ticker.start(30000)
        self._tick()

    def _tick(self):
        from zoneinfo import ZoneInfo
        from datetime import datetime
        now = QDateTime.currentDateTime().toSecsSinceEpoch()
        for city, tz in self.CITIES:
            lbl = self.rows[city]
            try:
                if tz == "localtime":
                    t = datetime.fromtimestamp(now)
                else:
                    t = datetime.fromtimestamp(now, ZoneInfo(tz))
                lbl.setText(t.strftime("%H:%M"))
            except Exception:
                lbl.setText("--:--")


# ---------------------------------------------------------------- System
class Ring(QWidget):
    """Circular progress gauge."""

    def __init__(self, label, color, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self._label = label
        self._color = QColor(color)
        self._sub = ""
        self.setFixedSize(92, 104)

    def set_value(self, v: float, sub: str = ""):
        self._value = max(0.0, min(1.0, v))
        self._sub = sub
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        rect = QRectF(6, 6, w - 12, w - 12)
        pen_bg = QPen(QColor(255, 255, 255, 18), 5)
        p.setPen(pen_bg)
        p.drawArc(rect, 0, 360 * 16)
        pen = QPen(self._color, 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 90 * 16, -int(self._value * 360 * 16))
        p.setPen(QColor(theme.TEXT))
        f = QFont()
        f.setPixelSize(18)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.drawText(QRectF(0, 34, w, 24), Qt.AlignmentFlag.AlignCenter, f"{int(self._value*100)}%")
        f2 = QFont()
        f2.setPixelSize(10)
        p.setFont(f2)
        p.setPen(QColor(theme.TEXT_FAINT))
        p.drawText(QRectF(0, 58, w, 16), Qt.AlignmentFlag.AlignCenter, self._label)
        if self._sub:
            p.drawText(QRectF(0, 74, w, 14), Qt.AlignmentFlag.AlignCenter, self._sub)


class SystemWidget(Card):
    def __init__(self, parent=None):
        super().__init__(parent, "System")
        grid = QGridLayout(self.content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        self.cpu = Ring("CPU", theme.ACCENT.name())
        self.gpu = Ring("GPU", theme.OK.name())
        self.ram = Ring("RAM", theme.WARN.name())
        self.storage = Ring("Disk", theme.DANGER.name())
        for i, r in enumerate((self.cpu, self.gpu, self.ram, self.storage)):
            grid.addWidget(r, 0, i)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(16)
        self.bat_lbl = QLabel("\u26A1 --")
        self.net_lbl = QLabel("\u21C4 --")
        for lbl in (self.bat_lbl, self.net_lbl):
            lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 11px; background: transparent;")
        stats_row.addWidget(self.bat_lbl)
        stats_row.addWidget(self.net_lbl)
        stats_row.addStretch(1)
        grid.addLayout(stats_row, 1, 0, 1, 4)

        t = QTimer(self)
        t.timeout.connect(self._refresh)
        t.start(2000)
        self._refresh()

    def _refresh(self):
        m = SystemMonitor.instance()
        self.cpu.set_value(m.cpu_usage, f"{m.cpu_temp:.0f}\u00B0C" if m.cpu_temp else "")
        self.gpu.set_value(m.gpu_usage, f"{m.gpu_temp:.0f}\u00B0C" if m.gpu_temp else "")
        self.ram.set_value(m.ram_usage, f"{m.ram_used:.1f} GB")
        self.storage.set_value(m.disk_usage, f"{m.disk_free:.0f} GB free")
        if m.battery is not None:
            self.bat_lbl.setText(f"\u26A1 {m.battery}%")
        else:
            self.bat_lbl.setText("\u26A1 \u00B7\u00B7\u00B7")
        self.net_lbl.setText(f"\u21C4 {m.net_down:.1f} / {m.net_up:.1f} MB/s")


# ---------------------------------------------------------------- Weather
class WeatherWidget(Card):
    def __init__(self, parent=None):
        super().__init__(parent, "Weather")
        from ..services.weather import WeatherService
        self.service = WeatherService()
        self.temp = QLabel("--\u00B0")
        self.temp.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 34px; font-weight: 300; background: transparent;")
        self.desc = QLabel("Fetching\u2026")
        self.desc.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px; background: transparent;")
        self.extra = QLabel("")
        self.extra.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        c = QHBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        left.addWidget(self.temp)
        left.addWidget(self.desc)
        c.addLayout(left, 1)
        right = QVBoxLayout()
        right.setAlignment(Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.extra)
        c.addLayout(right)
        self._load()

    def _load(self):
        self.service.get_forecast(self._apply)

    def _apply(self, data):
        if not data:
            self.desc.setText("Click to set city")
            return
        self.temp.setText(f"{data['temp']:.0f}\u00B0")
        self.desc.setText(f"{data['condition']} \u00B7 {data['city']}")
        self.extra.setText(f"H {data['hi']:.0f}\u00B0  L {data['lo']:.0f}\u00B0\nHumidity {data['humidity']}%")


# ---------------------------------------------------------------- Tasks
class TasksWidget(Card):
    def __init__(self, parent=None):
        super().__init__(parent, "Tasks")
        from ..core.config import db
        self._db = db("tasks")
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(4)
        self.list_box = QVBoxLayout()
        self.list_box.setContentsMargins(0, 0, 0, 0)
        self.list_box.setSpacing(2)
        c.addLayout(self.list_box)
        self._render()
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._render)
        self._refresh_timer.start(30000)

    def _render(self):
        while self.list_box.count():
            item = self.list_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        rows = self._db.execute(
            "SELECT * FROM tasks WHERE done=0 ORDER BY priority DESC LIMIT 6").fetchall()
        for r in rows:
            row = QHBoxLayout()
            btn = QPushButton("\u25CB")
            btn.setProperty("flat", True)
            btn.setFixedSize(22, 22)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip("Complete")
            btn.setStyleSheet(f"QPushButton {{ color: {theme.TEXT_FAINT.name()}; font-size: 15px; }}")
            btn.clicked.connect(lambda checked=False, tid=r["id"]: self._done(tid))
            lbl = QLabel(r["title"])
            lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px; background: transparent;")
            lbl.setWordWrap(True)
            row.addWidget(btn)
            row.addWidget(lbl, 1)
            self.list_box.addLayout(row)
        if not rows:
            lbl = QLabel("All clear \u2714")
            lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 12px; background: transparent;")
            self.list_box.addWidget(lbl)

    def _done(self, tid):
        self._db.execute("UPDATE tasks SET done=1 WHERE id=?", (tid,))
        self._db.commit()
        self._render()


# ---------------------------------------------------------------- Notes
class NotesWidget(Card):
    def __init__(self, parent=None):
        super().__init__(parent, "Notes")
        from ..core.config import db
        self._db = db("notes")
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(2)
        self.box = QVBoxLayout()
        self.box.setContentsMargins(0, 0, 0, 0)
        c.addLayout(self.box)
        self._render()

    def _render(self):
        while self.box.count():
            it = self.box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        rows = self._db.execute("SELECT * FROM notes ORDER BY updated DESC LIMIT 5").fetchall()
        for r in rows:
            lbl = QLabel(r["title"] or "Untitled")
            lbl.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 12px; background: transparent;")
            lbl.setCursor(Qt.CursorShape.PointingHandCursor)
            lbl.mousePressEvent = lambda e, nid=r["id"]: events.open_app.emit("notes", {"id": nid})
            self.box.addWidget(lbl)
        if not rows:
            lbl = QLabel("No notes yet")
            lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 12px; background: transparent;")
            self.box.addWidget(lbl)


# ---------------------------------------------------------------- Quotes
class QuoteWidget(Card):
    def __init__(self, parent=None):
        super().__init__(parent, "Quote")
        self.text = QLabel("")
        self.text.setWordWrap(True)
        self.text.setStyleSheet(f"color: {theme.TEXT_DIM.name()}; font-size: 13px; font-style: italic; background: transparent;")
        self.author = QLabel("")
        self.author.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.addWidget(self.text)
        c.addWidget(self.author, 0, Qt.AlignmentFlag.AlignRight)
        self._load()

    def _load(self):
        try:
            from ..core.config import db
            row = db("notes").execute("SELECT text, author FROM quotes ORDER BY RANDOM() LIMIT 1").fetchone()
            if row:
                self.text.setText(f"\u201C{row['text']}\u201D")
                self.author.setText(f"\u2014 {row['author']}")
                return
        except Exception:
            pass
        self.text.setText("\u201CThe best way to predict the future is to invent it.\u201D")
        self.author.setText("\u2014 Alan Kay")


# ---------------------------------------------------------------- Quick launch
class QuickLaunchWidget(Card):
    APPS = [("dashboard", "\u2302", "Home"), ("files", "\U0001F5C1", "Files"),
            ("music", "\u266A", "Music"), ("ai", "\u2726", "AI"),
            ("terminal", "\u203A_", "Terminal"), ("notes", "\u270E", "Notes"),
            ("settings", "\u2699", "Settings"), ("monitor", "\u2248", "Monitor")]

    def __init__(self, parent=None):
        super().__init__(parent, "Quick Launch")
        grid = QGridLayout(self.content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        for i, (app_id, glyph, label) in enumerate(self.APPS):
            cell = QPushButton(f"{glyph}\n{label}")
            cell.setProperty("flat", True)
            cell.setCursor(Qt.CursorShape.PointingHandCursor)
            cell.setFixedSize(64, 56)
            cell.setStyleSheet(
                f"QPushButton {{ border-radius: 12px; background: #FFFFFF08; color: {theme.TEXT_DIM.name()};"
                f"font-size: 10px; }}"
                f"QPushButton:hover {{ background: {theme.accent.name()}22; color: {theme.TEXT.name()}; }}")
            cell.clicked.connect(lambda checked=False, aid=app_id: events.open_app.emit(aid, {}))
            grid.addWidget(cell, i // 4, i % 4)


WIDGET_FACTORIES = {
    "clock": ClockWidget,
    "worldclock": WorldClockWidget,
    "system": SystemWidget,
    "weather": WeatherWidget,
    "tasks": TasksWidget,
    "notes": NotesWidget,
    "quotes": QuoteWidget,
    "quicklaunch": QuickLaunchWidget,
}


class Dashboard(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("dashboard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self.scroll_area = QWidget(self)
        self.grid = QGridLayout(self.scroll_area)
        self.grid.setContentsMargins(8, 8, 8, 8)
        self.grid.setSpacing(16)
        lay.addWidget(self.scroll_area)

        self.wallpaper = QLabel(self)
        self.wallpaper.setGeometry(self.rect())
        self.wallpaper.lower()

        self.rebuild()

    def refresh_wallpaper(self):
        from ..core.theme import Wallpaper
        from ..core.config import config
        from PySide6.QtGui import QPixmap
        path = config.get("theme", "wallpaper") or ""
        if path:
            try:
                pm = QPixmap(path)
                if not pm.isNull():
                    self.wallpaper.setPixmap(pm.scaled(self.width(), self.height(),
                                                       Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                                       Qt.TransformationMode.SmoothTransformation))
                    self.wallpaper.setGeometry(self.rect())
                    self.wallpaper.lower()
                    return
            except Exception:
                pass
        pm = Wallpaper.render((self.width(), self.height()))
        self.wallpaper.setPixmap(pm)
        self.wallpaper.setGeometry(self.rect())
        self.wallpaper.lower()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.refresh_wallpaper()

    def rebuild(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        enabled = config.get("dashboard", "widgets") or []
        cols = max(2, min(5, int(config.get("dashboard", "columns") or 4)))
        for i, wid in enumerate(enabled):
            factory = WIDGET_FACTORIES.get(wid)
            if not factory:
                continue
            card = factory(self.scroll_area)
            card.setMinimumHeight(150)
            self.grid.addWidget(card, i // cols, i % cols)
        self.grid.setColumnStretch(cols, 1)
