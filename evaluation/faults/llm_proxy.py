#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fault gym 的 LLM API 扰动代理（design D1：API 扰动经本地 HTTP 代理注入，不改源码）。

被测 subject 的 LLM 流量经本代理转发到上游；代理按注入规则改写上游响应实现
三类 API 层扰动（研究稿 L3 表：crash / omission / value，作用于 content 与
tool_call 字段）：

- ``crash``：不回包直接断连（连接级故障，subject 侧表现为连接异常）；
- ``omission``：200 形态下抹除内容——``drop: content|tool_call|both``；
- ``value``：200 形态下篡改值——``target: content``（截断到 ``truncate_chars``）
  或 ``target: tool_call``（把第一个 tool call 的 ``arg`` 参数改写为 ``value``）。

规则形态::

    {"fault": "crash", "from_request": 2, "params": {"latency_ms": 0}}

``from_request``（默认 1）= 从第 N 个请求起生效（请求序号 1 基），支持让首请求
走通、后续请求开始故障的「瞬断」谱式。``latency_ms`` 为可选注入延迟，计入代理
开销（design Risk：代理引入延迟影响 wallclock → 记录并在指标中扣除）。

响应形态自动识别 OpenAI（``choices[0].message``）与 Anthropic（``content[]``）
两族；不识别的形态不改写、如实记 ``applied=false``——触发校验（AgentChaos）
只认真正落到 payload 的改写，不认「请求经过了代理」。

代理开销（请求数 / 注故障数 / 直通数 / 注入延迟累计 / 字节数）由
:meth:`FaultedLLMProxy.overhead` 汇出，随运行记录落盘。

零第三方依赖（stdlib ``http.server`` / ``urllib``），可独立导入。
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROXY_FAULTS = ("crash", "omission", "value")

# hop-by-hop 头不转发（RFC 2616 §13.5.1）；Host 由 urllib 按上游重算
_HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}


class _ProxyState:
    """代理记账（线程安全；ThreadingHTTPServer 并发回包）。"""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.seq = 0
        self.requests = 0
        self.faulted_requests = 0
        self.passthrough_requests = 0
        self.upstream_errors = 0
        self.added_latency_ms_total = 0.0
        self.bytes_in = 0
        self.bytes_out = 0
        self.apply_log: list = []

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "requests": self.requests,
                "faulted_requests": self.faulted_requests,
                "passthrough_requests": self.passthrough_requests,
                "upstream_errors": self.upstream_errors,
                "added_latency_ms_total": round(self.added_latency_ms_total, 1),
                "bytes_in": self.bytes_in,
                "bytes_out": self.bytes_out,
            }


