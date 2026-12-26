# -*- coding: utf-8 -*-
"""重建版自测（无界面离屏）：核心链路 + 界面渲染 + 证据截图。

运行：set QT_QPA_PLATFORM=offscreen && python tests/smoke_test.py
注意：本脚本用假打印通道（monkeypatch win_api.print_image）验证链路，绝不真实出纸。
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1]
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_default_evid = SRC_ROOT.parents[3] / "08、证据" / "重建验证" if len(SRC_ROOT.parents) > 3 else SRC_ROOT / "_证据" / "重建验证"
EVID = Path(os.environ.get("DANMU_EVID_DIR") or _default_evid)
EVID.mkdir(parents=True, exist_ok=True)

from PIL import Image  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from src.ui.theme import apply_theme  # noqa: E402

apply_theme(app)

from src import app_paths  # noqa: E402
from src.app_context import AppContext  # noqa: E402
from src.printer import discovery, win_api  # noqa: E402
from src.printer.renderer import render_label, render_preview  # noqa: E402
from src.store.models import Template  # noqa: E402
from src.templates.defaults import builtin_templates  # noqa: E402
from src.templates.model import SAMPLE_DATA  # noqa: E402
from src.ui.dialogs.about import AboutDialog  # noqa: E402
from src.ui.dialogs.settings_dialog import SettingsDialog  # noqa: E402
from src.ui.dialogs.template_editor import TemplateEditorDialog  # noqa: E402
from src.ui.main_window import MainWindow  # noqa: E402

checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))


# ---- 假打印通道：记录调用但不出纸 ----
printed_calls: list[tuple[str, tuple]] = []


def _fake_print(printer_name: str, img, doc_name: str = ""):
    printed_calls.append((printer_name, img.size))
    return True, "mock-print-ok"


win_api.print_image = _fake_print  # type: ignore[assignment]
# 假在线打印机列表（避免真机脱机导致链路自测失败；第 13 项会恢复真实列表）
_real_list_printers = discovery.list_printers
discovery.list_printers = lambda: [{  # type: ignore[assignment]
    "name": "PUQU", "driver": "PUQU Printer Driver", "port": "USB", "is_default": True,
    "is_puqu": True, "status": 0, "status_text": "就绪", "offline": False, "score": 120,
}]

ctx = AppContext()
win = MainWindow(ctx)
win.show()
app.processEvents()
aid = win.account_id


def pump(sec: float = 0.15) -> None:
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_prints(expected: int, timeout: float = 6.0) -> int:
    end = time.time() + timeout
    while time.time() < end:
        pump(0.05)
        if ctx.print_repo.count_total(aid) >= expected:
            break
    return ctx.print_repo.count_total(aid)


# 1) 启动状态
tpls = ctx.template_repo.list_all(aid)
check("内置模板 4 套已就绪", len(tpls) == 4, ", ".join(t.name for t in tpls))
check("默认账户已创建并登录", win.account_id > 0 and ctx.current_account is not None,
      getattr(ctx.current_account, "display_name", ""))
check("初始规则=纯数字", ctx.danmu_service.rule_engine.mode == "number")

# 2) 连接演示模式（点界面按钮）
win.btn_connect.click()
pump(0.4)
check("演示模式连接成功", ctx.danmu_manager.running and win.btn_connect.text() == "停止弹幕",
      win.btn_connect.text() + " / " + ctx.danmu_manager._source_name)

# 3) 纯数字模式：点发送测试弹幕（界面入口）
before = ctx.print_repo.count_total(aid)
win.home.ed_test_nick.setText("摄影师小陈")
win.home.ed_test_content.setText("扣1")
win.home.btn_test_danmu.click()  # 纯数字模式不收「扣1」
pump(0.4)
check("纯数字模式拒绝「扣1」", ctx.print_repo.count_total(aid) == before)

win.home.ed_test_nick.setText("观众甲")
win.home.ed_test_content.setText("1")
win.home.btn_test_danmu.click()
n = wait_prints(before + 1)
check("纯数字模式命中「1」并打印", n == before + 1, f"prints={n}")
app.processEvents()

# 同用户防重
win.home.ed_test_nick.setText("观众甲")
win.home.ed_test_content.setText("2")
win.home.btn_test_danmu.click()
pump(0.5)
check("同用户防重生效（60 秒内第二次不打印）", ctx.print_repo.count_total(aid) == n)

# 4) 数字+文字模式（改界面控件 + 保存规则按钮）
win.home.cb_rule_mode.setCurrentIndex(win.home.cb_rule_mode.findData("number_text"))
win.home.on_save_rule()
pump(0.2)
check("规则保存为数字+文字", ctx.danmu_service.rule_engine.mode == "number_text")
win.home.ed_test_nick.setText("观众乙")
win.home.ed_test_content.setText("扣2")
win.home.btn_test_danmu.click()
n2 = wait_prints(n + 1)
check("数字+文字命中「扣2」并打印", n2 == n + 1, f"prints={n2}")

# 5) 关键词模式
win.home.cb_rule_mode.setCurrentIndex(win.home.cb_rule_mode.findData("keyword"))
win.home.ed_keywords.setText("想要,要")
win.home.on_save_rule()
win.home.ed_test_nick.setText("观众丙")
win.home.ed_test_content.setText("想要这个")
win.home.btn_test_danmu.click()
n3 = wait_prints(n2 + 1)
check("关键词模式命中「想要这个」并打印", n3 == n2 + 1, f"prints={n3}")
win.home.ed_test_nick.setText("观众丁")
win.home.ed_test_content.setText("随便看看")
win.home.btn_test_danmu.click()
pump(0.4)
check("关键词未命中不打印", ctx.print_repo.count_total(aid) == n3)

# 6) 黑名单：跳过 / 打印并盖章
win.home.ed_bl_nick.setText("黑粉一号")
win.home.cb_bl_mode.setCurrentIndex(win.home.cb_bl_mode.findData("skip"))
win.home.on_bl_add()
win.home.ed_test_nick.setText("黑粉一号")
win.home.ed_test_content.setText("想要")
win.home.btn_test_danmu.click()
pump(0.4)
check("黑名单-跳过生效", ctx.print_repo.count_total(aid) == n3)

win.home.ed_bl_nick.setText("黑粉二号")
win.home.cb_bl_mode.setCurrentIndex(win.home.cb_bl_mode.findData("mark"))
win.home.on_bl_add()
win.home.ed_test_nick.setText("黑粉二号")
win.home.ed_test_content.setText("想要")
win.home.btn_test_danmu.click()
n4 = wait_prints(n3 + 1)
check("黑名单-打印并盖章生效", n4 == n3 + 1, f"prints={n4}")
rec_mark = ctx.print_repo.list_recent(aid, 1)[0]
check("最近一条打印记录模板/昵称正确", rec_mark.nickname == "黑粉二号" and bool(rec_mark.template_name),
      f"{rec_mark.nickname} / {rec_mark.template_name}")

# 7) 孤品模式：前 2 名
win.home.cb_rule_mode.setCurrentIndex(win.home.cb_rule_mode.findData("number"))
win.home.sw_unique.setChecked(True)
win.home.sp_unique_limit.setValue(2)
win.home.on_reset_unique()
win.home.on_save_rule()
for i, nm in enumerate(["孤品A", "孤品B", "孤品C"]):
    win.home.ed_test_nick.setText(nm)
    win.home.ed_test_content.setText(str(i + 1))
    win.home.btn_test_danmu.click()
    pump(0.45)
n5 = wait_prints(n4 + 2)
pump(0.5)
check("孤品模式只打前 2 名", ctx.print_repo.count_total(aid) == n4 + 2 == n5,
      f"prints={ctx.print_repo.count_total(aid)} used={ctx.danmu_service.rule_engine.unique_used()}")
check("孤品名额已用 2/2", ctx.danmu_service.rule_engine.unique_used() == 2)

# 8) 还原默认规则（纯数字 / 无孤品 / 60s）
win.home.sw_unique.setChecked(False)
win.home.sp_dedupe.setValue(60)
win.home.cb_rule_mode.setCurrentIndex(win.home.cb_rule_mode.findData("number"))
win.home.on_save_rule()
pump(0.2)

# 9) 打印服务结果：留档 PNG + 假通道调用
recs = ctx.print_repo.list_recent(aid, 50)
ok_recs = [r for r in recs if r.status == "ok"]
check("打印记录全部成功（假通道）", len(ok_recs) == n5 and all(r.label_path for r in ok_recs),
      f"records={len(recs)} ok={len(ok_recs)} fake_calls={len(printed_calls)}")
label_files = [r.label_path for r in ok_recs if r.label_path and os.path.exists(r.label_path)]
check("标签留档 PNG 已落盘", len(label_files) == n5, f"{len(label_files)} 个")
if label_files:
    im = Image.open(label_files[0])
    check("留档 PNG 尺寸=160×120 (20×15mm@203dpi)", im.size == (160, 120), str(im.size))
    im.save(EVID / "打印留档样例.png")

# 10) 渲染预览（4 套内置模板）
prev_dir = EVID / "模板预览"
prev_dir.mkdir(exist_ok=True)
for tpl in tpls:
    img = render_preview(tpl.to_dict(), SAMPLE_DATA, scale=3.0)
    img.save(prev_dir / f"{tpl.name}.png")
check("4 套内置模板预览已渲染", len(list(prev_dir.glob("*.png"))) >= 4)

# 11) 模板编辑器构造 + 预览 + 保存模型
dlg = TemplateEditorDialog(tpls[0].clone(), win)
pump(0.2)
check("模板编辑器可打开并选中元素", dlg.lst.count() == len(tpls[0].elements), f"elements={dlg.lst.count()}")
dlg.grab().save(str(EVID / "截图_模板编辑器.png"))
dlg.reject()

# 12) 模板 CRUD
clone = tpls[1].clone()
clone.name = "自测模板-待删"
tid = ctx.template_repo.add(clone, aid)
got = ctx.template_repo.get(tid)
check("模板新增成功", got is not None and got.name == "自测模板-待删")
got.name = "自测模板-已改"
ctx.template_repo.update(got)
check("模板修改成功", ctx.template_repo.get(tid).name == "自测模板-已改")
ctx.template_repo.delete(tid)
check("模板删除成功", ctx.template_repo.get(tid) is None and len(ctx.template_repo.list_all(aid)) == 4)

# 13) 设备发现（只读；恢复真实枚举）
discovery.list_printers = _real_list_printers
plist = discovery.list_printers()
puqu = [p for p in plist if p["is_puqu"]]
best = discovery.best_printer()
check("发现本机普趣打印机", bool(puqu), "; ".join(p["name"] for p in plist[:4]))
check("自动挑选首选普趣", bool(best and best["is_puqu"]), best["name"] if best else "")
if best:
    w, h, dpi = win_api.printable_size(best["name"])
    check("普趣可打印区域 159×119 @203dpi", (w, h, dpi) == (159, 119, 203), f"{w}×{h} @{dpi}dpi")
    ctx.log_service.log("printer", f"自测：只读读取 {best['name']} 可打印区域 {w}×{h}px@{dpi}dpi（未出纸）", "info")

# 14) 设置 / 关于对话框可构造
s_dlg = SettingsDialog(win)
pump(0.2)
s_dlg.grab().save(str(EVID / "截图_设置对话框.png"))
s_dlg.reject()
a_dlg = AboutDialog(win)
pump(0.2)
a_dlg.grab().save(str(EVID / "截图_关于对话框.png"))
a_dlg.reject()
check("设置/关于对话框可正常构造", True)

# 15) 界面抓图（证据）
win.resize(1260, 840)
win.switch_page(0)
pump(0.3)
win.grab().save(str(EVID / "截图_首页.png"))
win.switch_page(1)
pump(0.3)
win.grab().save(str(EVID / "截图_模板库.png"))
win.switch_page(2)
pump(0.3)
win.grab().save(str(EVID / "截图_设备库.png"))
win.switch_page(3)
pump(0.3)
win.grab().save(str(EVID / "截图_日志与记录.png"))
win.switch_page(0)
check("界面证据截图 6 张已保存", len(list(EVID.glob("截图_*.png"))) >= 6)

# 16) 退出清理
ctx.danmu_manager.stop()
pump(0.2)
ctx.print_service.shutdown(2.0)
ctx.db.close()

fails = [c for c in checks if not c[1]]
summary = f"共 {len(checks)} 项，通过 {len(checks) - len(fails)} 项，失败 {len(fails)} 项"
print("=" * 60)
print(summary)
if fails:
    for c in fails:
        print("FAILED:", c[0], c[2])
(EVID / "自测结果.txt").write_text("\n".join(f"{'PASS' if ok else 'FAIL'}\t{name}\t{detail}" for name, ok, detail in checks) + "\n" + summary + "\n", encoding="utf-8")
sys.exit(1 if fails else 0)
