# Third-Party Notices

## sign.js (抖音直播 WebSocket 签名脚本)

- 文件：`src/danmu/assets/sign.js`
- 来源：开源项目 [saermart/DouyinLiveWebFetcher](https://github.com/saermart/DouyinLiveWebFetcher)（`sign.js`）
- 许可：GNU General Public License v3.0（GPL-3.0）
- 用途：在本地计算抖音直播弹幕 WebSocket 连接所需的 `signature` 参数；不联网、不收集用户数据。
- 版权归原作者及字节跳动相关权利人所有；本项目仅按 GPL-3.0 条款随项目分发，未修改脚本内容。

## Python 依赖

| 依赖 | 许可（摘要） | 用途 |
|---|---|---|
| PyQt6 | GPL-3.0 / 商业许可 | 桌面界面 |
| Pillow | MIT-CMU | 标签图像渲染 |
| pywin32 | PSF | Windows GDI 打印 / 打印机枚举 |
| websocket-client | Apache-2.0 | 弹幕 WebSocket 连接 |
| mini-racer | ISC | 本地执行签名 JS |
| psutil | BSD-3-Clause | 防休眠 / 进程探测 |

完整许可文本以各依赖包内 LICENSE 为准。