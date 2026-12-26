# 弹幕打印助手（Danmu Print Assistant）

抖音直播间公开弹幕自动打印工具：**粘贴直播间地址 → 命中条件规则 → 渲染 20×15mm 标签 → 普趣（PUQU）标签机自动出纸**。

当前版本：**V0.0.27**（Windows 10/11 64 位桌面程序，Python 3.13 + PyQt6）

> 免登录直连：网页弹幕只需要粘贴 `https://live.douyin.com/房间号` 或纯数字房间号即可读取公开聊天弹幕，**不需要登录抖音、不需要填写 Cookie**。

![首页](docs/screenshots/home.png)

## 功能

- **直播弹幕（免登录）**：解析直播间页面取得房间信息，使用本地 webmssdk 签名直连抖音直播弹幕 WebSocket，按最小 protobuf 解码读取聊天弹幕；断线自动重连（3 次），每 5 秒心跳。
- **演示模式**：本地模拟观众扣号，不需要网络，用于演练与自测。
- **触发规则**：纯数字 / 数字+文字 / 关键词；同用户防重（秒）；黑名单（跳过 / 打印并盖黑名单章）；孤品模式（前 N 名）；指定模板。
- **模板库**：4 套内置 20×15mm@203dpi 模板；新建、复制、可视化编辑（文本 / 边框 / 线 / 黑名单章，占位符 `{编号}{序号}{昵称}{内容}{时间}{日期}{月日}{直播间}`）、删除、设为默认、打印测试。
- **设备库**：扫描 Windows 打印机并按 PUQU / 普趣 / AQ20 → 系统默认 → 其它排序；在线/脱机状态；设为默认；只读打印通道自检；打印测试页（真实出纸 1 张，出纸前中文确认）。
- **打印**：Pillow 渲染 1bpp 标签，Windows GDI `StretchDIBits` 直送打印 DC；脱机预检（脱机不出纸并报错）；标签 PNG 留档；打印记录入库。
- **日志**：打印记录（双击看留档 PNG）+ 系统日志；清理 30 天前记录；打开标签留档目录。
- **系统集成**：托盘常驻、关闭到托盘、开机自启、防休眠、深浅色主题（WCAG AA 对比度）、Ctrl+1..4 切页 / F5 刷新、单实例锁、全局异常落盘、SQLite 在线备份/恢复（含 WAL、完整性校验、恢复前自动备份）。
- **命令行**：`弹幕打印助手.exe --room https://live.douyin.com/房间号` 启动后自动连接该直播间；`--hidden` 开机静默驻留托盘。

## 安装

从 [Releases](https://github.com/WL20250603/danmu-print-assistant/releases/latest) 下载 `danmu-print-assistant-setup-V0.0.27.exe`，双击安装：

- 安装到 `%LOCALAPPDATA%\Programs\弹幕打印助手`，无需管理员权限；
- 自动创建桌面快捷方式、开始菜单快捷方式与「应用和功能」卸载项；
- 卸载时可选择是否保留用户数据（模板、打印记录、设置、日志、标签留档）。

> 安装包未做代码签名，Windows SmartScreen 可能提示“未知发布者”；点“更多信息 → 仍要运行”即可。

也可以直接下载便携版 `danmu-print-assistant-portable-V0.0.27.exe`（运行后即「弹幕打印助手」）使用，用户数据保存在 exe 同级的 `用户数据` 文件夹。

## 使用

1. 「① 弹幕来源」选择「网页弹幕（抖音直播间，免登录）」，粘贴直播间地址或房间号，点「连接弹幕」。
2. 或选择「演示模式」，点「发送测试弹幕」演练规则与打印。
3. 在「② 触发规则」选择规则类型、模板、防重/黑名单/孤品设置，并保存。
4. 在「设备库」选择普趣（PUQU）打印机并设为默认；点击「打印通道自检」确认可打印区域。
5. 命中规则的弹幕自动渲染并送打印；未命中的弹幕只记日志，不出纸。

### 免登录弹幕说明与限制

- 只读取**公开直播间**的聊天弹幕，不发送任何内容、不下载视频流。
- 若直播间未开播、已下播、房间号错误或平台风控/接口改版，界面会给出中文原因并停止/重试。
- 抖音前端协议与签名会不定期更新；如某次无法连接，请更新到最新 Release。
- 本通道仅在 2026-12-26 对公开直播间做过实测；未做大规模/长时间挂机压测。

## 打印适配（普趣 PUQU）

- 默认 203dpi、20×15mm 纸张，可打印区域约 **159×119 px**（本机 PUQU 驱动实测）。
- 渲染图 160×120 → 按可打印区域居中铺满（`StretchDIBits` 1bpp 黑白）。
- 脱机检测使用 WMI `Win32_Printer.WorkOffline`。
- 真机出纸与对齐需连接实际标签机后，在「设备库 → 打印测试页」确认。

## 从源码运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py                              # 正常启动
python main.py --room https://live.douyin.com/房间号
```

环境：Windows 10/11 64 位、Python 3.13（3.11+ 理论可用，未逐一验证）。

## 测试

```powershell
$env:QT_QPA_PLATFORM="offscreen"; $env:QT_QPA_FONTDIR="C:\Windows\Fonts"
python tests\smoke_test.py                    # 核心链路 29 项（假打印通道，不出纸）
python tests\review_regression_test.py        # 评审回归 13 项
python tests\danmu_live_test.py               # 免登录弹幕离线自测 6 项
$env:DANMU_TEST_ROOM_URL="https://live.douyin.com/房间号"
python tests\danmu_live_test.py --live        # 额外联调真实直播间
```

## 目录

```
main.py                      启动入口（--hidden / --room）
src/
  danmu/                     弹幕源：免登录抖音直播 WebSocket / 演示 / 自动识别
    assets/sign.js           本地 webmssdk 签名脚本（见 THIRD_PARTY_NOTICES.md）
  core/                      打印、规则、日志、更新、电源保护、弹幕服务
  printer/                   渲染器、Windows GDI 打印、打印机发现
  store/                     SQLite 存储（账户/设置/模板/打印机/黑名单/打印/日志）
  templates/                 4 套内置模板
  ui/                        主窗口、主题、托盘、各类对话框与控件
tests/                       离线测试（smoke / review / danmu_live）
docs/screenshots/            界面截图
```

## 已知限制

- 未做代码签名；安装包为自解压安装包，Windows SmartScreen 可能提示未知发布者。
- 未做 24 小时长稳压测；打印队列目前在内存中，应用退出会丢弃未打印项。
- 抖音免登录弹幕依赖公开 WebSocket 协议，存在平台改版失效风险；Cookie 登录通道已移除。
- 标签机真实出纸需要本机安装普趣驱动并连接设备。

## 许可与致谢

- 本项目以 **GNU AGPL-3.0** 许可发布，详见 [LICENSE](LICENSE)。
- 签名脚本 `src/danmu/assets/sign.js` 来自开源项目 [saermart/DouyinLiveWebFetcher](https://github.com/saermart/DouyinLiveWebFetcher)，遵循 GPL-3.0；详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 依赖：PyQt6、Pillow、pywin32、websocket-client、psutil、mini-racer。