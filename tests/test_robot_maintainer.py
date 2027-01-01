"""tests/test_robot_maintainer.py — 机器人维护者契约用例（SPEC add-pace-acceptance-and-robot-maintainer T3.1）。

锁定契约（capability spec「机器人维护者」两场景 + design D1-D4）：
- dry-run：对 mock fenix 返回 2 条 pending → 生成 2 张结果卡，mock 收到 0 次 POST；
- 缺 prediction：草稿无 `## Prediction` 围栏 → 不发 POST（dry-run 与 --live 均
  如此），结果卡标 unpredicted；
- 物化：无 git diff 围栏 → unmaterialized，不自动接受（零 POST）；
- --live：决策 commit → POST accept 一次；护栏否决 → POST reject 一次；
  no-commit（hold）→ 累积跨周期、不发 POST；
- 终态卡（accepted/unpredicted/unmaterialized）跳过重处理；
- prediction 解析 / diff 围栏提取 / 臂视图登记 / dev 子集确定性 / run_replay
  臂视图合并缝。

评测通道一律走 ``--eval-cmd`` 注入缝（tests/fixtures/robot_eval_stub.py 合成
序列），不触真实 dev 批次；夹具纪律：全部 mock + tmp 落点。
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

from test_fenix_client import make_handler  # 复用按 API 参考文档实现的 mock fenix

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = PROJECT_ROOT / "evaluation"
FIXTURES = PROJECT_ROOT / "tests" / "fixtures"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rm():
    return _load("robot_maintainer_under_test", EVAL_DIR / "robot_maintainer.py")


@pytest.fixture(scope="module")
def run_replay_mod():
    return _load("run_replay_under_test", EVAL_DIR / "run_replay.py")


# ── 夹具数据（prediction 零核心围栏 + 物化 diff 围栏）─────────────────────────

PROPOSAL_PRED = """# proposal

候选草稿正文。

## Prediction

```yaml
metric: first_pass_rate
direction: up
magnitude: "+3pp"
horizon: "next-eval-batch"
basis: "依据 2026-12-31 机制核查证据"
```
"""

PROPOSAL_NO_PRED = "# proposal\n\n没有预测段的草稿。\n"

DESIGN_DIFF = """# design

实现方式（物化围栏）：

