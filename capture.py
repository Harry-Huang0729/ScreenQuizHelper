# -*- coding: utf-8 -*-
"""全屏框选截图覆盖层"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import ImageGrab
from PySide6.QtCore import Qt, QPoint, QRect, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from config import temp_dir


class CaptureOverlay(QWidget):
    captured = Signal(str)
    cancelled = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        self.start = QPoint()
        self.end = QPoint()
        self.dragging = False
        self._pending_bbox = None

    def start_capture(self):
        screen = QApplication.primaryScreen()
        geo = screen.virtualGeometry() if hasattr(screen, "virtualGeometry") else screen.geometry()
        self.setGeometry(geo)
        self.start = QPoint()
        self.end = QPoint()
        self.dragging = False
        self._pending_bbox = None
        self.show()
        self.raise_()
        self.activateWindow()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 115))
        rect = QRect(self.start, self.end).normalized()
        if self.dragging and rect.width() > 2 and rect.height() > 2:
            # 选区内透出原画面：用 CompositionMode_Clear 擦除遮罩
            p.setCompositionMode(QPainter.CompositionMode_Clear)
            p.fillRect(rect, Qt.transparent)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QPen(QColor("#4F8DFF"), 2))
            p.drawRect(rect)
            p.fillRect(rect.x(), max(0, rect.y() - 26), 130, 22, QColor(20, 24, 34, 220))
            p.setPen(QColor("white"))
            p.setFont(QFont("Microsoft YaHei UI", 9))
            p.drawText(rect.x() + 8, max(0, rect.y() - 26) + 16,
                       f"{rect.width()} × {rect.height()}")
        else:
            p.setPen(QColor(255, 255, 255, 220))
            p.setFont(QFont("Microsoft YaHei UI", 14))
            p.drawText(self.rect(), Qt.AlignCenter,
                       "拖动鼠标框选题目区域  ·  Esc / 右键取消")

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self._cancel()
            return
        if event.button() == Qt.LeftButton:
            self.start = event.position().toPoint()
            self.end = self.start
            self.dragging = True
            self.update()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if not self.dragging or event.button() != Qt.LeftButton:
            return
        self.dragging = False
        rect = QRect(self.start, event.position().toPoint()).normalized()
        self.hide()
        if rect.width() < 8 or rect.height() < 8:
            self.cancelled.emit()
            return
        geo = self.geometry()
        bbox = (geo.x() + rect.x(), geo.y() + rect.y(),
                geo.x() + rect.x() + rect.width(), geo.y() + rect.y() + rect.height())
        # 等覆盖层真正从屏幕移除后再抓屏
        self._pending_bbox = bbox
        QTimer.singleShot(120, self._do_grab)

    def _do_grab(self):
        bbox = self._pending_bbox
        self._pending_bbox = None
        try:
            img = ImageGrab.grab(bbox=bbox, all_screens=True)
            name = f"shot_{datetime.now():%Y%m%d_%H%M%S_%f}.png"
            path = temp_dir() / name
            img.save(path, "PNG")
            self.captured.emit(str(path))
        except Exception as e:
            self.cancelled.emit()
            print("截图失败:", e)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self._cancel()

    def _cancel(self):
        self.dragging = False
        self.hide()
        self.cancelled.emit()
