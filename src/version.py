# -*- coding: utf-8 -*-
# "弹幕打印助手" 数字铭牌单源模块（来源：K-WF-NP-001 数字铭牌统一规范 / K-WF-DT-001-002 设计令牌清单）
# 原始位置：05、工程/01、上位机源码/src/version.py
# 版本串格式：YYYY.MM.DD-SW-M-VX.X.X（上位机领域码 SW，角色码 M=主程序）
# 正式发布版冻结永不删改；调试版 VX.X.X-XX 调完即弃。
"""数字铭牌：产物身份标识的唯一来源。

本模块是全软件版本号、作者信息、铭牌文本的唯一权威源——任何界面/日志/文档
需要展示版本时，必须调用本模块，禁止硬编码（单源原则）。
"""
from __future__ import annotations

import os
import uuid

# ============ 来源标识（发布时定死，之后不变） ============
PRODUCT_NAME = "弹幕打印助手"
PRODUCT_DESC = "抖音直播间弹幕自动打印客户端"

# 版本串（4 段强制）：日期-领域码-角色码-版本号
VERSION_STRING = "2026.12.26-SW-M-V0.0.27"
# 语义化版本（供程序比较大小，禁止字符串比较版本号）
SEMVER = "0.0.27"
BUILD_DATE = "2026-12-26"

# 作者信息（真实信息，禁占位；取自设计令牌清单 np 域）
AUTHOR = "魏来"
EMAIL = ""
QQ_GROUP = "1073920254"
DOUYIN = "wl1986971988"
# 赞赏链接（硬件/桌面类用支付宝收款链接；只进完整铭牌）
ALIPAY_DONATE = "https://qr.alipay.com/fkx101906ciuyltwi0sog76"


def environment_segment() -> str:
    """环境段：上位机无硬件时填「主机名-MAC」（MAC 去分隔符大写十六进制）。"""
    host = os.environ.get("COMPUTERNAME") or "未知主机"
    mac = ""
    try:
        node = uuid.getnode()
        if (node >> 40) & 0xFF:  # 合法单播 MAC（避免随机多播位）
            mac = f"{node:012X}"
    except Exception:
        mac = ""
    if not mac:
        mac = "—"
    return f"{host}-{mac}"


def brief_nameplate() -> str:
    """精简铭牌（≤64 字符用途）：产物名 + 版本 + 环境。不含赞赏链接。"""
    return f"{PRODUCT_NAME} | 版本：{VERSION_STRING} | 环境：{environment_segment()}"


def full_nameplate() -> str:
    """完整铭牌：全部字段 + 赞赏（关于页 / README / 发布说明用）。邮箱为空时不输出空字段。"""
    email_part = f" | 邮箱：{EMAIL}" if EMAIL else ""
    return (
        f"【数字铭牌】产物：{PRODUCT_NAME} | 版本：{VERSION_STRING} | 环境：{environment_segment()}"
        f" | 作者：{AUTHOR}{email_part} | 抖音号：{DOUYIN} | 开源QQ群：{QQ_GROUP} "
        f"| 赞赏支持请复制链接到浏览器，通过浏览器打开支付宝：{ALIPAY_DONATE}"
    )


def semver_tuple(version: str = SEMVER) -> tuple[int, int, int]:
    """将语义版本字符串转换为可比较的整数元组。"""
    parts = (version or "0.0.0").split(".")
    nums = []
    for p in parts[:3]:
        try:
            nums.append(int("".join(ch for ch in p if ch.isdigit()) or "0"))
        except ValueError:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)  # type: ignore[return-value]
