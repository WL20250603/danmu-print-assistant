# -*- coding: utf-8 -*-
"""卡片容器组件：标题行（标题 + 副标题 + 右侧工具区 + 状态徽标）+ 内容区。

视觉纪律（规范 §4.2）：内边距 14 16、圆角 12（theme.py QSS）；hover 描边加深（LS），150ms。
页头模式（规范 §4.1 page_head=True）：11×11 强调色小方块 + 12.5px/700 标题 + 灰副标题，
用于模板库 / 设备库这类独立页的顶层卡片。
"""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PyQt6.QtGui import QColor, QCursor
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from src.ui.theme import Tokens, repolish


class Card(QFrame):
    """卡片容器：统一承载区块内容，自带标题行与状态徽标。"""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        parent: QWidget | None = None,
        page_head: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setProperty("hovered", "false")
        self._hovered = False

        # 阴影（规范 --shadow 近似，hover 微加深，150ms 平滑过渡）
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(Tokens.SHADOW_BLUR)
        self._shadow.setOffset(0, 2)
        self._shadow.setColor(QColor(20, 20, 30, Tokens.SHADOW_ALPHA))
        self.setGraphicsEffect(self._shadow)
        self._shadow_anim = QPropertyAnimation(self._shadow, b"blurRadius", self)
        self._shadow_anim.setDuration(Tokens.DUR_HOVER_MS)
        self._shadow_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        root = QVBoxLayout(self)
        root.setContentsMargins(
            Tokens.SPACE_16, Tokens.SPACE_16 - 2, Tokens.SPACE_16, Tokens.SPACE_16 - 2
        )  # 规范 §4.2 卡片 padding 14px 16px
        root.setSpacing(Tokens.SPACE_12)

        # —— 标题行 ——
        self._header = QWidget(self)
        head = QHBoxLayout(self._header)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(Tokens.SPACE_8)

        self._page_dot: QLabel | None = None
        if page_head:
            self._page_dot = QLabel(self._header)
            self._page_dot.setObjectName("appHeadDot")
            self._page_dot.setFixedSize(11, 11)

        self._title_label = QLabel(title, self._header)
        self._title_label.setObjectName("pageHeadTitle" if page_head else "cardTitle")
        self._subtitle_label = QLabel(subtitle, self._header)
        self._subtitle_label.setProperty("class", "muted")

        self._tools_row = QHBoxLayout()
        self._tools_row.setContentsMargins(0, 0, 0, 0)
        self._tools_row.setSpacing(Tokens.SPACE_8)

        self._badge = QLabel("", self._header)
        self._badge.setObjectName("cardBadge")
        self._badge.setProperty("kind", "info")
        self._badge.setVisible(False)

        if self._page_dot is not None:
            head.addWidget(self._page_dot)
            self._page_dot.setToolTip(f"{title}\n页面标识点（规范 §4.1 页头 11×11 强调方块）。")
        head.addWidget(self._title_label)
        head.addWidget(self._subtitle_label)
        head.addStretch(1)
        head.addLayout(self._tools_row)
        head.addWidget(self._badge)
        root.addWidget(self._header)

        # —— 内容区 ——
        self._body = QVBoxLayout()
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(Tokens.SPACE_8)
        root.addLayout(self._body, 1)

        self._refresh_header()

    # ---------- 公开接口 ----------
    def body_layout(self) -> QVBoxLayout:
        """内容区布局：调用方往里添加控件。"""
        return self._body

    def add_header_widget(self, w: QWidget) -> None:
        """把工具控件加入标题行右侧工具区。"""
        self._tools_row.addWidget(w)
        self._refresh_header()

    def set_status(self, text: str, kind: str = "info") -> None:
        """设置卡片级状态徽标（info/success/warn/error）；text 为空则隐藏徽标。"""
        self._badge.setText(text)
        self._badge.setProperty("kind", kind)
        repolish(self._badge)
        self._badge.setVisible(bool(text))
        self._refresh_header()

    def set_title(self, text: str) -> None:
        """更新标题文本（空则隐藏标题）。"""
        self._title_label.setText(text)
        self._refresh_header()

    def set_subtitle(self, text: str) -> None:
        """更新副标题文本（空则隐藏副标题）。"""
        self._subtitle_label.setText(text)
        self._refresh_header()

    # ---------- 内部 ----------
    def _refresh_header(self) -> None:
        """标题行为空时整行隐藏，避免出现无意义的空白。"""
        self._title_label.setVisible(bool(self._title_label.text()))
        self._subtitle_label.setVisible(bool(self._subtitle_label.text()))
        has_tools = self._tools_row.count() > 0
        has_badge = not self._badge.isHidden()
        has_text = bool(self._title_label.text() or self._subtitle_label.text())
        self._header.setVisible(bool(has_text or has_tools or has_badge))

    def _set_hovered(self, hovered: bool) -> None:
        if hovered == self._hovered:
            return
        self._hovered = hovered
        self.setProperty("hovered", "true" if hovered else "false")
        repolish(self)
        self._shadow.setColor(QColor(20, 20, 30, Tokens.SHADOW_ALPHA_HOVER if hovered else Tokens.SHADOW_ALPHA))
        self._shadow_anim.stop()
        self._shadow_anim.setStartValue(float(self._shadow.blurRadius()))
        self._shadow_anim.setEndValue(
            float(Tokens.SHADOW_BLUR_HOVER if hovered else Tokens.SHADOW_BLUR)
        )
        self._shadow_anim.start()

    # ---------- 事件 ----------
    def enterEvent(self, event) -> None:  # noqa: N802（Qt 命名）
        self._set_hovered(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802（Qt 命名）
        # 鼠标进入子控件时也会触发 leaveEvent，用全局坐标判断是否真的离开卡片
        if not self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            self._set_hovered(False)
        super().leaveEvent(event)

