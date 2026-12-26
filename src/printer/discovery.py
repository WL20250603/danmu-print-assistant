# -*- coding: utf-8 -*-
"""打印机发现与状态：枚举 Windows 打印机，按关键词给「普趣 PUQU」优先打分。"""
from __future__ import annotations

from src.store.models import PrinterProfile

_STATUS_BITS = [
    (0x00000001, "已暂停"),
    (0x00000002, "错误"),
    (0x00000004, "正在删除"),
    (0x00000008, "卡纸"),
    (0x00000010, "缺纸"),
    (0x00000020, "需要手动进纸"),
    (0x00000040, "纸张问题"),
    (0x00000080, "脱机"),
    (0x00000100, "正在输出"),
    (0x00000200, "忙"),
    (0x00000400, "正在打印"),
    (0x00000800, "出纸仓已满"),
    (0x00001000, "不可用"),
    (0x00002000, "设备错误"),
]


def status_text(code: int) -> str:
    if not code:
        return "就绪"
    parts = [name for bit, name in _STATUS_BITS if code & bit]
    return "、".join(parts) if parts else "就绪"


def _wmi_states() -> dict[str, tuple[bool, int]]:
    """WMI Win32_Printer 的 (WorkOffline, PrinterStatus)；失败返回空表（不影响枚举）。"""
    out: dict[str, tuple[bool, int]] = {}
    try:
        import win32com.client

        loc = win32com.client.Dispatch("WbemScripting.SWbemLocator")
        svc = loc.ConnectServer(".", "root\\cimv2")
        for p in svc.ExecQuery("SELECT Name, WorkOffline, PrinterStatus FROM Win32_Printer"):
            out[str(p.Name)] = (bool(p.WorkOffline), int(p.PrinterStatus or 0))
    except Exception:
        return out
    return out


def _is_puqu(name: str, driver: str) -> bool:
    text = f"{name} {driver}".upper()
    return "PUQU" in text or "普趣" in text or "AQ20" in text


def list_printers() -> list[dict]:
    """返回本机全部打印机（普趣优先、默认打印机其次）。只读，不出纸。"""
    result: list[dict] = []
    try:
        import win32print

        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        try:
            printers = win32print.EnumPrinters(flags, None, 2)
        except Exception:
            printers = []
        if not printers:
            return []
        default_name = ""
        try:
            default_name = win32print.GetDefaultPrinter()
        except Exception:
            pass
        wmi = _wmi_states()
        for p in printers:
            name = str(p.get("pPrinterName") or "")
            if not name:
                continue
            driver = str(p.get("pDriverName") or "")
            port = str(p.get("pPortName") or "")
            status = int(p.get("Status") or 0)
            try:
                handle = win32print.OpenPrinter(name)
                try:
                    info = win32print.GetPrinter(handle, 2)
                    status = int(info.get("Status") or status)
                finally:
                    win32print.ClosePrinter(handle)
            except Exception:
                pass
            puqu = _is_puqu(name, driver)
            work_offline, wmi_state = wmi.get(name, (False, 0))
            offline = bool(work_offline or wmi_state == 7)
            if offline:
                st_text = "脱机（未连接/未开机）"
            else:
                st_text = status_text(status)
            score = 0
            if puqu:
                score += 100
            if name == default_name:
                score += 20
            # 虚拟打印机降权（避免误选 PDF / OneNote / XPS）
            low = f"{name} {driver}".lower()
            if any(k in low for k in ("onenote", "xps", "pdf", "fax")):
                score -= 60
            result.append(
                {
                    "name": name,
                    "driver": driver,
                    "port": port,
                    "is_default": name == default_name,
                    "is_puqu": puqu,
                    "status": status,
                    "status_text": st_text,
                    "offline": offline,
                    "score": score,
                }
            )
    except Exception:
        return result
    result.sort(key=lambda x: (-x["score"], x["name"]))
    return result


def best_printer() -> dict | None:
    """自动挑选：普趣优先 → 系统默认 → 其余非虚拟打印机。"""
    items = list_printers()
    return items[0] if items else None


def discover_profiles() -> list[PrinterProfile]:
    return [
        PrinterProfile(
            name=it["name"], driver=it["driver"], port=it["port"],
            is_default=it["is_default"], is_puqu=it["is_puqu"],
            paper_width_mm=20.0, paper_height_mm=15.0,
        )
        for it in list_printers()
    ]