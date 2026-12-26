# -*- coding: utf-8 -*-
# 应用图标单源：用户自定义 > 项目定稿 > 内置兜底（窗口 / 托盘 / 快捷方式同源）
# 位置：05、工程/01、上位机源码/src/ui/app_icon.py
"""应用图标可替换。

为什么要这一层
--------------
exe 内嵌图标由打包时的 `.ico` 决定，运行时改不了；但**窗口图标、托盘图标、桌面
快捷方式图标**都可以指向用户自己选的图片。三者必须同源，否则会出现「窗口换了、
托盘还是旧的」这种不一致。

优先级（高 → 低）
-----------------
1. `用户数据/图标/user.ico`   —— 用户自己替换的（install_user_icon 生成）
2. `assets/app.ico`          —— 项目定稿图标（打包内置）
3. `assets/logo.png`         —— 内置位图兜底
4. Qt 标准图标               —— 最后兜底，保证永远不空

替换流程
--------
`install_user_icon(图片路径)`：
    等比缩放 + 透明补边到方形 → 生成 7 尺寸 ICO（16/24/32/48/64/128/256）
    → 写 `用户数据/图标/user.ico` 与 `user.png`（原图留档）
    → 重建桌面 / 开始菜单里指向本程序的快捷方式
    → 通知资源管理器刷新图标缓存

注意：`user.ico` 一旦存在就一直优先；`reset_user_icon()` 删掉它即恢复项目定稿。
"""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

# ICO 内要含的尺寸（Windows 任务栏/资源管理器/Alt+Tab 各自取不同档）
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)

#: 生成的 ico 文件名（固定，便于重置）
USER_ICO_NAME = "user.ico"
USER_PNG_NAME = "user.png"


# ---------- 路径 ----------
def user_icon_dir() -> Path:
    """用户自定义图标目录：`用户数据/图标`（跟随程序，不写系统目录）。"""
    from src.app_paths import PATHS  # noqa: PLC0415 - 避免模块级循环导入

    path = PATHS.data_dir / "图标"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


def user_icon_path() -> Path:
    return user_icon_dir() / USER_ICO_NAME


def builtin_icon_path() -> Path | None:
    """项目定稿图标：优先 app.ico（多尺寸），退回 logo.png。"""
    from src.app_paths import assets_dir  # noqa: PLC0415

    base = assets_dir()
    for name in ("app.ico", "logo.png"):
        candidate = base / name
        if candidate.exists():
            return candidate
    return None


def current_source() -> tuple[Path | None, str]:
    """当前生效的图标来源（路径, 中文说明）。"""
    user = user_icon_path()
    if user.exists():
        return user, "用户自定义"
    builtin = builtin_icon_path()
    if builtin is not None:
        return builtin, "项目定稿"
    return None, "Qt 内置兜底"


# ---------- 读取 ----------
def app_icon():
    """应用图标 QIcon（窗口 / 托盘 / 标题栏共用）。

    直接从 ICO/PNG 加载；Qt 会按需取对应尺寸，不做手工缩放（避免糊）。
    """
    from PyQt6.QtGui import QIcon  # noqa: PLC0415 - Qt 延迟导入

    path, _ = current_source()
    if path is not None and path.exists():
        icon = QIcon(str(path))
        if not icon.isNull():
            return icon

    # 最后兜底：Qt 标准图标（保证不出现空白图标）
    from PyQt6.QtWidgets import QApplication, QStyle  # noqa: PLC0415

    style = QApplication.style()
    if style is not None:
        return style.standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
    return QIcon()


def app_pixmap(size: int = 22, dpr: float = 2.0):
    """标题栏用的小尺寸 pixmap（按 dpr 超采样，保证高分屏清晰）。"""
    icon = app_icon()
    pm = icon.pixmap(int(round(size * dpr)), int(round(size * dpr)))
    if not pm.isNull():
        pm.setDevicePixelRatio(dpr)
    return pm


