# -*- coding: utf-8 -*-
"""日志服务：SQLite + 文件双写 + Qt 信号（界面实时刷新）。"""
from __future__ import annotations

import time

from PyQt6.QtCore import QObject, pyqtSignal

from src.app_paths import PATHS
from src.store.database import Database
from src.store.models import LogRecord
from src.store.repo_logs import LogRepo

_LEVEL_CN = {"info": "信息", "success": "成功", "warning": "警告", "error": "错误"}


class LogService(QObject):
    log_added = pyqtSignal(object)

    def __init__(self, db: Database, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._repo = LogRepo(db)
        self._account_id = 0

    def set_account(self, account_id: int) -> None:
        self._account_id = int(account_id or 0)

    @property
    def account_id(self) -> int:
        return self._account_id

    def log(self, topic: str, message: str, level: str = "info") -> LogRecord:
        level = level if level in _LEVEL_CN else "info"
        lid = self._repo.add(self._account_id, topic, level, message)
        rec = LogRecord(id=lid, account_id=self._account_id, ts=time.time(), topic=topic, level=level, message=message)
        # 文件落盘（按天）
        try:
            PATHS.log_dir.mkdir(parents=True, exist_ok=True)
            path = PATHS.log_dir / f"运行日志-{time.strftime('%Y%m%d')}.log"
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(
                    f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [{_LEVEL_CN.get(level, level)}] [{topic}] {message}\n"
                )
        except Exception:
            pass
        try:
            self.log_added.emit(rec)
        except Exception:
            pass
        return rec

    def list_recent(self, limit: int = 300) -> list[LogRecord]:
        return self._repo.list_recent(self._account_id, limit)

    def clear_old(self, days: int = 30) -> int:
        return self._repo.clear_old(self._account_id, days)