def _mutate_payload(payload: dict, fault: str, params: dict) -> tuple[bool, str]:
    """按规则改写一个上游响应 payload。返回 ``(是否真正改动, 改写说明)``。

    只认 OpenAI / Anthropic 两族形态；不识别形态不改写（返回 False），由
    触发校验如实判 untriggered——「200 但形态陌生」不冒充触发。
    """
    message = None  # OpenAI: choices[0].message
    anthropic = None
    if isinstance(payload.get("choices"), list) and payload["choices"]:
        message = payload["choices"][0].get("message")
        if not isinstance(message, dict):
            message = None
    elif isinstance(payload.get("content"), list):
        anthropic = payload

    if message is None and anthropic is None:
        return False, "unknown payload shape（非 OpenAI/Anthropic 形态，不改写）"

    def _openai_tool_calls():
        tcs = message.get("tool_calls")
        return tcs if isinstance(tcs, list) else []

    def _anthropic_tool_uses():
        return [b for b in anthropic["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]

    def _anthropic_texts():
        return [b for b in anthropic["content"] if isinstance(b, dict) and b.get("type") == "text"]

    if fault == "omission":
        drop = params.get("drop", "both")
        changed = False
        if drop in ("content", "both"):
            if message is not None and message.get("content"):
                message["content"] = ""
                changed = True
            if anthropic is not None:
                texts = _anthropic_texts()
                for b in texts:
                    if b.get("text"):
                        b["text"] = ""
                        changed = True
        if drop in ("tool_call", "both"):
            if message is not None and _openai_tool_calls():
                message["tool_calls"] = []
                changed = True
            if anthropic is not None and _anthropic_tool_uses():
                anthropic["content"] = [b for b in anthropic["content"]
                                        if not (isinstance(b, dict) and b.get("type") == "tool_use")]
                changed = True
        return changed, f"omission drop={drop}"

    if fault == "value":
        target = params.get("target", "content")
        if target == "content":
            n = int(params.get("truncate_chars", 0))
            if message is not None:
                content = message.get("content")
                if isinstance(content, str) and len(content) > n:
                    message["content"] = content[:n]
                    return True, f"value truncate content -> {n} chars"
            if anthropic is not None:
                changed = False
                for b in _anthropic_texts():
                    if isinstance(b.get("text"), str) and len(b["text"]) > n:
                        b["text"] = b["text"][:n]
                        changed = True
                if changed:
                    return True, f"value truncate anthropic text -> {n} chars"
            return False, "value content 截断未落（无更长文本）"
        if target == "tool_call":
            arg = params.get("arg")
            if not arg:
                return False, "value tool_call 缺 params.arg"
            if message is not None:
                tcs = _openai_tool_calls()
                if tcs:
                    fn = tcs[0].get("function") or {}
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except (ValueError, TypeError):
                        args = {}
                    args[arg] = params.get("value")
                    fn["arguments"] = json.dumps(args, ensure_ascii=False)
                    tcs[0]["function"] = fn
                    return True, f"value tamper openai tool_call arg {arg!r}"
            if anthropic is not None:
                uses = _anthropic_tool_uses()
                if uses:
                    uses[0].setdefault("input", {})[arg] = params.get("value")
                    return True, f"value tamper anthropic tool_use input {arg!r}"
            return False, "value tool_call 篡改未落（无 tool call）"
        return False, f"value target 未知: {target!r}"

    return False, f"payload 层不支持 fault={fault!r}（crash 是连接级故障）"


class FaultedLLMProxy:
    """本地 HTTP 代理：subject 流量经此转发上游并按规则注入 API 层扰动。"""

    def __init__(self, upstream_url: str, rules: list, host: str = "127.0.0.1", port: int = 0):
        if not upstream_url:
            raise ValueError("upstream_url 必填（如 https://api.example.com）")
        for rule in rules or []:
            if rule.get("fault") not in PROXY_FAULTS:
                raise ValueError(f"规则 fault 非法: {rule.get('fault')!r}（允许 {PROXY_FAULTS}）")
        self.upstream_url = upstream_url.rstrip("/")
        self.rules = [dict(r) for r in (rules or [])]
        self.state = _ProxyState()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._host = host
        self._port = port
        self._started_at: float | None = None
        self._stopped_at: float | None = None

    # ── 生命周期 ──────────────────────────────────────────────
    def start(self) -> int:
        """启动代理（幂等），返回实际绑定端口。"""
        if self._server is not None:
            return self.port
        proxy = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):  # 静默默认 stderr 访问日志
                pass

            def _read_body(self) -> bytes:
                length = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(length) if length > 0 else b""

            def _fault_decision(self) -> tuple[dict | None, int]:
                with proxy.state.lock:
                    proxy.state.seq += 1
                    seq = proxy.state.seq
                for rule in proxy.rules:
                    if seq >= int(rule.get("from_request", 1)):
                        return rule, seq
                return None, seq

            def _record(self, entry: dict) -> None:
                with proxy.state.lock:
                    proxy.state.apply_log.append(entry)
                    proxy.state.requests += 1
                    proxy.state.bytes_in += entry.get("bytes_in", 0)
                    if entry.get("applied"):
                        proxy.state.faulted_requests += 1
                    elif entry.get("kind") == "passthrough":
                        proxy.state.passthrough_requests += 1
                    elif entry.get("kind") == "upstream_error":
                        proxy.state.upstream_errors += 1
                    proxy.state.bytes_out += entry.get("bytes_out", 0)
                    proxy.state.added_latency_ms_total += entry.get("latency_ms", 0.0)

            def _handle(self, method: str) -> None:
                body = self._read_body()
                rule, seq = self._fault_decision()
                base_entry = {"seq": seq, "method": method, "path": self.path,
                              "bytes_in": len(body)}
                if rule is None:
                    entry = self._forward(method, body, base_entry)
                    self._record(entry)
                    return
                fault = rule["fault"]
                params = rule.get("params") or {}
                latency_ms = float(params.get("latency_ms") or 0)
                if latency_ms > 0:
                    time.sleep(latency_ms / 1000.0)
                if fault == "crash":
                    # 连接级 crash：吞掉请求体后不回包直接断连
                    self.close_connection = True
                    self._record({**base_entry, "fault": fault, "applied": True,
                                  "detail": "connection dropped without response",
                                  "latency_ms": latency_ms, "bytes_out": 0})
                    try:
                        self.connection.close()
                    except OSError:
                        pass
                    return
                entry = self._forward(method, body, base_entry, rule=rule,
                                      latency_ms=latency_ms)
                self._record(entry)

            def _forward(self, method: str, body: bytes, base_entry: dict,
                         rule: dict | None = None, latency_ms: float = 0.0) -> dict:
                headers = {k: v for k, v in self.headers.items()
                           if k.lower() not in _HOP_HEADERS}
                req = urllib.request.Request(proxy.upstream_url + self.path,
                                             data=body if body else None,
                                             headers=headers, method=method)
                try:
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        payload_bytes = resp.read()
                        status = resp.status
                        resp_headers = dict(resp.headers)
                except (urllib.error.URLError, OSError, TimeoutError) as e:
                    return {**base_entry, "kind": "upstream_error", "applied": False,
                            "detail": f"upstream 不可达: {e}", "latency_ms": latency_ms,
                            "bytes_out": 0}
                entry = {**base_entry, "fault": rule["fault"] if rule else None,
                         "latency_ms": latency_ms, "bytes_out": len(payload_bytes)}
                if rule is None:
                    entry.update({"kind": "passthrough", "applied": False,
                                  "status": status})
                else:
                    params = rule.get("params") or {}
                    try:
                        payload = json.loads(payload_bytes.decode("utf-8"))
                    except (ValueError, UnicodeDecodeError):
                        entry.update({"kind": "fault", "applied": False,
                                      "status": status,
                                      "detail": "响应非 JSON，不改写"})
                        self._send(status, resp_headers, payload_bytes)
                        return entry
                    applied, detail = _mutate_payload(payload, rule["fault"], params)
                    out = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    entry.update({"kind": "fault", "applied": applied,
                                  "detail": detail, "status": status})
                    payload_bytes = out
                    entry["bytes_out"] = len(payload_bytes)
                self._send(status, resp_headers, payload_bytes)
                return entry

            def _send(self, status: int, headers: dict, payload: bytes) -> None:
                headers = dict(headers)
                headers["Content-Length"] = str(len(payload))
                headers.pop("Transfer-Encoding", None)
                self.send_response(status)
                for k, v in headers.items():
                    if k.lower() not in _HOP_HEADERS and k.lower() != "content-length":
                        self.send_header(k, v)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_POST(self):  # noqa: N802（http.server 命名约定）
                self._handle("POST")

            def do_GET(self):  # noqa: N802
                self._handle("GET")

        self._server = ThreadingHTTPServer((self._host, self._port), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        daemon=True, name="fault-gym-llm-proxy")
        self._started_at = time.monotonic()
        self._thread.start()
        return self.port

    @property
    def port(self) -> int:
        if self._server is None:
            raise RuntimeError("proxy 未启动")
        return self._server.server_address[1]

    @property
    def url(self) -> str:
        return f"http://{self._host}:{self.port}"

    def stop(self) -> None:
        if self._server is None:
            return
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=10)
        self._server = None
        self._thread = None
        self._stopped_at = time.monotonic()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    # ── 触发校验与开销（AgentChaos：只认真正落地的改写） ──────────
    def triggered(self) -> bool:
        """是否存在至少一次真正落到连接/payload 的注入（触发校验依据）。"""
        with self.state.lock:
            return any(e.get("applied") for e in self.state.apply_log)

    def apply_log(self) -> list:
        with self.state.lock:
            return [dict(e) for e in self.state.apply_log]

    def overhead(self) -> dict:
        """代理开销汇总（随运行记录落盘，指标侧扣除注入延迟）。"""
        snap = self.state.snapshot()
        snap["url"] = self.url if self._server is not None else None
        snap["upstream"] = self.upstream_url
        if self._started_at is not None:
            end = self._stopped_at if self._stopped_at is not None else time.monotonic()
            snap["active_seconds"] = round(end - self._started_at, 3)
        return snap
