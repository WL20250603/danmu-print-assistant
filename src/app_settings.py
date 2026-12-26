# -*- coding: utf-8 -*-
# 应用设置单源：用户数据/应用设置.json 的唯一读写入口
# 位置：05、工程/01、上位机源码/src/app_settings.py
"""应用设置（跨账户、跨版本保留）。

与数据库里的「账户设置」区分：
- 本文件管**机器级 / 界面级**偏好（主题、强调色、关闭到托盘、退出询问、备份目录…），
  所有账户共用；
- 数据库 `settings` 表管**账户级**业务参数（触发规则、打印机绑定…）。

文件损坏时按空字典处理，不阻断启动；写入失败静默（下次再试）。
"""
from __future__ import annotations

import json
from typing import Any

from src.app_paths import PATHS


def load() -> dict:
    """读取全部设置（文件不存在 / 损坏 → 空字典）。"""
    path = PATHS.settings_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def read(key: str, default: Any = None) -> Any:
    return load().get(key, default)


def write(key: str, value: Any) -> None:
    data = load()
    data[key] = value
    save(data)


def write_many(items: dict) -> None:
    data = load()
    data.update(items)
    save(data)


def save(data: dict) -> None:
    try:
        PATHS.settings_path().write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


# ---------- 兼容旧调用（tray.py 曾用 read_setting / write_setting） ----------
def read_setting(key: str, default: Any = None) -> Any:
    return read(key, default)


def write_setting(key: str, value: Any) -> None:
    write(key, value)
