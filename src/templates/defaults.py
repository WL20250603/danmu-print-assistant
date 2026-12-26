# -*- coding: utf-8 -*-
"""内置模板（20mm × 15mm，203dpi → 160×120 设计像素）。"""
from __future__ import annotations

from src.store.models import Template
from src.templates.model import make_line, make_rect, make_stamp, make_text


def builtin_templates() -> list[Template]:
    out: list[Template] = []

    # 1) 联盟扣号·20×15：左大号数字 + 右昵称/弹幕/时间
    out.append(
        Template(
            name="联盟扣号·20×15",
            category="扣号",
            elements=[
                make_rect(2, 2, 156, 116, line_width=2, radius=6),
                make_line(66, 10, 0, 100, line_width=1),
                make_text("{编号}", 6, 24, 58, 64, size=46, bold=True, align="center"),
                make_text("昵称", 72, 10, 80, 16, size=9, align="left"),
                make_text("{昵称}", 72, 24, 80, 22, size=15, bold=True, align="left"),
                make_text("弹幕", 72, 50, 80, 14, size=9, align="left"),
                make_text("{内容}", 72, 63, 80, 22, size=13, align="left"),
                make_text("{时间}", 72, 92, 80, 14, size=10, align="left"),
            ],
        )
    )

    # 2) 店铺互动版·20×15：互动留念 + 昵称 + 内容 + 时间
    out.append(
        Template(
            name="店铺互动版·20×15",
            category="互动",
            elements=[
                make_rect(2, 2, 156, 116, line_width=2, radius=6),
                make_text("互动留念 · 感谢支持", 10, 7, 140, 15, size=10, bold=True, align="left"),
                make_line(10, 24, 140, 0, line_width=1),
                make_text("{昵称}", 10, 29, 140, 24, size=18, bold=True, align="left"),
                make_text("{内容}", 10, 56, 140, 24, size=15, align="left"),
                make_line(10, 86, 140, 0, line_width=1),
                make_text("{月日} {时间}", 10, 92, 90, 16, size=10, align="left"),
                make_text("No.{序号}", 100, 92, 50, 16, size=10, align="right"),
            ],
        )
    )

    # 3) 简约扣号版·20×15：超大数字居中 + 左上昵称 + 右下时间
    out.append(
        Template(
            name="简约扣号版·20×15",
            category="扣号",
            elements=[
                make_rect(2, 2, 156, 116, line_width=3, radius=8),
                make_text("{昵称}", 10, 8, 100, 18, size=13, bold=True, align="left"),
                make_text("{编号}", 20, 18, 120, 80, size=72, bold=True, align="center"),
                make_text("{时间}", 100, 97, 50, 14, size=10, align="right"),
                make_text("扣号", 10, 97, 40, 14, size=10, align="left"),
            ],
        )
    )

    # 4) 黑名单章样例：完整黑名单章元素（由规则黑名单“打印并标注”触发）
    out.append(
        Template(
            name="黑名单章样例·20×15",
            category="样例",
            elements=[
                make_rect(2, 2, 156, 116, line_width=2, radius=6),
                make_text("{昵称}", 10, 10, 140, 22, size=15, bold=True, align="left"),
                make_text("{内容}", 10, 34, 140, 22, size=13, align="left"),
                make_text("{时间}", 10, 92, 140, 14, size=10, align="left"),
                make_stamp("黑名单"),
            ],
        )
    )
    for i, t in enumerate(out):
        t.sort_order = i
    return out