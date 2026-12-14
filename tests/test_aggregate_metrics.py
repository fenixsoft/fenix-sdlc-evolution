"""aggregate_metrics.py 黑盒 CLI 契约用例（design D2 矩阵第 1-3 行）。

锁定契约（工具 docstring + 知识页 metrics-aggregation）：
- 空 runs 目录（含目录不存在）→ 退出码非 0 + stderr 明确错误，
  不产出静默空指标；
- 单条记录必填字段缺失/非法（verdict 须非空字符串）或 JSON 损坏 → 跳过
  该记录并 stderr 警告，不静默计入 total_runs、不产生 unknown 幽灵臂桶；
  正常记录仍聚合；
- 正常夹具 → 产出 metrics JSON，P0 字段在位（first_pass_rate /
  rework_loop_tokens / attribution_dist / breaker_rate + 周期级 counts）。

夹具 runs 样本由用例自造（tmp 内最小合法/损坏 JSON），不依赖
``evaluation/runs/`` 实验残留（design D2）。
"""

from __future__ import annotations

import json


def _write_runs(runs_dir, payload_by_name):
    """在 tmp runs 目录内自造记录样本（str=原样写入的损坏内容）。"""
    runs_dir.mkdir(parents=True, exist_ok=True)
    for name, payload in payload_by_name.items():
        p = runs_dir / name
        if isinstance(payload, str):
            p.write_text(payload, encoding="utf-8")
        else:
            p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return runs_dir


def _good_pass_rec(**extra):
    rec = {"arm": "baseline", "verdict": "pass", "tokens": {"in": 100, "out": 50}}
    rec.update(extra)
    return rec


def _good_fail_rec(**extra):
    rec = {
        "arm": "baseline",
        "verdict": "fail",
        "tokens": {"in": 200, "out": 80},
        "scenario_results": [{"frozen": "pass", "replay": "pass"}],
    }
    rec.update(extra)
    return rec


def test_missing_runs_dir_errors_nonzero(run_cli, iso_dir):
    """runs 目录不存在 → 退出码非 0 + stderr 明确错误（不产出静默空指标）。"""
    absent = iso_dir / "no_such_runs"
    out = iso_dir / "out" / "metrics.json"
    p = run_cli("aggregate_metrics.py", "--runs", str(absent), "--out", str(out))
    assert p.returncode != 0
    assert "错误" in p.stderr
    assert "runs 目录不存在" in p.stderr
    assert not out.exists(), "失败路径不得产出 metrics 文件"


def test_empty_runs_dir_errors_nonzero(run_cli, iso_dir):
    """空 runs 目录（无任何记录文件）→ 退出码非 0 + stderr 明确错误。"""
    runs = iso_dir / "runs_empty"
    runs.mkdir()
    out = iso_dir / "metrics.json"
    p = run_cli("aggregate_metrics.py", "--runs", str(runs), "--out", str(out))
    assert p.returncode != 0
    assert "错误" in p.stderr
    assert "runs 目录为空" in p.stderr
    assert not out.exists(), "失败路径不得产出 metrics 文件"


def test_bad_records_skipped_with_warning_good_still_aggregated(run_cli, iso_dir):
    """坏记录跳过 + stderr 警告关键词命中 + 正常记录仍聚合。

    坏样本三类：JSON 损坏 / 缺 verdict / verdict 非法（空白串）；
    好样本一条：应被聚合并计入 total_runs。
    """
    runs = iso_dir / "runs_mixed"
    _write_runs(runs, {
        "broken.json": "not-json{{{",  # JSONDecodeError → 跳过
        "missing_verdict.json": {"arm": "baseline"},  # 缺必填 verdict → 跳过
        "blank_verdict.json": {"arm": "baseline", "verdict": "   "},  # 非法 → 跳过
        "good.json": _good_pass_rec(),
    })
    out = iso_dir / "metrics.json"
    p = run_cli("aggregate_metrics.py", "--runs", str(runs), "--out", str(out))
    assert p.returncode == 0

    # stderr 警告关键词：三条坏记录逐条「警告: 跳过 …」
    assert "警告" in p.stderr
    assert p.stderr.count("跳过") == 3
    assert "verdict" in p.stderr, "缺/坏 verdict 的警告须点名缺陷字段"

    # 坏记录不静默计入：只有 good.json 进聚合
    metrics = json.loads(out.read_text(encoding="utf-8"))
    assert metrics["period_level"]["total_runs"] == 1
    assert "unknown" not in metrics["spec_level"], "不得产生 unknown 幽灵臂桶"
    assert metrics["spec_level"]["baseline"]["n_runs"] == 1


