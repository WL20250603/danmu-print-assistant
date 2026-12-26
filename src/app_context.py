# -*- coding: utf-8 -*-
"""应用上下文：全部服务的创建与装配中枢（main.py 与 UI 之间的唯一桥梁）。"""
from __future__ import annotations

from PyQt6.QtCore import QObject

from src import events
from src.core.account import AccountService
from src.core.danmu_service import DanmuService
from src.core.log_service import LogService
from src.core.print_service import PrintService
from src.core.update_service import UpdateService
from src.store.database import get_db
from src.store.repo_blacklist import BlacklistRepo
from src.store.repo_printers import PrinterRepo
from src.store.repo_prints import PrintRepo
from src.store.repo_settings import SettingsRepo
from src.store.repo_templates import TemplateRepo


class AppContext(QObject):
    """全局上下文（服务容器）。"""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        # ---- 数据层 ----
        self.db = get_db()
        self.settings_repo = SettingsRepo(self.db)
        self.template_repo = TemplateRepo(self.db)
        self.printer_repo = PrinterRepo(self.db)
        self.print_repo = PrintRepo(self.db)
        self.blacklist_repo = BlacklistRepo(self.db)

        # 首次启动写入内置模板（幂等）
        from src.templates.defaults import builtin_templates

        try:
            self.template_repo.ensure_builtin(builtin_templates())
        except Exception:
            pass

        # ---- 基础服务 ----
        self.log_service = LogService(self.db, parent=self)
        self.account_service = AccountService(self.db)
        self.current_account = None

        # ---- 业务服务 ----
        self.print_service = PrintService(self.db, self.log_service, parent=self)
        self.danmu_service = DanmuService(self.db, self.log_service, self.print_service, parent=self)
        self.update_service = UpdateService(self.db, self.log_service, self.settings_repo, parent=self)

        # 懒加载：弹幕源管理器
        self._danmu_manager = None

    # ---------------- 账户 ----------------
    def login_account(self, account) -> None:
        """绑定当前账户到所有服务（切换账户时重新调用）。"""
        self.current_account = account
        aid = account.id if account is not None else 0
        self.log_service.set_account(aid)
        self.print_service.set_account(aid)
        self.danmu_service.set_account(aid, account.display_name if account else "")
        self.update_service.set_account(aid)
        events.emit(events.TOPIC_ACCOUNT_CHANGED, aid)

    # ---------------- 弹幕管理器 ----------------
    @property
    def danmu_manager(self):
        if self._danmu_manager is None:
            from src.danmu.manager import DanmuManager

            aid = self.current_account.id if self.current_account is not None else 0
            self._danmu_manager = DanmuManager(self.log_service, self.settings_repo, aid, parent=self)
            self.danmu_service.attach_manager(self._danmu_manager)
        return self._danmu_manager

    # ---------------- 生命周期 ----------------
    def startup_tasks(self) -> None:
        self.log_service.log("system", "弹幕打印助手已启动，运行日志已就绪", level="info")
        from PyQt6.QtCore import QTimer

        QTimer.singleShot(3000, lambda: self.update_service.check_async(manual=False))

    def shutdown_tasks(self) -> None:
        events.emit(events.TOPIC_APP_EXITING)
        try:
            if self._danmu_manager is not None:
                self._danmu_manager.stop()
        except Exception:
            pass
        try:
            self.print_service.shutdown(timeout=4.0)
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass