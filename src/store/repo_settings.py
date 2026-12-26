# -*- coding: utf-8 -*-
"""账户级设置仓储（键值 JSON）。"""
from __future__ import annotations

import json
from typing import Any

from src.store.database import Database


class SettingsRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, account_id: int, key: str, default: Any = None) -> Any:
        row = self._db.query_one(
            "SELECT value FROM settings WHERE account_id=? AND key=?", (int(account_id), key)
        )
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except Exception:
            return default

    def set(self, account_id: int, key: str, value: Any) -> None:
        self._db.execute(
            "INSERT INTO settings(account_id, key, value) VALUES(?,?,?)"
            " ON CONFLICT(account_id, key) DO UPDATE SET value=excluded.value",
            (int(account_id), key, json.dumps(value, ensure_ascii=False)),
        )

    def delete(self, account_id: int, key: str) -> None:
        self._db.execute("DELETE FROM settings WHERE account_id=? AND key=?", (int(account_id), key))

    def all(self, account_id: int) -> dict:
        out = {}
        for row in self._db.query("SELECT key, value FROM settings WHERE account_id=?", (int(account_id),)):
            try:
                out[row["key"]] = json.loads(row["value"])
            except Exception:
                pass
        return out