#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fenix HTTP API 客户端 —— 机器人维护者的既有外部接口通道（零核心纪律）。

SPEC: add-pace-acceptance-and-robot-maintainer（T2.1）。
契约源: fenix-harness docs/help/reference/18-api-reference.md（evolution 段）
与 core/dashboard/routes/evolution_routes.py（响应字段）：

  GET  /api/evolution/items?project=<可选>
       → {"items": [摘要...]}，摘要字段 id / project / date_section / section /
         title / verdict / status / has_draft / spec_name / doc_source /
         created_at / decided_at（created_at 倒序）。
  GET  /api/evolution/draft?item_id=<id>&doc=<proposal|design|tasks|spec>
       → {"found": bool, "content": str}；缺参 400；doc 非白名单 400；
         未知条目 404；草稿缺失 → 200 + found:false。
  POST /api/evolution/accept   body {item_id, start_after?, async?}
       → 同步 200 + {ok, status, spec_name}（状态不允许/提交失败也 200，
         成败由 ok 字段表达）；异步 200 + {queued: true, item_id}。
  POST /api/evolution/reject   body {item_id}
       → 200 + {ok, status}；缺参 400；未知条目 404。

零核心纪律：评测器对 fenix 的一切驱动走既有外部接口，不为评测新增 gates /
页面 / 端点；本客户端只读（items / draft）+ accept / reject 两个既有写端点。

CLI（写操作显式 --live 门，D2 纪律同机器人维护者）:
  python3 evaluation/fenix_client.py --base-url URL items [--project P] [--out f]
  python3 evaluation/fenix_client.py --base-url URL draft --item-id ID --doc proposal [--out f]
  python3 evaluation/fenix_client.py --base-url URL accept --item-id ID [--start-after TS] [--async] --live
  python3 evaluation/fenix_client.py --base-url URL reject --item-id ID --live

退出码：0 成功；1 API / 传输错误（FenixAPIError，stderr 含状态与摘要）；
2 用法错误（缺参 / 写操作未加 --live）。
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# 草稿文档白名单（与 fenix 端 EVOLUTION_DOC_WHITELIST 同口径；客户端先行校验）
DOC_WHITELIST = ("proposal", "design", "tasks", "spec")

DEFAULT_TIMEOUT_S = 30.0


