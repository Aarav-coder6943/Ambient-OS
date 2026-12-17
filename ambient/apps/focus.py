"""Focus mode: distraction-free overlay with Pomodoro timer and ambient sound."""
from __future__ import annotations

import math
import threading

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QLinearGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSlider

from ..core.theme import theme
from ..core.config import config

SOUNDS = {
    "None": None,
    "Rain": "rain",
    "White noise": "white",
    "Brown noise": "brown",
    "Fan": "fan",
}


class _SoundEngine:
    """Generates ambient noise with pygame if available."""

    def __init__(self):
        self.sound_type = None
        self.volume = 0.4
        self._stop_flag = threading.Event()
        self._thread = None

    def play(self, sound_type: str):
        self.stop()
        self.sound_type = sound_type
        if sound_type is None:
            return
        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        try:
            import pygame
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.music.set_volume(self.volume)
            if self.sound_type == "rain":
                self._rain(pygame)
            elif self.sound_type == "white":
                self._noise(pygame, brown=False)
            elif self.sound_type == "brown":
                self._noise(pygame, brown=True)
            elif self.sound_type == "fan":
                self._fan(pygame)
        except Exception:
            pass

    def _noise(self, pygame, brown: bool):
        import numpy as np
        rate = 44100
        dur = 4.0
        samples = int(rate * dur)
        rng = np.random.default_rng()
        if brown:
            data = rng.normal(0, 0.18, samples)
            data = np.cumsum(data)
            data = data / max(1e-9, np.max(np.abs(data))) * 0.25
        else:
            data = rng.normal(0, 0.28, samples)
        stereo = np.repeat(data[:, None], 2, axis=1)
        while not self._stop_flag.is_set():
            audio = (stereo * 32767).astype(np.int16).tobytes()
            sound = pygame.mixer.Sound(buffer=audio)
            sound.play()
            while pygame.mixer.get_busy() and not self._stop_flag.is_set():
                pygame.time.wait(50)

    def _rain(self, pygame):
        import numpy as np
        rate = 44100
        dur = 4.0
        samples = int(rate * dur)
        rng = np.random.default_rng()
        base = rng.normal(0, 0.12, samples)
        base = np.abs(base) * 2.2
        base = np.minimum(base, 1.0) * 0.3
        drops = np.zeros(samples)
        for _ in range(samples // 120):
            i = rng.integers(0, samples - 60)
            amp = rng.uniform(0.15, 0.9)
            drops[i:i + 60] += np.linspace(amp, 0, 60)
        data = np.clip(base + drops, 0, 1)
        stereo = np.repeat(data[:, None], 2, axis=1)
        while not self._stop_flag.is_set():
            audio = (stereo * 32767).astype(np.int16).tobytes()
            sound = pygame.mixer.Sound(buffer=audio)
            sound.play()
            while pygame.mixer.get_busy() and not self._stop_flag.is_set():
                pygame.time.wait(50)

    def _fan(self, pygame):
        import numpy as np
        rate = 44100
        dur = 4.0
        samples = int(rate * dur)
        t = np.arange(samples) / rate
        blade = 0.5 * (1 + np.sin(2 * np.pi * 47 * t)) ** 8
        noise = np.random.default_rng().normal(0, 0.22, samples)
        data = np.clip(blade * 0.5 + noise * (0.3 + blade * 0.4), 0, 1)
        stereo = np.repeat(data[:, None], 2, axis=1)
        while not self._stop_flag.is_set():
            audio = (stereo * 32767).astype(np.int16).tobytes()
            sound = pygame.mixer.Sound(buffer=audio)
            sound.play()
            while pygame.mixer.get_busy() and not self._stop_flag.is_set():
                pygame.time.wait(50)

    def set_volume(self, v: float):
        self.volume = v
        try:
            import pygame
            pygame.mixer.music.set_volume(v)
        except Exception:
            pass

    def stop(self):
        self._stop_flag.set()
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.stop()
        except Exception:
            pass


sound_engine = _SoundEngine()


class FocusOverlay(QWidget):
    def __init__(self, shell):
        super().__init__(shell)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(shell.rect())

        self._work = int(config.get("pomodoro", "work", default=25)) * 60
        self._break = int(config.get("pomodoro", "break", default=5)) * 60
        self._remaining = self._work
        self._running = False
        self._on_break = False

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(24)

        self.timer_label = QLabel(self._fmt(self._remaining))
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timer_label.setStyleSheet(
            f"color: {theme.TEXT.name()}; font-size: 88px; font-weight: 200; background: transparent; letter-spacing: 4px;")
        lay.addWidget(self.timer_label)

        self.mode_label = QLabel("FOCUS")
        self.mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mode_label.setStyleSheet(
            f"color: {theme.TEXT_FAINT.name()}; font-size: 13px; letter-spacing: 6px; font-weight: 700; background: transparent;")
        lay.addWidget(self.mode_label)

        controls = QHBoxLayout()
        controls.setSpacing(14)
        controls.addStretch(1)
        self.start_btn = QPushButton("\u25B6  Start")
        self.reset_btn = QPushButton("\u21BA")
        self.close_btn = QPushButton("\u2715  Exit")
        for b in (self.start_btn, self.reset_btn, self.close_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(40)
            b.setStyleSheet(
                f"QPushButton {{ background: #FFFFFF10; border: 1px solid #FFFFFF26; border-radius: 12px;"
                f"color: {theme.TEXT.name()}; padding: 0 22px; font-size: 13px; }}"
                f"QPushButton:hover {{ background: {theme.accent.name()}33; }}")
        self.start_btn.clicked.connect(self._toggle_timer)
        self.reset_btn.clicked.connect(self._reset)
        self.close_btn.clicked.connect(self._exit)
        controls.addWidget(self.start_btn)
        controls.addWidget(self.reset_btn)
        controls.addWidget(self.close_btn)
        controls.addStretch(1)
        lay.addLayout(controls)

        sound_row = QHBoxLayout()
        sound_row.addStretch(1)
        self.sound_combo = QPushButton("Ambient: None")
        self.sound_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sound_combo.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {theme.TEXT_DIM.name()}; font-size: 12px; }}")
        self.sound_combo.clicked.connect(self._cycle_sound)
        sound_row.addWidget(self.sound_combo)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(int(config.get("focus", "sound_volume", default=0.4) * 100))
        self.vol.setFixedWidth(100)
        self.vol.valueChanged.connect(lambda v: (sound_engine.set_volume(v / 100),
                                                 config.set("focus", "sound_volume", value=v / 100)))
        sound_row.addWidget(self.vol)
        sound_row.addStretch(1)
        lay.addLayout(sound_row)

        self.hint = QLabel("Focus \u00B7 Ctrl+Shift+F to toggle")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        lay.addWidget(self.hint)

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start(1000)
        self._sound_idx = 0

    @staticmethod
    def open(shell=None):
        global _overlay
        target = shell
        if _overlay is None:
            _overlay = FocusOverlay(target)
        _overlay.showFullScreen()
        _overlay.raise_()
        _overlay.activateWindow()

    def _toggle_timer(self):
        self._running = not self._running
        self.start_btn.setText("\u23F8  Pause" if self._running else "\u25B6  Start")

    def _tick(self):
        if not self._running:
            return
        self._remaining -= 1
        if self._remaining <= 0:
            self._on_break = not self._on_break
            self._remaining = self._break if self._on_break else self._work
            self.mode_label.setText("BREAK \u2606" if self._on_break else "FOCUS")
        self.timer_label.setText(self._fmt(self._remaining))

    def _reset(self):
        self._remaining = self._work
        self._on_break = False
        self._running = False
        self.start_btn.setText("\u25B6  Start")
        self.mode_label.setText("FOCUS")
        self.timer_label.setText(self._fmt(self._remaining))

    def _cycle_sound(self):
        names = list(SOUNDS)
        self._sound_idx = (self._sound_idx + 1) % len(names)
        name = names[self._sound_idx]
        self.sound_combo.setText(f"Ambient: {name}")
        sound_engine.play(SOUNDS[name])

    def _exit(self):
        sound_engine.stop()
        self.hide()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._exit()
        elif e.key() == Qt.Key.Key_Space:
            self._toggle_timer()

    def paintEvent(self, e):
        p = QPainter(self)
        g = QLinearGradient(self.rect().topLeft(), self.rect().bottomRight())
        g.setColorAt(0, QColor(8, 8, 10, 245))
        g.setColorAt(1, QColor(12, 12, 16, 245))
        p.fillRect(self.rect(), g)
        accent = theme.accent
        accent.setAlpha(14)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        p.drawEllipse(QPointF(self.width() * 0.85, self.height() * 0.15), 220, 220)
        p.end()

    @staticmethod
    def _fmt(s: int) -> str:
        return f"{s // 60:02d}:{s % 60:02d}"


_overlay = None
