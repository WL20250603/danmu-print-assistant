# -*- coding: utf-8 -*-
"""轻提示 Toast：主窗口右下角浮层，2.6 秒后自动消失。"""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Qt
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

from src.ui.theme import Tokens


class Toast(QLabel):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            f"background: rgba(24,26,30,235); color:#fff; border-radius: 10px; padding: 10px 16px;"
            f"font-size: 13px; border-left: 4px solid {Tokens.BRAND};"
        )
        self.hide()
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)

    def show_message(self, text: str, msec: int = 2600) -> None:
        self.setText(text or "")
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            self.setFixedWidth(min(max(220, self.sizeHint().width() + 8), max(260, parent.width() - 80)))
            self.adjustSize()
            self.move(max(16, parent.width() - self.width() - 28), max(16, parent.height() - self.height() - 28))
        self._effect.setOpacity(0.0)
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(msec)

    def _fade_out(self) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        try:
            self._anim.finished.disconnect()
        except Exception:
            pass
        self._anim.finished.connect(self.hide)
        self._anim.start()
