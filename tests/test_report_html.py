"""tests/test_report_html.py — report_html / report_index / 批末报告链 黑盒契约。

SPEC: add-eval-observability-report（tasks 4.1）。

套件形态与既有 tests/ 纪律一致（SPEC add-evaluation-regression-suite design
D1/D2/D3）：subprocess 驱动 ``python3 evaluation/<tool>.py ...``，断言退出码 /
产物存在 / 关键口径标记；夹具（metrics.json / runs 记录 / 批次账本）由用例在
pytest tmp 自造，不依赖 ``evaluation/runs/``、``evaluation/reports/`` 实验
残留；单用例墙钟 ≤10s（配对 CI 用小 ``--b-iters`` 收敛）。

锁定的契约面（tasks 4.1 四项 + 批末自动生成场景）：
  1. null 口径：metrics.json ``rework_loop_tokens.sum = null`` → HTML 对应
     单元格为「—」而非 0（data-metric 锚点定位）；
  2. 臂对照表行数：N 格 × M 臂 → 表体行数 = N，列头含 M 臂与配对 CI；
  3. 索引行数：reports/ 下 3 个批次目录 → index.html 含 3 行；
  4. 文件大小：真实批次渲染产物 < 2MB（大 runs 走抽屉摘要降级路径）；
  5. 批末自动生成：run_batch --finalize-only（账本 + runs 夹具，tmp 隔离）→
     reports/<batch>/report.html 存在且含该批所有格。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT, SUBPROCESS_TIMEOUT_S

PY = sys.executable


# ── 夹具构造 ────────────────────────────────────────────────────────────────

def make_run(spec: str, arm: str, verdict: str, i: int, *, rerun: bool = False,
             tokens: dict | None = None) -> dict:
    return {"run_id": f"{spec}.{arm}.20260101T0000{i:02d}Z", "spec": spec, "arm": arm,
            "group": "S", "verdict": verdict, "rounds": 1,
            "tokens": tokens or {"in": 1000 + i, "out": 100},
            "wallclock": 100.0 + i, "rerun": rerun, "daemon_final_status": "done",
            "recorded_at": f"2026-01-01T00:00:{i:02d}Z", "scenario_results": []}


def write_metrics(path: Path, arms: list, *, rework_sum=None, schema=None) -> dict:
    spec_level = {}
    for a in arms:
        spec_level[a] = {"n_runs": 2, "n_valid": 2, "first_pass_rate": 0.5,
                         "scenario_retention_mean": 0.9,
                         "wallclock": {"n": 2, "median": 100.0, "p90": 200.0, "max": 300.0},
                         "tokens": {"n": 2, "median": 1100.0, "p90": 2000.0, "max": 3000},
                         "rework_loop_tokens": {"n": 1, "median": 500.0, "sum": rework_sum},
                         "breaker_rate": 0.0,
                         "budget_aligned": {"cost_per_pass": 2200.0}}
    m = {"spec_level": spec_level,
         "period_level": {"total_runs": 2, "infra_failures": 0, "rerun_count": 0,
                          "verdict_pass": 1, "verdict_fail": 1,
                          "verdict_ruler_mismatch": 0, "blocked_parked": 0,
                          "daemon_final_status_dist": {"done": 2}}}
    if schema:
        m["schema_version"] = schema
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return path


def make_batch(reports_root: Path, name: str, cells: list, arms: list) -> Path:
    """造一个批次报告包：runs/*.json + metrics.json（返回批次目录）。"""
    batch = reports_root / name
    runs = batch / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    i = 0
    for spec in cells:
        for arm in arms:
            i += 1
            (runs / f"{spec}.{arm}.json").write_text(
                json.dumps(make_run(spec, arm, "pass", i)), encoding="utf-8")
    write_metrics(batch / "metrics.json", arms)
    return batch


def run_tool(argv: list) -> subprocess.CompletedProcess:
    return subprocess.run([PY] + argv, cwd=str(PROJECT_ROOT), capture_output=True,
                          text=True, timeout=SUBPROCESS_TIMEOUT_S, env=__import__("os").environ)


# ── 1. null 口径 ────────────────────────────────────────────────────────────

def test_null_renders_em_dash_not_zero(tmp_path):
    """metrics rework_loop_tokens.sum = null → 对应单元格显「—」而非 0。"""
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "s1.baseline.json").write_text(json.dumps(make_run("s1", "baseline", "pass", 1)),
                                           encoding="utf-8")
    metrics = write_metrics(tmp_path / "metrics.json", ["baseline"], rework_sum=None)
    out = tmp_path / "report.html"
    r = run_tool(["evaluation/report_html.py", "--metrics", str(metrics),
                  "--runs", str(runs), "--out", str(out), "--b-iters", "200"])
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    # 单元格锚点：null → 「—」；禁止 0 伪装（单元格文本既不是「0」也不是「0.0」）
    marker = 'data-metric="speed.rework_loop_tokens.sum"'
    assert marker in html_text
    cell = html_text.split(marker, 1)[1].split(">", 1)[1].split("<", 1)[0]
    assert cell == "—", f"null 单元格应为「—」，实际 {cell!r}"


def test_missing_fields_render_em_dash(tmp_path):
    """v2.1 metrics 缺 v3 段（guardrails/outcome_layer/product_layer）→ 全部「—」占位。"""
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "s1.baseline.json").write_text(json.dumps(make_run("s1", "baseline", "fail", 1)),
                                           encoding="utf-8")
    metrics = write_metrics(tmp_path / "metrics.json", ["baseline"])
    out = tmp_path / "report.html"
    r = run_tool(["evaluation/report_html.py", "--metrics", str(metrics),
                  "--runs", str(runs), "--out", str(out), "--b-iters", "200"])
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    assert 'data-field="guardrails.pseudo_fix_rate">—<' in html_text
    assert 'data-field="guardrails.misfix_rate">—<' in html_text
    assert 'data-autonomy-level="A0">—<' in html_text  # 自主五卡占位
    assert 'data-field="product-layer">' in html_text   # 雷达占位区块在场


# ── 2. 臂对照表行数 ─────────────────────────────────────────────────────────

def test_arm_table_rows_and_ci_headers(tmp_path):
    """N 格 × M 臂 → 表体行数 = N；列头含 M 臂与配对 CI。"""
    cells = [f"spec-{c}" for c in "abcde"]          # N = 5
    arms = ["baseline", "wo_regression", "wo_attribution"]  # M = 3
    runs = tmp_path / "runs"
    runs.mkdir()
    i = 0
    for spec in cells:
        for arm in arms:
            i += 1
            (runs / f"{spec}.{arm}.json").write_text(
                json.dumps(make_run(spec, arm, "pass" if i % 2 else "fail", i)),
                encoding="utf-8")
    metrics = write_metrics(tmp_path / "metrics.json", arms)
    out = tmp_path / "report.html"
    r = run_tool(["evaluation/report_html.py", "--metrics", str(metrics),
                  "--runs", str(runs), "--out", str(out), "--b-iters", "500"])
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    assert html_text.count("data-cell-row=") == len(cells)
    for arm in arms:
        assert f'data-arm-col="{arm}"' in html_text
        assert f'data-ci="{arm}"' in html_text
    # 配对 CI（baseline 之外的臂 vs baseline）文案在场
    assert "配对CI" in html_text


# ── 3. 索引行数 ─────────────────────────────────────────────────────────────

def test_index_lists_three_batches(tmp_path):
    """reports/ 下 3 个批次目录 → index.html 含 3 行。"""
    reports = tmp_path / "reports"
    for name in ("batch_one", "batch_two", "batch_three"):
        make_batch(reports, name, cells=["s1", "s2"], arms=["baseline"])
    out = reports / "index.html"
    r = run_tool(["evaluation/report_index.py", "--reports-dir", str(reports),
                  "--out", str(out)])
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    assert html_text.count("data-batch-row=") == 3
    for name in ("batch_one", "batch_two", "batch_three"):
        assert f'data-batch-row="{name}"' in html_text


def test_index_missing_reports_dir(tmp_path):
    """reports 目录不存在 → 退出码 2 + 明确错误（与聚合器空目录口径一致）。"""
    r = run_tool(["evaluation/report_index.py", "--reports-dir", str(tmp_path / "nope"),
                  "--out", str(tmp_path / "index.html")])
    assert r.returncode == 2
    assert "不存在" in r.stderr


# ── 4. 文件大小 < 2MB ──────────────────────────────────────────────────────

def test_report_size_under_2mb(tmp_path):
    """大量 runs（240 条记录）渲染产物 < 2MB（超限走抽屉摘要降级）。"""
    runs = tmp_path / "runs"
    runs.mkdir()
    big_payload = {"scenario_results": [{"name": f"case-{j}", "status": "pass"} for j in range(60)]}
    i = 0
    for spec in (f"spec-{c}" for c in "abcdef"):
        for arm in ("baseline", "wo_regression"):
            i += 1
            rec = make_run(spec, arm, "pass", i)
            rec.update(big_payload)
            (runs / f"{spec}.{arm}.json").write_text(json.dumps(rec), encoding="utf-8")
    metrics = write_metrics(tmp_path / "metrics.json", ["baseline", "wo_regression"])
    out = tmp_path / "report.html"
    r = run_tool(["evaluation/report_html.py", "--metrics", str(metrics),
                  "--runs", str(runs), "--out", str(out), "--b-iters", "200"])
    assert r.returncode == 0, r.stderr
    size = out.stat().st_size
    assert size < 2 * 1024 * 1024, f"报告 {size} 字节超 2MB"


# ── 5. 批末自动生成（run_batch --finalize-only 黑盒） ───────────────────────

def test_finalize_only_generates_report_with_all_cells(tmp_path):
    """批次完成 → reports/<batch>/report.html 存在且含该批所有格。

    经 run_batch --finalize-only（不派发格子的收口入口）+ --runs-root /
    --reports-root 落点覆盖，tmp 全隔离（禁触真实 runs/reports）。
    """
    plan = {"name": "finalize_fixture", "cells": [
        {"spec": "cell-a", "arm": "baseline", "repeats": 1, "group": "S"},
        {"spec": "cell-a", "arm": "wo_regression", "repeats": 1, "group": "S"},
        {"spec": "cell-b", "arm": "baseline", "repeats": 1, "group": "R"},
    ]}
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    runs_root = tmp_path / "runs"
    batch_dir = runs_root / "batch_finalize_fixture"
    batch_dir.mkdir(parents=True)
    # 账本两行（run_record 指向账本外 runs 落点），归档应复制它们进报告包
    ledger_rows = []
    for j, (spec, arm) in enumerate([("cell-a", "baseline"), ("cell-a", "wo_regression"),
                                     ("cell-b", "baseline")], start=1):
        rec_path = runs_root / f"{spec}.{arm}.2026010{j}T000000Z.json"
        rec_path.write_text(json.dumps(make_run(spec, arm, "pass", j)), encoding="utf-8")
        ledger_rows.append({"cell_id": f"{spec}.{arm}", "repeat": 1, "rc": 0,
                            "transient": False, "run_record": str(rec_path)})
    (batch_dir / "progress.jsonl").write_text(
        "\n".join(json.dumps(x) for x in ledger_rows), encoding="utf-8")
    reports_root = tmp_path / "reports"
    r = run_tool(["evaluation/run_batch.py", "--plan", str(plan_path), "--finalize-only",
                  "--runs-root", str(runs_root), "--reports-root", str(reports_root)])
    assert r.returncode == 0, r.stderr
    report = reports_root / "finalize_fixture" / "report.html"
    assert report.is_file(), f"批末 report.html 未生成：{r.stderr[-300:]}"
    html_text = report.read_text(encoding="utf-8")
    for spec in ("cell-a", "cell-b"):   # 含该批所有格
        assert f'data-cell-row="{spec}"' in html_text
    assert (reports_root / "finalize_fixture" / "metrics.json").is_file()
    assert (reports_root / "finalize_fixture" / "repeatability.json").is_file()
    index = (reports_root / "index.html").read_text(encoding="utf-8")
    assert 'data-batch-row="finalize_fixture"' in index


def test_finalize_only_fail_open_on_empty_ledger(tmp_path):
    """账本空（无 runs）→ 批末链各步失败只记日志，退出码仍 0，不产出假报告。"""
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps({"name": "empty_batch",
                                     "cells": [{"spec": "s", "arm": "baseline"}]}),
                         encoding="utf-8")
    (tmp_path / "runs" / "batch_empty_batch").mkdir(parents=True)
    (tmp_path / "runs" / "batch_empty_batch" / "progress.jsonl").write_text("", encoding="utf-8")
    r = run_tool(["evaluation/run_batch.py", "--plan", str(plan_path), "--finalize-only",
                  "--runs-root", str(tmp_path / "runs"),
                  "--reports-root", str(tmp_path / "reports")])
    assert r.returncode == 0
    assert not (tmp_path / "reports" / "empty_batch" / "report.html").exists()
    assert "不阻断批次" in r.stderr  # fail-open 留痕
