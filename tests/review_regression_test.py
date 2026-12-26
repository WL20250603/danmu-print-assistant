# -*- coding: utf-8 -*-
r"""行业标准评审回归测试（无界面离屏，不出纸、不弹真窗口）。

覆盖 2026-12-26 评审发现并修复的项：
- UI 对比度（WCAG 2.1 AA）、首页编号连续性、快捷键；
- 关于对话框布局/内容真实性/检查更新反馈、设置「更新」页不再指向不存在的入口；
- 备份/恢复（SQLite 在线备份 API，包含 WAL 数据、完整性校验、恢复前自动备份）；
- 打印留档文件名唯一性（同秒同昵称不覆盖）；
- 深浅主题、窄窗口(1000×660)截图证据。

运行：set QT_QPA_PLATFORM=offscreen && set QT_QPA_FONTDIR=C:\Windows\Fonts && python tests/review_regression_test.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1]
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtGui import QShortcut  # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QWidget  # noqa: E402

app = QApplication([])

from src.ui import theme as theme_mod  # noqa: E402
from src.ui.theme import Tokens, apply_theme, refresh_theme  # noqa: E402

apply_theme(app)

from src import app_paths  # noqa: E402
from src.app_context import AppContext  # noqa: E402
from src.app_settings import write_setting  # noqa: E402
from src.core.log_service import LogService  # noqa: E402
from src.core.print_service import PrintService  # noqa: E402
from src.printer import discovery, win_api  # noqa: E402
from src.store.database import Database  # noqa: E402
from src.ui.dialogs import settings_dialog as settings_mod  # noqa: E402
from src.ui.dialogs.about import AboutDialog  # noqa: E402
from src.ui.dialogs.settings_dialog import SettingsDialog  # noqa: E402
from src.ui.dialogs.template_editor import TemplateEditorDialog  # noqa: E402
from src.ui.main_window import MainWindow  # noqa: E402

_default_evid = SRC_ROOT.parents[3] / "08、证据" / "行业评审" if len(SRC_ROOT.parents) > 3 else SRC_ROOT / "_证据" / "行业评审"
EVID = Path(os.environ.get("DANMU_EVID_DIR") or _default_evid)
EVID.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="danmu_review_"))
checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))


def pump(sec: float = 0.25) -> None:
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def contrast(a: str, b: str) -> float:
    def lum(h: str) -> float:
        h = h.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]

        def f(c: float) -> float:
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])

    l1, l2 = sorted([lum(a), lum(b)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


# =====================================================================
# 1) WCAG 2.1 AA 对比度（正文 ≥4.5:1）
# =====================================================================
L, D = theme_mod._LIGHT, theme_mod._DARK
pairs = [
    ("白字/品牌实心按钮", "#FFFFFF", Tokens.BRAND),
    ("浅色主文字/卡片", L["TEXT"], L["SURFACE"]),
    ("浅色次文字/卡片", L["TEXT_2"], L["SURFACE"]),
    ("浅色辅助文字/页面底", L["MUTED"], L["BG"]),
    ("浅色辅助文字/卡片", L["MUTED"], L["SURFACE"]),
    ("浅色强调文字/卡片", L["BRAND_TEXT"], L["SURFACE"]),
    ("浅色强调文字/强调底", L["BRAND_TEXT"], L["NAV_ACTIVE"]),
    ("浅色成功/卡片", L["SUCCESS"], L["SURFACE"]),
    ("浅色危险/卡片", L["DANGER"], L["SURFACE"]),
    ("深色主文字/卡片", D["TEXT"], D["SURFACE"]),
    ("深色次文字/卡片", D["TEXT_2"], D["SURFACE"]),
    ("深色辅助文字/卡片", D["MUTED"], D["SURFACE"]),
    ("深色辅助文字/页面底", D["MUTED"], D["BG"]),
    ("深色强调文字/卡片", D["BRAND_TEXT"], D["SURFACE"]),
    ("深色强调文字/强调底", D["BRAND_TEXT"], D["NAV_ACTIVE"]),
    ("深色成功/卡片", D["SUCCESS"], D["SURFACE"]),
    ("深色危险/卡片", D["DANGER"], D["SURFACE"]),
]
bad = [(n, round(contrast(a, b), 2)) for n, a, b in pairs if contrast(a, b) < 4.5]
worst = min((contrast(a, b), n) for n, a, b in pairs)
check("WCAG AA 文本对比度（17 组，全部 ≥4.5:1）", not bad, f"最低 {worst[0]:.2f}:1（{worst[1]}）; 不达标={bad}")

# 清理旧测试运行数据，保证截图与状态干净
if app_paths.PATHS.data_dir.exists():
    shutil.rmtree(app_paths.PATHS.data_dir, ignore_errors=True)
apply_theme(app)

ctx = AppContext()
win = MainWindow(ctx)
win.resize(1280, 800)
win.show()
pump(0.4)
aid = win.account_id

# =====================================================================
# 2) 首页信息架构：①~⑤ 编号连续；快捷键可发现
# =====================================================================
home_texts = [w.text() for w in win.home.findChildren(QLabel)]
seq_ok = all(any(t.startswith(prefix) for t in home_texts) for prefix in ("① 弹幕来源", "② 触发规则", "③ 黑名单", "④ 实时弹幕流", "⑤ 近期打印回执"))
check("首页分区编号 ①→⑤ 连续（黑名单为 ③）", seq_ok)
sc_keys = {sc.key().toString() for sc in win.findChildren(QShortcut)}
check("快捷键：Ctrl+1..4 切页 + F5 刷新", {"Ctrl+1", "Ctrl+2", "Ctrl+3", "Ctrl+4", "F5"}.issubset(sc_keys), ",".join(sorted(sc_keys)))

# =====================================================================
# 3) 关于对话框：布局不重叠、内容真实、检查更新有真实回执
# =====================================================================
win.switch_page(0)
pump(0.3)
win.grab().save(str(EVID / "浅色_首页_1280x800.png"))

about = AboutDialog(win)
about.show()
pump(0.3)
about_text = "\n".join(w.text() for w in about.findChildren(QLabel))
old_claims = [s for s in ("订单备注", "礼物图表", "失败订单一键重打", "自动更新开启") if s in about_text]
check("关于对话框已清除未实现的旧版功能宣称", not old_claims, f"残留={old_claims}")
check("关于对话框更新内容如实标注 V0.0.25 重建版", "V0.0.25 · 重建版" in about_text and "V0.0.24 及更早" in about_text)
about.check_update_requested.connect(lambda: about.show_update_result(ctx.update_service.check_now(manual=True)))
about._on_check_update_clicked()
pump(0.1)
check("关于→检查更新：回填真实离线提示（不假装已更新）", "离线重建版" in about._bottom_hint.text(), about._bottom_hint.text())
about.grab().save(str(EVID / "浅色_关于对话框.png"))
# 布局重叠自动检查：同一父容器内相邻“功能清单/更新内容/技术栈/赞赏支持”标题的 y 坐标应递增且不重叠
sec_labels = [w for w in about.findChildren(QLabel) if w.text() in ("功能清单", "更新内容", "技术栈说明", "赞赏支持")]
ys = sorted((w.mapTo(about, w.rect().topLeft()).y(), w.text()) for w in sec_labels)
about_ok = len(ys) == 4 and len({y for y, _ in ys}) == 4 and all(ys[i + 1][0] - ys[i][0] >= 20 for i in range(3))
check("关于对话框各区块无重叠（y 单调递增）", about_ok, str(ys))
about.reject()

# =====================================================================
# 4) 设置 · 更新页：真实检查、无幽灵入口
# =====================================================================
settings = SettingsDialog(win)
settings.show()
settings._nav.setCurrentRow(1)
pump(0.3)
labels_txt = "\n".join(w.text() for w in settings.findChildren(QLabel))
check("设置-更新页已移除不存在的「版本管理」入口说明", "版本管理" not in labels_txt)
btn_check = next((b for b in settings.findChildren(QPushButton) if b.text() == "立即检查"), None)
if btn_check is not None:
    btn_check.click()
    pump(0.1)
check("设置-更新页「立即检查」给出真实离线回执", "离线重建版" in settings._update_result_label.text(), settings._update_result_label.text())
settings.grab().save(str(EVID / "浅色_设置-更新页.png"))
settings.reject()

# =====================================================================
# 5) 备份/恢复：SQLite 在线备份 API（含 WAL、完整性校验、保护待恢复备份）
# =====================================================================
db_file = TMP / "test.db"
db1 = Database(db_file)
db1.execute("INSERT INTO settings(account_id,key,value) VALUES(0,'probe','v1')")
bak = TMP / "bak.db"
db1.backup_to(bak)
db1.execute("UPDATE settings SET value='v2' WHERE key='probe'")  # 写入 WAL，未 checkpoint
db1.restore_from(bak)
row = db1.query_one("SELECT value FROM settings WHERE key='probe'")
check("SQLite 在线备份/恢复往返（含 WAL 中数据）", row is not None and row["value"] == "v1", str(row["value"] if row else None))

# 通过 SettingsDialog 走一遍“备份→改动→恢复最近备份”
class _DummyWin(QWidget):
    def __init__(self, db):
        super().__init__()
        self.ctx = type("Ctx", (), {"db": db})()


backup_root = app_paths.PATHS.data_dir / "备份"
if backup_root.exists():
    shutil.rmtree(backup_root, ignore_errors=True)
dummy = _DummyWin(db1)
sd = SettingsDialog(dummy)
ok_bak = sd._backup_now(silent=True)
db1.execute("UPDATE settings SET value='v3' WHERE key='probe'")
orig_ask, orig_info = settings_mod._ask, settings_mod._info
settings_mod._ask = lambda *a, **k: True
settings_mod._info = lambda *a, **k: None
try:
    sd._restore_latest()
finally:
    settings_mod._ask, settings_mod._info = orig_ask, orig_info
row2 = db1.query_one("SELECT value FROM settings WHERE key='probe'")
backup_dirs = [p for p in backup_root.iterdir() if p.is_dir()] if backup_root.exists() else []
check("设置页备份→改动→恢复最近备份（并保留恢复前安全备份）",
      bool(ok_bak) and row2 is not None and row2["value"] == "v1" and len(backup_dirs) >= 2,
      f"value={row2['value'] if row2 else None}, 备份份数={len(backup_dirs)}")
sd.deleteLater()
dummy.deleteLater()
db1.close()

# =====================================================================
# 6) 打印留档文件名唯一性（同秒同昵称连续打印不覆盖）
# =====================================================================
pdb = Database(TMP / "print.db")
pdb.execute("INSERT INTO accounts(username, display_name) VALUES('u','测试')")
pdb.execute("INSERT INTO settings(account_id,key,value) VALUES(1,'default_printer','\"PUQU\"')")
plog = LogService(pdb)
psvc = PrintService(pdb, plog)
psvc.set_account(1)

fake_calls = []
win_api.print_image = lambda name, img, doc_name="": (fake_calls.append((name, img.size)) or (True, "mock-ok"))  # type: ignore[assignment]
orig_list = discovery.list_printers
discovery.list_printers = lambda: []  # type: ignore[assignment]
done = []
psvc.job_finished.connect(lambda r: done.append(r))
tpl_dict = ctx.template_repo.list_all(aid)[0].to_dict()
created_labels = []
try:
    psvc.submit(tpl_dict, {"昵称": "同秒同名", "内容": "1", "编号": "1"}, printer_name="PUQU", source="测试")
    psvc.submit(tpl_dict, {"昵称": "同秒同名", "内容": "2", "编号": "2"}, printer_name="PUQU", source="测试")
    end = time.time() + 6
    while time.time() < end and len(done) < 2:
        pump(0.05)
    rows = pdb.query("SELECT label_path, status FROM prints ORDER BY id")
    paths = [r["label_path"] for r in rows if r["status"] == "ok"]
    created_labels = [p for p in paths if p and os.path.exists(p)]
    check("同秒同昵称连续打印：留档 PNG 不互相覆盖",
          len(rows) == 2 and len(set(paths)) == 2 and all(os.path.exists(p) for p in paths),
          f"records={len(rows)}, unique_paths={len(set(paths))}")
finally:
    discovery.list_printers = orig_list  # type: ignore[assignment]
    psvc.shutdown(2.0)
    pdb.close()
    for p in created_labels:
        try:
            os.unlink(p)
        except OSError:
            pass

# =====================================================================
# 7) 截图证据：设备库、日志、模板编辑器、窄窗、深色主题
# =====================================================================
win.switch_page(2)
pump(0.3)
win.grab().save(str(EVID / "浅色_设备库_1280x800.png"))
win.switch_page(3)
pump(0.3)
win.grab().save(str(EVID / "浅色_日志_1280x800.png"))
edlg = TemplateEditorDialog(ctx.template_repo.list_all(aid)[0].clone(), win)
edlg.show()
pump(0.3)
edlg.grab().save(str(EVID / "浅色_模板编辑器.png"))
edlg.reject()

# 最小窗口 1100×680 检查：不得出现横向滚动/裁切（评审修复项）
win.resize(1100, 680)
from PyQt6.QtWidgets import QScrollArea  # noqa: E402

win.switch_page(0)
pump(0.3)
home_scroll = win.home.findChild(QScrollArea)
hmax_home = home_scroll.horizontalScrollBar().maximum() if home_scroll else -1
win.grab().save(str(EVID / "最小窗_首页_1100x680.png"))
win.switch_page(1)
pump(0.3)
tpl_scroll = win.templates.findChild(QScrollArea)
hmax_tpl = tpl_scroll.horizontalScrollBar().maximum() if tpl_scroll else -1
win.switch_page(2)
pump(0.3)
win.grab().save(str(EVID / "最小窗_设备库_1100x680.png"))
check("最小窗口 1100×680 无横向溢出（首页/模板库）", hmax_home == 0 and hmax_tpl == 0, f"hmax_home={hmax_home}, hmax_tpl={hmax_tpl}")

# 深色主题（截图后恢复浅色）
win.resize(1280, 800)
write_setting("theme", "dark")
refresh_theme(app)
win.switch_page(0)
pump(0.4)
win.grab().save(str(EVID / "深色_首页_1280x800.png"))
dark_about = AboutDialog(win)
dark_about.show()
pump(0.3)
dark_about.grab().save(str(EVID / "深色_关于对话框.png"))
dark_about.reject()
dark_settings = SettingsDialog(win)
dark_settings.show()
dark_settings._nav.setCurrentRow(1)
pump(0.3)
dark_settings.grab().save(str(EVID / "深色_设置-更新页.png"))
dark_settings.reject()
write_setting("theme", "light")
refresh_theme(app)
pump(0.2)

# =====================================================================
# 收尾 & 汇总
# =====================================================================
ctx.danmu_manager.stop()
pump(0.2)
ctx.print_service.shutdown(2.0)
ctx.db.close()
shutil.rmtree(TMP, ignore_errors=True)

fails = [c for c in checks if not c[1]]
summary = f"共 {len(checks)} 项，通过 {len(checks) - len(fails)} 项，失败 {len(fails)} 项"
print("=" * 60)
print(summary)
if fails:
    for c in fails:
        print("FAILED:", c[0], c[2])
(EVID / "评审回归测试结果.txt").write_text(
    "\n".join(f"{'PASS' if ok else 'FAIL'}\t{name}\t{detail}" for name, ok, detail in checks) + "\n" + summary + "\n",
    encoding="utf-8",
)
sys.exit(1 if fails else 0)
