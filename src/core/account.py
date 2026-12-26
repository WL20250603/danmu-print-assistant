# -*- coding: utf-8 -*-
# 账户服务：注册/登录/默认账户/改密（接口契约 §2.4）
# 原始位置：05、工程/01、上位机源码/src/core/account.py
"""账户服务与密码哈希（PBKDF2-HMAC-SHA256，120000 轮）。"""
from __future__ import annotations

import hashlib
import secrets

from src import events
from src.core.errors import AppError
from src.store.database import Database
from src.store.models import UserAccount
from src.store.repo_users import UserRepo

# 常量（《数据模型.md》§三：PBKDF2 120000 轮；salt 为 16 字节随机 hex）
PBKDF2_ROUNDS = 120000
SALT_BYTES = 16
USERNAME_MAX_LEN = 32
# 内置默认账户名（首次启动自动创建）
DEFAULT_USERNAME = "默认用户"


def make_salt() -> str:
    """生成随机盐：16 字节随机数的十六进制字符串（32 字符）。"""
    return secrets.token_hex(SALT_BYTES)


def _salt_to_bytes(salt: str) -> bytes:
    """盐统一按十六进制解码；非法 hex 时退回 UTF-8 字节，保证兼容。"""
    try:
        return bytes.fromhex(salt)
    except (ValueError, TypeError):
        return str(salt).encode("utf-8")


def hash_password(password: str, salt: str) -> str:
    """PBKDF2-HMAC-SHA256 密码哈希（返回十六进制字符串）。"""
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), _salt_to_bytes(salt), PBKDF2_ROUNDS
    ).hex()


class AccountService:
    """账户服务：管理当前登录账户与密码校验。"""

    def __init__(self, db: Database) -> None:
        self._repo = UserRepo(db)
        self._current: UserAccount | None = None

    # ---------- 查询 ----------
    def current(self) -> UserAccount | None:
        """当前登录账户；未登录为 None。"""
        return self._current

    # ---------- 注册 ----------
    def register(
        self, username: str, display_name: str, password: str = "", is_admin: bool = False
    ) -> UserAccount:
        """注册账户；用户名非空且 ≤32 字符且不重名，违规抛 AppError（中文）。"""
        name = (username or "").strip()
        if not name:
            raise AppError("账户名不能为空，请输入账户名")
        if len(name) > USERNAME_MAX_LEN:
            raise AppError(f"账户名不能超过 {USERNAME_MAX_LEN} 个字符，请缩减后重试")
        if self._repo.get_by_username(name) is not None:
            raise AppError(f"账户名【{name}】已存在，请换一个账户名")
        display = (display_name or "").strip() or name
        return self._repo.create(name, display, password, is_admin)

    # ---------- 登录 / 登出 ----------
    def login(self, username: str, password: str = "") -> UserAccount:
        """登录账户；账户不存在或密码不匹配抛 AppError（统一提示，不泄露账户是否存在）。"""
        account = self._repo.get_by_username((username or "").strip())
        if account is None:
            raise AppError("账户名或密码不正确")
        if account.password_hash:
            # 账户设置了密码：必须匹配
            if hash_password(password, account.password_salt) != account.password_hash:
                raise AppError("账户名或密码不正确")
        # 命中：更新登录时间并设为当前账户
        self._repo.touch_login(account.id)
        refreshed = self._repo.get(account.id)
        if refreshed is not None:
            account = refreshed
        self._current = account
        events.emit(events.TOPIC_ACCOUNT_CHANGED, account.id)
        return account

    def logout(self) -> None:
        """登出当前账户。"""
        self._current = None
        events.emit(events.TOPIC_ACCOUNT_CHANGED, 0)

    # ---------- 默认账户 ----------
    def ensure_default_account(self) -> UserAccount:
        """首次启动（accounts 为空）自动创建「默认用户」（无密码、管理员）；幂等。

        已有账户时：优先返回当前账户；若当前为空且存在无密码账户，则自动进入（打开即用），
        有密码的账户仍须显式登录。
        """
        if self._current is not None:
            return self._current
        if self._repo.count() == 0:
            account = self.register(DEFAULT_USERNAME, DEFAULT_USERNAME, "", is_admin=True)
            self._current = account
            events.emit(events.TOPIC_ACCOUNT_CHANGED, account.id)
            return account
        account = self._repo.get_by_username(DEFAULT_USERNAME)
        if account is None:
            all_accounts = self._repo.list_all()
            if not all_accounts:
                raise AppError("账户数据异常：未能找到可用账户，请重启程序重试")
            account = all_accounts[0]
        if not account.password_hash:
            # 无密码账户可直接进入
            self._current = account
            events.emit(events.TOPIC_ACCOUNT_CHANGED, account.id)
        return account

    # ---------- 修改密码 ----------
    def change_password(self, uid: int, old: str, new: str) -> None:
        """修改密码：原密码不符抛 AppError；new 为空表示清除密码（变为无密码账户）。"""
        account = self._repo.get(uid)
        if account is None:
            raise AppError("账户不存在或已被删除，请刷新账户列表后重试")
        if account.password_hash and hash_password(old, account.password_salt) != account.password_hash:
            raise AppError("原密码不正确，请重新输入")
        if new:
            salt = make_salt()
            self._repo.set_password(uid, hash_password(new, salt), salt)
        else:
            self._repo.set_password(uid, "", "")
        if self._current is not None and self._current.id == uid:
            refreshed = self._repo.get(uid)
            if refreshed is not None:
                self._current = refreshed