# ---------- 安装 / 重置 ----------
def _square_rgba(image):
    """等比缩放到 256 并居中补透明边，绝不拉伸变形。"""
    from PIL import Image  # noqa: PLC0415

    img = image.convert("RGBA")
    side = max(img.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    return canvas.resize((256, 256), Image.LANCZOS)


def install_user_icon(src: str | Path, rebuild: bool = True) -> tuple[bool, str]:
    """把任意图片装成用户自定义图标。

    Args:
        src: 源图片路径（png / jpg / bmp / webp 均可）。
        rebuild: 是否重建桌面 / 开始菜单快捷方式（自动化测试传 False，不动用户桌面）。

    Returns:
        (是否成功, 中文说明)
    """
    try:
        from PIL import Image  # noqa: PLC0415
    except ImportError:
        return False, "缺少 Pillow，无法处理图片（请先安装 Pillow）。"

    src_path = Path(src)
    if not src_path.exists():
        return False, f"图片不存在：{src_path}"

    try:
        with Image.open(src_path) as raw:
            square = _square_rgba(raw)
    except Exception as exc:  # 损坏文件 / 不支持的格式
        return False, f"图片读取失败：{exc}"

    target_dir = user_icon_dir()
    ico_path = target_dir / USER_ICO_NAME
    png_path = target_dir / USER_PNG_NAME
    try:
        square.save(png_path, format="PNG")
        square.save(ico_path, format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    except Exception as exc:
        return False, f"图标写入失败：{exc}"

    # 当前进程立即生效
    try:
        from PyQt6.QtWidgets import QApplication  # noqa: PLC0415

        app = QApplication.instance()
        if app is not None:
            app.setWindowIcon(app_icon())
    except Exception:
        pass

    shortcuts = rebuild_shortcuts() if rebuild else 0
    notify_shell()
    tail = f"，已更新 {shortcuts} 个快捷方式" if shortcuts else ("，未找到指向本程序的快捷方式" if rebuild else "")
    return True, f"图标已替换{tail}。窗口与托盘图标已刷新，桌面图标可能需要几秒缓存。"


def reset_user_icon(rebuild: bool = True) -> tuple[bool, str]:
    """删除用户自定义图标，恢复项目定稿。

    Args:
        rebuild: 是否重建快捷方式（自动化测试传 False）。
    """
    removed = 0
    for name in (USER_ICO_NAME, USER_PNG_NAME):
        path = user_icon_dir() / name
        try:
            if path.exists():
                path.unlink()
                removed += 1
        except OSError:
            pass

    if removed == 0:
        return True, "当前没有自定义图标，已是项目定稿。"

    try:
        from PyQt6.QtWidgets import QApplication  # noqa: PLC0415

        app = QApplication.instance()
        if app is not None:
            app.setWindowIcon(app_icon())
    except Exception:
        pass

    shortcuts = rebuild_shortcuts() if rebuild else 0
    notify_shell()
    tail = f"，已恢复 {shortcuts} 个快捷方式" if shortcuts else ""
    return True, f"已恢复项目定稿图标{tail}。"


# ---------- 快捷方式 / 图标缓存 ----------
def _shortcut_dirs() -> list[Path]:
    """可能存放本程序快捷方式的目录：桌面 + 开始菜单（用户级）。"""
    dirs: list[Path] = []
    for env in ("USERPROFILE", "OneDrive", "OneDriveConsumer"):
        base = os.environ.get(env)
        if base:
            dirs.append(Path(base) / "Desktop")
    appdata = os.environ.get("APPDATA")
    if appdata:
        dirs.append(Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    public = os.environ.get("PUBLIC")
    if public:
        dirs.append(Path(public) / "Desktop")
    # 去重 + 只保留存在的
    seen: set[str] = set()
    result: list[Path] = []
    for d in dirs:
        key = str(d).lower()
        if key in seen or not d.exists():
            continue
        seen.add(key)
        result.append(d)
    return result


def _target_exe() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    return Path(sys.argv[0]).resolve()


def rebuild_shortcuts() -> int:
    """把指向本程序的 .lnk 的图标改成当前生效图标，返回改动数量。

    只改 IconLocation，不动目标/参数/工作目录；找不到 COM 组件时静默跳过。
    """
    try:
        import win32com.client  # noqa: PLC0415 - 仅 Windows
    except Exception:
        return 0

    icon_path, _ = current_source()
    if icon_path is None:
        return 0

    exe = _target_exe()
    changed = 0
    try:
        shell = win32com.client.Dispatch("WScript.Shell")
    except Exception:
        return 0

    for folder in _shortcut_dirs():
        for lnk in folder.glob("*.lnk"):
            try:
                sc = shell.CreateShortcut(str(lnk))
                target = Path(sc.TargetPath).resolve() if sc.TargetPath else None
                if target is None or target != exe:
                    continue
                sc.IconLocation = f"{icon_path},0"
                sc.Save()
                changed += 1
            except Exception:
                continue
    return changed


def notify_shell() -> None:
    """通知 Windows 资源管理器刷新图标缓存（否则桌面图标要等很久才变）。"""
    try:
        SHCNE_ASSOCCHANGED = 0x08000000
        SHCNF_IDLIST = 0x0000
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception:
        pass
