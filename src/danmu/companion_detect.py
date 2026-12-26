# -*- coding: utf-8 -*-
"""直播伴侣探测：只枚举进程名 / 窗口标题（只读公开可见信息，不注入、不改写）。

说明（原版实测结论）：大多数 CEF 版直播伴侣读不到弹幕文本，所以“自动”模式
检测到伴侣只记一条日志，真正抓弹幕仍走网页通道或演示模式。
"""
from __future__ import annotations


def detect_companion() -> dict:
    """返回 {running: bool, processes: [..], windows: [..]}。"""
    procs: list[str] = []
    windows: list[str] = []
    try:
        import psutil

        for p in psutil.process_iter(["name", "exe"]):
            try:
                name = (p.info.get("name") or "")
                exe = (p.info.get("exe") or "")
                if any(k in name for k in ("直播伴侣", "LiveCompanion", "live_companion")) or \
                        any(k in exe for k in ("直播伴侣", "LiveCompanion")):
                    procs.append(name or exe)
            except Exception:
                continue
    except Exception:
        pass
    try:
        import win32gui

        def _cb(hwnd, _):
            try:
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if "直播伴侣" in title:
                        windows.append(title)
            except Exception:
                pass
            return True

        win32gui.EnumWindows(_cb, None)
    except Exception:
        pass
    return {"running": bool(procs or windows), "processes": sorted(set(procs)), "windows": windows}