def test_normal_runs_produce_p0_metrics(run_cli, iso_dir):
    """正常夹具 runs 目录 → metrics JSON 产出且 P0 字段在位（design D2 第 3 行）。"""
    runs = iso_dir / "runs_ok"
    _write_runs(runs, {
        "r1.json": _good_pass_rec(),
        "r2.json": _good_fail_rec(),
        "r3.json": _good_fail_rec(rerun=True),  # rerun 只进 rerun 计数，不进首轮口径
    })
    out = iso_dir / "metrics.json"
    p = run_cli("aggregate_metrics.py", "--runs", str(runs), "--out", str(out))
    assert p.returncode == 0

    metrics = json.loads(out.read_text(encoding="utf-8"))

    # 周期级 counts 在位且口径正确
    period = metrics["period_level"]
    assert period["total_runs"] == 3
    assert period["verdict_pass"] == 1
    assert period["verdict_fail"] == 2
    assert period["rerun_count"] == 1
    assert period["infra_failures"] == 0

    # SPEC 级 P0 字段在位（按臂分桶）
    arm = metrics["spec_level"]["baseline"]
    for key in ("first_pass_rate", "rework_loop_tokens", "attribution_dist",
                "breaker_rate"):
        assert key in arm, f"P0 字段缺失: {key}"
    # 首轮口径：2 条首轮有效（rerun 不进首轮），1 pass → 0.5
    assert arm["n_valid"] == 2
    assert arm["first_pass_rate"] == 0.5
    # rework_loop_tokens：判定不过格的 token 分布（fail 格 in+out = 280）
    assert arm["rework_loop_tokens"]["n"] == 1
    assert arm["rework_loop_tokens"]["sum"] == 280
    # attribution_dist：来自 scenario_results 的 frozen/replay 状态计数
    assert arm["attribution_dist"] == {"frozen:pass": 1, "replay:pass": 1}
    assert arm["breaker_rate"] == 0.0

    # 预算对齐双口径在位
    bac = metrics["budget_aligned_comparison"]
    assert "pass_rate_at_equal_token" in bac
    assert "cost_per_pass" in bac


def test_repeatability_noise_floor_from_synthetic_repeats(run_cli, iso_dir):
    """repeatability.py：同格 3 次重复 → verdict 一致率 / 保持率组内 SD 的口径锁定。

    合成：格 A 三次 pass/pass/fail（保持率 1/1/0.5，期望 2 场景）；格 B 两次全 pass。
    期望：重复格 2、verdict 一致格 1（一致率 0.5）、保持率组内 SD 均值 = (A 的 0.2887 + B 的 0)/2 ≈ 0.1443。
    rerun 记录与 ruler-mismatch 记录不进统计。
    """
    runs = iso_dir / "runs"
    runs.mkdir()
    def rec(i, spec, verdict, regressed, rerun=False):
        return {"run_id": f"{spec}.baseline.{i}", "spec": spec, "arm": "baseline", "group": "S",
                "verdict": verdict, "frozen_pass_n": 2, "regressed_scenarios": regressed,
                "rounds": 1, "wallclock": 100.0 * i, "tokens": None, "rerun": rerun,
                "daemon_final_status": "done", "timed_out": False}
    rows = [rec(1, "a", "pass", []), rec(2, "a", "pass", []), rec(3, "a", "fail", ["s1"]),
            rec(1, "b", "pass", []), rec(2, "b", "pass", []),
            rec(4, "a", "pass", [], rerun=True), rec(5, "a", "ruler-mismatch", [])]
    for i, r in enumerate(rows):
        (runs / f"{r['run_id']}.{i}.json").write_text(json.dumps(r), encoding="utf-8")
    out = iso_dir / "rep.json"
    p = run_cli("repeatability.py", "--runs", str(runs), "--out", str(out))
    assert p.returncode == 0, p.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["n_cells_repeated"] == 2 and rep["n_runs_in_repeated_cells"] == 5
    assert rep["cell_verdict_agreement"] == 0.5
    assert abs(rep["retention_within_sd"] - 0.1443) < 1e-3
    a = next(c for c in rep["cells"] if c["spec"] == "a")
    assert a["n"] == 3 and a["verdicts"] == ["pass", "pass", "fail"] and a["retention"] == [1.0, 1.0, 0.5]
