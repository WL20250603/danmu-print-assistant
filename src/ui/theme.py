# -*- coding: utf-8 -*-
"""主题系统：设计令牌 Tokens + 亮/暗两套 QSS + repolish 工具。

说明：本文件为重建版统一主题（原 theme.py 未回捞到全文），页面与回捞的
settings_dialog/about/card 等模块都只依赖 Tokens / is_dark / repolish 三个入口。
"""
from __future__ import annotations

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication, QWidget

from src.app_settings import read_setting


class Tokens:
    # ---- 品牌色（按 WCAG 2.1 AA 校核：白字/品牌底 ≥4.5:1，2026-12-26 评审修订） ----
    BRAND = "#D93A40"          # 实心按钮底：白字对比度 4.54:1
    BRAND_DEEP = "#B83237"     # hover / 深强调：白字对比度约 6.3:1
    BRAND_LITE = "#FFF0F0"
    BRAND_GLOW = "rgba(217,58,64,0.24)"
    ACCENT_SOFT = "#FFF1F0"
    # ---- 语义色 ----
    SUCCESS = "#0F7A52"        # 5.6:1 on white
    WARN = "#B45309"
    DANGER = "#DC2626"
    INFO = "#2563EB"
    # ---- 回捞模块（settings_dialog/about）直接引用的基础色（浅色默认值，apply_theme 会按主题同步） ----
    SURFACE = "#FFFFFF"
    TEXT = "#1B1F24"
    TEXT_2 = "#59616C"
    MUTED = "#636A73"          # 5.01:1 on BG #F4F5F7 / 5.64:1 on white
    LINE = "#E4E7EC"
    LINE_SOFT = "#EEF0F3"
    LINE_STRONG = "#CFD4DB"
    # ---- 间距 / 圆角 / 动效 ----
    SPACE_4 = 4
    SPACE_8 = 8
    SPACE_12 = 12
    SPACE_16 = 16
    SPACE_20 = 20
    SPACE_24 = 24
    RADIUS_CARD = 14
    RADIUS_CTRL = 9
    DUR_HOVER_MS = 140
    SHADOW_BLUR = 22
    SHADOW_BLUR_HOVER = 34
    SHADOW_ALPHA = 24
    SHADOW_ALPHA_HOVER = 44


_LIGHT = {
    "BG": "#F4F5F7",
    "BG_2": "#ECEEF1",
    "SURFACE": "#FFFFFF",
    "SURFACE_2": "#F8F9FB",
    "TEXT": "#1B1F24",
    "TEXT_2": "#59616C",
    "MUTED": "#636A73",
    "BRAND_TEXT": "#B83237",
    "SUCCESS": "#0F7A52",
    "DANGER": "#DC2626",
    "LINE": "#E4E7EC",
    "LINE_SOFT": "#EEF0F3",
    "LINE_STRONG": "#CFD4DB",
    "INPUT_BG": "#FFFFFF",
    "NAV_BG": "#FFFFFF",
    "NAV_ACTIVE": "#FFF0F0",
    "NAV_HOVER": "#F3F4F6",
    "HOVER": "#F3F4F6",
}

_DARK = {
    "BG": "#141517",
    "BG_2": "#1B1C1F",
    "SURFACE": "#1F2125",
    "SURFACE_2": "#25272C",
    "TEXT": "#F2F3F5",
    "TEXT_2": "#B4BAC3",
    "MUTED": "#8E96A1",
    "BRAND_TEXT": "#FF8A8E",
    "SUCCESS": "#3DD68C",
    "DANGER": "#FF7B7B",
    "LINE": "#2F3238",
    "LINE_SOFT": "#282A2F",
    "LINE_STRONG": "#3D4149",
    "INPUT_BG": "#1A1C20",
    "NAV_BG": "#1A1C20",
    "NAV_ACTIVE": "#3A2224",
    "NAV_HOVER": "#26282D",
    "HOVER": "#26282D",
}


def is_dark() -> bool:
    try:
        return str(read_setting("theme", "light") or "light").lower() == "dark"
    except Exception:
        return False


def colors() -> dict:
    return _DARK if is_dark() else _LIGHT


def color(name: str) -> str:
    return colors().get(name, "#000000")


def c(name: str) -> QColor:
    return QColor(color(name))


def repolish(widget: QWidget) -> None:
    if widget is None:
        return
    try:
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
        widget.update()
    except Exception:
        pass


def build_qss() -> str:
    k = colors()
    primary = k["BRAND_TEXT"]      # 文字/描边用强调色（浅色 #B83237 / 深色 #FF8A8E，均 ≥4.5:1）
    primary_bg = Tokens.BRAND      # 实心按钮底（白字 4.54:1）
    return f"""
* {{ font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif; font-size: 13px; }}
QWidget {{ color: {k['TEXT']}; }}
QMainWindow, QDialog {{ background: {k['BG']}; }}
QToolTip {{ background: {k['SURFACE']}; color: {k['TEXT']}; border: 1px solid {k['LINE']}; padding: 5px 8px; }}

/* ---------- 通用容器 ---------- */
QFrame#Page {{ background: {k['BG']}; }}
QFrame#SideRail {{ background: {k['NAV_BG']}; border-right: 1px solid {k['LINE']}; }}
QFrame#TitleBar {{ background: {k['SURFACE']}; border-bottom: 1px solid {k['LINE']}; }}
QFrame#Card, QWidget#Card {{ background: {k['SURFACE']}; border: 1px solid {k['LINE']}; border-radius: {Tokens.RADIUS_CARD}px; }}
QFrame#SoftCard {{ background: {k['SURFACE_2']}; border: 1px solid {k['LINE_SOFT']}; border-radius: 10px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QLabel#H1 {{ font-size: 22px; font-weight: 700; color: {k['TEXT']}; }}
QLabel#H2 {{ font-size: 16px; font-weight: 700; color: {k['TEXT']}; }}
QLabel#Sub {{ color: {k['TEXT_2']}; }}
QLabel#Muted {{ color: {k['MUTED']}; font-size: 12px; }}
QLabel[class="muted"] {{ color: {k['MUTED']}; }}
QLabel#Brand {{ color: {primary}; font-weight: 700; }}
QLabel#Pill {{ border-radius: 10px; padding: 2px 9px; font-size: 12px; background: {k['SURFACE_2']}; color: {k['TEXT_2']}; border: 1px solid {k['LINE']}; }}
QLabel#PillOk {{ border-radius: 10px; padding: 2px 9px; font-size: 12px; color: #0F7A52; background: #E6F6EF; border: 1px solid #B9E6D2; }}
QLabel#PillBad {{ border-radius: 10px; padding: 2px 9px; font-size: 12px; color: #A52020; background: #FDECEC; border: 1px solid #F5C2C2; }}

/* ---------- 按钮 ---------- */
QPushButton {{
    background: {k['SURFACE']}; color: {k['TEXT']}; border: 1px solid {k['LINE_STRONG']};
    border-radius: {Tokens.RADIUS_CTRL}px; padding: 7px 14px; min-height: 20px;
}}
QPushButton:hover {{ background: {k['HOVER']}; }}
QPushButton:pressed {{ background: {k['BG_2']}; }}
QPushButton:disabled {{ color: {k['MUTED']}; border-color: {k['LINE']}; background: {k['SURFACE_2']}; }}
QPushButton:focus {{ border: 2px solid {primary}; }}
QPushButton#PrimaryBtn {{ background: {primary_bg}; color: #FFFFFF; border: 1px solid {primary_bg}; font-weight: 600; }}
QPushButton#PrimaryBtn:hover {{ background: {Tokens.BRAND_DEEP}; border-color: {Tokens.BRAND_DEEP}; }}
QPushButton#PrimaryBtn:pressed {{ background: #9E2A2E; border-color: #9E2A2E; }}
QPushButton#PrimaryBtn:focus {{ border: 2px solid {k['TEXT']}; }}
QPushButton#PrimaryBtn:disabled {{ background: #E7B9BA; border-color: #E7B9BA; color: #FFFFFF; }}
QPushButton#DangerBtn {{ color: {Tokens.DANGER}; border-color: #F1C4C4; background: #FFF5F5; }}
QPushButton#DangerBtn:hover {{ background: #FDE8E8; }}
QPushButton#DangerBtn:focus {{ border: 2px solid {Tokens.DANGER}; }}
QPushButton#GhostBtn {{ background: transparent; border: 1px solid transparent; color: {k['TEXT_2']}; padding: 6px 10px; }}
QPushButton#GhostBtn:hover {{ background: {k['HOVER']}; color: {k['TEXT']}; }}
QPushButton#NavBtn {{
    text-align: left; background: transparent; border: none; border-radius: 10px;
    padding: 10px 12px; color: {k['TEXT_2']}; font-size: 14px; font-weight: 500;
}}
QPushButton#NavBtn:hover {{ background: {k['NAV_HOVER']}; color: {k['TEXT']}; }}
QPushButton#NavBtn:checked {{ background: {k['NAV_ACTIVE']}; color: {primary}; font-weight: 700; }}
QPushButton#LinkBtn {{ background: transparent; border: none; color: {primary}; padding: 2px 4px; }}
QPushButton#LinkBtn:hover {{ text-decoration: underline; }}

/* ---------- 输入控件 ---------- */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {k['INPUT_BG']}; color: {k['TEXT']}; border: 1px solid {k['LINE_STRONG']};
    border-radius: 8px; padding: 6px 9px; selection-background-color: {primary}; selection-color: #fff;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {primary}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {k['SURFACE']}; color: {k['TEXT']}; border: 1px solid {k['LINE']}; selection-background-color: {k['NAV_ACTIVE']}; selection-color: {k['TEXT']}; }}
QCheckBox, QRadioButton {{ spacing: 6px; }}

/* ---------- 表格 / 列表 ---------- */
QTableWidget, QTableView {{
    background: {k['SURFACE']}; alternate-background-color: {k['SURFACE_2']}; gridline-color: {k['LINE_SOFT']};
    border: 1px solid {k['LINE']}; border-radius: 10px; selection-background-color: {k['NAV_ACTIVE']}; selection-color: {k['TEXT']};
}}
QHeaderView::section {{ background: {k['SURFACE_2']}; color: {k['TEXT_2']}; border: none; border-bottom: 1px solid {k['LINE']}; padding: 7px 8px; font-weight: 600; }}
QTableCornerButton::section {{ background: {k['SURFACE_2']}; border: none; }}
QListWidget {{ background: {k['SURFACE']}; border: 1px solid {k['LINE']}; border-radius: 10px; padding: 4px; }}
QListWidget::item {{ padding: 7px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {k['NAV_ACTIVE']}; color: {k['TEXT']}; }}
QListWidget::item:hover {{ background: {k['HOVER']}; }}

/* ---------- 标签页 / 分组 ---------- */
QTabWidget::pane {{ border: 1px solid {k['LINE']}; border-radius: 10px; background: {k['SURFACE']}; }}
QTabBar::tab {{ background: transparent; color: {k['TEXT_2']}; padding: 8px 16px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {primary}; border-bottom: 2px solid {primary}; font-weight: 600; }}
QGroupBox {{ border: 1px solid {k['LINE']}; border-radius: 10px; margin-top: 12px; padding-top: 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {k['TEXT_2']}; }}

/* ---------- 滚动条 ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {k['LINE_STRONG']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {k['MUTED']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {k['LINE_STRONG']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {k['SURFACE']}; border: 1px solid {k['LINE']}; padding: 6px; border-radius: 8px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {k['NAV_ACTIVE']}; }}
"""


