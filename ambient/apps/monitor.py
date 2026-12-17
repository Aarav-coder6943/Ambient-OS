"""System Monitor: live pyqtgraph graphs for CPU/GPU/RAM/VRAM/Network/Disk."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QGridLayout, QLabel, QHBoxLayout

from ..core.theme import theme
from ..services.system import SystemMonitor
from . import app_window

try:
    import pyqtgraph as pg
    pg.setConfigOptions(antialias=True, background=None, foreground="#9BA0AC")
    HAS_PG = True
except Exception:
    HAS_PG = False


def _graph(parent, color, title):
    if not HAS_PG:
        lbl = QLabel(title + ": n/a")
        return lbl, None
    plot = pg.PlotWidget(parent)
    plot.setTitle(title, color="#9BA0AC", size="10pt")
    plot.showGrid(x=False, y=True, alpha=0.08)
    plot.setMenuEnabled(False)
    plot.setMouseEnabled(False, False)
    plot.hideButtons()
    plot.setMinimumHeight(120)
    plot.getAxis("bottom").setStyle(showValues=False)
    plot.getAxis("left").setStyle(showValues=True)
    curve = plot.plot(pen=pg.mkPen(color, width=2))
    plot.setYRange(0, 100)
    return plot, curve


class MonitorApp(QWidget):
    SERIES = 300

    def __init__(self, shell):
        self.window = app_window(shell, "monitor", "System Monitor", 760, 560, "\u2248", accent=QColor("#5EE6C8"))
        self.win = self.window
        self.mon = SystemMonitor.instance()
        body = self.window.body_layout
        body_widget = self.window.body

        grid = QGridLayout()
        grid.setSpacing(14)

        defs = [
            ("CPU", theme.ACCENT.name()), ("GPU", theme.OK.name()), ("RAM", theme.WARN.name()),
            ("VRAM", "#8B8CF8"), ("Network", "#FFB454"), ("Disk I/O", "#F87171"),
        ]
        self.curves = {}
        self.data = {k: [0.0] * self.SERIES for k, _ in defs}
        for i, (name, color) in enumerate(defs):
            plot, curve = _graph(body_widget, color, name)
            grid.addWidget(plot, i // 2, i % 2)
            if curve:
                self.curves[name] = curve

        body.addLayout(grid, 1)

        # summary line
        self.summary = QLabel("")
        self.summary.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        body.addWidget(self.summary)

        self.timer = QTimer(self.window)
        self.timer.timeout.connect(self._tick)
        self.timer.start(500)
        self._tick()

    def _tick(self):
        m = self.mon
        values = {
            "CPU": m.cpu_usage * 100,
            "GPU": m.gpu_usage * 100,
            "RAM": m.ram_usage * 100,
            "VRAM": (m.gpu_vram / 8.0) * 100 if m.gpu_vram else 0,
            "Network": min(100, (m.net_down + m.net_up) * 4),
            "Disk I/O": min(100, m.disk_usage * 120),
        }
        for k, v in values.items():
            self.data[k].append(v)
            self.data[k] = self.data[k][-self.SERIES:]
            if k in self.curves:
                self.curves[k].setData(self.data[k])
        self.summary.setText(
            f"CPU {m.cpu_usage*100:.0f}%  \u00B7  GPU {m.gpu_usage*100:.0f}%  \u00B7  RAM {m.ram_used:.1f}/{m.ram_total:.0f} GB"
            f"  \u00B7  VRAM {m.gpu_vram:.1f} GB  \u00B7  Net \u2193{m.net_down:.1f} \u2191{m.net_up:.1f} MB/s"
            f"  \u00B7  Disk {m.disk_free:.0f} GB free  \u00B7  Battery {m.battery if m.battery is not None else '--'}%")
