# -*- coding: utf-8 -*-
"""账户仓储（密码 PBKDF2-HMAC-SHA256，120000 轮）。"""
from __future__ import annotations

import hashlib
import secrets
import time

from src.store.database import Database
from src.store.models import UserAccount

_ROUNDS = 120000


def _hash(password: str, salt: str) -> str:
    try:
        salt_bytes = bytes.fromhex(salt)
    except Exception:
        salt_bytes = str(salt).encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, _ROUNDS).hex()


class UserRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, uid: int) -> UserAccount | None:
        row = self._db.query_one("SELECT * FROM accounts WHERE id=?", (int(uid),))
        return UserAccount.from_row(row) if row else None

    def get_by_username(self, username: str) -> UserAccount | None:
        row = self._db.query_one("SELECT * FROM accounts WHERE username=?", (username,))
        return UserAccount.from_row(row) if row else None

    def list_all(self) -> list[UserAccount]:
        return [UserAccount.from_row(r) for r in self._db.query("SELECT * FROM accounts ORDER BY id")]

    def count(self) -> int:
        row = self._db.query_one("SELECT COUNT(*) AS n FROM accounts")
        return int(row["n"]) if row else 0

    def create(self, username: str, display_name: str, password: str = "", is_admin: bool = False) -> UserAccount:
        salt = ""
        pwd_hash = ""
        if password:
            salt = secrets.token_hex(16)
            pwd_hash = _hash(password, salt)
        now = time.time()
        cur = self._db.execute(
            "INSERT INTO accounts(username, display_name, password_hash, password_salt, is_admin, created_at, last_login_at)"
            " VALUES(?,?,?,?,?,?,?)",
            (username, display_name or username, pwd_hash, salt, 1 if is_admin else 0, now, 0),
        )
        acc = self.get(int(cur.lastrowid))
        if acc is None:
            raise RuntimeError("创建账户失败")
        return acc

    def set_password(self, uid: int, password_hash: str, password_salt: str) -> None:
        self._db.execute(
            "UPDATE accounts SET password_hash=?, password_salt=? WHERE id=?",
            (password_hash, password_salt, int(uid)),
        )

    def touch_login(self, uid: int) -> None:
        self._db.execute("UPDATE accounts SET last_login_at=? WHERE id=?", (time.time(), int(uid)))

    def delete(self, uid: int) -> None:
        self._db.execute("DELETE FROM accounts WHERE id=?", (int(uid),))