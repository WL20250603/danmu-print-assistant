# -*- coding: utf-8 -*-
"""触发规则引擎：三种匹配模式 + 防重 + 黑名单 + 孤品模式。"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

from src.store.database import Database
from src.store.repo_blacklist import BlacklistRepo
from src.store.repo_settings import SettingsRepo
from src.store.repo_templates import TemplateRepo

MODE_NUMBER = "number"          # 纯数字：整条弹幕就是数字（可带 # 号）
MODE_NUMBER_TEXT = "number_text"  # 数字+文字：弹幕里含数字（如「扣1」「1号」）
MODE_KEYWORD = "keyword"        # 关键词：命中任一关键词（如「要」「想要」）

MODE_LABELS = {
    MODE_NUMBER: "纯数字",
    MODE_NUMBER_TEXT: "数字+文字",
    MODE_KEYWORD: "关键词",
}


@dataclass
class RuleDecision:
    matched: bool = False
    reason: str = ""
    template_id: int = 0
    extracted: str = ""
    black: bool = False
    rule_mode: str = MODE_NUMBER


class RuleEngine:
    """规则判定（线程安全：每次判定重新读取设置，短连接用同一 Database 锁）。"""

    def __init__(self, db: Database, settings_repo: SettingsRepo) -> None:
        self._db = db
        self._repo = settings_repo
        self._black = BlacklistRepo(db)
        self._templates = TemplateRepo(db)
        self._account_id = 0
        self._last_hit: dict[str, float] = {}
        self.load_from_store(settings_repo)

    # ---------- 配置 ----------
    def set_account(self, account_id: int) -> None:
        self._account_id = int(account_id or 0)
        self._last_hit.clear()
        self.load_from_store(self._repo)

    def load_from_store(self, repo: SettingsRepo | None = None) -> None:
        repo = repo or self._repo
        aid = self._account_id
        self.mode = str(repo.get(aid, "rule_mode", MODE_NUMBER) or MODE_NUMBER)
        if self.mode not in MODE_LABELS:
            self.mode = MODE_NUMBER
        kws = repo.get(aid, "rule_keywords", [])
        if isinstance(kws, str):
            kws = re.split(r"[,，\n;；]+", kws)
        self.keywords = [str(k).strip() for k in (kws or []) if str(k).strip()]
        try:
            self.dedupe_secs = max(0, int(repo.get(aid, "rule_dedupe_secs", 60)))
        except Exception:
            self.dedupe_secs = 60
        self.unique_enabled = bool(repo.get(aid, "rule_unique_enabled", False))
        try:
            self.unique_limit = max(0, int(repo.get(aid, "rule_unique_limit", 0)))
        except Exception:
            self.unique_limit = 0
        try:
            self.template_id = int(repo.get(aid, "rule_template_id", 0) or 0)
        except Exception:
            self.template_id = 0

    def reset_unique_counter(self) -> None:
        self._repo.set(self._account_id, "unique_used", 0)

    def unique_used(self) -> int:
        try:
            return int(self._repo.get(self._account_id, "unique_used", 0) or 0)
        except Exception:
            return 0

    # ---------- 判定 ----------
    def _match_content(self, content: str) -> tuple[bool, str]:
        text = (content or "").strip()
        if not text:
            return False, ""
        if self.mode == MODE_NUMBER:
            m = re.fullmatch(r"[#＃\s]*(\d{1,6})\s*", text)
            if m:
                return True, m.group(1)
            return False, ""
        if self.mode == MODE_NUMBER_TEXT:
            if len(text) > 40:
                return False, ""
            m = re.search(r"(\d{1,6})", text)
            if m:
                return True, m.group(1)
            return False, ""
        # keyword
        low = text.lower()
        for kw in self.keywords:
            if kw.lower() in low:
                return True, kw
        return False, ""

    def _default_template_id(self) -> int:
        if self.template_id:
            tpl = self._templates.get(self.template_id)
            if tpl is not None:
                return tpl.id
        items = self._templates.list_all(self._account_id)
        return items[0].id if items else 0

    def evaluate(self, nickname: str, content: str, user_key: str = "") -> RuleDecision:
        ok, extracted = self._match_content(content)
        if not ok:
            if self.mode == MODE_KEYWORD and not self.keywords:
                return RuleDecision(False, "未配置关键词，规则不命中", rule_mode=self.mode)
            return RuleDecision(False, f"{MODE_LABELS[self.mode]}未命中", rule_mode=self.mode)

        tid = self._default_template_id()
        if not tid:
            return RuleDecision(False, "没有可用模板，请先到模板库添加模板", rule_mode=self.mode)

        # 黑名单
        black = False
        entry = self._black.find(self._account_id, nickname or user_key)
        if entry is not None:
            if entry.get("mode") == "skip":
                return RuleDecision(False, f"黑名单用户【{nickname}】已跳过", extracted=extracted, rule_mode=self.mode)
            black = True

        now = time.time()
        key = (user_key or nickname or "").strip().lower()
        if self.dedupe_secs > 0 and key:
            last = self._last_hit.get(key, 0.0)
            if last and now - last < self.dedupe_secs:
                remain = int(self.dedupe_secs - (now - last)) + 1
                return RuleDecision(
                    False, f"同用户 {self.dedupe_secs} 秒内防重复（还需 {remain} 秒）",
                    extracted=extracted, rule_mode=self.mode,
                )

        # 孤品模式：前 N 名，用完自动停
        if self.unique_enabled and self.unique_limit > 0:
            if self.unique_used() >= self.unique_limit:
                return RuleDecision(
                    False, f"孤品模式名额已用完（前 {self.unique_limit} 名）",
                    extracted=extracted, rule_mode=self.mode,
                )

        # 命中：占用名额、记防重时间
        self._last_hit[key] = now
        if self.unique_enabled and self.unique_limit > 0:
            self._repo.set(self._account_id, "unique_used", self.unique_used() + 1)

        reason = f"{MODE_LABELS[self.mode]}命中：{extracted}" + ("（黑名单标注）" if black else "")
        return RuleDecision(True, reason, tid, extracted, black, self.mode)