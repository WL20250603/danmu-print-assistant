# -*- coding: utf-8 -*-
"""模板仓储：内置模板（account_id=0）+ 账户自定义模板。"""
from __future__ import annotations

import json
import time

from src.store.database import Database
from src.store.models import Template


class TemplateRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list_all(self, account_id: int = 0) -> list[Template]:
        rows = self._db.query(
            "SELECT * FROM templates WHERE account_id=0 OR account_id=? ORDER BY sort_order, id",
            (int(account_id),),
        )
        return [Template.from_row(r) for r in rows]

    def get(self, tid: int) -> Template | None:
        row = self._db.query_one("SELECT * FROM templates WHERE id=?", (int(tid),))
        return Template.from_row(row) if row else None

    def add(self, tpl: Template, account_id: int = 0) -> int:
        now = time.time()
        cur = self._db.execute(
            "INSERT INTO templates(account_id, name, category, width_mm, height_mm, dpi, elements_json,"
            " is_builtin, sort_order, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                int(account_id),
                tpl.name,
                tpl.category,
                float(tpl.width_mm),
                float(tpl.height_mm),
                int(tpl.dpi),
                json.dumps(tpl.elements, ensure_ascii=False),
                1 if tpl.is_builtin else 0,
                int(tpl.sort_order),
                now,
                now,
            ),
        )
        return int(cur.lastrowid)

    def update(self, tpl: Template) -> None:
        self._db.execute(
            "UPDATE templates SET name=?, category=?, width_mm=?, height_mm=?, dpi=?, elements_json=?,"
            " sort_order=?, updated_at=? WHERE id=?",
            (
                tpl.name,
                tpl.category,
                float(tpl.width_mm),
                float(tpl.height_mm),
                int(tpl.dpi),
                json.dumps(tpl.elements, ensure_ascii=False),
                int(tpl.sort_order),
                time.time(),
                int(tpl.id),
            ),
        )

    def delete(self, tid: int) -> None:
        self._db.execute("DELETE FROM templates WHERE id=? AND is_builtin=0", (int(tid),))

    def count(self, account_id: int = 0) -> int:
        row = self._db.query_one(
            "SELECT COUNT(*) AS n FROM templates WHERE account_id=0 OR account_id=?", (int(account_id),)
        )
        return int(row["n"]) if row else 0

    def ensure_builtin(self, builtin_templates: list[Template]) -> None:
        """首次启动写入内置模板（按名称幂等，不覆盖用户改过的副本）。"""
        existing = {
            r["name"]
            for r in self._db.query("SELECT name FROM templates WHERE is_builtin=1 AND account_id=0")
        }
        for idx, tpl in enumerate(builtin_templates):
            if tpl.name in existing:
                continue
            t = tpl.clone()
            t.is_builtin = True
            t.sort_order = idx
            self.add(t, account_id=0)