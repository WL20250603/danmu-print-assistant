# -*- coding: utf-8 -*-
# 位置：05、工程/03-上位机与HMI/弹幕打印助手/源码/src/danmu/douyin_web.py
"""网页弹幕通道（免登录）：输入直播间地址，直连抖音直播弹幕 WebSocket。

工作方式（不需要登录抖音、不需要填写 Cookie）：
1. 访问 live.douyin.com 获取匿名 ttwid，再打开直播间页面解析内部 room_id 与主播名；
2. 用本地内置的 webmssdk 签名脚本给 WebSocket 参数签名；
3. 直连抖音直播推送 WebSocket，解析 PushFrame/Response/ChatMessage（最小 protobuf 解码），
   把聊天弹幕转换成 DanmuMessage 发给上层规则引擎；
4. 断线自动重连（最多连续 3 次），每 5 秒发送心跳，收到结束消息或收到停止指令即退出。

说明：本通道只读取公开直播间的聊天弹幕，不发送任何内容，不下载视频流。
"""
from __future__ import annotations

import gzip
import hashlib
import os
import random
import re
import string
import threading
import time
import urllib.parse
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from src.danmu.base import BaseDanmuSource, DanmuMessage

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0"
)
_LIVE_HOST = "https://live.douyin.com/"

# 抖音直播 WebSocket 节点（与网页端一致的签名参数）
_WSS_BASE = (
    "wss://webcast100-ws-web-lq.douyin.com/webcast/im/push/v2/?app_name=douyin_web"
    "&version_code=180800&webcast_sdk_version=1.0.14-beta.0"
    "&update_version_code=1.0.14-beta.0&compress=gzip&device_platform=web&cookie_enabled=true"
    "&screen_width=1536&screen_height=864&browser_language=zh-CN&browser_platform=Win32"
    "&browser_name=Mozilla"
    "&browser_version=5.0%20(Windows%20NT%2010.0;%20Win64;%20x64)%20AppleWebKit/537.36%20(KHTML,"
    "%20like%20Gecko)%20Chrome/126.0.0.0%20Safari/537.36"
    "&browser_online=true&tz_name=Asia/Shanghai"
    "&cursor=d-1_u-1_fh-7392091211001140287_t-1721106114633_r-1"
    "&internal_ext=internal_src:dim|wss_push_room_id:{room_id}|wss_push_did:7319483754668557238"
    "|first_req_ms:1721106114541|fetch_time:1721106114633|seq:1|wss_info:0-1721106114633-0-0"
    "|wrds_v:7392094459690748497"
    "&host=https://live.douyin.com&aid=6383&live_id=1&did_rule=3&endpoint=live_pc&support_wrds=1"
    "&user_unique_id=7319483754668557238&im_path=/webcast/im/fetch/&identity=audience"
    "&need_persist_msg_count=15&insert_task_id=&live_reason=&room_id={room_id}&heartbeatDuration=0"
)

_SIGN_LOCK = threading.Lock()
_SIGN_CTX = None


# ---------------------------- 地址处理 ----------------------------
def extract_live_id(text: str) -> str:
    """从完整链接 / live.douyin.com/123 / 纯数字房间号中提取数字直播间号。"""
    raw = (text or "").strip()
    if not raw:
        return ""
    if raw.isdigit():
        return raw
    m = re.search(r"(?:live\.douyin\.com/|[?&](?:web_rid|room_id)=|/live/)(\d{6,})", raw)
    if m:
        return m.group(1)
    # 兜底：整段链接里只出现一组 6 位以上数字时也接受
    nums = re.findall(r"\d{6,}", raw)
    if len(nums) == 1:
        return nums[0]
    return ""


def normalize_room_url(text: str) -> str:
    """规范化直播间地址，返回规范链接；无法识别则返回空串。"""
    rid = extract_live_id(text)
    return f"https://live.douyin.com/{rid}" if rid else ""


def _clean_anchor(title: str) -> str:
    s = re.sub(r"\s*[-_–—]\s*抖音直播.*$", "", (title or "").strip())
    s = re.sub(r"的抖音直播间.*$", "", s).strip()
    return s or "直播间"


def _random_str(length: int = 182) -> str:
    alphabet = string.ascii_letters + string.digits + "-_"
    return "".join(random.choice(alphabet) for _ in range(length))


