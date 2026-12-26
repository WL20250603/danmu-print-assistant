# -*- coding: utf-8 -*-
"""打印记录仓储。"""
from __future__ import annotations

import time

from src.store.database import Database
from src.store.models import PrintRecord


class PrintRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, rec: PrintRecord) -> int:
        cur = self._db.execute(
            "INSERT INTO prints(account_id, ts, nickname, content, extracted, template_id, template_name,"
            " printer, status, error, label_path, rule_mode) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                int(rec.account_id), float(rec.ts or time.time()), rec.nickname, rec.content, rec.extracted,
                int(rec.template_id), rec.template_name, rec.printer, rec.status, rec.error, rec.label_path,
                rec.rule_mode,
            ),
        )
        return int(cur.lastrowid)

    def list_recent(self, account_id: int = 0, limit: int = 200) -> list[PrintRecord]:
        rows = self._db.query(
            "SELECT * FROM prints WHERE account_id=? ORDER BY ts DESC, id DESC LIMIT ?",
            (int(account_id), int(limit)),
        )
        return [PrintRecord.from_row(r) for r in rows]

    def count_today(self, account_id: int = 0) -> int:
        import datetime

        start = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        row = self._db.query_one(
            "SELECT COUNT(*) AS n FROM prints WHERE account_id=? AND ts>=? AND status='ok'",
            (int(account_id), start),
        )
        return int(row["n"]) if row else 0

    def count_total(self, account_id: int = 0) -> int:
        row = self._db.query_one("SELECT COUNT(*) AS n FROM prints WHERE account_id=?", (int(account_id),))
        return int(row["n"]) if row else 0

    def clear_old(self, account_id: int, days: int = 30) -> int:
        cutoff = time.time() - days * 86400
        cur = self._db.execute(
            "DELETE FROM prints WHERE account_id=? AND ts<?", (int(account_id), cutoff)
        )
        return cur.rowcount or 0