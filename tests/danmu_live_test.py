# -*- coding: utf-8 -*-
# 位置：05、工程/03-上位机与HMI/弹幕打印助手/源码/tests/danmu_live_test.py
r"""免登录弹幕通道自测。

默认只跑离线用例（URL 解析 / 最小 protobuf 编解码 / 签名脚本）；
设置环境变量 DANMU_TEST_ROOM_URL 时，再额外连真实直播间等待弹幕（联调用，不影响离线回归）。

用法：
  python tests\danmu_live_test.py
  $env:DANMU_TEST_ROOM_URL="https://live.douyin.com/494981696435"; python tests\danmu_live_test.py --live
"""
from __future__ import annotations

import gzip
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PyQt6.QtCore import QCoreApplication  # noqa: E402

from src.danmu import douyin_web as dw  # noqa: E402

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"PASS {name}" + (f" | {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"FAIL {name}" + (f" | {detail}" if detail else ""))


def _enc_varint(n: int) -> bytes:
    return dw._encode_varint(n)


def _field_bytes(no: int, b: bytes) -> bytes:
    return dw._encode_bytes(no, b)


def _field_varint(no: int, v: int) -> bytes:
    return _enc_varint((no << 3) | 0) + _enc_varint(v)


def offline_tests() -> None:
    cases = {
        "https://live.douyin.com/54414271645": "54414271645",
        "https://live.douyin.com/494981696435?show_type=live_cover": "494981696435",
        "live.douyin.com/123456789": "123456789",
        "123456789": "123456789",
        "https://live.douyin.com/": "",
        "https://example.com/abc": "",
    }
    ok = all(dw.extract_live_id(k) == v for k, v in cases.items())
    check("直播间地址解析（完整链接/带参数/纯数字/无效）", ok)
    check("normalize_room_url 输出规范链接",
          dw.normalize_room_url("54414271645") == "https://live.douyin.com/54414271645")

    # 构造一帧 ChatMessage：User(nickName=测试观众, id=42), content=扣1
    user = _field_varint(1, 42) + _field_bytes(3, "测试观众".encode("utf-8"))
    chat = _field_bytes(2, user) + _field_bytes(3, "扣1".encode("utf-8"))
    message = _field_bytes(1, b"WebcastChatMessage") + _field_bytes(2, chat)
    response = _field_bytes(1, message) + _field_bytes(5, b"ext-abc") + _field_varint(9, 1)
    push = (
        _field_varint(2, 987654321)
        + _field_bytes(7, b"msg")
        + _field_bytes(8, gzip.compress(response))
    )
    frame = dw._decode_push_frame(push)
    resp = dw._decode_response(gzip.decompress(frame["payload"]))
    chat_out = dw._decode_chat_message(resp["messages"][0]["payload"])
    check("PushFrame/Response/ChatMessage 解码",
          frame["payload_type"] == "msg" and frame["log_id"] == 987654321
          and resp["need_ack"] and resp["internal_ext"] == "ext-abc"
          and resp["messages"][0]["method"] == "WebcastChatMessage"
          and chat_out["nickname"] == "测试观众" and chat_out["content"] == "扣1"
          and chat_out["user_id"] == "42",
          f"{chat_out}")
    ack = dw._build_ack(987654321, "ext-abc")
    check("ACK 帧可回读", b"ext-abc" in ack and b"ack" in ack)
    ctrl = _field_varint(2, 3)
    check("下播控制消息 status=3 解码", dw._decode_control_status(ctrl) == 3)

    # 签名脚本（本地 mini-racer，离线）
    wss = dw._WSS_BASE.format(room_id="7723442075702414116")
    sig = dw._generate_signature(wss)
    check("本地 webmssdk 签名可用（不联网/不登录）", isinstance(sig, str) and len(sig) >= 8, f"len={len(sig)}")


def live_test(app: QCoreApplication, url: str, wait_seconds: float = 45.0) -> None:
    src = dw.DouyinWebSource()
    msgs: list[dict] = []
    notes: list[str] = []
    src.message.connect(lambda d: msgs.append(d))
    src.note.connect(lambda t: notes.append(t))
    src.start(url=url)
    deadline = time.time() + wait_seconds
    while time.time() < deadline and not msgs:
        app.processEvents()
        time.sleep(0.2)
    src.stop()
    app.processEvents()
    detail = f"收到 {len(msgs)} 条；" + (f"首条：{msgs[0]['nickname']}：{msgs[0]['content']}" if msgs else "；".join(notes[-3:]))
    check(f"免登录直连真实直播间收到弹幕（{url}）", len(msgs) > 0, detail[:200])


def main() -> int:
    app = QCoreApplication(sys.argv)
    offline_tests()
    url = (os.environ.get("DANMU_TEST_ROOM_URL") or "").strip()
    if "--live" in sys.argv and url:
        live_test(app, url)
    print("=" * 60)
    print(f"共 {PASS + FAIL} 项，通过 {PASS} 项，失败 {FAIL} 项")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
