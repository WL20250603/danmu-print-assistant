# -*- coding: utf-8 -*-
# 应用路径管理：程序内一切文件路径的唯一定位源（对齐 RULE-14 §三·五「用户数据夹」）
# 原始位置：05、工程/01、上位机源码/src/app_paths.py
"""路径服务：用户数据、日志、缓存、导出、发布目录的统一入口。

纪律（RULE-14 §三·五）：
- 用户可改参数 / 记录 / 缓存只写入「用户数据」夹，不写进源码树；
- 打包后「用户数据」位于程序 exe 同级目录；开发模式下位于源码目录；
- 升级程序时保留「用户数据」。
"""
from __future__ import annotations

import sys
from pathlib import Path

DATA_DIR_NAME = "用户数据"


class AppPaths:
    """应用级路径单例。"""

    def __init__(self) -> None:
        self.base_dir: Path = self._detect_base_dir()
        self.data_dir: Path = self.base_dir / DATA_DIR_NAME
        self.log_dir: Path = self.data_dir / "日志"
        self.cache_dir: Path = self.data_dir / "缓存"
        self.avatar_dir: Path = self.cache_dir / "头像"
        self.export_dir: Path = self.data_dir / "导出"
        self.update_cache_dir: Path = self.data_dir / "更新缓存"
        self.labels_dir: Path = self.data_dir / "标签留档"
        self.ui_config_dir: Path = self.data_dir / "界面配置"  # 拖动排序 / 引导状态等（§7 拖动排序持久化）
        self._ensure_dirs()

    # ---------- 探测 ----------
    def _detect_base_dir(self) -> Path:
        """打包后 = exe 所在目录；开发模式 = 源码目录（src 的上一级）。"""
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent
        return Path(__file__).resolve().parent.parent

    def _ensure_dirs(self) -> None:
        for d in (
            self.data_dir,
            self.log_dir,
            self.cache_dir,
            self.avatar_dir,
            self.export_dir,
            self.update_cache_dir,
            self.labels_dir,
            self.ui_config_dir,
        ):
            try:
                d.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass  # 目录不可写时延后报错（由使用方给出中文提示）

    # ---------- 数据库 ----------
    def db_path(self) -> Path:
        return self.data_dir / "弹幕打印助手.db"

    def settings_path(self) -> Path:
        """应用设置文件（窗口偏好、最后登录账户等）。"""
        return self.data_dir / "应用设置.json"

    # ---------- 资源 ----------
    def assets_dir(self) -> Path:
        """打包资源目录（图标、字体等）。

        PyInstaller 单文件模式下，spec 的 datas 在运行时解包到 `sys._MEIPASS`
        （临时目录），而不是 exe 同级目录——原实现打包后取不到 logo.png。
        开发模式下资源就在源码目录的 assets 文件夹。
        """
        if getattr(sys, "frozen", False):
            base = str(getattr(sys, "_MEIPASS", "") or self.base_dir)
            return Path(base) / "assets"
        return self.base_dir / "assets"

    # ---------- 项目/发布目录 ----------
    def project_root(self) -> Path | None:
        """定位项目根（向上逐级查找含「07、发布产物」与「00、交接入口」的目录；兼容旧代际）。"""
        cur = self.base_dir
        for _ in range(6):
            if (cur / "07、发布产物").exists() and (
                (cur / "00、交接入口").exists() or (cur / "AGENTS.md").exists()
            ):
                return cur
            if (cur / "09、发布归档").exists() and (cur / "01、项目入口").exists():
                return cur
            if cur.parent == cur:
                break
            cur = cur.parent
        return None

    def release_root(self) -> Path | None:
        """发布根目录：<项目根>/07、发布产物（兼容旧 09、发布归档）。"""
        root = self.project_root()
        if root is None:
            return None
        current = root / "07、发布产物"
        if current.exists():
            return current
        legacy = root / "09、发布归档"
        return legacy if legacy.exists() else current

    def current_exe(self) -> Path:
        """当前运行的程序本体。"""
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve()
        return Path(sys.argv[0]).resolve()


# 全局单例
PATHS = AppPaths()


# ---------- 便捷函数 ----------
def data_dir() -> Path:
    return PATHS.data_dir


def db_path() -> Path:
    return PATHS.db_path()


def log_dir() -> Path:
    return PATHS.log_dir


def avatar_cache_dir() -> Path:
    return PATHS.avatar_dir


def export_dir() -> Path:
    return PATHS.export_dir


def update_cache_dir() -> Path:
    return PATHS.update_cache_dir


def labels_dir() -> Path:
    return PATHS.labels_dir


def assets_dir() -> Path:
    return PATHS.assets_dir()


def project_root() -> Path | None:
    return PATHS.project_root()


def release_root() -> Path | None:
    return PATHS.release_root()