def _sync_tokens() -> None:
    """把 Tokens 中供回捞对话框直接引用的静态色同步为当前主题，避免深色主题下文字发灰/发白。"""
    k = colors()
    Tokens.SURFACE = k["SURFACE"]
    Tokens.TEXT = k["TEXT"]
    Tokens.TEXT_2 = k["TEXT_2"]
    Tokens.MUTED = k["MUTED"]
    Tokens.LINE = k["LINE"]
    Tokens.LINE_SOFT = k["LINE_SOFT"]
    Tokens.LINE_STRONG = k["LINE_STRONG"]
    Tokens.ACCENT_SOFT = "#3A2224" if is_dark() else "#FFF1F0"
    Tokens.BRAND_LITE = "#4A2A2D" if is_dark() else "#FFF0F0"
    Tokens.SUCCESS = k["SUCCESS"]


def apply_theme(app: QApplication) -> None:
    """应用主题：QSS + 调色板（供原生对话框一致显示）。"""
    dark = is_dark()
    _sync_tokens()
    pal = QPalette()
    if dark:
        pal.setColor(QPalette.ColorRole.Window, QColor(_DARK["BG"]))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(_DARK["TEXT"]))
        pal.setColor(QPalette.ColorRole.Base, QColor(_DARK["INPUT_BG"]))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(_DARK["SURFACE_2"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(_DARK["TEXT"]))
        pal.setColor(QPalette.ColorRole.Button, QColor(_DARK["SURFACE"]))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(_DARK["TEXT"]))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(_DARK["SURFACE"]))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor(_DARK["TEXT"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(Tokens.BRAND))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    else:
        pal.setColor(QPalette.ColorRole.Window, QColor(_LIGHT["BG"]))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(_LIGHT["TEXT"]))
        pal.setColor(QPalette.ColorRole.Base, QColor(_LIGHT["INPUT_BG"]))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(_LIGHT["SURFACE_2"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(_LIGHT["TEXT"]))
        pal.setColor(QPalette.ColorRole.Button, QColor(_LIGHT["SURFACE"]))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(_LIGHT["TEXT"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(Tokens.BRAND))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(pal)
    app.setStyleSheet(build_qss())


def refresh_theme(app: QApplication) -> None:
    apply_theme(app)
    for w in app.topLevelWidgets():
        repolish(w)