```diff
diff --git a/core/example.py b/core/example.py
--- a/core/example.py
+++ b/core/example.py
@@ -1,1 +1,2 @@
-x = 1
+x = 2
```
"""

DESIGN_PLAIN = "# design\n\n实现描述，无 diff 围栏。\n"


def _item(item_id, *, project="fenix", status="pending"):
    return {"id": item_id, "project": project, "date_section": "2026-12-31",
            "section": "improvements", "title": f"evo 候选 {item_id}",
            "verdict": "worth_spec", "status": status, "has_draft": True,
            "spec_name": None, "doc_source": "draft",
            "created_at": "2026-12-31T10:00:00+08:00", "decided_at": None}


def _store(items, drafts):
    return {"items": items, "drafts": drafts, "posts": {}, "bodies": {},
            "requests": []}


@pytest.fixture
def mock_evo():
    """起本地 mock fenix；用例经 store 键定制条目与草稿。"""
    store = _store([], {})
    server = ThreadingHTTPServerForTests = None  # noqa: F841 —— 占位注释防误删
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
    import threading
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", store
    finally:
        server.shutdown()
        server.server_close()


def _predicted_pair():
    """两条 pending 且含草稿与 prediction 的条目（spec 场景 1 夹具）。"""
    items = [_item("evo-imp-001"), _item("evo-imp-002")]
    drafts = {("evo-imp-001", "proposal"): PROPOSAL_PRED,
              ("evo-imp-001", "design"): DESIGN_DIFF,
              ("evo-imp-002", "proposal"): PROPOSAL_PRED,
              ("evo-imp-002", "design"): DESIGN_DIFF}
    return items, drafts


def _run_maintainer(run_cli, base_url, tmp_results, tmp_workspace, mode_args,
                    stub_mode="improve", budget=60):
    eval_cmd = (f"python3 {FIXTURES / 'robot_eval_stub.py'} {{out}} {stub_mode}")
    return run_cli("robot_maintainer.py", "--base-url", base_url,
                   "--results-dir", str(tmp_results),
                   "--workspace", str(tmp_workspace),
                   "--eval-cmd", eval_cmd, "--budget", str(budget), *mode_args)


def _card(results_dir: Path, item_id: str) -> dict:
    return json.loads((results_dir / f"{item_id}.json").read_text(encoding="utf-8"))


# ── 场景 1：dry-run（2 条 pending → 2 张结果卡，0 次 POST）────────────────────

def test_dry_run_two_pending_two_cards_zero_post(run_cli, mock_evo, iso_dir):
    base_url, store = mock_evo
    items, drafts = _predicted_pair()
    store["items"], store["drafts"] = items, drafts
    results, workspace = iso_dir / "results", iso_dir / "workspace"
    p = _run_maintainer(run_cli, base_url, results, workspace, [])
    assert p.returncode == 0, p.stderr
    summary = json.loads(p.stdout)
    assert summary["pending_with_draft"] == 2
    assert len(summary["processed"]) == 2
    assert store["posts"] == {}, "dry-run 不得发出任何 POST"
    assert store["requests"], "只读 GET 照常发生"
    cards = sorted(results.glob("*.json"))
    assert len(cards) == 2, "2 条 pending 须生成 2 张结果卡"
    for c in cards:
        card = json.loads(c.read_text(encoding="utf-8"))
        assert card["schema"] == "robot-maintainer-card/1"
        assert card["status"] == "accepted" and card["mode"] == "dry-run"
        assert card["posted"] is False
        assert card["prediction"]["metric"] == "first_pass_rate"
        assert card["prediction"]["direction"] == "up"
        assert card["verified"] is True
        assert card["materialization"]["status"] == "materialized"
        assert card["decision"]["stage"] == "committed"
        assert card["decision"]["evidence_trace"], "结果卡须带证据轨迹"


# ── 场景 2：缺 prediction 不自动接受（dry-run 与 --live 均零 POST）────────────

def test_unpredicted_no_post_in_live_and_dry_run(run_cli, mock_evo, iso_dir):
    base_url, store = mock_evo
    store["items"] = [_item("evo-unpred-003")]
    store["drafts"] = {("evo-unpred-003", "proposal"): PROPOSAL_NO_PRED,
                       ("evo-unpred-003", "design"): DESIGN_DIFF}
    results, workspace = iso_dir / "results", iso_dir / "workspace"
    for mode_args in (["--live"], []):
        p = _run_maintainer(run_cli, base_url, results, workspace, mode_args)
        assert p.returncode == 0, p.stderr
        assert store["posts"] == {}, "缺 prediction 条目任何模式都不得 POST"
        card = _card(results, "evo-unpred-003")
        assert card["status"] == "unpredicted"
        assert card["prediction"] is None and card["verified"] is None


def test_unmaterialized_no_post_and_skipped(run_cli, mock_evo, iso_dir):
    base_url, store = mock_evo
    store["items"] = [_item("evo-nodiff-004")]
    store["drafts"] = {("evo-nodiff-004", "proposal"): PROPOSAL_PRED,
                       ("evo-nodiff-004", "design"): DESIGN_PLAIN}
    results, workspace = iso_dir / "results", iso_dir / "workspace"
    for mode_args in ([], ["--live"]):
        p = _run_maintainer(run_cli, base_url, results, workspace, mode_args)
        assert p.returncode == 0, p.stderr
        assert store["posts"] == {}, "不可物化条目不自动接受（零 POST）"
    card = _card(results, "evo-nodiff-004")
    assert card["status"] == "unmaterialized"
    assert card["materialization"]["status"] == "unmaterialized"
    assert card["materialization"]["reason"] == "no_git_diff_fence"


# ── --live 执行路径 ───────────────────────────────────────────────────────────

def test_live_commit_posts_accept_once(run_cli, mock_evo, iso_dir):
    base_url, store = mock_evo
    items, drafts = _predicted_pair()
    store["items"], store["drafts"] = items[:1], {k: v for k, v in drafts.items()
                                                  if k[0] == "evo-imp-001"}
    results, workspace = iso_dir / "results", iso_dir / "workspace"
    p = _run_maintainer(run_cli, base_url, results, workspace, ["--live"])
    assert p.returncode == 0, p.stderr
    assert store["posts"].get("/api/evolution/accept") == 1
    assert store["bodies"]["/api/evolution/accept"][0] == {"item_id": "evo-imp-001"}
    card = _card(results, "evo-imp-001")
    assert card["status"] == "accepted" and card["posted"] is True
    assert card["post_result"]["ok"] is True
    assert card["post_result"]["spec_name"] == "spec-from-evo-imp-001"
    # 终态卡跳过重处理：再跑一轮不新增 POST、不新增评测批次
    p = _run_maintainer(run_cli, base_url, results, workspace, [])
    assert p.returncode == 0
    assert store["posts"].get("/api/evolution/accept") == 1
    card = _card(results, "evo-imp-001")
    assert len(card["accumulated"]["eval_batches"]) == 1
    assert card["history"][-1]["note"] == "终态卡跳过重处理"


def test_live_guardrail_veto_posts_reject(run_cli, mock_evo, iso_dir):
    base_url, store = mock_evo
    store["items"] = [_item("evo-imp-001")]
    store["drafts"] = {("evo-imp-001", "proposal"): PROPOSAL_PRED,
                       ("evo-imp-001", "design"): DESIGN_DIFF}
    results, workspace = iso_dir / "results", iso_dir / "workspace"
    p = _run_maintainer(run_cli, base_url, results, workspace, ["--live"],
                        stub_mode="guard")
    assert p.returncode == 0, p.stderr
    assert store["posts"].get("/api/evolution/reject") == 1
    card = _card(results, "evo-imp-001")
    assert card["status"] == "rejected" and card["posted"] is True
    assert card["decision"]["stage"] == "guardrail_veto"
    assert card["decision"]["guardrails"]["violations"][0]["guardrail"] == "pseudo_fix_rate"


def test_hold_accumulates_across_cycles_without_post(run_cli, mock_evo, iso_dir):
    """零效应候选：hold 跨周期累积（预算内逐批追加），全程零 POST；预算耗尽后
    不再新增评测批次，e-process 直接复算仍 hold。"""
    base_url, store = mock_evo
    store["items"] = [_item("evo-flat-005")]
    store["drafts"] = {("evo-flat-005", "proposal"): PROPOSAL_PRED,
                       ("evo-flat-005", "design"): DESIGN_DIFF}
    results, workspace = iso_dir / "results", iso_dir / "workspace"
    for expected_batches in (1, 2):
        p = _run_maintainer(run_cli, base_url, results, workspace, [],
                            stub_mode="none", budget=60)
        assert p.returncode == 0, p.stderr
        assert store["posts"] == {}
        card = _card(results, "evo-flat-005")
        assert card["status"] == "hold" and card["posted"] is False
        acc = card["accumulated"]
        assert len(acc["adjudication_diffs"]) == 30 * expected_batches
        assert len(acc["eval_batches"]) == expected_batches
    # 预算耗尽（60 对）→ 第三轮不再新增批次，复算仍 hold
    p = _run_maintainer(run_cli, base_url, results, workspace, [],
                        stub_mode="none", budget=60)
    assert p.returncode == 0
    card = _card(results, "evo-flat-005")
    assert len(card["accumulated"]["eval_batches"]) == 2
    assert card["decision"]["adjudication"]["budget_exhausted"] is True
    assert card["decision"]["stage"] == "sequential_no_commit"


# ── 解析 / 物化 / 臂视图（导入级）─────────────────────────────────────────────

def test_parse_prediction_variants(rm):
    pred = rm.parse_prediction(PROPOSAL_PRED)
    assert pred == {"metric": "first_pass_rate", "direction": "up",
                    "magnitude": "+3pp", "horizon": "next-eval-batch",
                    "basis": "依据 2026-12-31 机制核查证据"}
    assert rm.parse_prediction(PROPOSAL_NO_PRED) is None
    assert rm.parse_prediction(None) is None
    assert rm.parse_prediction("## Prediction\n\n```yaml\nmetric: m\ndirection: sideways\n```\n") is None
    assert rm.parse_prediction("## Prediction\n\n```yaml\nmetric: m\ndirection: up\n```\n") is None, \
        "缺 magnitude/horizon 视为无效预测"
    assert rm.parse_prediction("## Prediction\n\n```yaml\nmetric: [broken\n```\n") is None


def test_extract_diff_fences_git_only(rm):
    only_text = "# d\n\n```diff\nnot a git diff\n```\n"
    assert rm.extract_diff_fences([only_text]) is None
    design = "# d\n\n```diff\ndiff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n```\n"
    proposal = "# p\n\n```diff\ndiff --git a/b.py b/b.py\n--- a/b.py\n+++ b/b.py\n```\n"
    merged = rm.extract_diff_fences([design, proposal])
    assert merged is not None and merged.count("diff --git ") == 2
    assert merged.startswith("diff --git a/a.py"), "按 design → proposal 顺序拼接"
    assert rm.extract_diff_fences([None, ""]) is None


def test_materialize_registers_arm_view_idempotent(rm, iso_dir):
    workspace = iso_dir / "workspace"
    mat = rm.materialize("evo-imp-001", [DESIGN_DIFF], workspace)
    assert mat["status"] == "materialized" and mat["arm"] == "robot_evo-imp-001"
    patch = Path(mat["patch"])
    assert patch.is_file() and patch.is_absolute()
    assert mat["sha256"] and len(mat["sha256"]) == 64
    view = yaml.safe_load((workspace / "robot_arms.yaml").read_text(encoding="utf-8"))
    entry = view["arms"]["robot_evo-imp-001"]
    assert entry["patch"] == str(patch)
    # 幂等覆盖（同 id 再物化 → 同一臂条目，不重复堆积）
    rm.materialize("evo-imp-001", [DESIGN_DIFF], workspace)
    view2 = yaml.safe_load((workspace / "robot_arms.yaml").read_text(encoding="utf-8"))
    assert list(view2["arms"]) == ["robot_evo-imp-001"]


def test_dev_subset_plan_deterministic_and_cached(rm, iso_dir):
    workspace = iso_dir / "workspace"
    cells1 = rm.dev_subset_plan_cells(workspace=workspace)
    cells2 = rm.dev_subset_plan_cells(workspace=workspace)
    assert cells1 == cells2, "固定 dev 子集须逐字一致（序贯门同格配对前提）"
    assert len(cells1) == 10
    tools = {c["tool"] for c in cells1}
    assert tools == {"swebench", "replay"}, "dev 子集自 path1|path2 两侧选格"
    cache = json.loads((workspace / "dev_plan.json").read_text(encoding="utf-8"))
    assert cache["seed"] == 42 and cache["cells"] == cells1
    fresh = rm.dev_subset_plan_cells(workspace=iso_dir / "workspace2")
    assert fresh == cells1, "跨工作区重建仍同一子集（种子 42 确定性）"


def test_build_batch_plan_two_arms_paired(rm, iso_dir):
    workspace = iso_dir / "workspace"
    cells = [{"tool": "replay", "spec": "s1", "repeats": 1},
             {"tool": "swebench", "instance": "i1", "repeats": 1}]
    path = rm.build_batch_plan("evo-imp-001", "robot_evo-imp-001", cells,
                               "robot_evo-imp-001_b1", workspace)
    plan = json.loads(path.read_text(encoding="utf-8"))
    arms = [c["arm"] for c in plan["cells"]]
    assert arms == ["robot_evo-imp-001", "baseline"] * 2, "候选臂 × baseline 配对格"


def test_vectors_from_records_paired_and_signed(rm):
    def rec(spec, arm, verdict, retention):
        n = 4
        return {"run_id": f"{spec}.{arm}", "spec": spec, "arm": arm, "group": "S",
                "verdict": verdict, "frozen_pass_n": n,
                "regressed_scenarios": [f"s{k}" for k in range(round(n * (1 - retention)))],
                "rounds": 1, "wallclock": 10.0, "tokens": None, "rerun": False,
                "daemon_final_status": "done", "timed_out": False}
    records = [
        rec("s1", "robot_x", "pass", 1.0), rec("s1", "baseline", "fail", 1.0),
        rec("s2", "robot_x", "fail", 0.5), rec("s2", "baseline", "pass", 1.0),
    ]
    out = rm._vectors_from_records(records, arm="robot_x", baseline="baseline",
                                   adj_metric="first_pass_rate", adj_direction="up",
                                   ni_dims=("retention",))
    assert out["adjudication"]["diffs"] == [1.0, -1.0], "按格配对差（verdict 0/1）"
    assert out["ni_dims"]["retention"]["diffs"] == [0.0, -0.5], \
        "retention 按格配对差（s1 两臂保持率相等 → 0；s2 候选回退 → 负）"
    assert out["guardrails"]["pseudo_fix_rate"] is None, "机制不在场 null（禁 0 伪装）"
    # 方向符号化在 process_item 内做：_vectors_from_records 输出 raw 未符号化差，
    # _sign_diffs 按 prediction 方向取 improvement 正向（down 指标：降 = 好）
    out3 = rm._vectors_from_records(
        [{"run_id": "r", "spec": "s", "arm": "robot_x", "verdict": "pass",
          "wallclock": 5.0, "rerun": False, "daemon_final_status": "done",
          "timed_out": False, "frozen_pass_n": 4, "regressed_scenarios": []},
         {"run_id": "r2", "spec": "s", "arm": "baseline", "verdict": "pass",
          "wallclock": 10.0, "rerun": False, "daemon_final_status": "done",
          "timed_out": False, "frozen_pass_n": 4, "regressed_scenarios": []}],
        arm="robot_x", baseline="baseline", adj_metric="wallclock",
        adj_direction="down", ni_dims=())
    assert out3["adjudication"]["diffs"] == [-5.0], "裁决差按 raw（候选 − baseline）输出"
    assert out3["adjudication"]["metric"] == "wallclock"
    assert rm._sign_diffs([-5.0], "down", "wallclock") == [5.0], \
        "down 方向：候选更快 → improvement 差为正"
    assert rm._sign_diffs([0.3], "up", "first_pass_rate") == [0.3]


def test_run_replay_merges_robot_arm_view(rm, run_replay_mod, iso_dir, monkeypatch):
    workspace = iso_dir / "workspace"
    patch = workspace / "patches" / "x.patch"
    patch.parent.mkdir(parents=True)
    patch.write_text("diff --git a/a b/a\n", encoding="utf-8")
    view = rm.register_robot_arm("robot_x", patch.resolve(), "evo-x", workspace)
    monkeypatch.setattr(run_replay_mod, "ROBOT_ARMS_YAML", view)
    base, arms = run_replay_mod.load_arms()
    assert "robot_x" in arms, "run_replay.load_arms 须合并维护者候选臂视图"
    assert arms["robot_x"]["patch"] == str(patch.resolve())
    # 臂名冲突以 arms.yaml 为准（视图不得覆盖既有臂）
    data = yaml.safe_load(view.read_text(encoding="utf-8"))
    data["arms"]["baseline"] = {"description": "非法覆盖尝试"}
    view.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                    encoding="utf-8")
    _, arms = run_replay_mod.load_arms()
    assert arms["baseline"] != {"description": "非法覆盖尝试"}
    # 视图缺席 → 静默跳过，不影响既有臂装载
    monkeypatch.setattr(run_replay_mod, "ROBOT_ARMS_YAML",
                        iso_dir / "missing" / "robot_arms.yaml")
    _, arms = run_replay_mod.load_arms()
    assert "robot_x" not in arms and "baseline" in arms
