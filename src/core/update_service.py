# -*- coding: utf-8 -*-
"""更新检查（重建版：离线可用；更新源未配置时如实提示）。"""
from __future__ import annotations

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from src.store.database import Database
from src.store.repo_settings import SettingsRepo
from src.version import VERSION_STRING


class UpdateService(QObject):
    update_checked = pyqtSignal(str)  # 中文结果说明

    def __init__(self, db: Database, log_service, settings_repo: SettingsRepo, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._log = log_service
        self._settings = settings_repo
        self._account_id = 0

    def set_account(self, account_id: int) -> None:
        self._account_id = int(account_id or 0)

    def check_async(self, manual: bool = False) -> None:
        QTimer.singleShot(80, lambda: self.check_now(manual))

    def check_now(self, manual: bool = False) -> str:
        """执行一次版本状态检查并返回真实提示文案（重建版为离线版，不做下载/替换）。"""
        url = str(self._settings.get(self._account_id, "更新源", "") or "").strip()
        if not url:
            msg = f"当前版本 {VERSION_STRING}：离线重建版，未配置在线更新源，无可用更新。"
        else:
            msg = f"当前版本 {VERSION_STRING}：已配置更新源但重建版未启用在线下载，暂不执行在线更新。"
        self._log.log("update", msg, "info")
        self.update_checked.emit(msg)
        return msg