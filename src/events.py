# -*- coding: utf-8 -*-
"""事件总线（单源：全部跨模块事件主题只在这里定义）。"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable

TOPIC_ACCOUNT_CHANGED = "account.changed"
TOPIC_APP_EXITING = "app.exiting"
TOPIC_DANMU = "danmu.message"
TOPIC_DANMU_STATE = "danmu.state"
TOPIC_PRINTED = "print.finished"
TOPIC_LOG = "log.added"

_subscribers: dict[str, list[Callable]] = defaultdict(list)


def subscribe(topic: str, fn: Callable) -> None:
    if fn not in _subscribers[topic]:
        _subscribers[topic].append(fn)


def unsubscribe(topic: str, fn: Callable) -> None:
    try:
        _subscribers[topic].remove(fn)
    except ValueError:
        pass


def emit(topic: str, *args, **kwargs) -> None:
    for fn in list(_subscribers.get(topic, [])):
        try:
            fn(*args, **kwargs)
        except Exception:
            pass