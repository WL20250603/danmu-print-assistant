# -*- coding: utf-8 -*-
"""Windows GDI 打印通道：把 PIL 灰度标签图 → 1bpp DIB → StretchDIBits 直送打印机 DC。

实测说明：本机 PUQU（普趣 AQ20）驱动在 203dpi 下可打印区域为 159×119 px
（≈19.9×14.9mm，对应驱动里设置好的 20×15mm 纸张）。渲染图按可打印区域满幅铺开。
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from PIL import Image

from src.printer.renderer import image_to_1bpp_bytes

_gdi32 = ctypes.windll.gdi32
_HORZRES, _VERTRES, _LOGPIXELSX = 8, 10, 88
_SRCCOPY = 0x00CC0020
_DIB_RGB_COLORS = 0


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class RGBQUAD(ctypes.Structure):
    _fields_ = [("rgbBlue", ctypes.c_ubyte), ("rgbGreen", ctypes.c_ubyte),
                ("rgbRed", ctypes.c_ubyte), ("rgbReserved", ctypes.c_ubyte)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", RGBQUAD * 2)]


def _build_dib(img: Image.Image) -> tuple[ctypes.Array, ctypes.Array, int, int, int]:
    bits, w, h, stride = image_to_1bpp_bytes(img)
    bi = BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -h  # 负数 = top-down DIB（行序与 PIL 一致）
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 1
    bi.bmiHeader.biCompression = 0  # BI_RGB
    bi.bmiHeader.biSizeImage = len(bits)
    bi.bmiHeader.biClrUsed = 2
    bi.bmiHeader.biClrImportant = 2
    bi.bmiColors[0] = RGBQUAD(0, 0, 0, 0)        # 0 = 黑
    bi.bmiColors[1] = RGBQUAD(255, 255, 255, 0)  # 1 = 白
    buf = (ctypes.c_ubyte * len(bits)).from_buffer_copy(bits)
    return bi, buf, w, h, stride


def printable_size(printer_name: str) -> tuple[int, int, int]:
    """返回 (可打印宽 px, 可打印高 px, 驱动 DPI)；只创建 DC 读取能力，不出纸。"""
    import win32gui

    hdc = win32gui.CreateDC("WINSPOOL", printer_name, None)
    try:
        w = int(_gdi32.GetDeviceCaps(int(hdc), _HORZRES))
        h = int(_gdi32.GetDeviceCaps(int(hdc), _VERTRES))
        dpi = int(_gdi32.GetDeviceCaps(int(hdc), _LOGPIXELSX))
        return w, h, dpi
    finally:
        _gdi32.DeleteDC(int(hdc))


def print_image(printer_name: str, img: Image.Image, doc_name: str = "弹幕打印助手") -> tuple[bool, str]:
    """把一张 PIL 图（灰度/彩色均可）打印到指定打印机。调用即出纸，请先用预览确认。"""
    import win32gui
    import win32ui

    if not printer_name:
        return False, "未选择打印机"
    hdc = None
    dc = None
    try:
        hdc = win32gui.CreateDC("WINSPOOL", printer_name, None)
        hdc_int = int(hdc)
        page_w = int(_gdi32.GetDeviceCaps(hdc_int, _HORZRES))
        page_h = int(_gdi32.GetDeviceCaps(hdc_int, _VERTRES))
        if page_w <= 0 or page_h <= 0:
            return False, "打印机驱动没有返回可打印区域（请检查纸张设置）"

        # 按驱动可打印区域铺满（20×15mm = 159×119px）；不裁剪、保比例
        scale = min(page_w / img.width, page_h / img.height)
        dst_w = max(1, int(round(img.width * scale)))
        dst_h = max(1, int(round(img.height * scale)))
        dst_x = max(0, (page_w - dst_w) // 2)
        dst_y = max(0, (page_h - dst_h) // 2)

        bi, buf, w, h, _stride = _build_dib(img)
        dc = win32ui.CreateDCFromHandle(hdc)
        dc.StartDoc(doc_name)
        dc.StartPage()
        _gdi32.SetStretchBltMode(hdc_int, 3)  # COLORONCOLOR
        _gdi32.SetBrushOrgEx(hdc_int, 0, 0, None)
        n = _gdi32.StretchDIBits(
            hdc_int, dst_x, dst_y, dst_w, dst_h, 0, 0, w, h,
            buf, ctypes.byref(bi), _DIB_RGB_COLORS, _SRCCOPY,
        )
        dc.EndPage()
        dc.EndDoc()
        if n == 0:
            return False, "打印驱动未接收图像数据（可能脱机或缺纸）"
        return True, "已发送到打印机"
    except Exception as exc:  # noqa: BLE001
        try:
            if dc is not None:
                dc.AbortDoc()
        except Exception:
            pass
        return False, f"打印失败：{exc}"
    finally:
        try:
            if dc is not None:
                dc.DeleteDC()
        except Exception:
            pass
        try:
            if hdc is not None:
                _gdi32.DeleteDC(int(hdc))
        except Exception:
            pass