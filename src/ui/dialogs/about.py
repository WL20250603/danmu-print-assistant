# -*- coding: utf-8 -*-
# 关于对话框：完整数字铭牌 + 功能清单 + 准确更新说明 + 技术栈 + 赞赏链接
# 位置：05、工程/03-上位机与HMI/弹幕打印助手/源码/src/ui/dialogs/about.py
"""关于弹幕打印助手：全部版本/作者信息来自 src/version.py（单源，禁硬编码）。

2026-12-26 评审修订：
- 整个内容区放入 QScrollArea，修复小窗口下“更新内容/技术栈/赞赏支持”文字重叠的布局缺陷；
- 删除重建版没有实现的旧版功能宣称（订单备注、自动更新、礼物图表等），功能清单与本版真实能力一致；
- 更新内容只写 V0.0.25 重建版真实变更，并如实标注原版历史日志随原工程误删未回捞；
- 颜色统一跟随当前主题（Tokens 在 apply_theme 时同步）。
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.ui.theme import Tokens, is_dark
from src.version import (
    ALIPAY_DONATE,
    AUTHOR,
    DOUYIN,
    EMAIL,
    PRODUCT_DESC,
    PRODUCT_NAME,
    QQ_GROUP,
    VERSION_STRING,
    full_nameplate,
)

# 功能清单（中文，面向用户；只写重建版真实具备的能力）
_FEATURES = [
    "实时抓取抖音直播弹幕（演示模式 / 直播间地址免登录直连）",
    "触发规则：纯数字 / 数字+文字 / 关键词，同用户防重",
    "黑名单：跳过，或打印并盖「黑名单」章",
    "孤品模式：仅前 N 名命中打印，名额可重置",
    "模板库 + 可视化编辑器：4 套内置 20×15mm 模板，实时预览",
    "普趣（PUQU）标签机直打：脱机预检、本地 PNG 留档、打印与系统日志",
    "托盘常驻、开机自启、防休眠、深浅色主题；本地数据备份与恢复",
]

# 更新内容（只记录本重建版真实变更；原版 V0.0.24 及更早日志随原工程误删，未回捞，不编造）
_UPDATE_LOG = [
    ("V0.0.27 · 免登录弹幕", "网页弹幕改为免登录直连：只需粘贴直播间地址或房间号，不再需要登录或填写 Cookie；解析公开直播间弹幕 WebSocket，断线自动重连。新增 Windows 安装包与 GitHub 发布。"),
    ("V0.0.26 · 评审整改", "按行业标准评审整改：修复关于页文字重叠与旧功能误述、设置更新页假入口；对比度达 WCAG 2.1 AA，补 Ctrl+1..4/F5 快捷键与焦点样式、中文确认框；最小窗口 1100×680 不再横向溢出。"),
    ("V0.0.26 · 可靠性", "新增单实例锁（防重复启动重复出纸）与全局异常落盘；备份/恢复改用 SQLite 在线备份 API（含 WAL、完整性校验、恢复前自动备份）；留档 PNG 文件名加毫秒+序号防覆盖。"),
    ("V0.0.25 · 重建版", "原项目误删后按原功能重建：首页链路（弹幕来源 / 触发规则 / 黑名单 / 实时流 / 打印回执）、模板库与编辑器、设备库、日志与备份。"),
    ("V0.0.25 · 打印", "普趣驱动可打印区域只读自检（本机 159×119px @203dpi）；打印前脱机预检，脱机不出纸、不塞队列；标签 PNG 自动留档。"),
    ("V0.0.25 · 弹幕", "演示模式本地模拟；早期网页弹幕用无头 Edge + CDP 读取聊天区（V0.0.27 起改为免登录直连，不再需要 Cookie）。"),
    ("V0.0.25 · 数据", "SQLite 单库（模板 / 打印记录 / 日志 / 黑名单 / 设置）；设置页支持备份与恢复（SQLite 在线备份 API）。"),
    ("V0.0.24 及更早", "原版历史更新记录随原工程误删，本版不伪造、不复述无法核实的条目。"),
]

_TECH_STACK = (
    "界面：Python 3.13 + PyQt6（自研 QSS 设计系统，中文优先微软雅黑 UI）\n"
    "标签渲染：Pillow（灰度渲染、文本自动换行与缩放，1bpp 输出）\n"
    "打印通道：pywin32 / Windows GDI（StretchDIBits 1bpp 直送打印队列）\n"
    "数据存储：SQLite（本地文件，含 WAL，不在线上传）\n"
    "弹幕通道：抖音直播 WebSocket 免登录直连（演示模式为本地模拟）\n"
    "辅助依赖：psutil（防休眠）、websocket-client、mini-racer（本地签名）"
)


class AboutDialog(QDialog):
    """关于对话框。

    - 完整数字铭牌：from src.version import full_nameplate（单源）
    - 赞赏链接：只读框 + 【复制链接】
    - 【检查更新】：发射 check_update_requested 信号，主窗口把真实检查结果回填到 show_update_result()
    """

    check_update_requested = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"关于 {PRODUCT_NAME}")
        self.resize(640, 720)
        self.setMinimumSize(540, 520)
        self._build_ui()

    # ---------- 界面搭建 ----------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet("QScrollArea{background:transparent;border:0;}")
        body = QWidget()
        body.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(20, 20, 20, 12)
        lay.setSpacing(10)
        area.setWidget(body)
        root.addWidget(area, 1)

        # 标题区：产品名 + 一句话说明 + 版本号
        title = QLabel(PRODUCT_NAME)
        font_title = QFont()
        font_title.setPointSize(18)
        font_title.setBold(True)
        title.setFont(font_title)
        title.setStyleSheet(f"color:{Tokens.BRAND};")
        lay.addWidget(title)

        desc = QLabel(PRODUCT_DESC)
        desc.setProperty("class", "muted")
        desc.setStyleSheet(f"color:{Tokens.TEXT_2};")
        lay.addWidget(desc)

        version_label = QLabel(f"当前版本：{VERSION_STRING}")
        version_label.setStyleSheet(f"color:{Tokens.MUTED};")
        lay.addWidget(version_label)

        lay.addWidget(self._make_separator())

        # 完整数字铭牌（只读可选中 + 复制铭牌）
        lay.addWidget(self._make_section_label("数字铭牌"))
        self._nameplate_box = QPlainTextEdit()
        self._nameplate_box.setPlainText(full_nameplate())
        self._nameplate_box.setReadOnly(True)
        self._nameplate_box.setFixedHeight(92)
        self._nameplate_box.setToolTip("完整数字铭牌（版本 / 环境 / 作者 / 赞赏链接），可选中复制。")
        lay.addWidget(self._nameplate_box)

        row_nameplate = QHBoxLayout()
        row_nameplate.addStretch(1)
        btn_copy_nameplate = QPushButton("复制铭牌")
        btn_copy_nameplate.setToolTip("把完整数字铭牌复制到剪贴板（便于反馈问题或留档）。")
        btn_copy_nameplate.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy_nameplate.clicked.connect(
            lambda: self._copy_text(full_nameplate())
        )
        row_nameplate.addWidget(btn_copy_nameplate)
        lay.addLayout(row_nameplate)

        # 功能清单
        lay.addWidget(self._make_section_label("功能清单"))
        features = QLabel("\n".join(f"· {line}" for line in _FEATURES))
        features.setWordWrap(True)
        features.setStyleSheet(f"color:{Tokens.TEXT};")
        lay.addWidget(features)

        # 更新内容（逐版本：胶囊标签 + 一段人话，平铺；独立小滚动区，限高避免撑爆布局）
        lay.addWidget(self._make_section_label("更新内容"))
        lay.addWidget(self._build_update_log())

        # 技术栈说明
        lay.addWidget(self._make_section_label("技术栈说明"))
        tech = QLabel(_TECH_STACK)
        tech.setWordWrap(True)
        tech.setStyleSheet(f"color:{Tokens.TEXT_2};")
        lay.addWidget(tech)

        lay.addWidget(self._make_separator())

        # 赞赏链接（只读框 + 复制链接）
        lay.addWidget(self._make_section_label("赞赏支持"))
        donate_hint = QLabel("如果这个工具帮到了你，欢迎请作者喝杯咖啡（支付宝）。")
        donate_hint.setWordWrap(True)
        donate_hint.setStyleSheet(f"color:{Tokens.TEXT};")
        lay.addWidget(donate_hint)

        row_donate = QHBoxLayout()
        self._donate_edit = QLineEdit(ALIPAY_DONATE)
        self._donate_edit.setReadOnly(True)
        self._donate_edit.setToolTip("仅供查看，请点击右侧【复制链接】后在浏览器中打开。")
        row_donate.addWidget(self._donate_edit, 1)
        btn_copy_link = QPushButton("复制链接")
        btn_copy_link.setToolTip("复制赞赏链接到剪贴板，再到浏览器地址栏粘贴打开。")
        btn_copy_link.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy_link.clicked.connect(
            lambda: self._copy_text(ALIPAY_DONATE)
        )
        row_donate.addWidget(btn_copy_link)
        lay.addLayout(row_donate)

        # 作者联系方式
        contact_text = f"作者：{AUTHOR}　邮箱：{EMAIL or '—'}　抖音号：{DOUYIN}　开源QQ群：{QQ_GROUP}"
        contact = QLabel(contact_text)
        contact.setStyleSheet(f"color:{Tokens.MUTED};")
        contact.setWordWrap(True)
        contact.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(contact)
        lay.addStretch(1)

        # 底部固定区（不随内容滚动）：提示 + 按钮行
        foot = QWidget()
        foot_lay = QVBoxLayout(foot)
        foot_lay.setContentsMargins(20, 8, 20, 16)
        foot_lay.setSpacing(8)
        self._bottom_hint = QLabel("")
        self._bottom_hint.setWordWrap(True)
        self._bottom_hint.setStyleSheet(f"color:{Tokens.SUCCESS};")
        foot_lay.addWidget(self._bottom_hint)

        row_buttons = QHBoxLayout()
        btn_update = QPushButton("检查更新")
        btn_update.setToolTip("检查当前版本状态（重建版为离线版本，不会自动下载或替换程序）。")
        btn_update.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_update.clicked.connect(self._on_check_update_clicked)
        row_buttons.addWidget(btn_update)

        row_buttons.addStretch(1)
        btn_close = QPushButton("关闭")
        btn_close.setToolTip("关闭关于窗口。")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        row_buttons.addWidget(btn_close)
        foot_lay.addLayout(row_buttons)
        root.addWidget(foot)

    def _build_update_log(self) -> QScrollArea:
        """更新内容：「胶囊标签 + 一段人话」逐行平铺。"""
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setFixedHeight(176)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet(f"QScrollArea{{background:transparent;border:1px solid {Tokens.LINE};border-radius:10px;}}")

        body = QWidget()
        body.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(10, 4, 8, 4)
        lay.setSpacing(0)

        # 胶囊前景色：浅色用深强调，深色用浅强调（保证两种主题下都可读）
        chip_fg = "#FF8A8E" if is_dark() else Tokens.BRAND_DEEP

        for index, (tag, text) in enumerate(_UPDATE_LOG):
            row = QWidget()
            row_lay = QHBoxLayout(row)
            row_lay.setContentsMargins(0, 8, 0, 8)
            row_lay.setSpacing(10)

            chip = QLabel(tag)
            chip.setStyleSheet(
                f"color:{chip_fg};background:{Tokens.ACCENT_SOFT};"
                f"border:1px solid {Tokens.BRAND_GLOW};border-radius:10px;"
                "padding:2px 8px;font-size:11px;font-weight:700;"
            )
            chip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            row_lay.addWidget(chip, 0, Qt.AlignmentFlag.AlignTop)

            body_label = QLabel(text)
            body_label.setWordWrap(True)
            body_label.setStyleSheet(f"color:{Tokens.TEXT_2};font-size:12px;background:transparent;")
            body_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            row_lay.addWidget(body_label, 1)

            lay.addWidget(row)

            if index != len(_UPDATE_LOG) - 1:
                line = QFrame()
                line.setFixedHeight(1)
                line.setStyleSheet(f"background:{Tokens.LINE};border:0;")
                lay.addWidget(line)

        lay.addStretch(1)
        area.setWidget(body)
        return area

    def _make_section_label(self, text: str) -> QLabel:
        label = QLabel(text)
        font = QFont()
        font.setBold(True)
        label.setFont(font)
        label.setStyleSheet(f"color:{Tokens.TEXT};")
        return label

    def _make_separator(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"color:{Tokens.LINE};background:{Tokens.LINE};max-height:1px;border:0;")
        return line

    # ---------- 交互 ----------
    def _copy_text(self, text: str) -> None:
        """复制文本到剪贴板，并在底部提示区给中文反馈。"""
        QApplication.clipboard().setText(text)
        self._bottom_hint.setStyleSheet(f"color:{Tokens.SUCCESS};")
        self._bottom_hint.setText("已复制到剪贴板。")

    def _on_check_update_clicked(self) -> None:
        """发射检查更新请求；主窗口检查后调用 show_update_result() 回填真实结果。"""
        self.check_update_requested.emit()
        if not self._bottom_hint.text():
            self._bottom_hint.setStyleSheet(f"color:{Tokens.TEXT_2};")
            self._bottom_hint.setText("正在检查版本状态…")

    def show_update_result(self, msg: str) -> None:
        """主窗口/更新服务返回真实检查结果时调用。"""
        self._bottom_hint.setStyleSheet(f"color:{Tokens.TEXT_2};")
        self._bottom_hint.setText(str(msg or "检查完成。"))