class FenixAPIError(Exception):
    """fenix API 错误：HTTP 4xx/5xx（status=HTTP 码）或传输层失败（status=None）。"""

    def __init__(self, message: str, status=None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


class FenixClient:
    """fenix evolution API 客户端（纯 stdlib，无第三方依赖）。"""

    def __init__(self, base_url: str, timeout: float = DEFAULT_TIMEOUT_S):
        if not base_url:
            raise ValueError("base_url 不可为空")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # ── 传输层 ────────────────────────────────────────────────────────────────
    def _request(self, method: str, path: str, params: dict | None = None,
                 payload: dict | None = None) -> dict:
        query = ("?" + urllib.parse.urlencode(
            {k: v for k, v in (params or {}).items() if v is not None})) if params else ""
        url = f"{self.base_url}{path}{query}"
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001 —— 错误体读取失败不掩盖状态码
                pass
            raise FenixAPIError(f"fenix API HTTP {exc.code}（{method} {path}）: "
                                f"{body[:200]}", status=exc.code, body=body) from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise FenixAPIError(f"fenix API 连接失败（{method} {url}）: {exc}",
                                status=None) from exc

    # ── 只读端点 ──────────────────────────────────────────────────────────────
    def items(self, project: str | None = None) -> list:
        """GET /api/evolution/items —— 建议改进项摘要列表（created_at 倒序）。"""
        data = self._request("GET", "/api/evolution/items",
                             params={"project": project} if project else None)
        items = data.get("items")
        if not isinstance(items, list):
            raise FenixAPIError("items 响应缺 items 数组（契约不符）")
        return items

    def draft(self, item_id: str, doc: str) -> dict:
        """GET /api/evolution/draft —— 草稿文档内容。

        返回 {"found": bool, "content": str}；未知条目 / 参数缺失 → FenixAPIError。
        """
        if not item_id:
            raise ValueError("draft 须提供非空 item_id")
        if doc not in DOC_WHITELIST:
            raise ValueError(f"doc 须 ∈ {DOC_WHITELIST}，得到 {doc!r}")
        return self._request("GET", "/api/evolution/draft",
                             params={"item_id": item_id, "doc": doc})

    # ── 写端点（既有 accept/reject，不改 gates）──────────────────────────────
    def accept(self, item_id: str, start_after: str | None = None,
               async_mode: bool = False) -> dict:
        """POST /api/evolution/accept —— 接受条目（草稿移交 SPEC 流水线）。

        返回 200 响应体：同步 {ok, status, spec_name} / 异步 {queued, item_id}；
        状态不允许 / 提交失败同样是 200（成败看 ok 字段，由调用方解释）。
        """
        if not item_id:
            raise ValueError("accept 须提供非空 item_id")
        payload: dict = {"item_id": item_id}
        if start_after is not None:
            payload["start_after"] = start_after
        if async_mode:
            payload["async"] = True
        return self._request("POST", "/api/evolution/accept", payload=payload)

    def reject(self, item_id: str) -> dict:
        """POST /api/evolution/reject —— 拒绝条目。返回 {ok, status}。"""
        if not item_id:
            raise ValueError("reject 须提供非空 item_id")
        return self._request("POST", "/api/evolution/reject", payload={"item_id": item_id})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="fenix evolution API 客户端（items/draft/accept/reject；写操作须 --live）")
    ap.add_argument("--base-url", required=True, help="fenix dashboard 基址，如 http://127.0.0.1:8787")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S, help="请求超时秒数")
    sub = ap.add_subparsers(dest="command", required=True)

    p_items = sub.add_parser("items", help="GET /api/evolution/items")
    p_items.add_argument("--project", help="项目过滤")
    p_items.add_argument("--out", help="结果 JSON 落盘路径")

    p_draft = sub.add_parser("draft", help="GET /api/evolution/draft")
    p_draft.add_argument("--item-id", required=True)
    p_draft.add_argument("--doc", required=True, choices=list(DOC_WHITELIST))
    p_draft.add_argument("--out", help="结果 JSON 落盘路径")

    p_accept = sub.add_parser("accept", help="POST /api/evolution/accept（须 --live）")
    p_accept.add_argument("--item-id", required=True)
    p_accept.add_argument("--start-after", help="UTC ISO8601 定时拾取 / 'manual' 待激活")
    p_accept.add_argument("--async", dest="async_mode", action="store_true",
                          help="异步模式（200 + queued，经 accept-status 轮询终态）")
    p_accept.add_argument("--live", action="store_true", help="显式写门：缺省不发 POST")

    p_reject = sub.add_parser("reject", help="POST /api/evolution/reject（须 --live）")
    p_reject.add_argument("--item-id", required=True)
    p_reject.add_argument("--live", action="store_true", help="显式写门：缺省不发 POST")

    args = ap.parse_args(argv)
    try:
        client = FenixClient(args.base_url, timeout=args.timeout)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    if args.command in ("accept", "reject") and not args.live:
        print("写操作须显式 --live（D2 纪律：缺省 dry-run，不发 POST）", file=sys.stderr)
        return 2

    try:
        if args.command == "items":
            result = {"items": client.items(project=args.project)}
        elif args.command == "draft":
            result = client.draft(args.item_id, args.doc)
        elif args.command == "accept":
            result = client.accept(args.item_id, start_after=args.start_after,
                                   async_mode=args.async_mode)
        else:
            result = client.reject(args.item_id)
    except FenixAPIError as exc:
        print(f"fenix API 错误：{exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    out = getattr(args, "out", None)
    if out:
        Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
