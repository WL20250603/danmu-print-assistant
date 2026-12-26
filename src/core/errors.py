# -*- coding: utf-8 -*-
"""统一业务异常：message 一律为面向用户的中文。"""
from __future__ import annotations


class AppError(Exception):
    """可预期的业务错误（界面直接展示 str(exc)）。"""