# -*- coding: utf-8 -*-
"""标签渲染引擎：元素布局（文本/矩形/线/黑名单章）→ Pillow 灰度图。"""
from __future__ import annotations

import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from src.templates.model import resolve_text

_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]
_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


@lru_cache(maxsize=64)
def _font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    size = max(4, int(size))
    for path in (_BOLD_CANDIDATES if bold else _FONT_CANDIDATES):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _hex_to_gray(color: str, default: int = 0) -> int:
    """支持 #000 / #000000；灰度模式只用黑白深浅。"""
    try:
        c = (color or "").strip().lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
        return int(0.299 * r + 0.587 * g + 0.114 * b)
    except Exception:
        return default


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """中文按字换行、英文数字尽量不拆词；强制 \n 换行。"""
    lines: list[str] = []
    for raw in str(text).split("\n"):
        if raw == "":
            lines.append("")
            continue
        cur = ""
        for ch in raw:
            trial = cur + ch
            if _text_size(draw, trial, font)[0] <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
    return lines or [""]


def _fit_text(draw: ImageDraw.ImageDraw, text: str, w: int, h: int, size: int, bold: bool,
              align: str, valign: str, rotate: int) -> Image.Image:
    """把一段文字排进 w×h 的透明图层（自动缩字号 + 换行 + 垂直居中）。"""
    # 旋转 90/270 时交换画布宽高，按旋转后的视觉方向排版
    box_w, box_h = (h, w) if rotate in (90, 270, -90) else (w, h)
    fs = max(6, int(size))
    while True:
        font = _font(fs, bold)
        lines = _wrap_lines(draw, text, font, max(1, box_w - 2))
        line_h = max(1, int(fs * 1.18))
        total_h = line_h * len(lines)
        max_line_w = max((_text_size(draw, ln, font)[0] for ln in lines), default=0)
        if (total_h <= box_h - 2 and max_line_w <= box_w - 2) or fs <= 6:
            break
        fs -= 1

    layer = Image.new("L", (max(1, box_w), max(1, box_h)), 255)
    d = ImageDraw.Draw(layer)
    y = 0
    if valign == "center":
        y = max(0, (box_h - total_h) // 2)
    elif valign == "bottom":
        y = max(0, box_h - total_h)
    for ln in lines:
        lw, _lh = _text_size(d, ln, font)
        x = 0
        if align == "center":
            x = max(0, (box_w - lw) // 2)
        elif align == "right":
            x = max(0, box_w - lw)
        # 用锚点左上绘制（bbox 偏移归零）
        d.text((x, y), ln, font=font, fill=0)
        y += line_h
    if rotate:
        layer = layer.rotate(-rotate, expand=True, fillcolor=255)
    return layer


def _draw_element(img: Image.Image, el: dict, data: dict, scale: float) -> None:
    draw = ImageDraw.Draw(img)
    etype = (el.get("type") or "text").lower()
    x = int(round(float(el.get("x", 0)) * scale))
    y = int(round(float(el.get("y", 0)) * scale))
    w = int(round(float(el.get("w", 0)) * scale))
    h = int(round(float(el.get("h", 0)) * scale))
    rotate = int(el.get("rotate", 0) or 0)

    if etype == "rect":
        lw = max(1, int(round(float(el.get("line_width", 2)) * scale)))
        radius = int(round(float(el.get("radius", 0)) * scale))
        fill = 0 if el.get("fill") else None
        outline = 0
        box = [x, y, x + max(1, w), y + max(1, h)]
        if radius > 0:
            draw.rounded_rectangle(box, radius=radius, outline=outline, fill=fill, width=lw)
        else:
            draw.rectangle(box, outline=outline, fill=fill, width=lw)
        return

    if etype == "line":
        lw = max(1, int(round(float(el.get("line_width", 1)) * scale)))
        draw.line([x, y, x + w, y + h], fill=0, width=lw)
        return

    if etype == "stamp":
        if not data.get("black"):
            return
        text = resolve_text(el.get("text") or "黑名单", data)
        layer = _fit_text(draw, text, max(4, w), max(4, h), int(round(float(el.get("font_size", 20)) * scale)),
                          True, "center", "center", 0)
        # 白底转透明（文字黑=0 保留，白=255 透明）
        alpha = layer.point(lambda v: 255 if v < 128 else 0)
        if rotate:
            layer = layer.rotate(-rotate, expand=True, fillcolor=255)
            alpha = alpha.rotate(-rotate, expand=True, fillcolor=0)
        # 以元素中心贴到画布
        cx, cy = x + w // 2, y + h // 2
        px, py = cx - layer.width // 2, cy - layer.height // 2
        black_patch = Image.new("L", layer.size, 0)
        img.paste(black_patch, (px, py), alpha)
        return

    # 默认 text
    text = resolve_text(str(el.get("text", "")), data)
    if not text:
        return
    size = int(round(float(el.get("font_size", 16)) * scale))
    layer = _fit_text(
        draw, text, max(4, w), max(4, h), size, bool(el.get("bold", False)),
        str(el.get("align", "center")), str(el.get("valign", "center")), rotate,
    )
    # 白→透明，黑→实心
    alpha = layer.point(lambda v: 255 if v < 128 else 0)
    # 以元素中心为锚（旋转后尺寸变化时居中）
    cx, cy = x + w // 2, y + h // 2
    px, py = cx - layer.width // 2, cy - layer.height // 2
    black_patch = Image.new("L", layer.size, 0)
    img.paste(black_patch, (px, py), alpha)


def render_label(template: dict, data: dict, scale: float = 1.0) -> Image.Image:
    """渲染标签为灰度图（255 白底 / 0 黑字）。

    template: {width_mm, height_mm, dpi, elements}
    scale: 1.0 = 打印分辨率（203dpi）；2.0 用于高清预览
    """
    dpi = int(template.get("dpi") or 203)
    w = max(8, int(round(float(template.get("width_mm") or 20) / 25.4 * dpi * scale)))
    h = max(8, int(round(float(template.get("height_mm") or 15) / 25.4 * dpi * scale)))
    img = Image.new("L", (w, h), 255)
    for el in template.get("elements") or []:
        if isinstance(el, dict):
            _draw_element(img, el, data, scale)
    return img


def render_preview(template: dict, data: dict | None = None, scale: float = 3.0) -> Image.Image:
    """编辑器/卡片预览用：放大的 RGB 灰度图。"""
    payload = dict(data or {})
    return render_label(template, payload, scale=scale).convert("RGB")


def image_to_1bpp_bytes(img: Image.Image) -> tuple[bytes, int, int, int]:
    """转 1bpp MSB DIB 位数据（白=1 黑=0，StretchDIBits 用）。返回 (bits, w, h, stride)。"""
    mono = img.convert("L").point(lambda v: 255 if v >= 128 else 0, mode="1")
    w, h = mono.size
    stride = ((w + 31) // 32) * 4
    raw = mono.tobytes()  # PIL mode "1": 1 bit/px, MSB first, rows padded to byte boundary
    row_bytes = (w + 7) // 8
    if row_bytes == stride:
        return raw, w, h, stride
    out = bytearray()
    for row in range(h):
        line = raw[row * row_bytes:(row + 1) * row_bytes]
        out += line + b"\x00" * (stride - row_bytes)
    return bytes(out), w, h, stride