# -*- coding: utf-8 -*-
"""打印服务：渲染 → 落档 PNG → GDI 出纸 → 写打印记录（单工作线程串行）。"""
from __future__ import annotations

import queue
import re
import threading
import time

from PyQt6.QtCore import QObject, pyqtSignal

from src.app_paths import PATHS
from src.store.database import Database
from src.store.models import PrintRecord, Template
from src.store.repo_printers import PrinterRepo
from src.store.repo_prints import PrintRepo
from src.store.repo_settings import SettingsRepo
from src.store.repo_templates import TemplateRepo
from src.templates.model import SAMPLE_DATA


def _safe_name(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", text or "未知")[:24] or "未知"


class PrintService(QObject):
    """打印队列：submit() 入队，工作线程串行执行（防重复出纸 / 驱动并发冲突）。"""

    job_finished = pyqtSignal(object)  # dict: ok, error, record_id, printer, template_name, nickname

    def __init__(self, db: Database, log_service, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._log = log_service
        self._templates = TemplateRepo(db)
        self._printers = PrinterRepo(db)
        self._prints = PrintRepo(db)
        self._settings = SettingsRepo(db)
        self._account_id = 0
        self._seq = 0
        self._q: "queue.Queue[dict | None]" = queue.Queue()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def set_account(self, account_id: int) -> None:
        self._account_id = int(account_id or 0)

    # ---------- 打印机解析 ----------
    def resolve_printer(self, printer_name: str = "") -> str:
        if printer_name:
            return printer_name
        aid = self._account_id
        default = str(self._settings.get(aid, "default_printer", "") or "").strip()
        if default:
            return default
        prof = self._printers.get_default(aid)
        if prof is not None:
            return prof.name
        try:
            from src.printer.discovery import best_printer

            best = best_printer()
            return best["name"] if best else ""
        except Exception:
            return ""

    # ---------- 序号 ----------
    def next_seq(self, template_id: int) -> int:
        with self._lock:
            key = f"seq_{int(template_id)}"
            try:
                cur = int(self._settings.get(self._account_id, key, 0) or 0)
            except Exception:
                cur = 0
            cur += 1
            self._settings.set(self._account_id, key, cur)
            self._seq = cur
            return cur

    # ---------- 入队 ----------
    def submit(
        self,
        template: Template | dict,
        data: dict,
        printer_name: str = "",
        copies: int = 1,
        source: str = "弹幕",
        manual: bool = False,
    ) -> None:
        self._ensure_thread()
        tpl = template.to_dict() if isinstance(template, Template) else dict(template)
        job = {
            "template": tpl,
            "data": dict(data),
            "printer": printer_name,
            "copies": max(1, int(copies or 1)),
            "source": source,
            "manual": manual,
        }
        self._q.put(job)

    def submit_template_id(self, template_id: int, data: dict, printer_name: str = "",
                           source: str = "弹幕", manual: bool = False) -> bool:
        tpl = self._templates.get(int(template_id))
        if tpl is None:
            self._log.log("print", f"打印失败：模板 #{template_id} 不存在", "error")
            self.job_finished.emit({"ok": False, "error": "模板不存在", "nickname": data.get("昵称", "")})
            return False
        self.submit(tpl, data, printer_name=printer_name, source=source, manual=manual)
        return True

    def print_test_page(self, printer_name: str = "") -> None:
        """打印测试页（会出纸一张）：用第一套模板 + 样例数据。"""
        items = self._templates.list_all(self._account_id)
        if not items:
            self._log.log("print", "打印测试页失败：模板库为空", "error")
            return
        data = dict(SAMPLE_DATA)
        data.update({"昵称": "测试页", "内容": "打印测试 · 20×15", "编号": "88", "序号": "88"})
        self.submit(items[0], data, printer_name=printer_name, source="测试页", manual=True)

    # ---------- 工作线程 ----------
    def _ensure_thread(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._worker, name="print-worker", daemon=True)
            self._thread.start()

    def _worker(self) -> None:
        while True:
            job = self._q.get()
            if job is None:
                break
            try:
                result = self._process(job)
            except Exception as exc:  # noqa: BLE001
                result = {"ok": False, "error": f"打印异常：{exc}", "nickname": job["data"].get("昵称", "")}
                try:
                    self._log.log("print", f"打印异常：{exc}", "error")
                except Exception:
                    pass
            try:
                self.job_finished.emit(result)
            except Exception:
                pass

    def _process(self, job: dict) -> dict:
        from src.printer import win_api
        from src.printer.renderer import render_label

        tpl = job["template"]
        data = dict(job["data"])
        tid = int(tpl.get("id") or 0)
        nickname = str(data.get("昵称") or data.get("昵称", ""))
        content = str(data.get("内容", ""))

        # 序号：{序号} 全局自增；{编号} 若未给出则用序号
        seq = self.next_seq(tid)
        data.setdefault("序号", str(seq))
        if not data.get("编号"):
            data["编号"] = str(seq)
        data.setdefault("时间", time.strftime("%H:%M:%S"))
        data.setdefault("日期", time.strftime("%Y-%m-%d"))
        data.setdefault("月日", time.strftime("%m-%d"))

        printer = self.resolve_printer(job.get("printer", ""))
        record = PrintRecord(
            account_id=self._account_id, ts=time.time(), nickname=nickname, content=content,
            extracted=str(data.get("编号", "")), template_id=tid, template_name=str(tpl.get("name", "")),
            printer=printer, status="ok", error="", rule_mode=job.get("source", ""),
        )
        if not printer:
            record.status, record.error = "failed", "未找到可用打印机，请到设备库选择"
        else:
            # 脱机预检：脱机时不出纸、不把作业塞进队列（避免误以为已打印）
            offline_msg = ""
            try:
                from src.printer.discovery import list_printers

                for p in list_printers():
                    if p["name"] == printer and p.get("offline"):
                        offline_msg = "打印机脱机（未连接/未开机），请检查电源与 USB 后重试"
                        break
            except Exception:
                offline_msg = ""
            if offline_msg:
                record.status, record.error = "failed", offline_msg
            else:
                try:
                    img = render_label(tpl, data, scale=1.0)
                    # 标签留档
                    day = time.strftime("%Y%m%d")
                    folder = PATHS.labels_dir / day
                    folder.mkdir(parents=True, exist_ok=True)
                    # 精确到毫秒 + 序号 + 冲突兜底，避免同一秒同昵称互相覆盖留档
                    base = f"{time.strftime('%H%M%S')}_{int(time.time() * 1000) % 1000:03d}_{seq:04d}_{_safe_name(nickname)}"
                    label_path = folder / f"{base}.png"
                    n = 2
                    while label_path.exists():
                        label_path = folder / f"{base}_{n}.png"
                        n += 1
                    img.save(label_path)
                    record.label_path = str(label_path)
                except Exception as exc:  # noqa: BLE001
                    record.status, record.error = "failed", f"渲染失败：{exc}"
                if record.status == "ok":
                    ok = True
                    last_err = ""
                    for _ in range(job.get("copies", 1)):
                        ok, last_err = win_api.print_image(printer, img, doc_name="弹幕打印助手")
                        if not ok:
                            break
                    if not ok:
                        record.status, record.error = "failed", last_err

        try:
            record.id = self._prints.add(record)
        except Exception:
            pass

        if record.status == "ok":
            self._log.log("print", f"已打印：{nickname}「{content}」→ {record.template_name}（{printer}）", "success")
        else:
            self._log.log("print", f"打印失败：{nickname}「{content}」→ {record.error}", "error")

        return {
            "ok": record.status == "ok",
            "error": record.error,
            "record_id": record.id,
            "printer": printer,
            "template_name": record.template_name,
            "nickname": nickname,
            "content": content,
            "label_path": record.label_path,
            "manual": job.get("manual", False),
        }

    def shutdown(self, timeout: float = 3.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._q.put(None)
            self._thread.join(timeout=timeout)