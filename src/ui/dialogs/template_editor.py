# -*- coding: utf-8 -*-
"""模板编辑器（重建版）：元素列表 + 属性面板 + 实时预览。

元素：text（文本+占位符）、rect（边框/底框）、line（分割线）、stamp（黑名单章）。
"""
from __future__ import annotations

import copy

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from src.printer.renderer import render_preview
from src.store.models import Template
from src.templates.model import PLACEHOLDERS, SAMPLE_DATA, make_line, make_rect, make_stamp, make_text
from src.ui.theme import Tokens


class TemplateEditorDialog(QDialog):
    def __init__(self, template: Template, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("编辑模板" if template.id else "新建模板")
        self.resize(980, 640)
        self._tpl = template.clone() if template.id or template.is_builtin else template
        self._tpl.id = template.id
        self._tpl.is_builtin = template.is_builtin
        self._elements: list[dict] = copy.deepcopy(template.elements)
        self._sel = -1
        self._loading = False
        self._build_ui()
        self._reload_list()
        self._refresh_preview()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        QTimer.singleShot(0, self._refresh_preview)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "lb_preview"):
            self._refresh_preview()

    # ---------------- UI ----------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)

        # 顶部：模板基础信息
        top = QFrame()
        top.setObjectName("Card")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(14, 10, 14, 10)
        tl.setSpacing(10)
        tl.addWidget(QLabel("名称"))
        self.ed_name = QLineEdit(self._tpl.name)
        self.ed_name.setMinimumWidth(170)
        tl.addWidget(self.ed_name)
        tl.addWidget(QLabel("分类"))
        self.cb_cat = QComboBox()
        self.cb_cat.setEditable(True)
        self.cb_cat.addItems(["扣号", "互动", "样例", "自定义"])
        self.cb_cat.setCurrentText(self._tpl.category or "自定义")
        self.cb_cat.setFixedWidth(100)
        tl.addWidget(self.cb_cat)
        tl.addWidget(QLabel("宽"))
        self.sp_w = QDoubleSpinBox()
        self.sp_w.setRange(10, 100)
        self.sp_w.setDecimals(1)
        self.sp_w.setSingleStep(0.5)
        self.sp_w.setSuffix(" mm")
        self.sp_w.setValue(self._tpl.width_mm)
        tl.addWidget(self.sp_w)
        tl.addWidget(QLabel("高"))
        self.sp_h = QDoubleSpinBox()
        self.sp_h.setRange(10, 100)
        self.sp_h.setDecimals(1)
        self.sp_h.setSingleStep(0.5)
        self.sp_h.setSuffix(" mm")
        self.sp_h.setValue(self._tpl.height_mm)
        tl.addWidget(self.sp_h)
        tl.addWidget(QLabel("DPI"))
        self.sp_dpi = QSpinBox()
        self.sp_dpi.setRange(96, 600)
        self.sp_dpi.setValue(self._tpl.dpi or 203)
        tl.addWidget(self.sp_dpi)
        tl.addStretch(1)
        root.addWidget(top)

        body = QHBoxLayout()
        body.setSpacing(14)
        root.addLayout(body, 1)

        # 左：预览
        left = QFrame()
        left.setObjectName("Card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 12, 14, 12)
        ll.setSpacing(8)
        lbl = QLabel("实时预览（样例数据）")
        lbl.setObjectName("H2")
        ll.addWidget(lbl)
        self.lb_preview = QLabel()
        self.lb_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lb_preview.setMinimumSize(420, 320)
        self.lb_preview.setStyleSheet(
            f"background:{Tokens.BRAND_LITE if False else '#FAFAFB'}; border:1px dashed #C9CED6; border-radius:10px;"
        )
        ll.addWidget(self.lb_preview, 1)
        hint = QLabel(
            "可用占位符（写进元素「文本」里，运行时自动替换）：\n"
            + "、".join("{" + p + "}" for p in PLACEHOLDERS)
            + "\n样例：昵称 摄影师小陈 · 弹幕 扣1 · 编号 128"
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        ll.addWidget(hint)
        body.addWidget(left, 3)

        # 中：元素列表
        mid = QFrame()
        mid.setObjectName("Card")
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(10, 10, 10, 10)
        ml.setSpacing(6)
        ml.addWidget(QLabel("元素（上层覆盖下层）"))
        self.lst = QListWidget()
        self.lst.currentRowChanged.connect(self._on_select)
        ml.addWidget(self.lst, 1)
        row1 = QHBoxLayout()
        btn_add_text = QPushButton("+ 文本")
        btn_add_rect = QPushButton("+ 边框")
        btn_add_line = QPushButton("+ 线")
        btn_add_stamp = QPushButton("+ 黑名单章")
        for b in (btn_add_text, btn_add_rect, btn_add_line, btn_add_stamp):
            row1.addWidget(b)
        ml.addLayout(row1)
        row2 = QHBoxLayout()
        self.btn_up = QPushButton("上移")
        self.btn_down = QPushButton("下移")
        self.btn_dup = QPushButton("复制")
        self.btn_del = QPushButton("删除")
        self.btn_del.setObjectName("DangerBtn")
        for b in (self.btn_up, self.btn_down, self.btn_dup, self.btn_del):
            row2.addWidget(b)
        ml.addLayout(row2)
        btn_add_text.clicked.connect(lambda: self._add_element(make_text("新文本", 40, 45, 80, 26, 16)))
        btn_add_rect.clicked.connect(lambda: self._add_element(make_rect(4, 4, 152, 112, 2, 6)))
        btn_add_line.clicked.connect(lambda: self._add_element(make_line(10, 60, 140, 0, 1)))
        btn_add_stamp.clicked.connect(lambda: self._add_element(make_stamp()))
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down.clicked.connect(lambda: self._move(1))
        self.btn_dup.clicked.connect(self._duplicate)
        self.btn_del.clicked.connect(self._delete)
        body.addWidget(mid, 2)

        # 右：属性
        right = QFrame()
        right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 10, 12, 10)
        rl.setSpacing(6)
        rl.addWidget(QLabel("元素属性"))
        self.lb_prop_title = QLabel("未选中元素")
        self.lb_prop_title.setObjectName("Muted")
        rl.addWidget(self.lb_prop_title)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        form = QFormLayout(inner)
        form.setContentsMargins(0, 4, 4, 4)
        form.setSpacing(7)
        self.ed_text = QLineEdit()
        self.ed_text.setPlaceholderText("文本内容，可含 {昵称} {编号} 等")
        self.prop_text_row = QWidget()
        tr = QVBoxLayout(self.prop_text_row)
        tr.setContentsMargins(0, 0, 0, 0)
        tr.setSpacing(4)
        tr.addWidget(self.ed_text)
        ph_row = QHBoxLayout()
        ph_row.setSpacing(4)
        for p in PLACEHOLDERS[:5]:
            b = QPushButton("{" + p + "}")
            b.setObjectName("GhostBtn")
            b.setFixedHeight(24)
            b.clicked.connect(lambda _=False, token="{" + p + "}": self._insert_token(token))
            ph_row.addWidget(b)
        tr.addLayout(ph_row)
        self.sp_x = QSpinBox(); self.sp_x.setRange(-400, 600)
        self.sp_y = QSpinBox(); self.sp_y.setRange(-400, 600)
        self.sp_w2 = QSpinBox(); self.sp_w2.setRange(1, 800)
        self.sp_h2 = QSpinBox(); self.sp_h2.setRange(0, 800)
        self.sp_size = QSpinBox(); self.sp_size.setRange(6, 120)
        self.sp_line = QSpinBox(); self.sp_line.setRange(1, 20)
        self.sp_radius = QSpinBox(); self.sp_radius.setRange(0, 60)
        self.cb_align = QComboBox(); self.cb_align.addItems(["left", "center", "right"])
        self.cb_valign = QComboBox(); self.cb_valign.addItems(["top", "center", "bottom"])
        self.cb_rotate = QComboBox(); self.cb_rotate.addItems(["0", "90", "180", "270"])
        self.chk_bold = QComboBox(); self.chk_bold.addItems(["否", "是"])
        self.chk_fill = QComboBox(); self.chk_fill.addItems(["空心边框", "实心填充"])

        form.addRow("文本", self.prop_text_row)
        form.addRow("X", self.sp_x); form.addRow("Y", self.sp_y)
        form.addRow("宽 W", self.sp_w2); form.addRow("高 H", self.sp_h2)
        form.addRow("字号", self.sp_size)
        form.addRow("加粗", self.chk_bold)
        form.addRow("水平对齐", self.cb_align); form.addRow("垂直对齐", self.cb_valign)
        form.addRow("旋转", self.cb_rotate)
        form.addRow("线宽", self.sp_line); form.addRow("圆角", self.sp_radius)
        form.addRow("填充", self.chk_fill)
        self._labels = {w: form.labelForField(w) for w in (self.prop_text_row, self.sp_x, self.sp_y, self.sp_w2,
                                                          self.sp_h2, self.sp_size, self.chk_bold, self.cb_align,
                                                          self.cb_valign, self.cb_rotate, self.sp_line,
                                                          self.sp_radius, self.chk_fill)}
        scroll.setWidget(inner)
        rl.addWidget(scroll, 1)
        body.addWidget(right, 2)

        # 底部按钮
        bottom = QHBoxLayout()
        self.lb_err = QLabel("")
        self.lb_err.setStyleSheet(f"color:{Tokens.DANGER};")
        bottom.addWidget(self.lb_err, 1)
        btn_cancel = QPushButton("取消")
        btn_save = QPushButton("保存模板")
        btn_save.setObjectName("PrimaryBtn")
        btn_cancel.clicked.connect(self.reject)
        btn_save.clicked.connect(self._save)
        bottom.addWidget(btn_cancel)
        bottom.addWidget(btn_save)
        root.addLayout(bottom)

        # 信号
        for w in (self.sp_w, self.sp_h, self.sp_dpi):
            w.valueChanged.connect(self._refresh_preview)
        for w in (self.sp_x, self.sp_y, self.sp_w2, self.sp_h2, self.sp_size, self.sp_line,
                  self.sp_radius, self.sp_rotate if hasattr(self, "sp_rotate") else self.sp_radius):
            w.valueChanged.connect(self._on_prop_changed)
        self.ed_text.textEdited.connect(self._on_prop_changed)
        for w in (self.cb_align, self.cb_valign, self.cb_rotate, self.chk_bold, self.chk_fill):
            w.currentIndexChanged.connect(self._on_prop_changed)

    # ---------------- 元素操作 ----------------
    def _reload_list(self, select: int | None = None) -> None:
        self.lst.blockSignals(True)
        self.lst.clear()
        for i, el in enumerate(self._elements):
            t = el.get("type", "text")
            if t == "text":
                label = f"文本  「{el.get('text', '')}」"
            elif t == "rect":
                label = "边框 / 矩形"
            elif t == "line":
                label = "分割线"
            elif t == "stamp":
                label = f"黑名单章 「{el.get('text', '黑名单')}」"
            else:
                label = str(t)
            self.lst.addItem(f"{i + 1}. {label}")
        self.lst.blockSignals(False)
        if select is not None and 0 <= select < len(self._elements):
            self.lst.setCurrentRow(select)
        elif self._elements:
            self.lst.setCurrentRow(min(max(self._sel, 0), len(self._elements) - 1))
        else:
            self._sel = -1
            self._fill_props(None)

    def _add_element(self, el: dict) -> None:
        self._elements.append(el)
        self._reload_list(len(self._elements) - 1)
        self._refresh_preview()

    def _move(self, delta: int) -> None:
        i = self.lst.currentRow()
        j = i + delta
        if i < 0 or j < 0 or j >= len(self._elements):
            return
        self._elements[i], self._elements[j] = self._elements[j], self._elements[i]
        self._reload_list(j)
        self._refresh_preview()

    def _duplicate(self) -> None:
        i = self.lst.currentRow()
        if i < 0:
            return
        el = copy.deepcopy(self._elements[i])
        el["x"] = int(el.get("x", 0)) + 4
        el["y"] = int(el.get("y", 0)) + 4
        self._elements.insert(i + 1, el)
        self._reload_list(i + 1)
        self._refresh_preview()

    def _delete(self) -> None:
        i = self.lst.currentRow()
        if i < 0:
            return
        self._elements.pop(i)
        self._reload_list(min(i, len(self._elements) - 1) if self._elements else None)
        self._refresh_preview()

    def _insert_token(self, token: str) -> None:
        self.ed_text.insert(token)
        self._on_prop_changed()

    # ---------------- 属性 ↔ 元素 ----------------
    def _on_select(self, row: int) -> None:
        self._sel = row
        self._fill_props(self._elements[row] if 0 <= row < len(self._elements) else None)

    def _fill_props(self, el: dict | None) -> None:
        self._loading = True
        self._show_fields(el)
        if el is not None:
            t = el.get("type", "text")
            self.lb_prop_title.setText({"text": "文本元素", "rect": "边框/矩形元素", "line": "分割线元素",
                                        "stamp": "黑名单章元素"}.get(t, t))
            try:
                self.ed_text.setText(str(el.get("text", "")))
            except Exception:
                self.ed_text.setText("")
            self.sp_x.setValue(int(el.get("x", 0)))
            self.sp_y.setValue(int(el.get("y", 0)))
            self.sp_w2.setValue(int(el.get("w", 10)))
            self.sp_h2.setValue(int(el.get("h", 10)))
            self.sp_size.setValue(int(el.get("font_size", 16)))
            self.sp_line.setValue(int(el.get("line_width", 1)))
            self.sp_radius.setValue(int(el.get("radius", 0)))
            self.cb_align.setCurrentText(str(el.get("align", "center")))
            self.cb_valign.setCurrentText(str(el.get("valign", "center")))
            rot = int(el.get("rotate", 0) or 0) % 360
            self.cb_rotate.setCurrentText(str(rot) if str(rot) in ("0", "90", "180", "270") else "0")
            self.chk_bold.setCurrentIndex(1 if el.get("bold") else 0)
            self.chk_fill.setCurrentIndex(1 if el.get("fill") else 0)
        else:
            self.lb_prop_title.setText("未选中元素")
        self._loading = False

    def _show_fields(self, el: dict | None) -> None:
        if el is None:
            for w, lab in self._labels.items():
                w.setVisible(False); lab.setVisible(False)
            return
        t = el.get("type", "text")
        show = {
            "text": {"text": [self.prop_text_row], "geom": [self.sp_x, self.sp_y, self.sp_w2, self.sp_h2],
                     "font": [self.sp_size, self.chk_bold, self.cb_align, self.cb_valign, self.cb_rotate]},
            "stamp": {"text": [self.prop_text_row], "geom": [self.sp_x, self.sp_y, self.sp_w2, self.sp_h2],
                      "font": [self.sp_size, self.chk_bold, self.cb_align, self.cb_valign, self.cb_rotate]},
            "rect": {"geom": [self.sp_x, self.sp_y, self.sp_w2, self.sp_h2, self.sp_line, self.sp_radius, self.chk_fill]},
            "line": {"geom": [self.sp_x, self.sp_y, self.sp_w2, self.sp_h2, self.sp_line]},
        }.get(t, {"geom": [self.sp_x, self.sp_y, self.sp_w2, self.sp_h2]})
        visible_widgets = set()
        for grp in show.values():
            visible_widgets.update(grp)
        # 特殊：文本/章不显示 W/H? 仍然显示，便于精确排版
        for w, lab in self._labels.items():
            vis = w in visible_widgets
            w.setVisible(vis); lab.setVisible(vis)
        # 文本/章的线宽/圆角/填充隐藏由 visible_widgets 自动处理
        # 黑名单章不需要对齐项：保持显示也无害

    def _on_prop_changed(self, *_args) -> None:
        if self._loading:
            return
        i = self.lst.currentRow()
        if i < 0 or i >= len(self._elements):
            return
        el = self._elements[i]
        t = el.get("type", "text")
        el["x"] = int(self.sp_x.value()); el["y"] = int(self.sp_y.value())
        el["w"] = int(self.sp_w2.value()); el["h"] = int(self.sp_h2.value())
        if t in ("text", "stamp"):
            el["text"] = self.ed_text.text()
            el["font_size"] = int(self.sp_size.value())
            el["bold"] = self.chk_bold.currentIndex() == 1
            if t == "text":
                el["align"] = self.cb_align.currentText()
                el["valign"] = self.cb_valign.currentText()
                el["rotate"] = int(self.cb_rotate.currentText())
            else:
                el["rotate"] = int(self.cb_rotate.currentText())
        elif t == "rect":
            el["line_width"] = int(self.sp_line.value())
            el["radius"] = int(self.sp_radius.value())
            el["fill"] = self.chk_fill.currentIndex() == 1
        elif t == "line":
            el["line_width"] = int(self.sp_line.value())
        # 更新列表显示文字（不重建避免焦点丢失）
        item = self.lst.item(i)
        if item is not None:
            label = {"text": f"文本  「{el.get('text', '')}」", "rect": "边框 / 矩形", "line": "分割线",
                     "stamp": f"黑名单章 「{el.get('text', '黑名单')}」"}.get(t, t)
            item.setText(f"{i + 1}. {label}")
        self._refresh_preview()

    # ---------------- 预览 / 保存 ----------------
    def _tpl_dict(self) -> dict:
        return {
            "width_mm": float(self.sp_w.value()), "height_mm": float(self.sp_h.value()),
            "dpi": int(self.sp_dpi.value()), "elements": self._elements,
        }

    def _refresh_preview(self, *_args) -> None:
        try:
            img = render_preview(self._tpl_dict(), SAMPLE_DATA, scale=3.0)
            data = img.tobytes("raw", "RGB")
            from PyQt6.QtGui import QImage

            qimg = QImage(data, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888).copy()
            pm = QPixmap.fromImage(qimg)
            area_w = max(200, self.lb_preview.width() - 30)
            area_h = max(150, self.lb_preview.height() - 30)
            pm = pm.scaled(area_w, area_h, Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
            self.lb_preview.setPixmap(pm)
        except Exception as exc:  # noqa: BLE001
            self.lb_preview.setText(f"预览失败：{exc}")

    def _save(self) -> None:
        name = self.ed_name.text().strip()
        if not name:
            self.lb_err.setText("请填写模板名称")
            return
        if not self._elements:
            self.lb_err.setText("至少保留一个元素")
            return
        self._tpl.name = name
        self._tpl.category = self.cb_cat.currentText().strip()
        self._tpl.width_mm = float(self.sp_w.value())
        self._tpl.height_mm = float(self.sp_h.value())
        self._tpl.dpi = int(self.sp_dpi.value())
        self._tpl.elements = copy.deepcopy(self._elements)
        self.accept()

    def result_template(self) -> Template:
        return self._tpl


def edit_template(template: Template, parent=None) -> Template | None:
    dlg = TemplateEditorDialog(template, parent)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return dlg.result_template()
    return None
