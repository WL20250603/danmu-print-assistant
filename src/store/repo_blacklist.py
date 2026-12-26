# -*- coding: utf-8 -*-
"""黑名单仓储：mode = skip（跳过）/ mark（打印并盖黑名单章）。"""
from __future__ import annotations

import time

from src.store.database import Database


class BlacklistRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list_all(self, account_id: int = 0) -> list[dict]:
        rows = self._db.query(
            "SELECT * FROM blacklist WHERE account_id=? ORDER BY id DESC", (int(account_id),)
        )
        return [dict(r) for r in rows]

    def add(self, account_id: int, nickname: str, mode: str = "skip", note: str = "") -> int:
        key = (nickname or "").strip().lower()
        cur = self._db.execute(
            "INSERT INTO blacklist(account_id, user_key, nickname, mode, note, created_at) VALUES(?,?,?,?,?,?)",
            (int(account_id), key, (nickname or "").strip(), mode if mode in ("skip", "mark") else "skip", note, time.time()),
        )
        return int(cur.lastrowid)

    def delete(self, account_id: int, bid: int) -> None:
        self._db.execute("DELETE FROM blacklist WHERE account_id=? AND id=?", (int(account_id), int(bid)))

    def find(self, account_id: int, nickname: str) -> dict | None:
        key = (nickname or "").strip().lower()
        row = self._db.query_one(
            "SELECT * FROM blacklist WHERE account_id=? AND (user_key=? OR lower(nickname)=?) LIMIT 1",
            (int(account_id), key, key),
        )
        return dict(row) if row else None