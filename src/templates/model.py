# -*- coding: utf-8 -*-
"""模板模型：元素字典约定 + 占位符替换（渲染/编辑器共用）。"""
from __future__ import annotations

import re

PLACEHOLDERS = ["编号", "序号", "昵称", "内容", "时间", "日期", "月日", "直播间"]

SAMPLE_DATA = {
    "编号": "128",
    "序号": "128",
    "昵称": "摄影师小陈",
    "内容": "扣1",
    "时间": "21:05:33",
    "日期": "2026-12-26",
    "月日": "12-26",
    "直播间": "示例直播间",
    "black": False,
}

_PH_RE = re.compile(r"\{([^{}]+)\}")


def resolve_text(text: str, data: dict) -> str:
    """把 {编号} 等占位符替换成实际值；未知占位符原样保留。"""

    def _sub(m: re.Match) -> str:
        key = m.group(1)
        val = data.get(key)
        return str(val) if val is not None else m.group(0)

    return _PH_RE.sub(_sub, text or "")


def make_text(text: str, x: int, y: int, w: int, h: int, size: int = 16, bold: bool = False,
              align: str = "center", valign: str = "center", rotate: int = 0) -> dict:
    return {
        "type": "text", "text": text, "x": x, "y": y, "w": w, "h": h,
        "font_size": size, "bold": bold, "align": align, "valign": valign, "rotate": rotate,
    }


def make_rect(x: int, y: int, w: int, h: int, line_width: int = 2, radius: int = 4, fill: bool = False) -> dict:
    return {"type": "rect", "x": x, "y": y, "w": w, "h": h, "line_width": line_width,
            "radius": radius, "fill": fill}


def make_line(x: int, y: int, w: int, h: int = 0, line_width: int = 1) -> dict:
    return {"type": "line", "x": x, "y": y, "w": w, "h": h, "line_width": line_width}


def make_stamp(text: str = "黑名单", x: int = 44, y: int = 40, w: int = 72, h: int = 30,
               size: int = 20, rotate: int = -14) -> dict:
    return {"type": "stamp", "text": text, "x": x, "y": y, "w": w, "h": h,
            "font_size": size, "rotate": rotate}