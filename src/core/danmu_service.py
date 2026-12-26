# -*- coding: utf-8 -*-
"""弹幕业务服务：收弹幕 → 规则判定 → 命中自动打印 → 推送界面。"""
from __future__ import annotations

import time

from PyQt6.QtCore import QObject, pyqtSignal

from src.core.rule_engine import RuleEngine
from src.store.database import Database
from src.store.repo_settings import SettingsRepo


class DanmuService(QObject):
    feed = pyqtSignal(dict)          # 每条处理结果（界面弹幕流）
    connected_changed = pyqtSignal(bool, str)  # 连接状态变化

    def __init__(self, db: Database, log_service, print_service, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._log = log_service
        self._print = print_service
        self._settings = SettingsRepo(db)
        self.rule_engine = RuleEngine(db, self._settings)
        self.account_id = 0
        self.account_name = ""
        self.manager = None

    def set_account(self, account_id: int, display_name: str = "") -> None:
        self.account_id = int(account_id or 0)
        self.account_name = display_name or ""
        self.rule_engine.set_account(self.account_id)
        self._print.set_account(self.account_id)
        if self.manager is not None:
            self.manager.configure(self.account_id, self._settings)

    def attach_manager(self, manager) -> None:
        self.manager = manager
        manager.configure(self.account_id, self._settings)
        manager.message.connect(self.on_message)
        manager.state.connect(lambda st: self.connected_changed.emit(bool(st.get("connected")), str(st.get("text", ""))))

    # ---------- 消息入口（可能在任意线程被信号排队到主线程） ----------
    def on_message(self, msg: dict) -> None:
        nickname = str(msg.get("nickname") or "观众").strip()
        content = str(msg.get("content") or "").strip()
        user_key = str(msg.get("user_id") or nickname)
        ts = float(msg.get("ts") or time.time())
        kind = str(msg.get("kind") or "chat")
        if kind != "chat" or not content:
            return

        decision = self.rule_engine.evaluate(nickname, content, user_key)
        info = {
            "ts": ts,
            "nickname": nickname,
            "content": content,
            "kind": kind,
            "matched": decision.matched,
            "reason": decision.reason,
            "extracted": decision.extracted,
            "black": decision.black,
            "template_id": decision.template_id,
            "printed": False,
        }
        if decision.matched:
            data = {"昵称": nickname, "内容": content, "black": bool(decision.black)}
            if decision.extracted.isdigit():
                data["编号"] = decision.extracted
            ok = self._print.submit_template_id(decision.template_id, data, source="弹幕")
            info["printed"] = bool(ok)
            if ok:
                self._log.log("danmu", f"规则命中：{nickname}「{content}」→ {decision.reason}，已提交打印", "success")
            else:
                self._log.log("danmu", f"规则命中但提交打印失败：{nickname}「{content}」", "error")
        else:
            self._log.log("danmu", f"未打印：{nickname}「{content}」— {decision.reason}", "info")
        self.feed.emit(info)

    # ---------- 测试弹幕 ----------
    def inject_test(self, nickname: str = "测试观众", content: str = "扣1") -> None:
        if self.manager is not None:
            self.manager.test_danmu(nickname, content)
        else:
            self.on_message({"nickname": nickname, "content": content, "user_id": f"test:{nickname}", "ts": time.time(), "kind": "chat"})