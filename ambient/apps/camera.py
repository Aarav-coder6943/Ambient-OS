"""Webcam floating window: face detection, background blur, picture-in-picture."""
from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer, QRect
from PySide6.QtGui import QImage, QPixmap, QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QSlider

from ..core.theme import theme
from . import app_window

HAAR_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
_FACE_CASCADE = None
try:
    _FACE_CASCADE = cv2.CascadeClassifier(HAAR_PATH)
except Exception:
    _FACE_CASCADE = None


class CameraApp(QWidget):
    def __init__(self, shell):
        self.window = app_window(shell, "camera", "Webcam", 420, 340, "\U0001F4F7", accent=QColor("#7FD1FF"), min_size=(300, 240))
        self.win = self.window
        body = self.window.body_layout

        self.view = QLabel("Starting camera\u2026")
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setMinimumSize(320, 240)
        self.view.setStyleSheet(
            f"background: #0A0A0E; border: 1px solid #FFFFFF14; border-radius: 12px;"
            f"color: {theme.TEXT_FAINT.name()};")
        body.addWidget(self.view, 1)

        bar = QHBoxLayout()
        self.blur_btn = QPushButton("Blur")
        self.blur_btn.setCheckable(True)
        self.blur_btn.setProperty("flat", True)
        self.blur_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.blur_btn.clicked.connect(lambda: self._render())
        bar.addWidget(self.blur_btn)
        self.face_btn = QPushButton("Faces")
        self.face_btn.setCheckable(True)
        self.face_btn.setProperty("flat", True)
        self.face_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        bar.addWidget(self.face_btn)
        bar.addStretch(1)
        body.addLayout(bar)

        self.cap = None
        self._start_camera()

    def _start_camera(self):
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                self.view.setText("No webcam found")
                return
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.timer = QTimer(self.window)
            self.timer.timeout.connect(self._frame)
            self.timer.start(33)
        except Exception:
            self.view.setText("Camera unavailable")

    def _frame(self):
        if self.cap is None or not self.cap.isOpened():
            return
        ok, frame = self.cap.read()
        if not ok:
            return
        frame = cv2.flip(frame, 1)
        if self.blur_btn.isChecked():
            blurred = cv2.GaussianBlur(frame, (45, 45), 0)
            if _FACE_CASCADE is not None:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = _FACE_CASCADE.detectMultiScale(gray, 1.15, 5, minSize=(60, 60))
                mask = np.zeros(frame.shape[:2], dtype=np.uint8)
                for (x, y, w, h) in faces:
                    x, y = max(0, x - 30), max(0, y - 30)
                    w, h = min(frame.shape[1] - x, w + 60), min(frame.shape[0] - y, h + 60)
                    mask[y:y + h, x:x + w] = 255
                kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (80, 80))
                mask = cv2.dilate(cv2.erode(mask, kernel), kernel)
                frame = np.where(mask[..., None] == 255, frame, blurred)
        if self.face_btn.isChecked() and _FACE_CASCADE is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = _FACE_CASCADE.detectMultiScale(gray, 1.15, 5, minSize=(60, 60))
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (91, 157, 255), 2)
                cv2.circle(frame, (x + w // 2, y + h // 2), max(4, w // 14), (91, 157, 255), -1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        self.view.setPixmap(QPixmap.fromImage(img).scaled(
            self.view.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def closeEvent(self, e):
        try:
            if self.cap:
                self.cap.release()
        except Exception:
            pass
        super().closeEvent(e)
