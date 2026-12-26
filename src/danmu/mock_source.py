# -*- coding: utf-8 -*-
"""演示模式弹幕源：本地模拟观众扣号，用于演练链路（无风控、无网络）。"""
from __future__ import annotations

import random

from PyQt6.QtCore import QTimer

from src.danmu.base import BaseDanmuSource, DanmuMessage

_SAMPLES = [
    ("摄影师小陈", "扣1"),
    ("白云苍狗", "1"),
    ("小美同学", "想要 2号"),
    ("阿伟", "666"),
    ("柚子茶", "扣 8"),
    ("隔壁老王", "3"),
    ("大橘为重", "扣1"),
    ("晚风", "要一个"),
]


class MockSource(BaseDanmuSource):
    """演示模式：start() 后每 5 秒自动来一条样例弹幕；inject() 立即发一条。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setInterval(5000)
        self._timer.timeout.connect(self._tick)
        self._running = False
        self._last = ""

    def start(self, **kwargs) -> None:
        self._running = True
        self._timer.start()
        self.state.emit({"connected": True, "mode": "demo", "text": "演示模式已连接"})
        self.note.emit("演示模式已启动：每 5 秒自动来一条模拟弹幕，也可点【发送测试弹幕】。")

    def stop(self) -> None:
        self._running = False
        self._timer.stop()
        self.state.emit({"connected": False, "mode": "demo", "text": "演示模式已断开"})

    def _tick(self) -> None:
        if not self._running:
            return
        name, text = random.choice([s for s in _SAMPLES if s[0] != self._last])
        self._last = name
        self.inject(name, text)

    def inject(self, nickname: str, content: str, user_id: str = "") -> None:
        self.message.emit(
            DanmuMessage(nickname=nickname or "测试观众", content=content or "扣1",
                         user_id=user_id or f"demo:{nickname or '测试观众'}").to_dict()
        )