# ---------------------------- 极简 protobuf 解码 ----------------------------
def _read_varint(data: bytes, i: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        if i >= len(data):
            raise ValueError("varint 越界")
        b = data[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, i
        shift += 7
        if shift > 70:
            raise ValueError("varint 过长")


def _parse_fields(data: bytes):
    """把 protobuf 字节流拆成 [(field_no, wire_type, value), ...]。"""
    i = 0
    n = len(data)
    out = []
    while i < n:
        key, i = _read_varint(data, i)
        field_no, wire_type = key >> 3, key & 0x7
        if wire_type == 0:
            val, i = _read_varint(data, i)
        elif wire_type == 1:
            val = data[i:i + 8]
            i += 8
        elif wire_type == 2:
            length, i = _read_varint(data, i)
            val = data[i:i + length]
            i += length
        elif wire_type == 5:
            val = data[i:i + 4]
            i += 4
        else:
            break
        out.append((field_no, wire_type, val))
    return out


def _encode_varint(value: int) -> bytes:
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        if value:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _encode_bytes(field_no: int, payload: bytes) -> bytes:
    return _encode_varint((field_no << 3) | 2) + _encode_varint(len(payload)) + payload


def _decode_push_frame(data: bytes) -> dict:
    frame = {"log_id": 0, "payload_type": "", "payload": b""}
    for field_no, wire_type, val in _parse_fields(data):
        if field_no == 2 and wire_type == 0:
            frame["log_id"] = int(val)
        elif field_no == 7 and wire_type == 2:
            frame["payload_type"] = bytes(val).decode("utf-8", "replace")
        elif field_no == 8 and wire_type == 2:
            frame["payload"] = bytes(val)
    return frame


def _decode_response(data: bytes) -> dict:
    result = {"messages": [], "internal_ext": "", "need_ack": False}
    for field_no, wire_type, val in _parse_fields(data):
        if field_no == 1 and wire_type == 2:
            result["messages"].append(_decode_message(bytes(val)))
        elif field_no == 5 and wire_type == 2:
            result["internal_ext"] = bytes(val).decode("utf-8", "replace")
        elif field_no == 9 and wire_type == 0:
            result["need_ack"] = bool(val)
    return result


def _decode_message(data: bytes) -> dict:
    msg = {"method": "", "payload": b""}
    for field_no, wire_type, val in _parse_fields(data):
        if field_no == 1 and wire_type == 2:
            msg["method"] = bytes(val).decode("utf-8", "replace")
        elif field_no == 2 and wire_type == 2:
            msg["payload"] = bytes(val)
    return msg


def _decode_chat_message(data: bytes) -> dict:
    out = {"nickname": "", "content": "", "user_id": ""}
    for field_no, wire_type, val in _parse_fields(data):
        if field_no == 2 and wire_type == 2:
            for uf, uw, uv in _parse_fields(bytes(val)):
                if uf == 3 and uw == 2:
                    out["nickname"] = bytes(uv).decode("utf-8", "replace")
                elif uf == 1028 and uw == 2:
                    out["user_id"] = bytes(uv).decode("utf-8", "replace")
                elif uf == 1 and uw == 0 and not out["user_id"]:
                    out["user_id"] = str(uv)
        elif field_no == 3 and wire_type == 2:
            out["content"] = bytes(val).decode("utf-8", "replace")
    return out


def _decode_control_status(data: bytes) -> int:
    for field_no, wire_type, val in _parse_fields(data):
        if field_no == 2 and wire_type == 0:
            return int(val)
    return 0


def _build_ack(log_id: int, internal_ext: str) -> bytes:
    return (
        _encode_varint((2 << 3) | 0) + _encode_varint(int(log_id))
        + _encode_bytes(7, b"ack")
        + _encode_bytes(8, internal_ext.encode("utf-8"))
    )


# ---------------------------- 签名 ----------------------------
def _generate_signature(wss: str) -> str:
    """用本地内置 webmssdk 脚本计算 WebSocket 签名（不联网、不登录）。"""
    global _SIGN_CTX
    params = (
        "live_id,aid,version_code,webcast_sdk_version,"
        "room_id,sub_room_id,sub_channel_id,did_rule,"
        "user_unique_id,device_platform,device_type,ac,identity"
    ).split(",")
    query = urllib.parse.urlparse(wss).query
    maps = {}
    for item in query.split("&"):
        if "=" in item:
            k, v = item.split("=", 1)
            maps[k] = v
        elif item:
            maps[item] = ""
    joined = ",".join(f"{p}={maps.get(p, '')}" for p in params)
    md5_param = hashlib.md5(joined.encode("utf-8")).hexdigest()
    with _SIGN_LOCK:
        if _SIGN_CTX is None:
            from py_mini_racer import MiniRacer

            sign_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sign.js")
            with open(sign_path, "r", encoding="utf-8") as fh:
                script = fh.read()
            ctx = MiniRacer()
            ctx.eval(script)
            _SIGN_CTX = ctx
        return str(_SIGN_CTX.call("get_sign", md5_param))


# ---------------------------- 直播间解析 ----------------------------
def _http_get(url: str, cookie: str = "", timeout: float = 12.0) -> tuple[str, list[str]]:
    headers = {
        "User-Agent": _USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": _LIVE_HOST,
    }
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", "replace")
        set_cookies = resp.headers.get_all("Set-Cookie") or []
        return body, set_cookies


def resolve_room(live_id: str) -> tuple[str, str, str]:
    """解析直播间：返回 (内部 room_id, 匿名 ttwid, 主播名)。失败抛 RuntimeError（中文原因）。"""
    ttwid = ""
    try:
        _, cookies = _http_get(_LIVE_HOST)
        for c in cookies:
            m = re.search(r"ttwid=([^;,\s]+)", c)
            if m:
                ttwid = m.group(1)
                break
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"无法访问抖音直播（{exc}）") from exc
    if not ttwid:
        raise RuntimeError("未能获取匿名访问凭证（ttwid），请检查网络后重试")

    url = _LIVE_HOST + live_id
    cookie = f"ttwid={ttwid}; msToken={_random_str()}; __ac_nonce=0123407cc00a9e438deb4"
    try:
        html, _ = _http_get(url, cookie=cookie)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"打开直播间失败（{exc}）") from exc

    room_id = ""
    for pattern in (r'roomId\\":\\"(\d+)\\"', r'roomId"\s*:\s*"(\d+)"', r'roomId\\?":\\?"(\d+)'):
        m = re.search(pattern, html)
        if m:
            room_id = m.group(1)
            break
    if not room_id:
        if "直播已结束" in html or "已下播" in html:
            raise RuntimeError("该直播间当前未开播或已下播")
        raise RuntimeError("未在直播间页面找到房间信息（请确认直播间地址正确且正在开播）")

    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if m:
        title = _clean_anchor(re.sub(r"\s+", " ", m.group(1)).strip())
    if not title:
        for pattern in (r'nickname\\":\\"([^"\\]{1,40})', r'"nickname"\s*:\s*"([^"]{1,40})"'):
            for cand in re.findall(pattern, html)[:8]:
                cand = cand.strip()
                if cand and not cand.startswith("$"):
                    title = cand
                    break
            if title:
                break
    return room_id, ttwid, title or "直播间"


