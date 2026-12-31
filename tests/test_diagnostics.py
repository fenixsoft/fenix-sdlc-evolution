"""diagnostics 诊断层黑盒 CLI 契约用例（SPEC add-diagnostics-aggregation）。

锁定场景（specs/diagnostics-aggregation/spec.md + tasks 2.1）：
- 和等于总：fixture 转录含 3 阶段会话 → Σ stage_tokens = tokens.in+tokens.out；
- oracle 分类正确：element_exists / text_contains / json_path+expected 各 1
  → 分布 weak=1 / medium=1 / strong=1（D1 三档简化版）；
- 命中计数：fixture state history 含 2 次声明 lint 拒绝 / 10 次晋升
  → declaration_lint rate = 0.2；
- null 口径：转录缺席 / usage 全 0 / 无 rulers / 无重复格 / 门事件通道缺席
  → 对应字段 null（D2 纪律，不 0 伪装）；
- 转录在场与缺席两态：同一 runs 目录增删 <run>.artifacts/runs/ 两态对照。

夹具全部由用例在 tmp 自造（转录事件形态按 daemon 契约最小伪造：
``assistant``/``user`` 事件 ``message.usage`` 携带 input/output 总量），
不依赖 ``evaluation/runs/`` 实验残留与仓内 ``data/path2/rulers``。
"""

from __future__ import annotations

import json
import shutil


def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _rec(**extra):
    rec = {"run_id": "run-01", "spec": "spec-a", "arm": "baseline",
           "verdict": "pass", "tokens": {"in": 300, "out": 80}}
    rec.update(extra)
    return rec


