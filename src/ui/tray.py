# -*- coding: utf-8 -*-
# 托盘常驻 + 关闭到托盘 + 开机自启（规范 §3.2 落地件）
# 位置：05、工程/01、上位机源码/src/ui/tray.py
"""托盘控制器。

规范 §3.2 规定项：
- 托盘常驻：左键单击唤起主窗；右键菜单含「显示主窗 / 核心动作 / 开机自启 / 关闭到托盘 / 退出」；
- closeToTray 开启时 close 只隐藏到托盘（MainWindow.closeEvent 拦截）；
- 开机自启写 HKCU\\...\\Run，启动命令追加 --hidden；
- 托盘通知双通道（气泡提醒 + 窗口 toast 由调用方负责）。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from src.app_paths import PATHS
from src.app_settings import read_setting, write_setting
from src.ui.app_icon import app_icon
from src.version import PRODUCT_NAME

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_VALUE = PRODUCT_NAME


# ---------- 开机自启（注册表 HKCU Run） ----------
def _startup_command() -> str:
    """开机自启命令：打包后 exe 直启；开发模式用 pythonw main.py，均追加 --hidden。"""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}" --hidden'
    main_py = PATHS.base_dir / "main.py"
    return f'"{sys.executable}" "{main_py}" --hidden'


def autostart_enabled() -> bool:
    try:
        import winreg  # noqa: PLC0415 - 仅 Windows 需要

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, _AUTOSTART_VALUE)
            return bool(str(value).strip())
    except FileNotFoundError:
        return False
    except Exception:
        return False


def set_autostart(enabled: bool) -> bool:
    """写/删 HKCU Run 项；失败返回 False（不抛异常，不阻塞界面）。"""
    try:
        import winreg  # noqa: PLC0415

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(key, _AUTOSTART_VALUE, 0, winreg.REG_SZ, _startup_command())
            else:
                try:
                    winreg.DeleteValue(key, _AUTOSTART_VALUE)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


class TrayController:
    """托盘常驻控制器：菜单动作与主窗口联动。"""

    def __init__(self, window) -> None:
        self._window = window
        self._menu = QMenu()

        self.act_show = QAction("显示主窗", self._menu)
        self.act_show.triggered.connect(self.show_window)
        self.act_core = QAction("连接弹幕", self._menu)
        self.act_core.triggered.connect(self._trigger_core_action)
        self.act_autostart = QAction("开机自启", self._menu)
        self.act_autostart.setCheckable(True)
        self.act_autostart.setChecked(autostart_enabled())
        self.act_autostart.toggled.connect(self._toggle_autostart)
        self.act_close_to_tray = QAction("关闭到托盘", self._menu)
        self.act_close_to_tray.setCheckable(True)
        self.act_close_to_tray.setChecked(bool(read_setting("close_to_tray", True)))
        self.act_close_to_tray.toggled.connect(self._toggle_close_to_tray)
        self.act_quit = QAction("退出", self._menu)
        self.act_quit.triggered.connect(self.quit_app)

        for act in (
            self.act_show,
            self.act_core,
            None,
            self.act_autostart,
            self.act_close_to_tray,
            None,
            self.act_quit,
        ):
            if act is None:
                self._menu.addSeparator()
            else:
                self._menu.addAction(act)
        self._menu.aboutToShow.connect(self._refresh_core_label)

        icon = app_icon()
        if icon.isNull():
            icon = QApplication.windowIcon()
        self._tray = QSystemTrayIcon(icon, self._window)
        self._tray.setToolTip(PRODUCT_NAME)
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)

        # 回填主窗开关：关闭到托盘
        self._window._close_to_tray = bool(read_setting("close_to_tray", True))
        # 关闭到托盘开启时，「关窗」不代表退出（退出走托盘菜单）
        QApplication.instance().setQuitOnLastWindowClosed(not self._window._close_to_tray)

    # ---------- 生命周期 ----------
    def show(self) -> None:
        self._tray.show()

    # ---------- 动作 ----------
    def show_window(self) -> None:
        win = self._window
        win.showNormal() if win.isMinimized() else None
        win.show()
        win.raise_()
        win.activateWindow()

    def _on_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_window()

    def _refresh_core_label(self) -> None:
        """菜单展开时同步核心动作文案（连接 ↔ 停止）。"""
        try:
            text = self._window.btn_connect.text()
            self.act_core.setText(f"{text}（核心动作）")
        except Exception:
            pass

    def _trigger_core_action(self) -> None:
        try:
            self._window.btn_connect.click()
        except Exception:
            pass

    def _toggle_autostart(self, enabled: bool) -> None:
        ok = set_autostart(bool(enabled))
        write_setting("autostart", bool(enabled))
        if not ok:
            self.act_autostart.blockSignals(True)
            self.act_autostart.setChecked(not enabled)
            self.act_autostart.blockSignals(False)

    def _toggle_close_to_tray(self, enabled: bool) -> None:
        write_setting("close_to_tray", bool(enabled))
        self._window._close_to_tray = bool(enabled)
        QApplication.instance().setQuitOnLastWindowClosed(not bool(enabled))

    def quit_app(self) -> None:
        self._window._really_quit = True
        self._tray.hide()
        QApplication.quit()

