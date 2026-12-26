# -*- coding: utf-8 -*-
# 图标模块：规范风格内联图标（stroke 1.6~1.8、圆头圆角、颜色跟随调用者）
# 位置：05、工程/01、上位机源码/src/ui/widgets/icons.py
"""轻量图标绘制（规范 §16.3：图标用内联风格，无第三方依赖）。

不用 QtSvg（规避 PyInstaller 打包遗漏 QtSvg.dll 的风险）：直接以 QPainter 按
24×24 的网格语义绘制，输出 QPixmap。色彩跟随调用者（等价 stroke:currentColor）。
新增图标：在 _painters 里加一个绘图函数即可。
"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

# 逻辑网格（图标语义坐标 24×24，与规范 stroke 宽度对齐）
_GRID = 24.0
_STROKE = 1.8  # 规范 1.6~1.8，取上限：小尺寸下依旧可读


def _pen(color: str) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(_STROKE)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _paint_home(p: QPainter) -> None:
    """首页：屋顶 + 屋身。"""
    path = QPainterPath()
    path.moveTo(3.5, 11.0)
    path.lineTo(12.0, 4.0)
    path.lineTo(20.5, 11.0)
    p.drawPath(path)
    body = QPainterPath()
    body.moveTo(5.5, 10.0)
    body.lineTo(5.5, 20.0)
    body.lineTo(18.5, 20.0)
    body.lineTo(18.5, 10.0)
    p.drawPath(body)


def _paint_templates(p: QPainter) -> None:
    """模板库：错位叠放的两张卡片 + 卡面横线。"""
    p.drawRect(QRectF(7.5, 3.5, 13.0, 11.0))  # 后卡
    p.drawRect(QRectF(3.5, 7.5, 13.0, 13.0))  # 前卡
    p.drawLine(QPointF(6.5, 12.0), QPointF(13.5, 12.0))
    p.drawLine(QPointF(6.5, 15.5), QPointF(11.0, 15.5))


def _paint_printer(p: QPainter) -> None:
    """打印机：顶部纸仓 + 机身 + 出纸槽。"""
    p.drawRect(QRectF(7.0, 3.5, 10.0, 5.0))            # 顶部纸
    p.drawRoundedRect(QRectF(3.5, 8.5, 17.0, 8.0), 2.2, 2.2)  # 机身
    p.drawRect(QRectF(7.0, 14.5, 10.0, 6.0))           # 出纸
    p.drawEllipse(QPointF(18.4, 11.4), 0.9, 0.9)       # 状态灯


def _paint_printer_bold(p: QPainter) -> None:
    """大画面打印机（设备卡 38px 头像内用，同 printer 但加粗出纸槽）。"""
    _paint_printer(p)


def _paint_scan(p: QPainter) -> None:
    """扫描：放大镜（重新扫描按钮）。"""
    p.drawEllipse(QPointF(10.5, 10.5), 6.0, 6.0)
    p.drawLine(QPointF(15.2, 15.2), QPointF(20.0, 20.0))


def _paint_trash(p: QPainter) -> None:
    """删除：垃圾桶（档案删除按钮）。"""
    p.drawLine(QPointF(4.5, 6.5), QPointF(19.5, 6.5))
    path = QPainterPath()
    path.moveTo(7.0, 6.5)
    path.lineTo(8.0, 20.0)
    path.lineTo(16.0, 20.0)
    path.lineTo(17.0, 6.5)
    p.drawPath(path)
    p.drawLine(QPointF(10.0, 3.5), QPointF(14.0, 3.5))
    p.drawLine(QPointF(10.0, 10.0), QPointF(10.0, 17.0))
    p.drawLine(QPointF(14.0, 10.0), QPointF(14.0, 17.0))


def _paint_close(p: QPainter) -> None:
    """关闭：×（常驻 toast 手动关闭 / 窗口按钮）。"""
    p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
    p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))


def _paint_win_min(p: QPainter) -> None:
    """窗口按钮：最小化（12 网格横线）。"""
    p.drawLine(QPointF(4.0, 12.0), QPointF(20.0, 12.0))


def _paint_win_max(p: QPainter) -> None:
    """窗口按钮：最大化（12 网格方框，圆角 1）。"""
    p.drawRoundedRect(QRectF(4.0, 4.0, 16.0, 16.0), 1.5, 1.5)


def _paint_win_restore(p: QPainter) -> None:
    """窗口按钮：还原（双叠方框）。"""
    p.drawRoundedRect(QRectF(7.0, 3.0, 14.0, 14.0), 1.5, 1.5)
    p.drawRoundedRect(QRectF(3.0, 7.0, 14.0, 14.0), 1.5, 1.5)


def _paint_print_desk(p: QPainter) -> None:
    """手动打印台：一张标签纸 + 向下箭头 + 出纸槽（语义=把这张打出去）。"""
    p.drawRect(QRectF(7.5, 2.5, 9.0, 7.0))                       # 标签纸
    p.drawLine(QPointF(9.5, 5.0), QPointF(13.5, 5.0))            # 纸面内容线
    path = QPainterPath()                                        # 向下箭头
    path.moveTo(12.0, 10.5)
    path.lineTo(12.0, 15.5)
    p.drawPath(path)
    arrow = QPainterPath()
    arrow.moveTo(9.0, 13.0)
    arrow.lineTo(12.0, 16.0)
    arrow.lineTo(15.0, 13.0)
    p.drawPath(arrow)
    p.drawLine(QPointF(3.5, 20.5), QPointF(20.5, 20.5))          # 出纸槽


def _paint_logs(p: QPainter) -> None:
    """运行日志：三横线（首末满宽、中间短）。对齐资产库 logs.svg。"""
    p.drawLine(QPointF(4.0, 7.0), QPointF(20.0, 7.0))
    p.drawLine(QPointF(4.0, 12.0), QPointF(16.0, 12.0))
    p.drawLine(QPointF(4.0, 17.0), QPointF(20.0, 17.0))


def _paint_about(p: QPainter) -> None:
    """关于：圆 + 竖线 + 实心点。对齐资产库 about.svg。"""
    p.drawEllipse(QPointF(12.0, 12.0), 9.6, 9.6)
    p.drawLine(QPointF(12.0, 10.2), QPointF(12.0, 17.4))
    p.save()
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12.0, 6.6), 1.08, 1.08)
    p.restore()


def _paint_folder(p: QPainter) -> None:
    """文件夹：斜面开页。对齐资产库 folder.svg。"""
    path = QPainterPath()
    path.moveTo(3.4, 17.9)
    path.lineTo(3.4, 6.5)
    path.quadTo(3.4, 5.3, 4.6, 5.3)
    path.lineTo(8.7, 5.3)
    path.lineTo(10.6, 7.5)
    path.lineTo(18.3, 7.5)
    path.quadTo(19.5, 7.5, 19.5, 8.7)
    path.lineTo(19.5, 17.9)
    path.quadTo(19.5, 19.1, 18.3, 19.1)
    path.lineTo(4.6, 19.1)
    path.quadTo(3.4, 19.1, 3.4, 17.9)
    p.drawPath(path)


def _paint_settings(p: QPainter) -> None:
    """设置：中心圆 + 八向短齿。对齐资产库 settings.svg。"""
    p.drawEllipse(QPointF(12.0, 12.0), 3.0, 3.0)
    for a, b in (
        ((12.0, 2.0), (12.0, 5.0)), ((12.0, 19.0), (12.0, 22.0)),
        ((2.0, 12.0), (5.0, 12.0)), ((19.0, 12.0), (22.0, 12.0)),
        ((4.9, 4.9), (7.0, 7.0)), ((17.0, 17.0), (19.1, 19.1)),
        ((19.1, 4.9), (17.0, 7.0)), ((7.0, 17.0), (4.9, 19.1)),
    ):
        p.drawLine(QPointF(*a), QPointF(*b))


def _paint_help(p: QPainter) -> None:
    """帮助：圆圈 + 问号钩 + 实心点。对齐资产库 help.svg。"""
    p.drawEllipse(QPointF(12.0, 12.0), 9.6, 9.6)
    hook = QPainterPath()
    hook.moveTo(9.55, 9.4)
    hook.arcTo(QRectF(9.55, 6.9, 5.0, 5.0), 180.0, -230.0)
    hook.lineTo(13.0, 13.9)
    p.drawPath(hook)
    p.save()
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12.0, 17.15), 1.05, 1.05)
    p.restore()


def _paint_update(p: QPainter) -> None:
    """检查更新：环形箭头。对齐资产库 update.svg。"""
    ring = QPainterPath()
    ring.arcMoveTo(QRectF(4.1, 4.1, 15.8, 15.8), 60.0)
    ring.arcTo(QRectF(4.1, 4.1, 15.8, 15.8), 60.0, -320.0)
    p.drawPath(ring)
    arrow = QPainterPath()
    arrow.moveTo(15.5, 9.0)
    arrow.lineTo(19.9, 9.0)
    arrow.lineTo(19.9, 4.6)
    p.drawPath(arrow)


def _paint_logout(p: QPainter) -> None:
    """退出：门框 + 向右箭头。对齐资产库 logout.svg。"""
    door = QPainterPath()
    door.moveTo(14.4, 4.5)
    door.lineTo(6.2, 4.5)
    door.quadTo(4.5, 4.5, 4.5, 6.2)
    door.lineTo(4.5, 17.8)
    door.quadTo(4.5, 19.5, 6.2, 19.5)
    door.lineTo(14.4, 19.5)
    p.drawPath(door)
    p.drawLine(QPointF(16.4, 8.5), QPointF(19.9, 12.0))
    p.drawLine(QPointF(19.9, 12.0), QPointF(16.4, 15.5))
    p.drawLine(QPointF(19.9, 12.0), QPointF(10.4, 12.0))


def _paint_theme(p: QPainter) -> None:
    """深浅模式：太阳（八道光芒 + 圆）。对齐资产库 theme 语义。"""
    p.drawEllipse(QPointF(12.0, 12.0), 4.2, 4.2)
    for a, b in (
        ((12.0, 2.4), (12.0, 4.8)), ((12.0, 19.2), (12.0, 21.6)),
        ((2.4, 12.0), (4.8, 12.0)), ((19.2, 12.0), (21.6, 12.0)),
        ((5.2, 5.2), (6.9, 6.9)), ((17.1, 17.1), (18.8, 18.8)),
        ((18.8, 5.2), (17.1, 6.9)), ((6.9, 17.1), (5.2, 18.8)),
    ):
        p.drawLine(QPointF(*a), QPointF(*b))


def _paint_accounts(p: QPainter) -> None:
    """账户：圆头 + 肩弧。对齐资产库 accounts 语义（切换账户）。"""
    p.drawEllipse(QPointF(12.0, 8.4), 3.6, 3.6)
    shoulder = QPainterPath()
    shoulder.moveTo(4.8, 20.2)
    shoulder.arcTo(QRectF(4.8, 13.0, 14.4, 14.4), 180.0, -180.0)
    p.drawPath(shoulder)


#: 名称 → 绘图函数。只登记界面真实用到的图标：本项目没有"通用图标全家桶"，
#: 用不到的（device / user / supplier / key / search）不画也不注册。
_PAINTERS = {
    "home": _paint_home,
    "templates": _paint_templates,
    "printer": _paint_printer,
    "printer_bold": _paint_printer_bold,
    "scan": _paint_scan,
    "trash": _paint_trash,
    "close": _paint_close,
    "win_min": _paint_win_min,
    "win_max": _paint_win_max,
    "win_restore": _paint_win_restore,
    "print_desk": _paint_print_desk,
    "logs": _paint_logs,
    "about": _paint_about,
    "folder": _paint_folder,
    # 侧边栏底部入口菜单（2026-12-02 加，替代标题栏四个文字按钮）
    "settings": _paint_settings,
    "help": _paint_help,
    "update": _paint_update,
    "logout": _paint_logout,
    "theme": _paint_theme,
    "accounts": _paint_accounts,
}


def icon_pixmap(name: str, size: int, color: str, dpr: float = 2.0) -> QPixmap | None:
    """按名绘制图标 → QPixmap（逻辑像素 size、按 dpr 超采样保清晰）；未知名返回 None。"""
    painter_fn = _PAINTERS.get(name)
    if painter_fn is None:
        return None
    px = max(8, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(_pen(color))
    p.scale(px / _GRID, px / _GRID)  # 逻辑坐标 24 → 物理像素
    painter_fn(p)
    p.end()
    pm.setDevicePixelRatio(dpr)  # 显示尺寸 = size 逻辑像素
    return pm

    p.drawEllipse(QPointF(12.0, 6.6), 1.08, 1.08)
    p.restore()


def _paint_folder(p: QPainter) -> None:
    """文件夹：斜面开页。对齐资产库 folder.svg。"""
    path = QPainterPath()
    path.moveTo(3.4, 17.9)
    path.lineTo(3.4, 6.5)
    path.quadTo(3.4, 5.3, 4.6, 5.3)
    path.lineTo(8.7, 5.3)
    path.lineTo(10.6, 7.5)
    path.lineTo(18.3, 7.5)
    path.quadTo(19.5, 7.5, 19.5, 8.7)
    path.lineTo(19.5, 17.9)
    path.quadTo(19.5, 19.1, 18.3, 19.1)
    path.lineTo(4.6, 19.1)
    path.quadTo(3.4, 19.1, 3.4, 17.9)
    p.drawPath(path)


def _paint_key(p: QPainter) -> None:
    """密钥：钥匙（圆环 + 杆 + 齿）。对齐资产库 key.svg。"""
    p.drawEllipse(QPointF(8.2, 15.8), 3.6, 3.6)
    p.drawLine(QPointF(10.8, 13.2), QPointF(20.0, 4.0))
    path = QPainterPath()
    path.moveTo(16.2, 4.0)
    path.lineTo(20.0, 4.0)
    path.lineTo(20.0, 7.8)
    p.drawPath(path)
    p.drawLine(QPointF(13.2, 7.0), QPointF(15.6, 9.4))


def _paint_supplier(p: QPainter) -> None:
    """供应商：屋顶 + 库房 + 门。对齐资产库 supplier.svg。"""
    path = QPainterPath()
    path.moveTo(3.5, 9.5)
    path.lineTo(12.0, 4.0)
    path.lineTo(20.5, 9.5)
    p.drawPath(path)
    body = QPainterPath()
    body.moveTo(5.5, 9.5)
    body.lineTo(5.5, 20.0)
    body.lineTo(18.5, 20.0)
    body.lineTo(18.5, 9.5)
    p.drawPath(body)
    door = QPainterPath()
    door.moveTo(9.5, 20.0)
    door.lineTo(9.5, 14.0)
    door.lineTo(14.5, 14.0)
    door.lineTo(14.5, 20.0)
    p.drawPath(door)


def _paint_search(p: QPainter) -> None:
    """搜索：放大镜（与 scan 同形，语义区分：scan=重新扫描，search=查找）。"""
    p.drawEllipse(QPointF(10.5, 10.5), 6.0, 6.0)
    p.drawLine(QPointF(15.2, 15.2), QPointF(20.0, 20.0))


def _paint_device(p: QPainter) -> None:
    """设备：标签打印机/设备盒（重建补齐）。"""
    path = QPainterPath()
    path.addRoundedRect(3.2, 5.0, 17.6, 12.0, 2.4, 2.4)
    p.drawPath(path)
    p.drawLine(QPointF(7.0, 9.0), QPointF(17.0, 9.0))
    p.drawLine(QPointF(7.0, 12.8), QPointF(13.0, 12.8))
    p.drawLine(QPointF(8.0, 17.0), QPointF(8.0, 20.2))
    p.drawLine(QPointF(16.0, 17.0), QPointF(16.0, 20.2))


def _paint_user(p: QPainter) -> None:
    """用户：头像（头 + 肩）。"""
    p.drawEllipse(QPointF(12.0, 8.4), 3.7, 3.7)
    path = QPainterPath()
    path.moveTo(4.6, 20.0)
    path.quadTo(5.0, 14.2, 12.0, 14.2)
    path.quadTo(19.0, 14.2, 19.4, 20.0)
    p.drawPath(path)


_PAINTERS = {
    "home": _paint_home,
    "templates": _paint_templates,
    "printer": _paint_printer,
    "printer_bold": _paint_printer_bold,
    "print_desk": _paint_print_desk,
    "device": _paint_device,
    "logs": _paint_logs,
    "settings": _paint_settings,
    "user": _paint_user,
    "about": _paint_about,
    "folder": _paint_folder,
    "key": _paint_key,
    "supplier": _paint_supplier,
    "search": _paint_search,
    "scan": _paint_scan,
    "trash": _paint_trash,
    "close": _paint_close,
    "win_min": _paint_win_min,
    "win_max": _paint_win_max,
    "win_restore": _paint_win_restore,
}


def icon_pixmap(name: str, size: int, color: str, dpr: float = 2.0) -> QPixmap | None:
    """按名绘制图标 → QPixmap（逻辑像素 size、按 dpr 超采样保清晰）；未知名返回 None。"""
    painter_fn = _PAINTERS.get(name)
    if painter_fn is None:
        return None
    px = max(8, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(_pen(color))
    p.scale(px / _GRID, px / _GRID)  # 逻辑坐标 24 → 物理像素
    painter_fn(p)
    p.end()
    pm.setDevicePixelRatio(dpr)  # 显示尺寸 = size 逻辑像素
    return pm