class DouyinWebSource(BaseDanmuSource):
    """免登录抖音直播弹幕源：后台线程直连 WebSocket，断线自动重连。"""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._ws_lock = threading.Lock()
        self._ws = None
        self._room_url = ""

    # ---------- 生命周期 ----------
    def start(self, url: str = "", cookie: str = "", port: int = 9611, **kwargs) -> None:
        self._stop_silent()
        live_id = extract_live_id(url)
        if not live_id:
            self.state.emit({"connected": False, "mode": "web", "text": "未填写或无法识别直播间地址"})
            self.note.emit("网页弹幕未启动：请填写抖音直播间链接（如 https://live.douyin.com/房间号）或纯数字房间号。")
            return
        self._room_url = f"https://live.douyin.com/{live_id}"
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, args=(live_id,), name="douyin-live-ws", daemon=True,
        )
        self._thread.start()

    def _stop_silent(self) -> None:
        """停掉当前线程/连接，不发状态信号（start() 重连时用）。"""
        self._stop.set()
        self._close_ws()
        th = self._thread
        if th is not None and th.is_alive() and th is not threading.current_thread():
            th.join(timeout=4)
        self._thread = None

    def stop(self) -> None:
        was = self._thread is not None
        self._stop_silent()
        if was:
            try:
                self.state.emit({"connected": False, "mode": "web", "text": "网页弹幕已断开"})
            except Exception:
                pass

    def _close_ws(self) -> None:
        with self._ws_lock:
            ws = self._ws
            self._ws = None
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass

    # ---------- 后台线程 ----------
    def _run(self, live_id: str) -> None:
        import websocket

        failures = 0
        while not self._stop.is_set():
            ws = None
            try:
                self.note.emit(f"网页弹幕：正在解析直播间 {self._room_url}（免登录）…")
                self.state.emit({"connected": True, "mode": "web", "text": "正在解析直播间…"})
                room_id, ttwid, anchor = resolve_room(live_id)
                wss = _WSS_BASE.format(room_id=room_id)
                signature = _generate_signature(wss)
                wss += f"&signature={signature}"
                self.note.emit(f"网页弹幕：直播间「{anchor}」解析成功，正在连接弹幕通道…")
                self.state.emit({"connected": True, "mode": "web", "text": f"正在连接：{anchor}…"})

                ws = websocket.create_connection(
                    wss,
                    header={"cookie": f"ttwid={ttwid}", "user-agent": _USER_AGENT},
                    timeout=15,
                    suppress_origin=True,
                )
                ws.settimeout(1.0)
                with self._ws_lock:
                    self._ws = ws
                failures = 0
                connected_at = time.time()
                self.state.emit({"connected": True, "mode": "web", "text": f"已连接：{anchor}（免登录）"})
                self.note.emit(f"网页弹幕已连接：{anchor}（免登录直连，等待弹幕…）")

                last_hb = time.time()
                while not self._stop.is_set():
                    # 5 秒心跳（与网页端协议一致，作为 PING 帧发送）
                    if time.time() - last_hb >= 5.0:
                        ws.send(_encode_bytes(7, b"hb"), opcode=websocket.ABNF.OPCODE_PING)
                        last_hb = time.time()
                    if time.time() - connected_at > 6 * 3600:
                        self.note.emit("网页弹幕已连续运行 6 小时，自动重连以保持稳定。")
                        break
                    try:
                        raw = ws.recv()
                    except websocket.WebSocketTimeoutException:
                        continue
                    if not raw:
                        continue
                    if isinstance(raw, str):
                        raw = raw.encode("utf-8")
                    try:
                        frame = _decode_push_frame(raw)
                        if frame["payload_type"] != "msg" or not frame["payload"]:
                            continue
                        payload = frame["payload"]
                        if payload[:2] == b"\x1f\x8b":
                            payload = gzip.decompress(payload)
                        response = _decode_response(payload)
                        if response["need_ack"] and response["internal_ext"]:
                            try:
                                if ws is not None:
                                    ws.send(
                                        _build_ack(frame["log_id"], response["internal_ext"]),
                                        opcode=websocket.ABNF.OPCODE_BINARY,
                                    )
                            except Exception:
                                pass
                        ended = False
                        for msg in response["messages"]:
                            method = msg["method"]
                            if method == "WebcastChatMessage":
                                chat = _decode_chat_message(msg["payload"])
                                nick = (chat["nickname"] or "").strip()
                                content = (chat["content"] or "").strip()
                                if not nick or not content:
                                    continue
                                self.message.emit(
                                    DanmuMessage(
                                        nickname=nick,
                                        content=content,
                                        user_id=f"douyin:{chat['user_id'] or nick}",
                                        kind="chat",
                                    ).to_dict()
                                )
                            elif method == "WebcastControlMessage":
                                if _decode_control_status(msg["payload"]) == 3:
                                    ended = True
                        if ended:
                            self.note.emit("网页弹幕：直播间已下播，弹幕通道停止。")
                            self.state.emit({"connected": False, "mode": "web", "text": "直播间已下播"})
                            self._close_ws()
                            return
                    except Exception:
                        # 单条消息解析失败不影响整条连接
                        continue
            except Exception as exc:  # noqa: BLE001
                if self._stop.is_set():
                    break
                failures += 1
                msg = str(exc).strip() or exc.__class__.__name__
                if failures >= 3:
                    self.note.emit(f"网页弹幕连接失败（已重试 {failures} 次）：{msg}")
                    self.state.emit({"connected": False, "mode": "web", "text": "网页弹幕连接失败"})
                    return
                self.note.emit(f"网页弹幕连接中断，3 秒后重试（第 {failures}/3 次）：{msg}")
                self.state.emit({"connected": True, "mode": "web", "text": "连接中断，正在重试…"})
                self._stop.wait(3.0)
            finally:
                self._close_ws()
        # 正常停止时由 stop() 统一发出「网页弹幕已断开」，这里不重复发。