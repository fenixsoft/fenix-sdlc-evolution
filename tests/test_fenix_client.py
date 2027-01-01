"""tests/test_fenix_client.py — fenix 客户端契约用例（SPEC add-pace-acceptance-and-robot-maintainer T2.1）。

锁定契约（capability spec「契约」场景 + fenix API 参考文档 evolution 段）：
- items：GET /api/evolution/items?project= → {"items": [...]}，摘要字段
  id / project / status / has_draft / spec_name / doc_source / verdict 等
  与参考文档一致；--project 过滤参数照传；
- draft：GET /api/evolution/draft?item_id=&doc= → {"found", "content"}；
  doc 白名单客户端先行校验（proposal|design|tasks|spec）；
- accept / reject：POST 请求体 {item_id, ...}、Content-Type application/json，
  响应成败由 ok 字段表达；写操作须显式 --live（缺省 dry-run 零 POST，D2）；
- 错误路径：未知条目 404 → 退出码 1；传输层连接失败 → 退出码 1。

mock server：用例内起 ThreadingHTTPServer（127.0.0.1 随机端口），按参考文档
字段实现四个端点并记录全部请求（方法 / 路径 / query / body），供断言请求体
契约与 POST 计数。夹具不触任何真实 fenix 实例。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

# ── mock fenix（按 API 参考文档字段实现）─────────────────────────────────────

ITEMS = [
    {"id": "evo-2026-12-31-001", "project": "fenix", "date_section": "2026-12-31",
     "section": "improvements", "title": "收紧 verify 门 fail-closed 语义",
     "verdict": "worth_spec", "status": "pending", "has_draft": True,
     "spec_name": None, "doc_source": "draft",
     "created_at": "2026-12-31T10:00:00+08:00", "decided_at": None},
    {"id": "evo-2026-12-30-002", "project": "other", "date_section": "2026-12-30",
     "section": "improvements", "title": "日志轮转降噪",
     "verdict": "worth_spec", "status": "pending", "has_draft": True,
     "spec_name": None, "doc_source": "draft",
     "created_at": "2026-12-30T10:00:00+08:00", "decided_at": None},
    {"id": "evo-2026-12-29-003", "project": "fenix", "date_section": "2026-12-29",
     "section": "improvements", "title": "已接受条目",
     "verdict": "worth_spec", "status": "accepted", "has_draft": False,
     "spec_name": "fix-log-rotation", "doc_source": "spec",
     "created_at": "2026-12-29T10:00:00+08:00", "decided_at": "2026-12-29T12:00:00+08:00"},
]

DRAFT_PROPOSAL = "# proposal\n\n候选草稿正文……\n\n## Prediction\n\n```yaml\nmetric: first_pass_rate\ndirection: up\n```\n"

DOC_WHITELIST = ("proposal", "design", "tasks", "spec")


def make_handler(store):
    """构造绑定记录字典 store 的 mock handler（items/draft/accept/reject 四端点）。"""

    class MockFenixHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _json(self, code, payload):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):  # 静默访问日志
            pass

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            store["requests"].append({"method": "GET", "path": u.path, "query": self.path})
            if u.path == "/api/evolution/items":
                project = (q.get("project") or [None])[0]
                rows = [i for i in store["items"]
                        if project is None or i["project"] == project]
                self._json(200, {"items": rows})
            elif u.path == "/api/evolution/draft":
                item_id = (q.get("item_id") or [None])[0]
                doc = (q.get("doc") or [None])[0]
                if not item_id:
                    self._json(400, {"error": "缺少 item_id 参数"})
                    return
                if not doc:
                    self._json(400, {"error": "缺少 doc 参数（proposal|design|tasks|spec）"})
                    return
                if doc not in DOC_WHITELIST:
                    self._json(400, {"error": f"非法 doc 参数（应为 proposal|design|tasks|spec）: {doc}"})
                    return
                if item_id not in {i["id"] for i in store["items"]}:
                    self._json(404, {"error": f"条目不存在: {item_id}"})
                    return
                content = store["drafts"].get((item_id, doc))
                if content is None:
                    self._json(200, {"found": False})
                else:
                    self._json(200, {"found": True, "content": content})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            u = urlparse(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8")
            store["requests"].append({
                "method": "POST", "path": u.path, "body": json.loads(raw) if raw else None,
                "content_type": self.headers.get("Content-Type")})
            if u.path not in ("/api/evolution/accept", "/api/evolution/reject"):
                self._json(404, {"error": "not found"})
                return
            try:
                body = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                self._json(400, {"error": "请求体须为 JSON"})
                return
            item_id = body.get("item_id")
            if not item_id:
                self._json(400, {"error": "缺少 item_id"})
                return
            if item_id not in {i["id"] for i in store["items"]}:
                self._json(404, {"error": f"条目不存在: {item_id}"})
                return
            store["posts"][u.path] = store["posts"].get(u.path, 0) + 1
            store["bodies"].setdefault(u.path, []).append(body)
            if u.path == "/api/evolution/accept":
                self._json(200, {"ok": True, "status": "accepted",
                                 "spec_name": f"spec-from-{item_id}"})
            else:
                self._json(200, {"ok": True, "status": "rejected"})

    return MockFenixHandler


@pytest.fixture
def mock_fenix():
    """起本地 mock fenix（随机端口），返回 base_url 与记录 store。"""
    store = {"items": ITEMS, "drafts": {("evo-2026-12-31-001", "proposal"): DRAFT_PROPOSAL},
             "posts": {}, "bodies": {}, "requests": []}
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", store
    finally:
        server.shutdown()
        server.server_close()


def _run(run_cli, base_url, *args):
    return run_cli("fenix_client.py", "--base-url", base_url, *args)


# ── items ─────────────────────────────────────────────────────────────────────

def test_items_parses_reference_doc_fields(run_cli, mock_fenix):
    base_url, store = mock_fenix
    p = _run(run_cli, base_url, "items")
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    rows = payload["items"]
    assert len(rows) == 3, "mock 全量 3 条"
    # 契约：摘要字段与 API 参考文档一致（逐字段存在性）
    required = {"id", "project", "date_section", "section", "title", "verdict",
                "status", "has_draft", "spec_name", "doc_source", "created_at",
                "decided_at"}
    for row in rows:
        assert required <= set(row), f"items 摘要缺字段: {required - set(row)}"
    assert any(r["id"] == "evo-2026-12-31-001" and r["status"] == "pending"
               and r["has_draft"] and r["doc_source"] == "draft" for r in rows)


def test_items_project_filter_passes_query(run_cli, mock_fenix):
    base_url, store = mock_fenix
    p = _run(run_cli, base_url, "items", "--project", "fenix")
    assert p.returncode == 0
    rows = json.loads(p.stdout)["items"]
    assert {r["project"] for r in rows} == {"fenix"}
    assert any("project=fenix" in r["query"] for r in store["requests"]), \
        "project 过滤须以 query 参数透传"


def test_items_out_file(run_cli, mock_fenix, iso_dir):
    base_url, _ = mock_fenix
    out = iso_dir / "items.json"
    p = _run(run_cli, base_url, "items", "--out", str(out))
    assert p.returncode == 0
    assert json.loads(out.read_text(encoding="utf-8"))["items"]


# ── draft ─────────────────────────────────────────────────────────────────────

def test_draft_found_content(run_cli, mock_fenix):
    base_url, _ = mock_fenix
    p = _run(run_cli, base_url, "draft", "--item-id", "evo-2026-12-31-001",
             "--doc", "proposal")
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    assert payload == {"found": True, "content": DRAFT_PROPOSAL}


def test_draft_missing_doc_file_found_false(run_cli, mock_fenix):
    base_url, _ = mock_fenix
    p = _run(run_cli, base_url, "draft", "--item-id", "evo-2026-12-31-001",
             "--doc", "design")
    assert p.returncode == 0
    assert json.loads(p.stdout) == {"found": False}


def test_draft_doc_whitelist_enforced_client_side(run_cli, mock_fenix):
    base_url, store = mock_fenix
    p = _run(run_cli, base_url, "draft", "--item-id", "x", "--doc", "../../etc/passwd")
    assert p.returncode == 2, "doc 非白名单须客户端先行拒绝（choices）"
    assert store["requests"] == [], "非法 doc 不得触达任何请求"


def test_draft_unknown_item_404_maps_exit1(run_cli, mock_fenix):
    base_url, _ = mock_fenix
    p = _run(run_cli, base_url, "draft", "--item-id", "no-such", "--doc", "proposal")
    assert p.returncode == 1, p.stderr
    assert "404" in p.stderr


# ── accept / reject（写端点）─────────────────────────────────────────────────

def test_accept_live_posts_reference_body(run_cli, mock_fenix):
    base_url, store = mock_fenix
    p = _run(run_cli, base_url, "accept", "--item-id", "evo-2026-12-31-001", "--live")
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    assert payload["ok"] is True and payload["status"] == "accepted"
    assert store["posts"].get("/api/evolution/accept") == 1
    body = store["bodies"]["/api/evolution/accept"][0]
    assert body == {"item_id": "evo-2026-12-31-001"}, \
        f"同步 accept 请求体须恰为 {{item_id}}，得到 {body}"
    assert store["requests"][-1]["content_type"] == "application/json"


def test_accept_async_and_start_after_body(run_cli, mock_fenix):
    base_url, store = mock_fenix
    p = _run(run_cli, base_url, "accept", "--item-id", "evo-2026-12-31-001",
             "--start-after", "2027-01-02T00:00:00Z", "--async", "--live")
    assert p.returncode == 0
    body = store["bodies"]["/api/evolution/accept"][0]
    assert body == {"item_id": "evo-2026-12-31-001",
                    "start_after": "2027-01-02T00:00:00Z", "async": True}


def test_reject_live_posts_item_id(run_cli, mock_fenix):
    base_url, store = mock_fenix
    p = _run(run_cli, base_url, "reject", "--item-id", "evo-2026-12-31-001", "--live")
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout) == {"ok": True, "status": "rejected"}
    assert store["posts"].get("/api/evolution/reject") == 1
    assert store["bodies"]["/api/evolution/reject"][0] == {"item_id": "evo-2026-12-31-001"}


def test_write_without_live_gate_no_post(run_cli, mock_fenix):
    """写操作缺 --live → 退出码 2 且零 POST（D2 显式写门）。"""
    base_url, store = mock_fenix
    for cmd in ("accept", "reject"):
        p = _run(run_cli, base_url, cmd, "--item-id", "evo-2026-12-31-001")
        assert p.returncode == 2, p.stderr
        assert "--live" in p.stderr
    assert store["posts"] == {}, "未加 --live 不得发出任何 POST"


def test_transport_failure_maps_exit1(run_cli):
    """连接不存在的端口 → 传输层失败退出码 1（不裸栈）。"""
    p = _run(run_cli, "http://127.0.0.1:9", "items")
    assert p.returncode == 1, p.stderr
    assert "fenix API" in p.stderr
