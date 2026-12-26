# -*- coding: utf-8 -*-
"""运行日志仓储（SQLite 侧）。"""
from __future__ import annotations

import time

from src.store.database import Database
from src.store.models import LogRecord


class LogRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, account_id: int, topic: str, level: str, message: str) -> int:
        cur = self._db.execute(
            "INSERT INTO logs(account_id, ts, topic, level, message) VALUES(?,?,?,?,?)",
            (int(account_id), time.time(), topic, level, message),
        )
        return int(cur.lastrowid)

    def list_recent(self, account_id: int = 0, limit: int = 300) -> list[LogRecord]:
        rows = self._db.query(
            "SELECT * FROM logs WHERE account_id=? OR account_id=0 ORDER BY ts DESC, id DESC LIMIT ?",
            (int(account_id), int(limit)),
        )
        return [LogRecord.from_row(r) for r in rows]

    def clear_old(self, account_id: int, days: int = 30) -> int:
        cutoff = time.time() - days * 86400
        cur = self._db.execute("DELETE FROM logs WHERE account_id=? AND ts<?", (int(account_id), cutoff))
        return cur.rowcount or 0