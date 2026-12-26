# -*- coding: utf-8 -*-
"""弹幕消息模型与数据源基类。"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from PyQt6.QtCore import QObject, pyqtSignal


@dataclass
class DanmuMessage:
    nickname: str = ""
    content: str = ""
    user_id: str = ""
    ts: float = field(default_factory=time.time)
    kind: str = "chat"  # chat / gift / like / member / system
    avatar: str = ""

    def to_dict(self) -> dict:
        return {
            "nickname": self.nickname,
            "content": self.content,
            "user_id": self.user_id,
            "ts": self.ts,
            "kind": self.kind,
            "avatar": self.avatar,
        }


class BaseDanmuSource(QObject):
    """所有弹幕源的统一接口：message(dict) / state(dict) 信号。"""

    message = pyqtSignal(dict)
    state = pyqtSignal(dict)
    note = pyqtSignal(str)

    def start(self, **kwargs) -> None:  # noqa: D401
        raise NotImplementedError

    def stop(self) -> None:
        pass

    def inject(self, nickname: str, content: str, user_id: str = "") -> None:
        """测试弹幕注入（默认直接发 message 信号）。"""
        self.message.emit(
            DanmuMessage(nickname=nickname, content=content, user_id=user_id or f"test:{nickname}").to_dict()
        )