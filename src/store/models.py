# -*- coding: utf-8 -*-
"""数据模型（dataclass，与数据库行互转）。"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class UserAccount:
    id: int = 0
    username: str = ""
    display_name: str = ""
    password_hash: str = ""
    password_salt: str = ""
    is_admin: bool = False
    created_at: float = 0.0
    last_login_at: float = 0.0

    @classmethod
    def from_row(cls, row: Any) -> "UserAccount":
        return cls(
            id=int(row["id"]),
            username=row["username"],
            display_name=row["display_name"] or row["username"],
            password_hash=row["password_hash"] or "",
            password_salt=row["password_salt"] or "",
            is_admin=bool(row["is_admin"]),
            created_at=float(row["created_at"] or 0),
            last_login_at=float(row["last_login_at"] or 0),
        )


@dataclass
class Template:
    id: int = 0
    account_id: int = 0
    name: str = "未命名模板"
    category: str = ""
    width_mm: float = 20.0
    height_mm: float = 15.0
    dpi: int = 203
    elements: list[dict] = field(default_factory=list)
    is_builtin: bool = False
    sort_order: int = 0
    created_at: float = 0.0
    updated_at: float = 0.0

    @property
    def width_px(self) -> int:
        return max(1, int(round(self.width_mm / 25.4 * self.dpi)))

    @property
    def height_px(self) -> int:
        return max(1, int(round(self.height_mm / 25.4 * self.dpi)))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "width_mm": self.width_mm,
            "height_mm": self.height_mm,
            "dpi": self.dpi,
            "elements": self.elements,
            "is_builtin": self.is_builtin,
            "sort_order": self.sort_order,
        }

    @classmethod
    def from_row(cls, row: Any) -> "Template":
        try:
            elements = json.loads(row["elements_json"] or "[]")
        except Exception:
            elements = []
        return cls(
            id=int(row["id"]),
            account_id=int(row["account_id"]),
            name=row["name"] or "未命名模板",
            category=row["category"] or "",
            width_mm=float(row["width_mm"] or 20),
            height_mm=float(row["height_mm"] or 15),
            dpi=int(row["dpi"] or 203),
            elements=elements if isinstance(elements, list) else [],
            is_builtin=bool(row["is_builtin"]),
            sort_order=int(row["sort_order"] or 0),
            created_at=float(row["created_at"] or 0),
            updated_at=float(row["updated_at"] or 0),
        )

    def clone(self) -> "Template":
        return Template(
            id=0,
            account_id=self.account_id,
            name=self.name,
            category=self.category,
            width_mm=self.width_mm,
            height_mm=self.height_mm,
            dpi=self.dpi,
            elements=json.loads(json.dumps(self.elements, ensure_ascii=False)),
            is_builtin=False,
            sort_order=self.sort_order,
            created_at=0,
            updated_at=time.time(),
        )


@dataclass
class PrinterProfile:
    id: int = 0
    account_id: int = 0
    name: str = ""
    driver: str = ""
    port: str = ""
    is_default: bool = False
    is_puqu: bool = False
    paper_width_mm: float = 20.0
    paper_height_mm: float = 15.0
    last_seen: float = 0.0

    @classmethod
    def from_row(cls, row: Any) -> "PrinterProfile":
        return cls(
            id=int(row["id"]),
            account_id=int(row["account_id"]),
            name=row["name"],
            driver=row["driver"] or "",
            port=row["port"] or "",
            is_default=bool(row["is_default"]),
            is_puqu=bool(row["is_puqu"]),
            paper_width_mm=float(row["paper_width_mm"] or 20),
            paper_height_mm=float(row["paper_height_mm"] or 15),
            last_seen=float(row["last_seen"] or 0),
        )


@dataclass
class PrintRecord:
    id: int = 0
    account_id: int = 0
    ts: float = 0.0
    nickname: str = ""
    content: str = ""
    extracted: str = ""
    template_id: int = 0
    template_name: str = ""
    printer: str = ""
    status: str = "ok"
    error: str = ""
    label_path: str = ""
    rule_mode: str = ""

    @classmethod
    def from_row(cls, row: Any) -> "PrintRecord":
        return cls(
            id=int(row["id"]),
            account_id=int(row["account_id"]),
            ts=float(row["ts"] or 0),
            nickname=row["nickname"] or "",
            content=row["content"] or "",
            extracted=row["extracted"] or "",
            template_id=int(row["template_id"] or 0),
            template_name=row["template_name"] or "",
            printer=row["printer"] or "",
            status=row["status"] or "ok",
            error=row["error"] or "",
            label_path=row["label_path"] or "",
            rule_mode=row["rule_mode"] or "",
        )


@dataclass
class LogRecord:
    id: int = 0
    account_id: int = 0
    ts: float = 0.0
    topic: str = "system"
    level: str = "info"
    message: str = ""

    @classmethod
    def from_row(cls, row: Any) -> "LogRecord":
        return cls(
            id=int(row["id"]),
            account_id=int(row["account_id"]),
            ts=float(row["ts"] or 0),
            topic=row["topic"] or "system",
            level=row["level"] or "info",
            message=row["message"] or "",
        )