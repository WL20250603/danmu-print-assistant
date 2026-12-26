# -*- coding: utf-8 -*-
# 防止系统休眠：运行期间按设置保持唤醒
# 位置：05、工程/01、上位机源码/src/core/power_guard.py
"""防止休眠（Windows SetThreadExecutionState）。

直播挂机场景：软件要在后台长时间收弹幕，系统睡眠会直接断流。
开启后用 `ES_CONTINUOUS | ES_SYSTEM_REQUIRED` 阻止系统睡眠（屏幕仍可关，
不打扰用户）；关闭时恢复 `ES_CONTINUOUS`。

注意：该状态是**线程级**的，必须在主线程调用并保持主线程存活——Qt 主线程
正好满足；设置页与主窗口都在主线程，直接调用即可。
"""
from __future__ import annotations

#: 连续生效（不设置则只对下一次调用有效）
ES_CONTINUOUS = 0x80000000
#: 要求系统保持工作（阻止睡眠）
ES_SYSTEM_REQUIRED = 0x00000001


def apply_prevent_sleep(enabled: bool) -> bool:
    """开启 / 关闭防休眠。

    Returns:
        是否调用成功（非 Windows 或 API 不可用时返回 False，不抛异常）。
    """
    try:
        import ctypes  # noqa: PLC0415 - 仅 Windows 需要

        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if enabled else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
        return True
    except Exception:
        return False
