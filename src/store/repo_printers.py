# -*- coding: utf-8 -*-
"""打印机档案仓储。"""
from __future__ import annotations

import time

from src.store.database import Database
from src.store.models import PrinterProfile


class PrinterRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list_all(self, account_id: int = 0) -> list[PrinterProfile]:
        rows = self._db.query("SELECT * FROM printers WHERE account_id=? ORDER BY id", (int(account_id),))
        return [PrinterProfile.from_row(r) for r in rows]

    def get(self, account_id: int, name: str) -> PrinterProfile | None:
        row = self._db.query_one(
            "SELECT * FROM printers WHERE account_id=? AND name=?", (int(account_id), name)
        )
        return PrinterProfile.from_row(row) if row else None

    def get_default(self, account_id: int = 0) -> PrinterProfile | None:
        row = self._db.query_one(
            "SELECT * FROM printers WHERE account_id=? AND is_default=1 ORDER BY id LIMIT 1", (int(account_id),)
        )
        return PrinterProfile.from_row(row) if row else None

    def upsert(self, account_id: int, p: PrinterProfile) -> None:
        existing = self.get(account_id, p.name)
        now = time.time()
        if existing is None:
            self._db.execute(
                "INSERT INTO printers(account_id, name, driver, port, is_default, is_puqu, paper_width_mm,"
                " paper_height_mm, last_seen) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    int(account_id), p.name, p.driver, p.port, 1 if p.is_default else 0,
                    1 if p.is_puqu else 0, p.paper_width_mm, p.paper_height_mm, now,
                ),
            )
        else:
            self._db.execute(
                "UPDATE printers SET driver=?, port=?, is_puqu=?, last_seen=? WHERE id=?",
                (p.driver, p.port, 1 if p.is_puqu else 0, now, existing.id),
            )

    def set_default(self, account_id: int, name: str) -> None:
        self._db.execute("UPDATE printers SET is_default=0 WHERE account_id=?", (int(account_id),))
        self._db.execute(
            "UPDATE printers SET is_default=1 WHERE account_id=? AND name=?", (int(account_id), name)
        )

    def remove_missing(self, account_id: int, alive_names: set[str]) -> None:
        rows = self._db.query("SELECT id, name FROM printers WHERE account_id=?", (int(account_id),))
        for r in rows:
            if r["name"] not in alive_names:
                self._db.execute("DELETE FROM printers WHERE id=?", (int(r["id"]),))