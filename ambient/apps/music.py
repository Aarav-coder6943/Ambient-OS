"""Music player: folder library, queue, playlists, mini-player."""
from __future__ import annotations

import os
import random
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QTimer, QTime
from PySide6.QtGui import QColor, QPixmap, QFont
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem,
    QSlider, QSplitter, QFileDialog, QSlider, QMenu, QGraphicsOpacityEffect,
)

from ..core.theme import theme
from ..core.config import config
from . import app_window

AUDIO_EXTS = {".mp3", ".flac", ".wav", ".m4a", ".ogg", ".aac", ".wma", ".opus"}
ART_FILES = {"cover.jpg", "cover.png", "folder.jpg", "folder.png", "album.jpg"}


class MusicApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "music", "Music", 720, 520, "\u266A", accent=QColor("#5EE6C8"))
        self.win = self.window
        body = self.window.body_layout

        self.player = QMediaPlayer(self.window)
        self.audio = QAudioOutput(self.window)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(float(config.get("music", "volume", default=0.8)))
        self.playlist: list[str] = []
        self.current_idx = 0

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(2)
        split.setStyleSheet("QSplitter::handle { background: #FFFFFF14; }")

        # library
        self.lib = QListWidget()
        self.lib.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14; border-radius: 12px; padding: 8px; }}"
            f"QListWidget::item {{ padding: 8px 10px; border-radius: 8px; color: {theme.TEXT_DIM.name()}; }}"
            f"QListWidget::item:selected {{ background: {theme.accent.name()}2E; color: {theme.TEXT.name()}; }}")
        self.lib.itemDoubleClicked.connect(lambda it: self._play_index(self.lib.row(it)))
        split.addWidget(self.lib)

        right = QVBoxLayout()

        # artwork + info
        info_row = QHBoxLayout()
        self.art = QLabel("")
        self.art.setFixedSize(88, 88)
        self.art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.art.setStyleSheet(f"background: #FFFFFF0D; border-radius: 12px; color: {theme.TEXT_FAINT.name()}; font-size: 10px;")
        info_row.addWidget(self.art)
        col = QVBoxLayout()
        self.song_lbl = QLabel("Nothing playing")
        self.song_lbl.setStyleSheet(f"color: {theme.TEXT.name()}; font-size: 15px; font-weight: 700; background: transparent;")
        self.artist_lbl = QLabel("")
        self.artist_lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 12px; background: transparent;")
        col.addWidget(self.song_lbl)
        col.addWidget(self.artist_lbl)
        col.addStretch(1)
        info_row.addLayout(col, 1)
        right.addLayout(info_row)

        # progress
        self.position = QLabel("0:00")
        self.duration = QLabel("0:00")
        self.position.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 10px; background: transparent;")
        self.duration.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 10px; background: transparent;")
        prog_row = QHBoxLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setStyleSheet("QSlider::groove { height: 4px; }")
        self.slider.sliderMoved.connect(lambda v: self.player.setPosition(v))
        prog_row.addWidget(self.position)
        prog_row.addWidget(self.slider, 1)
        prog_row.addWidget(self.duration)
        right.addLayout(prog_row)

        # controls
        controls = QHBoxLayout()
        controls.setSpacing(10)
        controls.addStretch(1)
        self.prev_btn = QPushButton("\u23EE")
        self.play_btn = QPushButton("\u25B6")
        self.next_btn = QPushButton("\u23ED")
        for b in (self.prev_btn, self.play_btn, self.next_btn):
            b.setProperty("flat", True)
            b.setFixedSize(44, 44)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ font-size: 18px; border-radius: 22px; background: #FFFFFF0D; color: {theme.TEXT.name()}; }}"
                f"QPushButton:hover {{ background: #FFFFFF1A; }}")
        self.play_btn.setStyleSheet(
            f"QPushButton {{ font-size: 18px; border-radius: 22px; background: {theme.accent.name()}; color: white; }}"
            f"QPushButton:hover {{ background: {theme.accent.name()}DD; }}")
        self.prev_btn.clicked.connect(self._prev)
        self.play_btn.clicked.connect(self._toggle)
        self.next_btn.clicked.connect(self._next)
        controls.addWidget(self.prev_btn)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.next_btn)
        self.vol_btn = QPushButton("\U0001F50A")
        self.vol_btn.setProperty("flat", True)
        self.vol_btn.setFixedSize(36, 36)
        self.vol_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.vol_btn.clicked.connect(self._mute)
        controls.addWidget(self.vol_btn)
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setFixedWidth(90)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(int(self.audio.volume() * 100))
        self.vol_slider.valueChanged.connect(lambda v: (self.audio.setVolume(v / 100), config.set("music", "volume", value=v / 100)))
        controls.addWidget(self.vol_slider)
        controls.addStretch(1)
        right.addLayout(controls)

        self.queue_lbl = QLabel("QUEUE")
        self.queue_lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 10px; font-weight: 700; letter-spacing: 1.5px; background: transparent;")
        right.addWidget(self.queue_lbl)
        self.queue = QListWidget()
        self.queue.setStyleSheet(
            f"QListWidget {{ background: rgba(14,14,18,150); border: 1px solid #FFFFFF14; border-radius: 12px; padding: 8px; max-height: 120px; }}"
            f"QListWidget::item {{ padding: 6px 8px; border-radius: 6px; color: {theme.TEXT_DIM.name()}; }}")
        self.queue.itemDoubleClicked.connect(lambda it: self._play_index(self.queue.row(it)))
        right.addWidget(self.queue)

        split.addWidget(QWidget())
        body.addWidget(split, 1)

        # bottom bar
        bottom = QHBoxLayout()
        self.scan_btn = QPushButton("\U0001F4C2  Add folder")
        self.scan_btn.setProperty("flat", True)
        self.scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scan_btn.clicked.connect(self._scan_folder)
        bottom.addWidget(self.scan_btn)
        self.shuffle_btn = QPushButton("\u2631 Shuffle")
        self.shuffle_btn.setProperty("flat", True)
        self.shuffle_btn.setCheckable(True)
        self.shuffle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.shuffle_btn.clicked.connect(self._toggle_shuffle)
        bottom.addWidget(self.shuffle_btn)
        bottom.addStretch(1)
        self.mode_lbl = QLabel("")
        self.mode_lbl.setStyleSheet(f"color: {theme.TEXT_FAINT.name()}; font-size: 11px; background: transparent;")
        bottom.addWidget(self.mode_lbl)
        body.addLayout(bottom)

        self.player.positionChanged.connect(lambda pos: self._on_position(pos))
        self.player.durationChanged.connect(lambda d: self.duration.setText(_fmt(d)))
        self.player.mediaStatusChanged.connect(self._on_status)
        self._shuffle = False

        # auto scan music folder
        default_music = Path.home() / "Music"
        if default_music.exists():
            self._load_folder(default_music)

    # ------------------------------------------------------------------ ops
    def _scan_folder(self):
        folder = QFileDialog.getExistingDirectory(self.window, "Add music folder")
        if folder:
            self._load_folder(Path(folder))

    def _load_folder(self, folder: Path):
        songs = []
        for ext in AUDIO_EXTS:
            songs.extend(folder.rglob(f"*{ext}"))
        songs.sort()
        self.playlist = [str(s) for s in songs]
        self.mode_lbl.setText(f"{len(self.playlist)} songs in library")
        self._render_queue()
        if self.playlist:
            self.lib.clear()
            for s in songs:
                it = QListWidgetItem(s.name)
                it.setForeground(QColor(theme.TEXT_DIM))
                self.lib.addItem(it)

    def _play_index(self, idx: int):
        if not self.playlist:
            return
        self.current_idx = idx
        path = self.playlist[idx]
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()
        self.play_btn.setText("\u23F8")
        self.song_lbl.setText(Path(path).stem)
        self._load_art(Path(path).parent)
        self.queue.setCurrentRow(idx)

    def _load_art(self, folder: Path):
        art = None
        for name in ART_FILES:
            p = folder / name
            if p.exists():
                art = p
                break
        if art:
            pm = QPixmap(str(art))
            self.art.setPixmap(pm.scaled(88, 88, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.art.setText("no\nart")

    def _render_queue(self):
        self.queue.clear()
        for s in self.playlist:
            it = QListWidgetItem(Path(s).name)
            it.setData(Qt.ItemDataRole.UserRole, s)
            self.queue.addItem(it)

    def _toggle(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play_btn.setText("\u25B6")
        else:
            if self.player.source().isEmpty() and self.playlist:
                self._play_index(0)
            else:
                self.player.play()
            self.play_btn.setText("\u23F8")

    def _next(self):
        if not self.playlist:
            return
        if self._shuffle:
            idx = random.randrange(len(self.playlist))
        else:
            idx = (self.current_idx + 1) % len(self.playlist)
        self._play_index(idx)

    def _prev(self):
        if not self.playlist:
            return
        idx = (self.current_idx - 1) % len(self.playlist)
        self._play_index(idx)

    def _toggle_shuffle(self):
        self._shuffle = self.shuffle_btn.isChecked()
        self.mode_lbl.setText("Shuffle ON" if self._shuffle else f"{len(self.playlist)} songs in library")

    def _mute(self):
        self.audio.setMuted(not self.audio.isMuted())

    def _on_position(self, pos):
        self.slider.setValue(pos)
        self.position.setText(_fmt(pos))

    def _on_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._next()


def _fmt(ms: int) -> str:
    ms = max(0, ms)
    s = ms // 1000
    return f"{s // 60}:{s % 60:02d}"
