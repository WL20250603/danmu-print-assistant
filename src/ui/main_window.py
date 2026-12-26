# -*- coding: utf-8 -*-
"""主窗口（重建版）：左侧导航 + 首页 / 模板库 / 设备库 / 日志 四个页面。

首页承载全部核心链路：弹幕来源连接 → 触发规则（纯数字/数字+文字/关键词 + 防重 + 黑名单 +
孤品模式）→ 自动打印 → 实时弹幕流与打印回执。
"""
from __future__ import annotations

import os
import time

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QImage, QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
    QSpinBox, QStackedWidget, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from src import events
from src.app_paths import PATHS
from src.app_settings import read_setting
from src.printer import discovery, win_api
from src.printer.renderer import render_preview
from src.store.models import Template
from src.templates.model import SAMPLE_DATA
from src.ui.app_icon import app_icon
from src.ui.theme import Tokens, color, is_dark, refresh_theme, repolish
from src.ui.widgets.icons import icon_pixmap
from src.ui.widgets.switch import Switch
from src.ui.widgets.toast import Toast
from src.version import PRODUCT_NAME, VERSION_STRING


def _confirm(parent, title: str, text: str) -> bool:
    """中文确认对话框（固定「确定 / 取消」，不依赖 Qt 英文标准按钮）。"""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Question)
    yes = box.addButton("确定", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


def _fmt_ts(ts: float, with_date: bool = False) -> str:
    try:
        return time.strftime("%m-%d %H:%M:%S" if with_date else "%H:%M:%S", time.localtime(ts))
    except Exception:
        return ""


def _icon(name: str, size: int = 18, col: str | None = None) -> QIcon:
    pm = icon_pixmap(name, size, col or color("TEXT_2"))
    return QIcon(pm) if pm is not None else QIcon()


def _pixmap_from_pil(pil_img, max_w: int, max_h: int) -> QPixmap:
    rgb = pil_img.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888).copy()
    pm = QPixmap.fromImage(qimg)
    return pm.scaled(max_w, max_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _card() -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName("Card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)
    return f, lay


class NavRail(QFrame):
    """左侧导航：品牌 + 4 个页面入口 + 主题切换 + 版本号。"""

    def __init__(self, main) -> None:
        super().__init__()
        self._main = main
        self.setObjectName("SideRail")
        self.setFixedWidth(182)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 16, 12, 12)
        lay.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(8)
        logo = QLabel()
        logo.setFixedSize(30, 30)
        icon = app_icon()
        logo.setPixmap(icon.pixmap(30, 30))
        brand.addWidget(logo)
        col = QVBoxLayout()
        col.setSpacing(0)
        t1 = QLabel("弹幕打印助手")
        t1.setStyleSheet("font-size: 14px; font-weight: 700;")
        t2 = QLabel("直播互动 · 自动打印")
        t2.setObjectName("Muted")
        col.addWidget(t1); col.addWidget(t2)
        brand.addLayout(col)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(14)

        self.buttons: list[QPushButton] = []
        for i, (text, icon_name, tip) in enumerate((
            ("首页", "home", "首页（Ctrl+1）"),
            ("模板库", "templates", "模板库（Ctrl+2）"),
            ("设备库", "device", "设备库（Ctrl+3）"),
            ("日志", "logs", "日志与记录（Ctrl+4）"),
        )):
            btn = QPushButton(f"  {text}")
            btn.setObjectName("NavBtn")
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(tip)
            btn.setIcon(_icon(icon_name, 18))
            btn.setIconSize(pm_size(18))
            btn.setFixedHeight(40)
            btn.clicked.connect(lambda _=False, b=btn: self._main.switch_page_by_button(b))
            self.buttons.append(btn)
            lay.addWidget(btn)
        self.buttons[0].setChecked(True)
        lay.addStretch(1)

        self.btn_theme = QPushButton("  切换深色主题" if not is_dark() else "  切换浅色主题")
        self.btn_theme.setObjectName("GhostBtn")
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme.setIcon(_icon("theme", 16))
        self.btn_theme.setIconSize(pm_size(16))
        self.btn_theme.clicked.connect(self._main.toggle_theme)
        lay.addWidget(self.btn_theme)

        ver = QLabel(f"V{VERSION_STRING.split('-V')[-1] if '-V' in VERSION_STRING else VERSION_STRING}")
        ver.setObjectName("Muted")
        ver.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(ver)
        lay.addSpacing(4)


def pm_size(s: int):
    from PyQt6.QtCore import QSize

    return QSize(s, s)


# =====================================================================
# 首页
# =====================================================================
class HomePage(QWidget):
    def __init__(self, ctx, main) -> None:
        super().__init__()
        self.ctx = ctx
        self.main = main
        self._feed_count = 0
        self._build_ui()
        self._wire_signals()
        self.load_state()

    # ---------- UI ----------
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)

        # 标题
        head = QHBoxLayout()
        title = QLabel("首页")
        title.setObjectName("H1")
        head.addWidget(title)
        sub = QLabel("抖音直播弹幕 → 规则判定 → 自动打印（普趣标签机）")
        sub.setObjectName("Sub")
        head.addSpacing(10); head.addWidget(sub)
        head.addStretch(1)
        self.lb_conn_pill = QLabel("弹幕：未连接")
        self.lb_conn_pill.setObjectName("Pill")
        head.addWidget(self.lb_conn_pill)
        lay.addLayout(head)

        # 统计行
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.lb_stat_today = self._stat_card(stats, "今日已打印", "0", "张")
        self.lb_stat_src = self._stat_card(stats, "当前弹幕源", "未连接", "", small=True)
        self.lb_stat_tpl = self._stat_card(stats, "当前规则模板", "—", "", small=True)
        lay.addLayout(stats)

        # ① 弹幕来源
        c1, l1 = _card()
        self._card_title(l1, "① 弹幕来源", "演示模式本地模拟；网页弹幕免登录——填抖音直播间地址或房间号，直接直连读取公开弹幕。")
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("来源"))
        self.cb_mode = QComboBox()
        self.cb_mode.addItem("演示模式（本地模拟，免登录）", "demo")
        self.cb_mode.addItem("网页弹幕（抖音直播间，免登录）", "web")
        self.cb_mode.addItem("自动识别", "auto")
        self.cb_mode.setFixedWidth(230)
        row.addWidget(self.cb_mode)
        row.addWidget(QLabel("直播间"))
        self.ed_room = QLineEdit()
        self.ed_room.setPlaceholderText("粘贴 https://live.douyin.com/房间号 或纯数字房间号（无需登录、无需 Cookie）")
        row.addWidget(self.ed_room, 1)
        self.btn_connect = QPushButton("连接弹幕")
        self.btn_connect.setObjectName("PrimaryBtn")
        self.btn_connect.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_connect.setMinimumWidth(112)
        row.addWidget(self.btn_connect)
        l1.addLayout(row)

        row3 = QHBoxLayout()
        row3.setSpacing(8)
        row3.addWidget(QLabel("测试弹幕"))
        self.ed_test_nick = QLineEdit("测试观众")
        self.ed_test_nick.setFixedWidth(120)
        self.ed_test_nick.setPlaceholderText("昵称")
        row3.addWidget(self.ed_test_nick)
        self.ed_test_content = QLineEdit("扣1")
        self.ed_test_content.setFixedWidth(140)
        self.ed_test_content.setPlaceholderText("弹幕内容")
        row3.addWidget(self.ed_test_content)
        self.btn_test_danmu = QPushButton("发送测试弹幕")
        self.btn_test_danmu.setCursor(Qt.CursorShape.PointingHandCursor)
        row3.addWidget(self.btn_test_danmu)
        self.lb_src_state = QLabel("未连接")
        self.lb_src_state.setObjectName("Muted")
        row3.addWidget(self.lb_src_state, 1)
        l1.addLayout(row3)
        lay.addWidget(c1)

        # ② 触发规则 + ③ 黑名单 / 实时流
        mid = QHBoxLayout()
        mid.setSpacing(14)
        c2, l2 = _card()
        self._card_title(l2, "② 触发规则", "命中后按所选模板渲染并送打印机；不命中的弹幕只记日志不打印。")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10); grid.setVerticalSpacing(8)
        grid.addWidget(QLabel("匹配模式"), 0, 0)
        self.cb_rule_mode = QComboBox()
        self.cb_rule_mode.addItem("纯数字（整条弹幕就是数字，如 1 / 12）", "number")
        self.cb_rule_mode.addItem("数字+文字（含数字即可，如 扣1 / 1号）", "number_text")
        self.cb_rule_mode.addItem("关键词（包含任一关键词）", "keyword")
        grid.addWidget(self.cb_rule_mode, 0, 1, 1, 3)
        grid.addWidget(QLabel("关键词"), 1, 0)
        self.ed_keywords = QLineEdit()
        self.ed_keywords.setPlaceholderText("多个用逗号分隔，如：要,想要,扣1（仅关键词模式生效）")
        grid.addWidget(self.ed_keywords, 1, 1, 1, 3)
        grid.addWidget(QLabel("使用模板"), 2, 0)
        self.cb_rule_tpl = QComboBox()
        grid.addWidget(self.cb_rule_tpl, 2, 1, 1, 3)
        grid.addWidget(QLabel("同用户防重"), 3, 0)
        self.sp_dedupe = QSpinBox()
        self.sp_dedupe.setRange(0, 3600)
        self.sp_dedupe.setSuffix(" 秒")
        self.sp_dedupe.setFixedWidth(110)
        grid.addWidget(self.sp_dedupe, 3, 1)
        hint = QLabel("同一观众在设定秒数内再次命中只打印一次（0=不防重）")
        hint.setObjectName("Muted")
        grid.addWidget(hint, 3, 2, 1, 2)
        l2.addLayout(grid)

        uniq_row = QHBoxLayout()
        uniq_row.setSpacing(8)
        self.sw_unique = Switch()
        self.sw_unique.setAccessibleName("孤品模式")
        self.sw_unique.setToolTip("开启后仅前 N 名命中弹幕会打印，名额用完自动停止")
        uniq_row.addWidget(self.sw_unique)
        uniq_row.addWidget(QLabel("孤品模式"))
        self.sp_unique_limit = QSpinBox()
        self.sp_unique_limit.setRange(1, 9999)
        self.sp_unique_limit.setValue(10)
        self.sp_unique_limit.setSuffix(" 名")
        self.sp_unique_limit.setFixedWidth(94)
        uniq_row.addWidget(self.sp_unique_limit)
        self.lb_unique_used = QLabel("已用 0 / 10")
        self.lb_unique_used.setObjectName("Muted")
        uniq_row.addWidget(self.lb_unique_used)
        self.btn_reset_unique = QPushButton("重置名额")
        self.btn_reset_unique.setObjectName("GhostBtn")
        uniq_row.addWidget(self.btn_reset_unique)
        uniq_row.addStretch(1)
        self.btn_save_rule = QPushButton("保存规则")
        self.btn_save_rule.setObjectName("PrimaryBtn")
        self.btn_save_rule.setCursor(Qt.CursorShape.PointingHandCursor)
        uniq_row.addWidget(self.btn_save_rule)
        l2.addLayout(uniq_row)
        self.lb_rule_hint = QLabel("仅前 N 名命中会打印，名额用完自动停止打印（适合限量福利）。")
        self.lb_rule_hint.setObjectName("Muted")
        l2.addWidget(self.lb_rule_hint)
        mid.addWidget(c2, 3)

        c3, l3 = _card()
        self._card_title(l3, "③ 黑名单", "命中黑名单的观众：跳过 或 打印并盖「黑名单」章（模板需含黑名单章元素）。")
        bl_row = QHBoxLayout()
        bl_row.setSpacing(6)
        self.ed_bl_nick = QLineEdit()
        self.ed_bl_nick.setPlaceholderText("观众昵称")
        bl_row.addWidget(self.ed_bl_nick, 1)
        self.cb_bl_mode = QComboBox()
        self.cb_bl_mode.addItem("跳过", "skip")
        self.cb_bl_mode.addItem("打印并盖章", "mark")
        bl_row.addWidget(self.cb_bl_mode)
        self.btn_bl_add = QPushButton("添加")
        bl_row.addWidget(self.btn_bl_add)
        l3.addLayout(bl_row)
        self.lst_black = QListWidget()
        self.lst_black.setMinimumHeight(112)
        l3.addWidget(self.lst_black, 1)
        self.btn_bl_del = QPushButton("删除选中")
        self.btn_bl_del.setObjectName("DangerBtn")
        l3.addWidget(self.btn_bl_del, 0, Qt.AlignmentFlag.AlignRight)
        mid.addWidget(c3, 2)
        lay.addLayout(mid)

        # ④ 实时弹幕流
        c4, l4 = _card()
        self._card_title(l4, "④ 实时弹幕流", "命中的弹幕会立即提交打印；这里显示每条弹幕的处理结果。")
        self.tb_feed = QTableWidget(0, 3)
        self.tb_feed.setHorizontalHeaderLabels(["时间", "观众", "弹幕 → 处理结果"])
        self.tb_feed.verticalHeader().setVisible(False)
        self.tb_feed.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tb_feed.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tb_feed.setShowGrid(False)
        self.tb_feed.setMinimumHeight(190)
        self.tb_feed.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_feed.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_feed.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        l4.addWidget(self.tb_feed)
        lay.addWidget(c4)

        # ⑤ 近期打印
        c5, l5 = _card()
        self._card_title(l5, "⑤ 近期打印回执", "每张标签同时留档到 用户数据\\标签留档\\日期\\。")
        self.tb_prints = QTableWidget(0, 5)
        self.tb_prints.setHorizontalHeaderLabels(["时间", "观众", "编号", "模板", "状态"])
        self.tb_prints.verticalHeader().setVisible(False)
        self.tb_prints.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tb_prints.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tb_prints.setShowGrid(False)
        self.tb_prints.setMinimumHeight(130)
        self.tb_prints.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tb_prints.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        l5.addWidget(self.tb_prints)
        lay.addWidget(c5)

    def _card_title(self, lay: QVBoxLayout, title: str, sub: str = "") -> None:
        t = QLabel(title)
        t.setObjectName("H2")
        lay.addWidget(t)
        if sub:
            s = QLabel(sub)
            s.setObjectName("Muted")
            s.setWordWrap(True)
            lay.addWidget(s)

    def _stat_card(self, row: QHBoxLayout, label: str, value: str, unit: str, small: bool = False) -> QLabel:
        f, lay = _card()
        l = QLabel(label)
        l.setObjectName("Muted")
        lay.addWidget(l)
        v = QLabel(value)
        if small:
            v.setStyleSheet("font-size: 16px; font-weight: 700;")
        else:
            v.setStyleSheet("font-size: 28px; font-weight: 800;" + f" color:{Tokens.BRAND};")
        lay.addWidget(v)
        f.setMinimumWidth(170)
        row.addWidget(f, 1)
        return v

    # ---------- 信号 ----------
    def _wire_signals(self) -> None:
        self.btn_connect.clicked.connect(self.on_connect_clicked)
        self.btn_test_danmu.clicked.connect(self.on_test_danmu)
        self.btn_save_rule.clicked.connect(self.on_save_rule)
        self.btn_reset_unique.clicked.connect(self.on_reset_unique)
        self.btn_bl_add.clicked.connect(self.on_bl_add)
        self.btn_bl_del.clicked.connect(self.on_bl_del)
        self.cb_rule_mode.currentIndexChanged.connect(self._sync_rule_controls)
        self.sw_unique.toggled.connect(self._sync_rule_controls)
        self.sp_unique_limit.valueChanged.connect(lambda _v: self._refresh_unique_label())

        svc = self.ctx.danmu_service
        svc.feed.connect(self.on_feed)
        svc.connected_changed.connect(self.on_conn_changed)
        mgr = self.ctx.danmu_manager
        mgr.note.connect(self.on_source_note)
        mgr.state.connect(self.on_source_state)
        self.ctx.print_service.job_finished.connect(self.on_job_finished)
        self.ctx.log_service.log_added.connect(self._on_log_for_stats)

    # ---------- 状态装载 ----------
    def load_state(self) -> None:
        aid = self.main.account_id
        s = self.ctx.settings_repo
        mode = str(s.get(aid, "danmu_mode", "demo") or "demo")
        idx = self.cb_mode.findData(mode)
        self.cb_mode.setCurrentIndex(idx if idx >= 0 else 0)
        self.ed_room.setText(str(s.get(aid, "danmu_room_url", "") or ""))
        self.cb_rule_mode.setCurrentIndex(max(0, self.cb_rule_mode.findData(
            str(s.get(aid, "rule_mode", "number") or "number"))))
        kws = s.get(aid, "rule_keywords", [])
        self.ed_keywords.setText("，".join(kws) if isinstance(kws, list) else str(kws or ""))
        self.sp_dedupe.setValue(int(s.get(aid, "rule_dedupe_secs", 60) or 0))
        self.sw_unique.setChecked(bool(s.get(aid, "rule_unique_enabled", False)))
        self.sp_unique_limit.setValue(max(1, int(s.get(aid, "rule_unique_limit", 10) or 10)))
        self.reload_templates()
        self.refresh_blacklist()
        self._sync_rule_controls()
        self.refresh_stats()

    def reload_templates(self) -> None:
        aid = self.main.account_id
        cur = int(self.ctx.settings_repo.get(aid, "rule_template_id", 0) or 0)
        self.cb_rule_tpl.blockSignals(True)
        self.cb_rule_tpl.clear()
        for tpl in self.ctx.template_repo.list_all(aid):
            self.cb_rule_tpl.addItem(f"{tpl.name}（{tpl.width_mm:g}×{tpl.height_mm:g}mm）", tpl.id)
        i = self.cb_rule_tpl.findData(cur)
        self.cb_rule_tpl.setCurrentIndex(i if i >= 0 else 0)
        self.cb_rule_tpl.blockSignals(False)
        tname = self.cb_rule_tpl.currentText() or "—"
        self.lb_stat_tpl.setText(tname.split("（")[0])
        self.lb_stat_tpl.setToolTip(tname)

    def _sync_rule_controls(self, *_args) -> None:
        mode = self.cb_rule_mode.currentData()
        self.ed_keywords.setEnabled(mode == "keyword")
        self.sp_unique_limit.setEnabled(self.sw_unique.isChecked())
        self._refresh_unique_label()

    def _refresh_unique_label(self) -> None:
        used = self.ctx.danmu_service.rule_engine.unique_used()
        limit = self.sp_unique_limit.value()
        if self.sw_unique.isChecked():
            self.lb_unique_used.setText(f"已用 {used} / {limit}")
        else:
            self.lb_unique_used.setText("孤品模式未开启")

    def refresh_stats(self) -> None:
        aid = self.main.account_id
        self.lb_stat_today.setText(str(self.ctx.print_repo.count_today(aid)))
        self._refresh_recent_prints()
        self._refresh_unique_label()

    def _refresh_recent_prints(self) -> None:
        aid = self.main.account_id
        recs = self.ctx.print_repo.list_recent(aid, 10)
        self.tb_prints.setRowCount(len(recs))
        for r, rec in enumerate(recs):
            ok = rec.status == "ok"
            vals = [_fmt_ts(rec.ts), rec.nickname, rec.extracted, rec.template_name, "成功" if ok else f"失败：{rec.error}"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if not ok:
                    it.setForeground(QColor(color("DANGER")))
                self.tb_prints.setItem(r, c, it)

    # ---------- 弹幕源 ----------
    def on_connect_clicked(self) -> None:
        mgr = self.ctx.danmu_manager
        if mgr.running:
            mgr.disconnect_source()
            return
        mode = self.cb_mode.currentData() or "demo"
        url = self.ed_room.text().strip()
        if mode in ("web", "auto") and not url:
            if mode == "web":
                QMessageBox.information(self, "缺少直播间地址", "网页弹幕需要在「直播间」里粘贴抖音直播间链接或房间号（免登录）。")
                return
        aid = self.main.account_id
        self.ctx.settings_repo.set(aid, "danmu_mode", mode)
        self.ctx.settings_repo.set(aid, "danmu_room_url", url)
        self.ctx.settings_repo.set(aid, "danmu_cookie", "")  # 免登录直连，不再保存/使用 Cookie
        self.lb_src_state.setText("正在连接…")
        mgr.connect_source(mode=mode, url=url)

    def on_source_note(self, text: str) -> None:
        self.lb_src_state.setText(text[:70] + ("…" if len(text) > 70 else ""))
        self.lb_src_state.setToolTip(text)
        self.main.toast(text)

    def on_source_state(self, st: dict) -> None:
        text = str(st.get("text") or "")
        if text:
            self.lb_src_state.setText(text)
            self.lb_src_state.setToolTip(text)
        self._apply_conn_state(bool(st.get("connected")), text)

    def on_conn_changed(self, connected: bool, text: str) -> None:
        if text:
            self.lb_stat_src.setText(text if len(text) < 18 else text[:18] + "…")
        self._apply_conn_state(connected, text)

    def _apply_conn_state(self, connected: bool, text: str = "") -> None:
        mgr = self.ctx.danmu_manager
        if connected:
            self.lb_conn_pill.setText("弹幕：已连接")
            self.lb_conn_pill.setObjectName("PillOk")
            self.btn_connect.setText("停止弹幕")
            self.lb_stat_src.setText("已连接")
        else:
            self.lb_conn_pill.setText("弹幕：未连接")
            self.lb_conn_pill.setObjectName("Pill")
            self.btn_connect.setText("连接弹幕")
            self.lb_stat_src.setText("未连接")
        repolish(self.lb_conn_pill)

    def on_test_danmu(self) -> None:
        nick = self.ed_test_nick.text().strip() or "测试观众"
        content = self.ed_test_content.text().strip() or "扣1"
        self.ctx.danmu_service.inject_test(nick, content)

    # ---------- 规则 ----------
    def on_save_rule(self) -> None:
        aid = self.main.account_id
        s = self.ctx.settings_repo
        mode = self.cb_rule_mode.currentData() or "number"
        kws = [k.strip() for k in self.ed_keywords.text().replace(";", "，").replace("；", ",").replace("，", ",").replace("\n", ",").split(",") if k.strip()]
        tid = int(self.cb_rule_tpl.currentData() or 0)
        s.set(aid, "rule_mode", mode)
        s.set(aid, "rule_keywords", kws)
        s.set(aid, "rule_dedupe_secs", int(self.sp_dedupe.value()))
        s.set(aid, "rule_unique_enabled", bool(self.sw_unique.isChecked()))
        s.set(aid, "rule_unique_limit", int(self.sp_unique_limit.value()))
        s.set(aid, "rule_template_id", tid)
        self.ctx.danmu_service.rule_engine.load_from_store(s)
        self.main.home.reload_templates()
        self._refresh_unique_label()
        self.main.toast("规则已保存并立即生效")

    def on_reset_unique(self) -> None:
        self.ctx.danmu_service.rule_engine.reset_unique_counter()
        self._refresh_unique_label()
        self.main.toast("孤品名额已重置为 0")

    # ---------- 黑名单 ----------
    def refresh_blacklist(self) -> None:
        aid = self.main.account_id
        self._black_rows = self.ctx.blacklist_repo.list_all(aid)
        self.lst_black.clear()
        for r in self._black_rows:
            mode = "打印并盖章" if r.get("mode") == "mark" else "跳过"
            self.lst_black.addItem(f"{r.get('nickname', '')} · {mode}")

    def on_bl_add(self) -> None:
        nick = self.ed_bl_nick.text().strip()
        if not nick:
            return
        mode = self.cb_bl_mode.currentData() or "skip"
        self.ctx.blacklist_repo.add(self.main.account_id, nick, mode)
        self.ed_bl_nick.clear()
        self.refresh_blacklist()
        self.main.toast(f"已加入黑名单：{nick}（{'打印并盖章' if mode == 'mark' else '跳过'}）")

    def on_bl_del(self) -> None:
        row = self.lst_black.currentRow()
        if row < 0 or row >= len(getattr(self, "_black_rows", [])):
            return
        bid = self._black_rows[row]["id"]
        self.ctx.blacklist_repo.delete(self.main.account_id, bid)
        self.refresh_blacklist()
        self.main.toast("已移出黑名单")

    # ---------- 弹幕流 / 打印回执 ----------
    def on_feed(self, info: dict) -> None:
        self._feed_count += 1
        row = 0
        self.tb_feed.insertRow(0)
        matched = bool(info.get("matched"))
        ts_item = QTableWidgetItem(_fmt_ts(info.get("ts") or time.time()))
        nick_item = QTableWidgetItem(str(info.get("nickname", "")))
        reason = str(info.get("reason", ""))
        text = f"{info.get('content', '')}  →  {'【已打印】' if matched else '未打印：'}{reason}"
        res_item = QTableWidgetItem(text)
        if matched:
            res_item.setForeground(QColor(color("SUCCESS")))
        else:
            res_item.setForeground(QColor(color("MUTED")))
        self.tb_feed.setItem(row, 0, ts_item)
        self.tb_feed.setItem(row, 1, nick_item)
        self.tb_feed.setItem(row, 2, res_item)
        while self.tb_feed.rowCount() > 120:
            self.tb_feed.removeRow(self.tb_feed.rowCount() - 1)

    def on_job_finished(self, result: dict) -> None:
        self.refresh_stats()
        if result.get("ok"):
            self.main.toast(f"已打印：{result.get('nickname', '')} → {result.get('template_name', '')}")
        else:
            self.main.toast(f"打印失败：{result.get('error', '')}")

    def _on_log_for_stats(self, rec) -> None:
        if rec.topic in ("print",):
            self.lb_stat_today.setText(str(self.ctx.print_repo.count_today(self.main.account_id)))


# =====================================================================
# 模板库
# =====================================================================
class TemplateCard(QFrame):
    clicked = pyqtSignal(int)
    double_clicked = pyqtSignal(int)

    def __init__(self, tpl: Template, selected: bool, is_default: bool, parent=None) -> None:
        super().__init__(parent)
        self.tpl = tpl
        self._selected = selected
        self.setObjectName("Card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(268, 286)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 10)
        lay.setSpacing(4)

        preview_box = QLabel()
        preview_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_box.setFixedHeight(176)
        preview_box.setStyleSheet(
            "background:#F5F5F7; border:1px solid #E4E7EC; border-radius:8px;"
        )
        try:
            pm = _pixmap_from_pil(render_preview(tpl.to_dict(), SAMPLE_DATA, scale=2.2), 210, 158)
            preview_box.setPixmap(pm)
        except Exception as exc:  # noqa: BLE001
            preview_box.setText(f"预览失败：{exc}")
        lay.addWidget(preview_box)

        name = QLabel(tpl.name)
        name.setStyleSheet("font-weight: 700; font-size: 14px;")
        name.setWordWrap(False)
        name.setToolTip(tpl.name)
        lay.addWidget(name)

        meta = QHBoxLayout()
        meta.setSpacing(6)
        cat = QLabel(tpl.category or "未分类")
        cat.setObjectName("Pill")
        meta.addWidget(cat)
        size = QLabel(f"{tpl.width_mm:g}×{tpl.height_mm:g}mm · {tpl.dpi}dpi")
        size.setObjectName("Muted")
        meta.addWidget(size)
        meta.addStretch(1)
        if tpl.is_builtin:
            b = QLabel("内置")
            b.setObjectName("Pill")
            meta.addWidget(b)
        lay.addLayout(meta)

        foot = QLabel("★ 当前规则默认模板" if is_default else "双击编辑 / 下方操作")
        foot.setStyleSheet(f"color: {color('BRAND_TEXT') if is_default else color('MUTED')}; font-size: 12px;")
        lay.addWidget(foot)
        self._apply_border()

    def _apply_border(self) -> None:
        b = Tokens.BRAND if self._selected else color("LINE")
        w = 2 if self._selected else 1
        self.setStyleSheet(
            f"QFrame#Card{{background:{color('SURFACE')}; border:{w}px solid {b}; border-radius:14px;}}"
        )

    def set_selected(self, sel: bool) -> None:
        self._selected = sel
        self._apply_border()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.clicked.emit(self.tpl.id)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.double_clicked.emit(self.tpl.id)
        super().mouseDoubleClickEvent(event)


class TemplatesPage(QWidget):
    def __init__(self, ctx, main) -> None:
        super().__init__()
        self.ctx = ctx
        self.main = main
        self._selected_id = 0
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        title = QLabel("模板库")
        title.setObjectName("H1")
        head.addWidget(title)
        sub = QLabel("标签 20×15mm / 203dpi；内置 4 套，可复制后自定义元素与占位符")
        sub.setObjectName("Sub")
        head.addSpacing(10); head.addWidget(sub)
        head.addStretch(1)
        lay.addLayout(head)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.btn_new = QPushButton("新建模板")
        self.btn_new.setObjectName("PrimaryBtn")
        self.btn_edit = QPushButton("编辑")
        self.btn_dup = QPushButton("复制为新模板")
        self.btn_del = QPushButton("删除")
        self.btn_del.setObjectName("DangerBtn")
        self.btn_default = QPushButton("设为规则默认")
        self.btn_test = QPushButton("打印测试（出纸 1 张）")
        for b in (self.btn_new, self.btn_edit, self.btn_dup, self.btn_del, self.btn_default, self.btn_test):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            bar.addWidget(b)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.lb_hint = QLabel("")
        self.lb_hint.setObjectName("Muted")
        lay.addWidget(self.lb_hint)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(2, 2, 8, 8)
        self.grid.setSpacing(14)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.grid_host)
        lay.addWidget(self.scroll, 1)
        self.cards: dict[int, TemplateCard] = {}

        self.btn_new.clicked.connect(self.on_new)
        self.btn_edit.clicked.connect(self.on_edit)
        self.btn_dup.clicked.connect(self.on_dup)
        self.btn_del.clicked.connect(self.on_del)
        self.btn_default.clicked.connect(self.on_set_default)
        self.btn_test.clicked.connect(self.on_test_print)

    def selected_template(self) -> Template | None:
        if not self._selected_id:
            return None
        return self.ctx.template_repo.get(self._selected_id)

    def refresh(self) -> None:
        self._reload()

    def _reload(self, select_id: int | None = None) -> None:
        aid = self.main.account_id
        tpls = self.ctx.template_repo.list_all(aid)
        default_id = int(self.ctx.settings_repo.get(aid, "rule_template_id", 0) or 0)
        if select_id is not None:
            self._selected_id = select_id
        ids = {t.id for t in tpls}
        if self._selected_id not in ids:
            self._selected_id = default_id if default_id in ids else (tpls[0].id if tpls else 0)
        # 清空网格
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self.cards.clear()
        for i, tpl in enumerate(tpls):
            card = TemplateCard(tpl, tpl.id == self._selected_id, tpl.id == default_id)
            card.clicked.connect(self._on_card_clicked)
            card.double_clicked.connect(self._on_card_double)
            self.grid.addWidget(card, i // 3, i % 3, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            self.cards[tpl.id] = card
        cur = self.ctx.template_repo.get(self._selected_id) if self._selected_id else None
        if cur is not None:
            self.lb_hint.setText(
                f"已选：{cur.name} · {cur.width_mm:g}×{cur.height_mm:g}mm · {cur.dpi}dpi · {len(cur.elements)} 个元素"
                + ("（内置模板不可改，可复制后编辑）" if cur.is_builtin else "")
            )
        else:
            self.lb_hint.setText("还没有模板，点「新建模板」开始。")

    def _on_card_clicked(self, tid: int) -> None:
        self._selected_id = tid
        for i, c in self.cards.items():
            c.set_selected(i == tid)
        self._reload(tid)

    def _on_card_double(self, tid: int) -> None:
        self._selected_id = tid
        self.on_edit()

    def on_new(self) -> None:
        from src.ui.dialogs.template_editor import edit_template

        base = Template(name="新模板", category="扣号", width_mm=20, height_mm=15, dpi=203,
                        elements=self._starter_elements())
        out = edit_template(base, self)
        if out is None:
            return
        tid = self.ctx.template_repo.add(out, self.main.account_id)
        self.ctx.log_service.log("template", f"新建模板：{out.name}（#{tid}）", "success")
        self.main.home.reload_templates()
        self._reload(tid)
        self.main.toast(f"模板已保存：{out.name}")

    def _starter_elements(self) -> list[dict]:
        tpls = self.ctx.template_repo.list_all(self.main.account_id)
        if tpls and tpls[0].elements:
            import copy

            return copy.deepcopy(tpls[0].elements)
        return []

    def on_edit(self) -> None:
        from src.ui.dialogs.template_editor import edit_template

        tpl = self.selected_template()
        if tpl is None:
            return
        if tpl.is_builtin:
            self.main.toast("内置模板不可直接修改，请点「复制为新模板」再编辑")
            return
        out = edit_template(tpl, self)
        if out is None:
            return
        self.ctx.template_repo.update(out)
        self.ctx.log_service.log("template", f"更新模板：{out.name}（#{out.id}）", "success")
        self.main.home.reload_templates()
        self._reload(out.id)
        self.main.toast(f"模板已更新：{out.name}")

    def on_dup(self) -> None:
        from src.ui.dialogs.template_editor import edit_template

        tpl = self.selected_template()
        if tpl is None:
            return
        clone = tpl.clone()
        clone.name = f"{tpl.name} 副本"
        out = edit_template(clone, self)
        if out is None:
            return
        tid = self.ctx.template_repo.add(out, self.main.account_id)
        self.ctx.log_service.log("template", f"复制模板：{out.name}（#{tid}）", "success")
        self.main.home.reload_templates()
        self._reload(tid)
        self.main.toast(f"已保存为新模板：{out.name}")

    def on_del(self) -> None:
        tpl = self.selected_template()
        if tpl is None:
            return
        if tpl.is_builtin:
            self.main.toast("内置模板不可删除")
            return
        if not _confirm(self, "删除模板", f"确定删除模板「{tpl.name}」？此操作不可撤销。"):
            return
        aid = self.main.account_id
        self.ctx.template_repo.delete(tpl.id)
        if int(self.ctx.settings_repo.get(aid, "rule_template_id", 0) or 0) == tpl.id:
            self.ctx.settings_repo.set(aid, "rule_template_id", 0)
            self.ctx.danmu_service.rule_engine.load_from_store(self.ctx.settings_repo)
        self.ctx.log_service.log("template", f"删除模板：{tpl.name}（#{tpl.id}）", "warning")
        self.main.home.reload_templates()
        self._reload()
        self.main.toast("模板已删除")

    def on_set_default(self) -> None:
        tpl = self.selected_template()
        if tpl is None:
            return
        aid = self.main.account_id
        self.ctx.settings_repo.set(aid, "rule_template_id", tpl.id)
        self.ctx.danmu_service.rule_engine.load_from_store(self.ctx.settings_repo)
        self.main.home.reload_templates()
        self._reload(tpl.id)
        self.main.toast(f"已将「{tpl.name}」设为规则默认模板")

    def on_test_print(self) -> None:
        tpl = self.selected_template()
        if tpl is None:
            return
        if not _confirm(
            self, "打印测试页",
            f"将用模板「{tpl.name}」驱动打印机出纸 1 张（样例数据：摄影师小陈 / 扣1 / 128）。\n确认出纸？",
        ):
            return
        self.ctx.print_service.submit(tpl, dict(SAMPLE_DATA), source="测试页", manual=True)


# =====================================================================
# 设备库
# =====================================================================
class DevicesPage(QWidget):
    def __init__(self, ctx, main) -> None:
        super().__init__()
        self.ctx = ctx
        self.main = main
        self._printers: list[dict] = []
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        title = QLabel("设备库")
        title.setObjectName("H1")
        head.addWidget(title)
        sub = QLabel("自动优先选择普趣（PUQU）标签机；驱动里纸张请设为 20×15mm / 203dpi")
        sub.setObjectName("Sub")
        head.addSpacing(10); head.addWidget(sub)
        head.addStretch(1)
        lay.addLayout(head)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.btn_refresh = QPushButton("重新扫描打印机")
        self.btn_refresh.setObjectName("PrimaryBtn")
        self.btn_default = QPushButton("设为默认打印机")
        self.btn_test = QPushButton("打印测试页（出纸 1 张）")
        self.btn_selfcheck = QPushButton("打印通道自检（只读，不出纸）")
        for b in (self.btn_refresh, self.btn_default, self.btn_test, self.btn_selfcheck):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            bar.addWidget(b)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.tb = QTableWidget(0, 6)
        self.tb.setHorizontalHeaderLabels(["打印机名称", "驱动", "端口", "类型", "状态", "默认"])
        self.tb.verticalHeader().setVisible(False)
        self.tb.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tb.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tb.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tb.setAlternatingRowColors(True)
        self.tb.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tb.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        hh = self.tb.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.tb.setColumnWidth(1, 190)
        self.tb.setColumnWidth(2, 140)
        lay.addWidget(self.tb, 1)

        self.lb_check = QLabel("点「打印通道自检」会调用 Windows 驱动读取可打印区域（不出纸）。")
        self.lb_check.setObjectName("Sub")
        self.lb_check.setWordWrap(True)
        self.lb_check.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.lb_check)

        tip, tl = _card()
        t = QLabel("普趣（PUQU）标签机使用要点")
        t.setObjectName("H2")
        tl.addWidget(t)
        for line in (
            "• 纸张：20mm × 15mm 标签纸，驱动分辨率 203dpi（本机实测可打印区域 159×119 px）。",
            "• 驱动：使用普趣官方 Windows 驱动；本程序通过 GDI（StretchDIBits 1bpp 黑白）直送打印队列，不依赖厂商软件。",
            "• 自动挑选顺序：名称/驱动含 PUQU/普趣/AQ20 → 系统默认打印机 → 其余非虚拟打印机。",
            "• 打印测试页会真实出纸；点之前请确认标签纸已装好、打印机在线。",
        ):
            l = QLabel(line)
            l.setObjectName("Sub")
            l.setWordWrap(True)
            tl.addWidget(l)
        lay.addWidget(tip)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_default.clicked.connect(self.on_set_default)
        self.btn_test.clicked.connect(self.on_test_print)
        self.btn_selfcheck.clicked.connect(self.on_selfcheck)

    def refresh(self) -> None:
        aid = self.main.account_id
        self._printers = discovery.list_printers()
        for it in self._printers:
            from src.store.models import PrinterProfile

            self.ctx.printer_repo.upsert(
                aid, PrinterProfile(name=it["name"], driver=it["driver"], port=it["port"],
                                    is_default=it["is_default"], is_puqu=it["is_puqu"])
            )
        cur_default = str(self.ctx.settings_repo.get(aid, "default_printer", "") or "")
        if not cur_default:
            best = next((p["name"] for p in self._printers if p.get("is_puqu")), "")
            if not best and self._printers:
                best = next((p["name"] for p in self._printers if p.get("is_default")), self._printers[0]["name"])
            cur_default = best
        self.tb.setRowCount(len(self._printers))
        select_row = 0
        for r, it in enumerate(self._printers):
            is_def = it["name"] == cur_default
            if is_def:
                select_row = r
            vals = [
                it["name"], it["driver"], it["port"],
                "普趣标签机" if it.get("is_puqu") else "其它",
                it.get("status_text", "就绪"),
                "✓ 默认" if is_def else "",
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if c == 3 and it.get("is_puqu"):
                    item.setForeground(QColor(color("BRAND_TEXT")))
                if c == 4 and it.get("offline"):
                    item.setForeground(QColor(color("DANGER")))
                if c in (1, 2):
                    item.setToolTip(str(v))
                self.tb.setItem(r, c, item)
        if self._printers:
            self.tb.selectRow(select_row)
            off = [p for p in self._printers if p["name"] == cur_default and p.get("offline")]
            extra = "；⚠ 当前默认打印机处于脱机状态（请检查电源与 USB 线），恢复前打印会失败并提示" if off else ""
            self.lb_check.setText(f"已发现 {len(self._printers)} 台打印机；当前默认：{cur_default or '未选择'}{extra}")
        else:
            self.lb_check.setText("没有发现任何打印机。请检查 Windows 里是否已安装普趣打印机驱动。")

    def _selected_printer(self) -> str:
        row = self.tb.currentRow()
        if 0 <= row < len(self._printers):
            return self._printers[row]["name"]
        return ""

    def on_set_default(self) -> None:
        name = self._selected_printer()
        if not name:
            return
        aid = self.main.account_id
        self.ctx.settings_repo.set(aid, "default_printer", name)
        self.ctx.printer_repo.set_default(aid, name)
        self.ctx.log_service.log("printer", f"默认打印机已设为：{name}", "success")
        self.refresh()
        self.main.toast(f"默认打印机：{name}")

    def on_test_print(self) -> None:
        name = self._selected_printer() or self.ctx.print_service.resolve_printer()
        if not name:
            return
        if not _confirm(
            self, "打印测试页",
            f"将向「{name}」发送一张 20×15mm 测试标签（真实出纸 1 张）。\n确认出纸？",
        ):
            return
        self.ctx.print_service.print_test_page(printer_name=name)

    def on_selfcheck(self) -> None:
        name = self._selected_printer()
        if not name:
            self.lb_check.setText("请先在列表里选中一台打印机。")
            return
        try:
            w, h, dpi = win_api.printable_size(name)
            self.lb_check.setText(
                f"打印通道自检通过（只读，未出纸）：{name}\n"
                f"可打印区域 {w}×{h} px @ {dpi} dpi（≈ {w / dpi * 25.4:.1f}×{h / dpi * 25.4:.1f} mm）"
            )
            self.ctx.log_service.log("printer", f"打印通道自检：{name} → {w}×{h}px @{dpi}dpi", "success")
        except Exception as exc:  # noqa: BLE001
            self.lb_check.setText(f"打印通道自检失败：{exc}")
            self.ctx.log_service.log("printer", f"打印通道自检失败：{exc}", "error")


# =====================================================================
# 日志
# =====================================================================
class LogsPage(QWidget):
    def __init__(self, ctx, main) -> None:
        super().__init__()
        self.ctx = ctx
        self.main = main
        self._records: list = []
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        title = QLabel("日志与记录")
        title.setObjectName("H1")
        head.addWidget(title)
        head.addStretch(1)
        self.btn_refresh = QPushButton("刷新")
        self.btn_clear = QPushButton("清理 30 天前记录")
        self.btn_open_dir = QPushButton("打开标签留档目录")
        for b in (self.btn_refresh, self.btn_clear, self.btn_open_dir):
            head.addWidget(b)
        lay.addLayout(head)

        self.tabs = QTabWidget()
        self.tb_prints = QTableWidget(0, 8)
        self.tb_prints.setHorizontalHeaderLabels(["时间", "观众", "弹幕", "编号", "模板", "打印机", "状态", "错误"])
        self.tb_prints.verticalHeader().setVisible(False)
        self.tb_prints.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tb_prints.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tb_prints.setAlternatingRowColors(True)
        self.tb_prints.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_prints.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tb_prints.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_prints.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_prints.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_prints.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_prints.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self.tb_prints.setToolTip("双击任意打印记录可打开对应的留档标签图（PNG）")
        self.tb_prints.cellDoubleClicked.connect(self.on_open_label)
        self.tabs.addTab(self.tb_prints, "打印记录")

        self.tb_logs = QTableWidget(0, 4)
        self.tb_logs.setHorizontalHeaderLabels(["时间", "级别", "分类", "内容"])
        self.tb_logs.verticalHeader().setVisible(False)
        self.tb_logs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tb_logs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tb_logs.setAlternatingRowColors(True)
        self.tb_logs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_logs.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_logs.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tb_logs.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tabs.addTab(self.tb_logs, "系统日志")
        lay.addWidget(self.tabs, 1)

        self._throttle = QTimer(self)
        self._throttle.setSingleShot(True)
        self._throttle.setInterval(350)
        self._throttle.timeout.connect(self.refresh)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_clear.clicked.connect(self.on_clear)
        self.btn_open_dir.clicked.connect(self.on_open_dir)
        self.ctx.log_service.log_added.connect(lambda _r: self._throttle.start())
        self.ctx.print_service.job_finished.connect(lambda _r: self._throttle.start())

    def _schedule_refresh(self, *_args) -> None:
        self._throttle.start()

    def refresh(self) -> None:
        aid = self.main.account_id
        prints = self.ctx.print_repo.list_recent(aid, 200)
        self._records = prints
        self.tb_prints.setRowCount(len(prints))
        for r, rec in enumerate(prints):
            vals = [
                _fmt_ts(rec.ts, True), rec.nickname, rec.content, rec.extracted, rec.template_name,
                rec.printer, "成功" if rec.status == "ok" else "失败", rec.error,
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v or ""))
                if rec.status != "ok" and c >= 6:
                    it.setForeground(QColor(color("DANGER")))
                self.tb_prints.setItem(r, c, it)
        logs = self.ctx.log_service.list_recent(300)
        lvl_cn = {"info": "信息", "success": "成功", "warning": "警告", "error": "错误"}
        self.tb_logs.setRowCount(len(logs))
        for r, lg in enumerate(logs):
            vals = [_fmt_ts(lg.ts, True), lvl_cn.get(lg.level, lg.level), lg.topic, lg.message]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if lg.level == "error" and c == 1:
                    it.setForeground(QColor(color("DANGER")))
                elif lg.level == "success" and c == 1:
                    it.setForeground(QColor(color("SUCCESS")))
                self.tb_logs.setItem(r, c, it)

    def on_open_label(self, row: int, _col: int = 0) -> None:
        """双击打印记录：打开对应留档标签 PNG。"""
        if not (0 <= row < len(self._records)):
            return
        path = str(getattr(self._records[row], "label_path", "") or "")
        if not path or not os.path.exists(path):
            self.main.toast("该记录没有留档标签图（可能未生成或已被清理）")
            return
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            self.main.toast(f"打开留档图失败：{exc}")

    def on_clear(self) -> None:
        aid = self.main.account_id
        n1 = self.ctx.print_repo.clear_old(aid, 30)
        n2 = self.ctx.log_service.clear_old(30)
        self.refresh()
        self.main.toast(f"已清理 {n1} 条打印记录、{n2} 条日志（30 天前）")

    def on_open_dir(self) -> None:
        try:
            PATHS.labels_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(str(PATHS.labels_dir))  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            self.main.toast(f"打开目录失败：{exc}")


# =====================================================================
# 主窗口
# =====================================================================
class MainWindow(QMainWindow):
    def __init__(self, ctx) -> None:
        super().__init__()
        self.ctx = ctx
        self._really_quit = False
        self._confirming_exit = False
        self._close_to_tray = True
        self._tray = None
        self.account_id = 0
        self.setWindowTitle(f"{PRODUCT_NAME}  {VERSION_STRING}")
        self.setWindowIcon(app_icon())
        self.resize(1280, 820)
        # 最小宽度按首页/模板库内容的最小宽度实测算出（导航 182 + 内容约 870 + 滚动条），
        # 避免 1000×660 时出现横向滚动条/右侧内容被裁（2026-12-26 评审修订）
        self.setMinimumSize(1100, 680)

        # 账户（单机默认账户，自动创建）
        acc = ctx.account_service.ensure_default_account()
        ctx.login_account(acc)
        self.account_id = acc.id

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.nav = NavRail(self)
        root.addWidget(self.nav)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        self.home = HomePage(ctx, self)
        self.templates = TemplatesPage(ctx, self)
        self.devices = DevicesPage(ctx, self)
        self.logs = LogsPage(ctx, self)
        for page in (self.home, self.templates, self.devices, self.logs):
            self.stack.addWidget(page)
        self.btn_connect = self.home.btn_connect  # 托盘控制器读取
        self.stack.setCurrentIndex(0)

        self._toast_widget = Toast(self)
        try:
            from src.app_settings import read_setting
            from src.core.power_guard import apply_prevent_sleep

            apply_prevent_sleep(bool(read_setting("prevent_sleep", False)))
        except Exception:
            pass
        self._setup_tray()
        self._setup_shortcuts()
        ctx.startup_tasks()

    def _setup_shortcuts(self) -> None:
        """键盘快捷键：Ctrl+1..4 切换页面，F5 刷新当前页（Windows 桌面软件通用约定）。"""
        for i in range(4):
            sc = QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self)
            sc.activated.connect(lambda idx=i: self.switch_page(idx))
        sc_refresh = QShortcut(QKeySequence("F5"), self)
        sc_refresh.activated.connect(self._refresh_current_page)

    def _refresh_current_page(self) -> None:
        page = self.stack.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()
        elif hasattr(page, "refresh_stats"):
            page.refresh_stats()
        self.toast("已刷新")

    # ---------- 托盘 ----------
    def _setup_tray(self) -> None:
        try:
            from PyQt6.QtWidgets import QSystemTrayIcon

            if not QSystemTrayIcon.isSystemTrayAvailable():
                return
            from src.ui.tray import TrayController

            self._tray = TrayController(self)
            self._tray.show()
        except Exception as exc:  # noqa: BLE001
            try:
                self.ctx.log_service.log("system", f"托盘初始化失败（不影响使用）：{exc}", "warning")
            except Exception:
                pass

    # ---------- 导航 ----------
    def switch_page_by_button(self, btn: QPushButton) -> None:
        try:
            idx = self.nav.buttons.index(btn)
        except ValueError:
            idx = 0
        self.switch_page(idx)

    def switch_page(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if 0 <= idx < len(self.nav.buttons):
            self.nav.buttons[idx].setChecked(True)
        page = self.stack.currentWidget()
        if hasattr(page, "refresh") and idx != 0:
            page.refresh()
        elif idx == 0:
            self.home.refresh_stats()

    def toast(self, text: str) -> None:
        try:
            self._toast_widget.show_message(text)
        except Exception:
            pass

    # ---------- 主题 / 设置 / 关于 ----------
    def toggle_theme(self) -> None:
        from src.app_settings import write_setting

        new = "light" if is_dark() else "dark"
        write_setting("theme", new)
        app = QApplication.instance()
        refresh_theme(app)
        # 刷新依赖颜色的页面与图标
        self.nav.btn_theme.setText("  切换深色主题" if new == "light" else "  切换浅色主题")
        col = color("TEXT_2")
        for btn, name in zip(self.nav.buttons, ("home", "templates", "device", "logs")):
            btn.setIcon(_icon(name, 18, col))
        self.nav.btn_theme.setIcon(_icon("theme", 16, col))
        self.templates.refresh()
        self.toast(f"已切换为{'深色' if new == 'dark' else '浅色'}主题")

    def open_settings(self) -> None:
        from src.ui.dialogs.settings_dialog import SettingsDialog

        dlg = SettingsDialog(self)
        dlg.exec()
        # 设置可能改了主题/防休眠等：统一刷新
        try:
            from src.core.power_guard import apply_prevent_sleep

            apply_prevent_sleep(bool(read_setting("prevent_sleep", False)))
        except Exception:
            pass
        app = QApplication.instance()
        refresh_theme(app)
        self.home.load_state()
        self.templates.refresh()
        self.nav.btn_theme.setText("  切换深色主题" if not is_dark() else "  切换浅色主题")

    def open_about(self) -> None:
        from src.ui.dialogs.about import AboutDialog

        dlg = AboutDialog(self)
        dlg.check_update_requested.connect(
            lambda: dlg.show_update_result(self.ctx.update_service.check_now(manual=True))
        )
        dlg.exec()

    # ---------- 关闭 ----------
    def closeEvent(self, event) -> None:  # noqa: N802
        # 真正退出：按设置做一次确认（防直播中误关）
        if self._really_quit or self._tray is None:
            try:
                if bool(read_setting("confirm_exit", False)) and not self._confirming_exit:
                    self._confirming_exit = True
                    ok = _confirm(self, "退出确认", "确定退出弹幕打印助手？退出后将停止接收弹幕与自动打印。")
                    self._confirming_exit = False
                    if not ok:
                        self._really_quit = False
                        event.ignore()
                        return
            except Exception:
                pass
        if self._close_to_tray and self._tray is not None and not self._really_quit:
            event.ignore()
            self.hide()
            return
        try:
            self.ctx.shutdown_tasks()
        except Exception:
            pass
        event.accept()
