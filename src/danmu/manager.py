# -*- coding: utf-8 -*-
"""弹幕源管理器：演示 / 网页 / 自动（带断线提示与回退）。"""
from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from src.danmu.base import DanmuMessage
from src.danmu.douyin_web import DouyinWebSource
from src.danmu.mock_source import MockSource

MODE_DEMO = "demo"
MODE_WEB = "web"
MODE_AUTO = "auto"

MODE_LABELS = {MODE_DEMO: "演示模式", MODE_WEB: "网页弹幕", MODE_AUTO: "自动识别"}


class DanmuManager(QObject):
    """统一管理弹幕源生命周期；对上层只暴露 message / state / note 信号。"""

    message = pyqtSignal(dict)
    state = pyqtSignal(dict)
    note = pyqtSignal(str)

    def __init__(self, log_service=None, settings_repo=None, account_id: int = 0, parent=None) -> None:
        super().__init__(parent)
        self._log = log_service
        self._settings = settings_repo
        self._account_id = int(account_id or 0)
        self._source = None
        self._source_name = ""
        self.running = False
        self.mode = MODE_DEMO
        self.room_url = ""
        self.cookie = ""

    # ---------- 配置 ----------
    def configure(self, account_id: int, settings_repo) -> None:
        self._account_id = int(account_id or 0)
        self._settings = settings_repo
        self._load_cfg()

    def _load_cfg(self) -> None:
        if self._settings is None:
            return
        aid = self._account_id
        self.mode = str(self._settings.get(aid, "danmu_mode", MODE_DEMO) or MODE_DEMO)
        if self.mode not in MODE_LABELS:
            self.mode = MODE_DEMO
        self.room_url = str(self._settings.get(aid, "danmu_room_url", "") or "").strip()
        self.cookie = str(self._settings.get(aid, "danmu_cookie", "") or "").strip()

    def _emit_state(self, text: str, connected: bool, mode: str) -> None:
        self.state.emit({"connected": connected, "mode": mode, "text": text})

    def _emit_note(self, text: str) -> None:
        self.note.emit(text)
        if self._log is not None:
            try:
                self._log.log("danmu", text, "info")
            except Exception:
                pass

    # ---------- 连接 / 断开 ----------
    def connect_source(self, mode: str | None = None, url: str | None = None,
                       cookie: str | None = None) -> None:
        self.stop()
        self._load_cfg()
        if mode:
            self.mode = mode
        if url is not None:
            self.room_url = url.strip()
        if cookie is not None:
            self.cookie = cookie.strip()

        actual = self.mode
        if self.mode == MODE_AUTO:
            from src.danmu.companion_detect import detect_companion

            info = detect_companion()
            if info["running"]:
                self._emit_note(
                    "自动识别：检测到直播伴侣在运行（只读探测，不修改）；但多数 CEF 版伴侣读不到弹幕文本，"
                    "自动模式改用网页弹幕/演示模式。"
                )
            if self.room_url:
                actual = MODE_WEB
            else:
                actual = MODE_DEMO
                self._emit_note("自动识别：未填写直播间地址，回退到演示模式。")

        if actual == MODE_WEB:
            src = DouyinWebSource(self)
            src.message.connect(self.message.emit)
            src.state.connect(self.state.emit)
            src.note.connect(self._emit_note)
            self._source = src
            self._source_name = "网页弹幕"
            self.running = True
            src.start(url=self.room_url, cookie=self.cookie)
            self._log and self._log.log("danmu", f"正在连接网页弹幕：{self.room_url or '（未填地址）'}", "info")
            return

        # 演示模式
        src = MockSource(self)
        src.message.connect(self.message.emit)
        src.state.connect(self.state.emit)
        src.note.connect(self._emit_note)
        self._source = src
        self._source_name = "演示模式"
        self.running = True
        src.start()
        self._log and self._log.log("danmu", "已连接演示模式弹幕源", "success")

    def disconnect_source(self) -> None:
        self.stop()
        self._emit_state("弹幕已断开", False, self.mode)

    def stop(self) -> None:
        src = self._source
        self._source = None
        self._source_name = ""
        self.running = False
        if src is not None:
            try:
                src.stop()
            except Exception:
                pass

    # ---------- 测试弹幕 ----------
    def test_danmu(self, nickname: str = "测试观众", content: str = "扣1") -> None:
        """任何模式下都直接注入一条测试弹幕（走真实规则与打印链路）。"""
        nickname = (nickname or "").strip() or "测试观众"
        content = (content or "").strip() or "扣1"
        self.message.emit(
            DanmuMessage(nickname=nickname, content=content, user_id=f"test:{nickname}").to_dict()
        )