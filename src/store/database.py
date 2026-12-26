# -*- coding: utf-8 -*-
"""SQLite 数据库：连接、建表、线程安全读写（重建版）。"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from src.app_paths import PATHS

_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    password_salt TEXT NOT NULL DEFAULT '',
    is_admin INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL DEFAULT 0,
    last_login_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS settings (
    account_id INTEGER NOT NULL DEFAULT 0,
    key TEXT NOT NULL,
    value TEXT NOT NULL DEFAULT 'null',
    PRIMARY KEY (account_id, key)
);
CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT '',
    width_mm REAL NOT NULL DEFAULT 20,
    height_mm REAL NOT NULL DEFAULT 15,
    dpi INTEGER NOT NULL DEFAULT 203,
    elements_json TEXT NOT NULL DEFAULT '[]',
    is_builtin INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL DEFAULT 0,
    updated_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS printers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL,
    driver TEXT NOT NULL DEFAULT '',
    port TEXT NOT NULL DEFAULT '',
    is_default INTEGER NOT NULL DEFAULT 0,
    is_puqu INTEGER NOT NULL DEFAULT 0,
    paper_width_mm REAL NOT NULL DEFAULT 20,
    paper_height_mm REAL NOT NULL DEFAULT 15,
    last_seen REAL NOT NULL DEFAULT 0,
    UNIQUE(account_id, name)
);
CREATE TABLE IF NOT EXISTS blacklist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL DEFAULT 0,
    user_key TEXT NOT NULL DEFAULT '',
    nickname TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'skip',
    note TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS prints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL DEFAULT 0,
    ts REAL NOT NULL DEFAULT 0,
    nickname TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    extracted TEXT NOT NULL DEFAULT '',
    template_id INTEGER NOT NULL DEFAULT 0,
    template_name TEXT NOT NULL DEFAULT '',
    printer TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ok',
    error TEXT NOT NULL DEFAULT '',
    label_path TEXT NOT NULL DEFAULT '',
    rule_mode TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL DEFAULT 0,
    ts REAL NOT NULL DEFAULT 0,
    topic TEXT NOT NULL DEFAULT 'system',
    level TEXT NOT NULL DEFAULT 'info',
    message TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL DEFAULT 0,
    ts REAL NOT NULL DEFAULT 0,
    nickname TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS idx_prints_ts ON prints(ts);
CREATE INDEX IF NOT EXISTS idx_logs_ts ON logs(ts);
CREATE INDEX IF NOT EXISTS idx_blacklist_acc ON blacklist(account_id);
"""


class Database:
    """单连接 + 互斥锁（跨线程安全，WAL 模式）。"""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else PATHS.db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False, timeout=15)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def executemany(self, sql: str, seq) -> None:
        with self._lock:
            self._conn.executemany(sql, seq)
            self._conn.commit()

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return list(self._conn.execute(sql, params).fetchall())

    def query_one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.commit()
                self._conn.close()
            except Exception:
                pass

    # ---------- 备份 / 恢复（SQLite 在线备份 API，WAL 下也能拿到一致快照） ----------
    def backup_to(self, dest_path: str | Path) -> None:
        """把当前库的一致快照写入 dest_path（自动包含 WAL 里的最新数据）。"""
        dest_path = Path(dest_path)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            self._conn.commit()
            dest = sqlite3.connect(str(dest_path))
            try:
                self._conn.backup(dest)
            finally:
                dest.close()

    def restore_from(self, src_path: str | Path) -> None:
        """用备份库覆盖当前库（先校验备份完整性；在同一把锁内原子替换页面）。"""
        src_path = Path(src_path)
        src = sqlite3.connect(str(src_path))
        try:
            chk = src.execute("PRAGMA integrity_check").fetchone()
            if not chk or str(chk[0]).lower() != "ok":
                raise ValueError("备份数据库完整性校验失败")
            tbl = src.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='templates'"
            ).fetchone()
            if not tbl:
                raise ValueError("备份文件不是弹幕打印助手的数据库（缺少 templates 表）")
            with self._lock:
                src.backup(self._conn)
                self._conn.commit()
        finally:
            src.close()


_db: Database | None = None


def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
    return _db


def reset_db_singleton() -> None:
    global _db
    _db = None