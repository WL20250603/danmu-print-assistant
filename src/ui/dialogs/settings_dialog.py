# -*- coding: utf-8 -*-
# 统一设置对话框：启动与窗口 / 通知 / 更新 / 数据与备份
# 位置：05、工程/01、上位机源码/src/ui/dialogs/settings_dialog.py
"""统一设置页。

范围原则（皇帝 2026-12-02 定）
------------------------------
**项目需要什么才做什么**。本软件是单机直播打印工具：单一品牌蓝、无云端、无第三方
供应商、无多账户。所以这里只放四组真会被用到的设置；「换强调色 / 背景图 / 云同步 /
隐私统计 / 关于」这类别的项目需要、本项目不需要的区块一律不摆——摆出来就是假门。

四组与实现的对应：
- 启动与窗口 → tray.py（HKCU\\...\\Run）/ main_window.closeEvent / core/power_guard
- 通知       → 托盘气泡与提示音开关
- 更新       → 主窗口「版本管理」卡的检查更新 + 关于页更新内容
- 数据与备份 → 把数据库与应用设置复制到备份目录，可回滚
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontMetrics, QIcon
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.app_paths import PATHS
from src.ui.theme import Tokens
from src.ui.widgets.icons import icon_pixmap
from src.ui.widgets.switch import Switch
from src.version import PRODUCT_NAME, VERSION_STRING


# ---------- 设置读写（统一走 src/app_settings.py） ----------
def _read(key: str, default):
    from src.app_settings import read

    return read(key, default)


def _write(key: str, value) -> None:
    from src.app_settings import write

    write(key, value)


def _button(text: str, primary: bool = False) -> QPushButton:
    """按设计系统取按钮样式。

    默认 QPushButton 是白底白边，落在白色卡片上等于看不见；这里直接按 token 写成
    inline 样式：卡片内一律 ghost（透明底 + 强描边），只有"立即备份"这类主动作用
    用 primary。用 inline 而不用全局 QSS 的 btnStyle 选择器——祖先设过 styleSheet
    时属性选择器求值不稳定（首版「立即备份」就被渲染成白底白字）。
    """
    btn = QPushButton(text)
    if primary:
        btn.setStyleSheet(
            f"QPushButton{{background:{Tokens.BRAND};border:1px solid {Tokens.BRAND_DEEP};"
            f"border-radius:8px;padding:6px 13px;color:#FFFFFF;font-weight:600;font-size:12px;}}"
            f"QPushButton:hover{{background:{Tokens.BRAND_DEEP};}}"
            f"QPushButton:pressed{{background:{Tokens.BRAND_DEEP};padding:7px 13px 5px 13px;}}"
        )
    else:
        btn.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {Tokens.LINE_STRONG};"
            f"border-radius:8px;padding:6px 13px;color:{Tokens.MUTED};font-weight:600;font-size:12px;}}"
            f"QPushButton:hover{{background:{Tokens.ACCENT_SOFT};border-color:{Tokens.BRAND_GLOW};"
            f"color:{Tokens.BRAND_DEEP};}}"
            f"QPushButton:pressed{{background:{Tokens.ACCENT_SOFT};border-color:{Tokens.BRAND};"
            f"color:{Tokens.BRAND};}}"
        )
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


def _ask(parent: QWidget, title: str, text: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Question)
    yes = box.addButton("确定", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes


def _info(parent: QWidget, title: str, text: str) -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Information)
    box.addButton("知道了", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


class SettingsDialog(QDialog):
    """统一设置（四组，全部为真开关）。"""

    #: 备份路径显示的最大像素宽（超出中间省略，完整路径进 tooltip）
    _PATH_ELIDE_PX = 470

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"设置 · {PRODUCT_NAME}")
        self.resize(820, 640)
        self.setMinimumSize(720, 560)
        self._build_ui()

    # ================= 骨架 =================
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        head = QWidget()
        head_lay = QVBoxLayout(head)
        head_lay.setContentsMargins(22, 16, 22, 12)
        head_lay.setSpacing(2)
        title = QLabel("设置")
        title.setStyleSheet("font-size:18px;font-weight:700;")
        head_lay.addWidget(title)
        subtitle = QLabel("改动立即生效并保存到 用户数据/应用设置.json，重启后保持。")
        subtitle.setProperty("class", "muted")
        subtitle.setStyleSheet(f"color:{Tokens.MUTED};")
        head_lay.addWidget(subtitle)
        root.addWidget(head)

        body = QHBoxLayout()
        body.setContentsMargins(16, 0, 16, 0)
        body.setSpacing(14)
        root.addLayout(body, 1)

        self._nav = QListWidget()
        self._nav.setFixedWidth(168)
        self._nav.setStyleSheet(
            f"QListWidget{{background:{Tokens.SURFACE};border:1px solid {Tokens.LINE};"
            f"border-radius:{Tokens.RADIUS_CARD}px;padding:6px;outline:0;}}"
            f"QListWidget::item{{height:38px;border-radius:8px;padding-left:6px;}}"
            f"QListWidget::item:selected{{background:{Tokens.ACCENT_SOFT};color:{Tokens.BRAND_DEEP};}}"
        )
        body.addWidget(self._nav)

        self._stack = QStackedWidget()
        body.addWidget(self._stack, 1)

        self._add_page("启动与窗口", "home", self._page_startup())
        self._add_page("更新", "about", self._page_update())
        self._add_page("数据与备份", "folder", self._page_backup())

        self._nav.currentRowChanged.connect(self._stack.setCurrentIndex)
        self._nav.setCurrentRow(0)

        foot = QHBoxLayout()
        foot.setContentsMargins(22, 10, 22, 16)
        btn_reset = _button("恢复默认设置")
        btn_reset.setToolTip("清空 应用设置.json，回到出厂值（不动模板、打印记录与账户）。")
        btn_reset.clicked.connect(self._reset_all)
        foot.addWidget(btn_reset)
        foot.addStretch(1)
        btn_close = _button("关闭", primary=True)
        btn_close.clicked.connect(self.accept)
        foot.addWidget(btn_close)
        root.addLayout(foot)

    def _add_page(self, name: str, icon_name: str, page: QWidget) -> None:
        item = QListWidgetItem(QIcon(icon_pixmap(icon_name, 16, Tokens.MUTED)), name)
        self._nav.addItem(item)
        self._stack.addWidget(page)

    # ================= 行控件 =================
    def _row(self, title: str, subtitle: str = "") -> tuple[QWidget, QHBoxLayout]:
        """一行设置：标题在左、控件在右，说明独占下一行（不与控件抢高度）。"""
        wrap = QWidget()
        outer = QVBoxLayout(wrap)
        outer.setContentsMargins(0, 10, 0, 10)
        outer.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(8)
        label = QLabel(title)
        label.setStyleSheet("font-size:13px;")
        top.addWidget(label, 1)
        outer.addLayout(top)

        if subtitle:
            hint = QLabel(subtitle)
            hint.setProperty("class", "muted")
            hint.setStyleSheet(f"color:{Tokens.MUTED};")
            hint.setWordWrap(True)
            outer.addWidget(hint)
        return wrap, top

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{Tokens.LINE_SOFT};border:0;")
        return line

    def _card(self, title: str, subtitle: str = "") -> tuple[QWidget, QVBoxLayout]:
        card = QWidget()
        # 用 objectName 限定选择器：否则 QWidget{} 会级联到卡片内每一层子控件，
        # 给每个内部容器都画一圈边框+白底（首版就踩了这个坑，行里出现"框中框"）。
        card.setObjectName("settingsCard")
        card.setStyleSheet(
            f"QWidget#settingsCard{{background:{Tokens.SURFACE};border:1px solid {Tokens.LINE};"
            f"border-radius:{Tokens.RADIUS_CARD}px;}}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(0)
        if title:
            head = QLabel(title)
            head.setStyleSheet("font-size:13px;font-weight:700;border:0;")
            lay.addWidget(head)
        if subtitle:
            hint = QLabel(subtitle)
            hint.setProperty("class", "muted")
            hint.setWordWrap(True)
            hint.setStyleSheet(f"border:0;color:{Tokens.MUTED};")
            lay.addWidget(hint)
        return card, lay

    def _switch(self, lay: QVBoxLayout, key: str, default: bool, title: str, subtitle: str = "") -> Switch:
        row, row_lay = self._row(title, subtitle)
        sw = Switch()
        sw.setChecked(bool(_read(key, default)))
        sw.toggled.connect(lambda checked, k=key: _write(k, bool(checked)))
        row_lay.addWidget(sw, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(row)
        return sw

    def _scroll_page(self) -> tuple[QScrollArea, QVBoxLayout]:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet("QScrollArea{background:transparent;border:0;}")
        body = QWidget()
        body.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(2, 2, 8, 8)
        lay.setSpacing(12)
        area.setWidget(body)
        return area, lay

    def _elide_path(self, path: str) -> str:
        metrics = QFontMetrics(self.font())
        return metrics.elidedText(path, Qt.TextElideMode.ElideMiddle, self._PATH_ELIDE_PX)

    # ================= 1. 启动与窗口 =================
    def _page_startup(self) -> QWidget:
        area, page = self._scroll_page()
        card, lay = self._card("开机与启动")

        self._autostart_switch = self._switch(
            lay, "autostart", False,
            "开机自启",
            "写 HKCU\\...\\Run，启动命令带 --hidden（静默进托盘，不弹主窗）。",
        )
        self._autostart_switch.blockSignals(True)
        try:
            from src.ui.tray import autostart_enabled

            self._autostart_switch.setChecked(bool(autostart_enabled()))
        except Exception:
            pass
        self._autostart_switch.blockSignals(False)
        self._autostart_switch.toggled.connect(self._toggle_autostart)

        self._switch(lay, "start_minimized", False, "启动时最小化", "手动启动也直接进托盘，不弹主窗。")
        page.addWidget(card)

        card2, lay2 = self._card("窗口行为")
        self._switch(lay2, "close_to_tray", True, "关闭到托盘", "点右上角关闭只隐藏，退出走托盘菜单。")
        lay2.addWidget(self._divider())
        self._switch(lay2, "confirm_exit", False, "退出前询问", "真正退出时弹一次确认，防直播中误关。")
        page.addWidget(card2)

        card3, lay3 = self._card("运行期间")
        self._switch(
            lay3, "prevent_sleep", False,
            "防止系统休眠",
            "直播挂机时保持系统唤醒，避免睡眠断掉弹幕连接；退出软件即恢复。",
        )
        page.addWidget(card3)
        page.addStretch(1)
        return area

    def _toggle_autostart(self, enabled: bool) -> None:
        try:
            from src.ui.tray import set_autostart

            if not set_autostart(bool(enabled)):
                _info(self, "设置失败", "写注册表失败（可能被安全软件拦截），本次未生效。")
        except Exception:
            pass

    # ================= 3. 更新 =================
    def _page_update(self) -> QWidget:
        area, page = self._scroll_page()
        card, lay = self._card("版本")
        row, row_lay = self._row("当前版本", VERSION_STRING)
        btn_content = _button("查看更新内容")
        btn_content.setToolTip("打开「关于」里的更新内容（按版本逐条平铺）。")
        btn_content.clicked.connect(self._open_changelog)
        row_lay.addWidget(btn_content)
        lay.addWidget(row)
        lay.addWidget(self._divider())

        row2, row2_lay = self._row("检查版本状态", "读取本地更新源配置并给出当前版本提示。")
        btn_check = _button("立即检查")
        btn_check.clicked.connect(self._check_update)
        row2_lay.addWidget(btn_check)
        lay.addWidget(row2)
        self._update_result_label = QLabel("")
        self._update_result_label.setWordWrap(True)
        self._update_result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._update_result_label.setStyleSheet(f"color:{Tokens.MUTED};border:0;")
        lay.addWidget(self._update_result_label)
        page.addWidget(card)

        card2, lay2 = self._card("更新方式", "本重建版是本地离线版本：不包含在线自动下载与自动替换程序。")
        tip = QLabel("更新源配置键：用户数据/应用设置.json（重建版只读提示，不会联网下载或覆盖程序）。")
        tip.setProperty("class", "muted")
        tip.setStyleSheet(f"color:{Tokens.MUTED};")
        tip.setWordWrap(True)
        lay2.addWidget(tip)
        page.addWidget(card2)
        page.addStretch(1)
        return area

    def _open_changelog(self) -> None:
        from src.ui.dialogs.about import AboutDialog

        AboutDialog(self).exec()

    def _check_update(self) -> None:
        window = self.parent()
        ctx = getattr(window, "ctx", None)
        svc = getattr(ctx, "update_service", None)
        if svc is not None:
            msg = svc.check_now(manual=True)
            self._update_result_label.setText(msg)
            return
        self._update_result_label.setText(f"当前版本 {VERSION_STRING}：离线重建版，无可用更新。")

    # ================= 4. 数据与备份 =================
    def _page_backup(self) -> QWidget:
        area, page = self._scroll_page()
        card, lay = self._card("备份", "备份数据库（模板 / 打印记录 / 账户）与应用设置；日志与缓存不进备份。")

        # 备份目录：标题行放两个按钮，路径单独一行中间省略
        row = QWidget()
        outer = QVBoxLayout(row)
        outer.setContentsMargins(0, 10, 0, 10)
        outer.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(8)
        name = QLabel("备份目录")
        name.setStyleSheet("font-size:13px;")
        top.addWidget(name, 1)
        btn_dir = _button("更改…")
        btn_dir.clicked.connect(self._pick_backup_dir)
        top.addWidget(btn_dir)
        btn_open = _button("打开")
        btn_open.clicked.connect(self._open_backup_dir)
        top.addWidget(btn_open)
        outer.addLayout(top)

        self._backup_dir_label = QLabel("")
        self._backup_dir_label.setProperty("class", "muted")
        self._backup_dir_label.setStyleSheet(f"color:{Tokens.MUTED};")
        self._refresh_backup_dir_label()
        outer.addWidget(self._backup_dir_label)
        lay.addWidget(row)
        lay.addWidget(self._divider())

        row2, row2_lay = self._row("立即备份", "在备份目录下生成 时间戳/ 一份完整副本。")
        btn_now = _button("立即备份", primary=True)
        btn_now.clicked.connect(self._backup_now)
        row2_lay.addWidget(btn_now)
        btn_restore = _button("从最近备份恢复")
        btn_restore.clicked.connect(self._restore_latest)
        row2_lay.addWidget(btn_restore)
        lay.addWidget(row2)
        lay.addWidget(self._divider())

        row3, row3_lay = self._row("保留份数", "超出后自动删最旧的一份。")
        self._keep_spin = QSpinBox()
        # Qt6 用 QSS 画三角箭头会退化成黑方块，这里交回 Fusion 的 +/− 符号
        self._keep_spin.setButtonSymbols(QSpinBox.ButtonSymbols.PlusMinus)
        self._keep_spin.setRange(1, 50)
        self._keep_spin.setFixedWidth(78)
        self._keep_spin.setValue(int(_read("备份保留份数", 5) or 5))
        self._keep_spin.valueChanged.connect(lambda v: _write("备份保留份数", int(v)))
        row3_lay.addWidget(self._keep_spin)
        lay.addWidget(row3)
        page.addWidget(card)
        page.addStretch(1)
        return area

    def _backup_dir(self) -> Path:
        raw = str(_read("备份目录", "") or "").strip()
        base = Path(raw) if raw else (PATHS.data_dir / "备份")
        try:
            base.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        return base

    def _refresh_backup_dir_label(self) -> None:
        full = str(self._backup_dir())
        self._backup_dir_label.setText(self._elide_path(full))
        self._backup_dir_label.setToolTip(full)

    def _pick_backup_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择备份目录", str(self._backup_dir()))
        if not path:
            return
        _write("备份目录", path)
        self._refresh_backup_dir_label()

    def _open_backup_dir(self) -> None:
        import os

        try:
            os.startfile(str(self._backup_dir()))  # noqa: S606 - 仅 Windows，打开资源管理器
        except Exception:
            pass

    def _backup_db_to(self, target_file: Path) -> None:
        """用 SQLite 在线备份 API 生成一致快照（包含 WAL 中尚未 checkpoint 的数据）。"""
        ctx = getattr(self.parent(), "ctx", None)
        db = getattr(ctx, "db", None)
        if db is not None and hasattr(db, "backup_to"):
            db.backup_to(target_file)
            return
        import sqlite3

        src = sqlite3.connect(str(PATHS.db_path()))
        dest = sqlite3.connect(str(target_file))
        try:
            src.backup(dest)
        finally:
            dest.close()
            src.close()

    def _backup_now(self, silent: bool = False, protect: Path | None = None) -> bool:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = self._backup_dir() / stamp
        # 同一秒连点两次时避免覆盖前一份
        n = 2
        while target.exists():
            target = self._backup_dir() / f"{stamp}-{n}"
            n += 1
        try:
            target.mkdir(parents=True, exist_ok=True)
            self._backup_db_to(target / "弹幕打印助手.db")
            if PATHS.settings_path().exists():
                shutil.copy2(PATHS.settings_path(), target / "应用设置.json")
        except Exception as exc:
            if not silent:
                _info(self, "备份失败", f"写入失败：{exc}")
            return False
        removed = self._prune_backups(protect=protect)
        if not silent:
            tail = f"，已清理 {removed} 份旧备份" if removed else ""
            _info(self, "备份完成", f"已备份到：\n{target}{tail}")
        return True

    def _prune_backups(self, protect: Path | None = None) -> int:
        keep = max(1, int(_read("备份保留份数", 5) or 5))
        try:
            folders = sorted([p for p in self._backup_dir().iterdir() if p.is_dir()], key=lambda p: p.name)
        except OSError:
            return 0
        # 受保护目录（正在被恢复的那一份）不参与清理
        if protect is not None:
            folders = [p for p in folders if p.resolve() != protect.resolve()]
        removed = 0
        for folder in (folders[:-keep] if len(folders) > keep else []):
            try:
                shutil.rmtree(folder)
                removed += 1
            except OSError:
                pass
        return removed

    def _restore_latest(self) -> None:
        try:
            folders = sorted([p for p in self._backup_dir().iterdir() if p.is_dir()], key=lambda p: p.name)
        except OSError:
            folders = []
        if not folders:
            _info(self, "没有备份", "备份目录里还没有任何备份，请先点【立即备份】。")
            return
        latest = folders[-1]
        db_file = latest / "弹幕打印助手.db"
        if not db_file.exists():
            _info(self, "备份不完整", f"{latest} 里没有数据库文件，已中止。")
            return
        if not _ask(
            self, "确认恢复",
            f"将用 {latest.name} 的备份覆盖当前数据库，\n当前数据会先自动备份一份。\n恢复使用 SQLite 在线恢复，完成后界面数据会重新载入。",
        ):
            return
        try:
            # 恢复前先完整备份当前数据（失败则不继续覆盖；保护正在恢复的备份不被保留份数清理）
            if not self._backup_now(silent=True, protect=latest):
                _info(self, "恢复中止", "恢复前的自动备份失败，为避免丢数据已中止恢复。")
                return
            ctx = getattr(self.parent(), "ctx", None)
            db = getattr(ctx, "db", None)
            if db is not None and hasattr(db, "restore_from"):
                db.restore_from(db_file)
            else:
                import sqlite3

                src = sqlite3.connect(str(db_file))
                dest = sqlite3.connect(str(PATHS.db_path()))
                try:
                    chk = src.execute("PRAGMA integrity_check").fetchone()
                    if not chk or str(chk[0]).lower() != "ok":
                        raise ValueError("备份数据库完整性校验失败")
                    src.backup(dest)
                    dest.commit()
                finally:
                    dest.close()
                    src.close()
        except Exception as exc:
            _info(self, "恢复失败", f"恢复未完成：{exc}")
            return
        _info(self, "恢复完成", "数据库已恢复（恢复前的数据也已自动备份）。界面数据已重新载入；若个别页面未刷新请重启软件。")

    # ================= 底部：恢复默认 =================
    def _reset_all(self) -> None:
        if not _ask(
            self,
            "确认恢复默认",
            "将清空 应用设置.json（开机自启 / 通知 / 备份等偏好）。\n"
            "模板、打印记录、账户、黑名单不受影响。\n恢复后需要重启软件。",
        ):
            return
        try:
            if PATHS.settings_path().exists():
                PATHS.settings_path().unlink()
        except OSError:
            pass
        _info(self, "已恢复", "设置已清空，请重启软件生效。")
