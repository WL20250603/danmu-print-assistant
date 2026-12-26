# -*- coding: utf-8 -*-
"""弹幕打印助手 · 启动入口（重建版 V0.0.27）。

用法：
    python main.py                      # 正常启动
    python main.py --hidden             # 开机自启：只驻留托盘
    python main.py --room <直播间地址>  # 启动后自动连接该抖音直播间（免登录）

2026-12-26 评审修订：
- 单实例锁（QLockFile）：重复启动只提示“已在运行”，避免两个实例同时抢打印造成重复出纸；
- 全局异常钩子：未处理异常写入 用户数据/日志/crash-YYYYMMDD.log，并弹中文错误提示（不静默闪退）。
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
import time
import traceback
from pathlib import Path

# 让源码根目录进 sys.path（开发模式 / PyInstaller 均可）
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _install_crash_hook() -> None:
    """未处理异常落盘 + 中文提示，避免打包后窗口闪退没有任何线索。"""

    def _handle(exc_type, exc, tb, thread_name: str = "main") -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log_path = ""
        try:
            from src.app_paths import PATHS

            PATHS.log_dir.mkdir(parents=True, exist_ok=True)
            log_path = str(PATHS.log_dir / time.strftime("crash-%Y%m%d.log"))
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} [{thread_name}] =====\n{text}\n")
        except Exception:
            pass
        if os.environ.get("QT_QPA_PLATFORM", "") == "offscreen":
            return
        try:
            from PyQt6.QtWidgets import QApplication, QMessageBox

            if QApplication.instance() is not None:
                detail = f"{exc_type.__name__}: {exc}"
                where = f"\n\n详细堆栈已写入：\n{log_path}" if log_path else ""
                QMessageBox.critical(None, "弹幕打印助手 - 程序异常", f"发生未处理的异常：\n{detail}{where}\n\n程序可能无法继续正常工作，建议重启软件。")
        except Exception:
            pass

    sys.excepthook = _handle

    def _thread_hook(args) -> None:
        _handle(args.exc_type, args.exc_value, args.exc_traceback, f"thread:{getattr(args.thread, 'name', '?')}")

    threading.excepthook = _thread_hook


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--hidden", action="store_true")
    parser.add_argument("--room", default="", help="启动后自动连接该抖音直播间地址（免登录）")
    args, _unknown = parser.parse_known_args()

    from PyQt6.QtCore import QLockFile, Qt
    from PyQt6.QtGui import QFont
    from PyQt6.QtWidgets import QApplication, QMessageBox

    from src.app_context import AppContext
    from src.app_paths import PATHS
    from src.app_settings import read_setting
    from src.core.power_guard import apply_prevent_sleep
    from src.ui.app_icon import app_icon
    from src.ui.main_window import MainWindow
    from src.ui.theme import apply_theme
    from src.version import PRODUCT_NAME, VERSION_STRING

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(PRODUCT_NAME)
    app.setApplicationDisplayName(PRODUCT_NAME)
    app.setApplicationVersion(VERSION_STRING)
    app.setOrganizationName("弹幕打印助手")
    app.setWindowIcon(app_icon())
    _install_crash_hook()

    # ---- 单实例锁：数据目录下弹幕打印助手.lock（进程异常退出后 QLockFile 会自动识别陈旧锁） ----
    lock = QLockFile(str(PATHS.data_dir / "弹幕打印助手.lock"))
    if not lock.tryLock(100):
        if os.environ.get("QT_QPA_PLATFORM", "") != "offscreen":
            QMessageBox.information(
                None,
                PRODUCT_NAME,
                "弹幕打印助手已经在运行中。\n请查看任务栏，或从右下角系统托盘的「弹幕打印助手」图标打开；不要重复启动，以免重复打印。",
            )
        return 0

    try:
        try:
            font = QFont("Microsoft YaHei UI")
            font.setPointSize(int(read_setting("font_size", 10) or 10))
            app.setFont(font)
        except Exception:
            pass
        apply_theme(app)

        # 防止系统休眠（直播挂机场景）
        try:
            apply_prevent_sleep(bool(read_setting("prevent_sleep", False)))
        except Exception:
            pass

        ctx = AppContext()
        win = MainWindow(ctx)

        # 托盘不可用时，--hidden / 启动时最小化 也强制显示主窗
        show = True
        if args.hidden or bool(read_setting("start_minimized", False)):
            try:
                from PyQt6.QtWidgets import QSystemTrayIcon

                show = not QSystemTrayIcon.isSystemTrayAvailable()
            except Exception:
                show = True
        if show:
            win.show()

        # --room：启动后自动切到「网页弹幕（免登录）」并连接该直播间
        if args.room:
            try:
                home = win.home
                idx = home.cb_mode.findData("web")
                if idx >= 0:
                    home.cb_mode.setCurrentIndex(idx)
                home.ed_room.setText(args.room)
                home.on_connect_clicked()
            except Exception:
                pass

        rc = app.exec()
        try:
            ctx.shutdown_tasks()
        except Exception:
            pass
        return rc
    finally:
        try:
            lock.unlock()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())