def _transcript(path, lane, calls):
    """伪造单条 run jsonl 转录：provider_marker 带 agent_type + 逐调用 usage。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "provider_marker", "agent_type": lane}]
    for i, o in calls:
        lines.append({"type": "assistant",
                      "message": {"usage": {"input_tokens": i,
                                            "output_tokens": o}}})
    path.write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n",
        encoding="utf-8")


def _three_stage_runs(runs):
    """3 阶段会话转录 + 1 条全 0 会话（judge）+ 一致 tokens 的运行记录。"""
    tdir = runs / "run-01.artifacts" / "runs"
    _transcript(tdir / "impl-spec-a-1-a1.jsonl", "implementer",
                [(100, 30), (150, 20)])
    _transcript(tdir / "verifier-spec-a-1.jsonl", "verifier", [(40, 30)])
    _transcript(tdir / "planner-plan-spec-a-1.jsonl", "planner-plan", [(10, 0)])
    _transcript(tdir / "judge-spec-a-1.jsonl", "judge", [(0, 0)])
    _write_json(runs / "run-01.json", _rec())
    return runs


def _agg(run_cli, runs, out, *extra):
    p = run_cli("aggregate_metrics.py", "--runs", str(runs), "--out", str(out),
                *extra)
    assert p.returncode == 0, p.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_stage_sum_equals_record_tokens(run_cli, iso_dir):
    """和等于总：Σ stage_tokens = tokens.in+tokens.out（3 阶段会话 fixture）。"""
    runs = _three_stage_runs(iso_dir / "runs")
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3")
    att = m["diagnostics"]["tokenomics_stage_attribution"]
    stage_sum = sum(s["total"] for s in att["stages"].values())
    assert stage_sum == att["total"] == att["total_in"] + att["total_out"]
    assert att["total"] == 300 + 80  # 与运行记录 tokens.in+out 一致
    assert set(att["stages"]) == {"implementation", "verification", "planning"}
    assert att["stages"]["implementation"]["sessions"] == 1
    assert att["n_sessions"] == 3  # 全 0 会话不计（D4）


def test_oracle_three_tiers(run_cli, iso_dir):
    """分类正确：element_exists / text_contains / json_path+expected 各 1。"""
    runs = iso_dir / "runs"
    _write_json(runs / "run-01.json", _rec())
    rulers = iso_dir / "rulers" / "spec-a"
    _write_json(rulers / "test_scenarios.json", [
        {"id": "s1", "assertions": [{"type": "element_exists",
                                     "expected": "#btn"}]},
        {"id": "s2", "assertions": [{"type": "text_contains",
                                     "expected": "hello"}]},
        {"id": "s3", "assertions": [{"type": "json_path",
                                     "expected": "$.a"}]},
    ])
    _write_json(iso_dir / "rulers" / "rulers_index.json",
                {"entries": [{"name": "spec-a", "ruler_valid": True}]})
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3",
             "--rulers", str(iso_dir / "rulers"))
    dist = m["diagnostics"]["oracle_strength_dist"]
    assert (dist["weak"], dist["medium"], dist["strong"]) == (1, 1, 1)
    assert dist["n_scenarios"] == 3


def test_declaration_lint_hit_rate(run_cli, iso_dir):
    """命中计数：2 次声明 lint 拒绝 / 10 次晋升 → rate = 0.2。"""
    runs = iso_dir / "runs"
    _write_json(runs / "run-01.json", _rec())
    fenixd = iso_dir / "fenixd"
    changes = ([[1, "implementing"]]
               + [[i, "ready"] for i in range(2, 12)]
               + [[99, "lint_rejected"], [100, "lint_rejected"]])
    _write_json(fenixd / ".fenix" / "admin_state_history.json",
                {"spec-a": {"last_status": "ready", "changes": changes}})
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3",
             "--fenixd-root", str(fenixd))
    gate = m["diagnostics"]["gate_hit_rates"]["declaration_lint"]
    assert gate == {"hits": 2, "total": 10, "rate": 0.2}
    assert m["diagnostics"]["gate_hit_rates"]["gate_events"] == {
        "promotions": 10, "lint_rejections": 2}


def test_null_discipline_when_inputs_absent(run_cli, iso_dir):
    """null 口径：全输入缺席 → 诊断字段 null，不 0 伪装（D2）。"""
    runs = iso_dir / "runs"
    _write_json(runs / "solo.json",
                _rec(run_id="solo", tokens=None))  # 无 daemon_final_status 字段
    empty_rulers = iso_dir / "rulers-empty"
    empty_rulers.mkdir()
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3",
             "--rulers", str(empty_rulers))
    d = m["diagnostics"]
    assert d["tokenomics_stage_attribution"] is None
    assert d["harness_tax"] is None
    assert d["oracle_strength_dist"] is None
    assert d["flaky_rate"] is None
    assert d["noise_floor"] is None
    gate = d["gate_hit_rates"]
    assert gate["declaration_lint"] is None  # 晋升/lint 通道均不在场
    assert gate["completion"] is None  # gates 声明式通道不在场
    assert gate["deliverables"] is None
    assert gate["zero_change"] is None
    assert gate["blocked_env"] is None  # 运行记录无 daemon_final_status/blocked_parked


def test_zero_usage_transcripts_are_null(run_cli, iso_dir):
    """usage 全 0（provider 未回 usage）→ 阶段归因与组件成本 null（D4）。"""
    runs = iso_dir / "runs"
    _write_json(runs / "run-01.json", _rec())
    _transcript(runs / "run-01.artifacts" / "runs" / "impl-x.jsonl",
                "implementer", [(0, 0), (0, 0)])
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3")
    d = m["diagnostics"]
    assert d["tokenomics_stage_attribution"] is None
    assert d["harness_tax"] is None


def test_transcript_present_vs_absent(run_cli, iso_dir):
    """转录在场与缺席两态：同一 runs 增删 artifacts/runs 对照归因 null ↔ 在场。"""
    runs = iso_dir / "runs"
    _three_stage_runs(runs)
    m = _agg(run_cli, runs, iso_dir / "m1.json", "--schema", "v3")
    assert m["diagnostics"]["tokenomics_stage_attribution"] is not None
    assert m["diagnostics"]["harness_tax"] is not None
    # 缺席态：移除 artifacts/runs/ 后同目录重跑
    runs_absent = iso_dir / "runs-absent"
    shutil.copytree(runs, runs_absent)
    shutil.rmtree(runs_absent / "run-01.artifacts" / "runs")
    m2 = _agg(run_cli, runs_absent, iso_dir / "m2.json", "--schema", "v3")
    assert m2["diagnostics"]["tokenomics_stage_attribution"] is None
    assert m2["diagnostics"]["harness_tax"] is None


def test_harness_tax_components(run_cli, iso_dir):
    """组件成本相邻差分近似：fixed=会话输入下界和；growth=正增量和；reshare=第 2 轮起输入和。"""
    runs = iso_dir / "runs"
    _three_stage_runs(runs)
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3")
    tax = m["diagnostics"]["harness_tax"]
    # implementer 会话 inputs=[100,150]（fixed=100, growth=50, reshare=150）
    # verifier [40]、planner [10]（单调用：growth=reshare=0）
    assert tax["system_prompt_tool_defs_est"] == 100 + 40 + 10
    assert tax["context_growth_total"] == 50
    assert tax["context_reshare_total"] == 150
    assert tax["n_calls"] == 4
    assert tax["input_total"] == 300 and tax["output_total"] == 80


def test_flaky_and_noise_floor_with_repeats(run_cli, iso_dir):
    """同格重复运行：verdict 不一致格 → flaky_rate=1.0；noise_floor 在场。"""
    runs = iso_dir / "runs"
    _write_json(runs / "r1.json", _rec(run_id="r1", verdict="pass"))
    _write_json(runs / "r2.json", _rec(run_id="r2", verdict="fail"))
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3")
    d = m["diagnostics"]
    assert d["flaky_rate"] == 1.0
    assert d["noise_floor"]["n_cells_repeated"] == 1
    assert d["noise_floor"]["retention_within_sd"] is None  # 冻结尺字段缺席


def test_gates_declared_channel_zero_event_is_zero(run_cli, iso_dir):
    """gates 对象在场即声明通道已清点：零事件 → 0.0 率（非 null）。"""
    runs = iso_dir / "runs"
    _write_json(runs / "run-01.json", _rec(gates={
        "completion_gate_rejections": 0, "deliverable_gate_rejections": 1}))
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3")
    gate = m["diagnostics"]["gate_hit_rates"]
    assert gate["completion"] == {"hits": 0, "total": 1, "rate": 0.0}
    assert gate["deliverables"] == {"hits": 1, "total": 1, "rate": 1.0}
    assert gate["zero_change"] == {"hits": 0, "total": 1, "rate": 0.0}


def test_blocked_env_gate_from_records(run_cli, iso_dir):
    """blocked-env 门：daemon_final_status=blocked 计分子，字段在场计分母。"""
    runs = iso_dir / "runs"
    _write_json(runs / "a.json", _rec(run_id="a",
                                      daemon_final_status="blocked"))
    _write_json(runs / "b.json", _rec(run_id="b", daemon_final_status="done"))
    m = _agg(run_cli, runs, iso_dir / "m.json", "--schema", "v3")
    assert m["diagnostics"]["gate_hit_rates"]["blocked_env"] == {
        "hits": 1, "total": 2, "rate": 0.5}


def test_diagnostics_cli_standalone(run_cli, iso_dir):
    """diagnostics.py 独立 CLI：六键 + status 段形态，退出码 0。"""
    runs = _three_stage_runs(iso_dir / "runs")
    out = iso_dir / "diag.json"
    p = run_cli("diagnostics.py", "--runs", str(runs), "--out", str(out))
    assert p.returncode == 0, p.stderr
    d = json.loads(out.read_text(encoding="utf-8"))
    for key in ("tokenomics_stage_attribution", "harness_tax",
                "gate_hit_rates", "flaky_rate", "oracle_strength_dist",
                "noise_floor", "dora_four_keys", "flow_five_metrics",
                "mutation_kill_rate", "coverage", "status"):
        assert key in d, f"diagnostics 段缺键 {key}"
    att = d["tokenomics_stage_attribution"]
    assert att["total"] == 380
    assert d["dora_four_keys"] is None and d["mutation_kill_rate"] is None
    assert "add-fault-injection-gym" in d["status"]
