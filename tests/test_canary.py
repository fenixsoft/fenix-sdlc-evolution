"""tests/test_canary.py — canary.py 黑盒 CLI 契约用例（SPEC add-canary-release-gate 任务 1.2）。

锁定契约（capability spec「轮换」场景 + design D1 防火墙）：
- 分层抽样确定性（sample）：同池快照 + 同季度种子 → 成员清单逐项一致；
  层(来源×族/组)占比分配，各族格数差 ≤1；
- D1 防火墙：set.json 成员只含 ID 与哈希（content_sha256）及标记元数据，
  不含任务内容字段；
- 季度轮换（rotate）：集合规模不变、各族比例 ±1 格，轮出者标记
  ``released``（released_quarter + release_reason=rotate）；同季度重跑拒绝；
- 轮出标记（release）：--ids 标记 released，重复标记幂等；未知 ID 拒绝；
  set.json 重建须显式 --force；池不足建集拒绝。

夹具纪律：三源池 manifest 由用例在 tmp 自造（形态对齐 data/path2 /
l2a / l2b 真实 manifest），不触真实池与 evaluation/canary/set.json。
"""

from __future__ import annotations

import json
from collections import Counter

MEMBER_ALLOWED_KEYS = {"id", "source", "stratum", "content_sha256", "status",
                       "added_quarter", "released_quarter", "release_reason"}


def _make_pools(root, *, groups=("R", "A", "S"), per_group=10, extra=True):
    """三源池夹具：5 层等大（l1:R/A/S × 10 + l2a:library × 10 + l2b:api × 10，
    共 50 格）——层等大时「层间格数差 ≤1」与「rotate 比例 ±1」才可断言。"""
    entries = []
    for g in groups:
        for i in range(per_group):
            entries.append({"name": f"{g.lower()}-cell-{i:02d}", "group": g,
                            "patient": f"p-{g}-{i}" * 4,
                            "anchor_date": "2026-09-15T10:00:00+08:00"})
    l1 = root / "snapshot_manifest.json"
    l1.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    tasks = [{"task_id": f"l2a-fix-{i:02d}", "family": "library",
              "repo": "https://example.com/x.git", "base_commit": "a" * 40,
              "reference_commit": "b" * 40} for i in range(1, per_group + 1)]
    l2a = root / "l2a_manifest.json"
    l2a.write_text(json.dumps({"valid_count": per_group, "tasks": tasks},
                              ensure_ascii=False), encoding="utf-8")
    cards = [{"id": f"api-fix-{i:02d}", "family": "api", "tier": "low",
              "title": "夹具卡", "dir": f"data/l2b/cards/api-fix-{i:02d}"}
             for i in range(1, per_group + 1)]
    l2b = root / "l2b_manifest.json"
    l2b.write_text(json.dumps({"card_count": per_group, "cards": cards},
                              ensure_ascii=False), encoding="utf-8")
    return l1, l2a, l2b


def _pool_args(l1, l2a, l2b, set_path):
    return ["--l1-manifest", str(l1), "--l2a-manifest", str(l2a),
            "--l2b-manifest", str(l2b), "--set", str(set_path)]


def _sample(run_cli, pools, set_path, quarter="2026-Q1", size=20):
    l1, l2a, l2b = pools
    p = run_cli("canary.py", "sample", "--quarter", quarter, "--size", str(size),
                *_pool_args(l1, l2a, l2b, set_path))
    assert p.returncode == 0, p.stderr
    return p


def _load_set(set_path) -> dict:
    return json.loads(set_path.read_text(encoding="utf-8"))


def _active_strata(s: dict) -> dict:
    return dict(Counter(m["stratum"] for m in s["members"]
                        if m.get("status") != "released"))


# ── 分层抽样：确定性 + 分层 ─────────────────────────────────────────────────


def test_sample_deterministic_same_pool_and_quarter(run_cli, iso_dir):
    """同池快照 + 同季度两次 sample → 成员清单逐项一致（D5 确定性口径）。"""
    pools = _make_pools(iso_dir)
    _sample(run_cli, pools, iso_dir / "a" / "set.json", quarter="2026-Q1")
    _sample(run_cli, pools, iso_dir / "b" / "set.json", quarter="2026-Q1")
    a, b = _load_set(iso_dir / "a" / "set.json"), _load_set(iso_dir / "b" / "set.json")
    assert [m["id"] for m in a["members"]] == [m["id"] for m in b["members"]]
    assert a["seed_text"] == b["seed_text"]
    # 季度入种子：换季度种子文本必然不同（确定性本身可检验）
    _sample(run_cli, pools, iso_dir / "c" / "set.json", quarter="2026-Q2")
    c = _load_set(iso_dir / "c" / "set.json")
    assert c["seed_text"] != a["seed_text"]


def test_sample_stratified_family_counts_within_one(run_cli, iso_dir):
    """5 等大层（各 10 格）抽 20 → 每层 4 格，层间最大差 ≤1（分层占比）。"""
    pools = _make_pools(iso_dir)
    _sample(run_cli, pools, iso_dir / "set.json", quarter="2026-Q1", size=20)
    s = _load_set(iso_dir / "set.json")
    counts = _active_strata(s)
    assert sum(counts.values()) == 20
    assert set(counts) == {"l1:R", "l1:A", "l1:S", "l2a:library", "l2b:api"}
    assert max(counts.values()) - min(counts.values()) <= 1


# ── D1 防火墙：set.json 只含 ID 与哈希 ──────────────────────────────────────


def test_set_json_contains_only_ids_and_hashes(run_cli, iso_dir):
    """成员字段 ⊆ {ID, 源, 层, 内容哈希, 状态, 季度标记}——不含任务内容。"""
    pools = _make_pools(iso_dir)
    _sample(run_cli, pools, iso_dir / "set.json", quarter="2026-Q1", size=20)
    s = _load_set(iso_dir / "set.json")
    assert s["kind"] == "canary_set"
    assert len(s["members"]) == 20
    for m in s["members"]:
        assert set(m.keys()) <= MEMBER_ALLOWED_KEYS
        assert isinstance(m["id"], str) and m["id"]
        h = m["content_sha256"]
        assert len(h) == 64 and all(c in "0123456789abcdef" for c in h)
    # 池内容（patient 提交、任务描述等）不得入集
    blob = json.dumps(s, ensure_ascii=False)
    assert "p-R-0" not in blob and "https://example.com" not in blob


# ── 季度轮换：规模不变、族比例 ±1、轮出者标记 released ─────────────────────


def test_rotate_preserves_size_and_family_ratio(run_cli, iso_dir):
    """capability「轮换·规模不变」场景：30 格池 rotate 1/3 → 集合规模不变，
    各族比例 ±1 格，轮出者标记 released。"""
    pools = _make_pools(iso_dir)
    set_path = iso_dir / "set.json"
    _sample(run_cli, pools, set_path, quarter="2026-Q1", size=20)
    before = _active_strata(_load_set(set_path))
    p = run_cli("canary.py", "rotate", "--quarter", "2026-Q2",
                *_pool_args(*pools, set_path))
    assert p.returncode == 0, p.stderr
    s = _load_set(set_path)
    after = _active_strata(s)
    assert sum(after.values()) == sum(before.values()) == 20   # 规模不变
    for st, n in before.items():
        assert abs(after.get(st, 0) - n) <= 1, f"层 {st} 比例漂移 >1 格"
    released = [m for m in s["members"] if m.get("status") == "released"]
    assert released, "rotate 必须轮出成员"
    for m in released:
        assert m["released_quarter"] == "2026-Q2"
        assert m["release_reason"] == "rotate"


def test_rotate_refuses_same_quarter_and_missing_set(run_cli, iso_dir):
    """同季度重跑拒绝（轮换只指向新季度）；set.json 缺失拒绝（rc=1）。"""
    pools = _make_pools(iso_dir)
    set_path = iso_dir / "set.json"
    _sample(run_cli, pools, set_path, quarter="2026-Q1", size=20)
    p = run_cli("canary.py", "rotate", "--quarter", "2026-Q1",
                *_pool_args(*pools, set_path))
    assert p.returncode == 1
    p = run_cli("canary.py", "rotate", "--quarter", "2026-Q2",
                *_pool_args(*pools, iso_dir / "nope.json"))
    assert p.returncode == 1


# ── 轮出标记：release 子命令 ────────────────────────────────────────────────


def test_release_marks_ids_and_is_idempotent(run_cli, iso_dir):
    """release --ids 标记 released；重复标记幂等；未知 ID 拒绝（rc=1）。"""
    pools = _make_pools(iso_dir)
    set_path = iso_dir / "set.json"
    _sample(run_cli, pools, set_path, quarter="2026-Q1", size=20)
    target = _load_set(set_path)["members"][0]["id"]
    p = run_cli("canary.py", "release", "--ids", target, "--reason", "leak",
                "--quarter", "2026-Q2", *_pool_args(*pools, set_path))
    assert p.returncode == 0, p.stderr
    m = {x["id"]: x for x in _load_set(set_path)["members"]}[target]
    assert m["status"] == "released" and m["release_reason"] == "leak"
    p = run_cli("canary.py", "release", "--ids", f"{target},ghost-cell",
                *_pool_args(*pools, set_path))
    assert p.returncode == 1
    p = run_cli("canary.py", "release", "--ids", target, "--reason", "leak",
                *_pool_args(*pools, set_path))
    assert p.returncode == 0  # 幂等：已 released 重复标记不改写历史
    assert len([x for x in _load_set(set_path)["members"]
                if x["id"] == target and x["status"] == "released"]) == 1


# ── 建集守卫：覆盖须 --force；池不足拒绝 ───────────────────────────────────


def test_sample_refuses_overwrite_and_short_pool(run_cli, iso_dir):
    """既有 set.json 未带 --force 拒绝重建；池 < size 拒绝建集。"""
    pools = _make_pools(iso_dir)
    set_path = iso_dir / "set.json"
    _sample(run_cli, pools, set_path, quarter="2026-Q1", size=20)
    p = run_cli("canary.py", "sample", "--quarter", "2026-Q1", "--size", "20",
                *_pool_args(*pools, set_path))
    assert p.returncode == 1
    assert "--force" in p.stderr
    p = run_cli("canary.py", "sample", "--quarter", "2026-Q1", "--size", "20",
                "--force", *_pool_args(*pools, set_path))
    assert p.returncode == 0
    p = run_cli("canary.py", "sample", "--quarter", "2026-Q1", "--size", "99",
                *_pool_args(*pools, iso_dir / "short.json"))
    assert p.returncode == 1
    assert "池不足" in p.stderr


def test_bad_quarter_rejected(run_cli, iso_dir):
    """非法季度格式拒绝（rc=1，基架错误面）。"""
    pools = _make_pools(iso_dir)
    p = run_cli("canary.py", "sample", "--quarter", "2026Q1",
                *_pool_args(*pools, iso_dir / "set.json"))
    assert p.returncode == 1
