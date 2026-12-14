"""bootstrap_ci.py 黑盒 CLI 契约用例（design D2 矩阵第 4-5 行）。

锁定契约（知识页 bootstrap-statistics + 工具文件头）：
- ``--demo`` → 退出码 0，输出含点估计（point_estimate）与 95% CI（ci95），
  并带预注册判定行——工具自身冒烟通道；
- ``--demo`` 重复两次 → stdout 逐字节一致（B=10000、种子 42 的幂等契约，
  同一输入重复运行结果一致）。
"""

from __future__ import annotations

import json


def test_demo_exit0_with_point_estimate_and_ci(run_cli):
    p = run_cli("bootstrap_ci.py", "--demo")
    assert p.returncode == 0
    assert p.stderr == ""

    # stdout 前半是结果 JSON（indent=2），后半是「预注册判定」人类可读行
    marker = "预注册判定"
    assert marker in p.stdout, "缺少预注册判定行"
    payload = json.loads(p.stdout.split(marker)[0])
    assert "point_estimate" in payload, "输出缺点估计"
    assert "ci95" in payload, "输出缺 95% CI"
    assert payload["b"] == 10000, "B=10000 契约"
    assert payload["seed"] == 42, "种子 42 契约"
    assert payload["verdict"], "输出缺预注册判定结论"


def test_demo_idempotent_byte_identical(run_cli):
    """--demo 重复两次 stdout 逐字节一致（B=10000 种子 42 幂等契约）。"""
    p1 = run_cli("bootstrap_ci.py", "--demo")
    p2 = run_cli("bootstrap_ci.py", "--demo")
    assert p1.returncode == 0
    assert p2.returncode == 0
    assert p1.stdout == p2.stdout, "固定种子下重复运行输出必须逐字节一致"


def test_non_inferiority_from_runs_dir(run_cli, iso_dir):
    """非劣性（协议 v2.1 §5.2）：从 runs 目录按臂配对，CI 下界 > −N 判非劣。

    合成：6 格，候选臂 v 与 baseline b 的 retention 几乎相同（v 略高），其中一格 v 重复 2 次
    （取均值）；rerun 与 ruler-mismatch 记录不进配对。预期 mean_a ≥ mean_b，ni_verdict 非劣。
    另一组：候选臂大幅退化（retention 全 0）→ 不能判定非劣。
    """
    runs = iso_dir / "runs"
    runs.mkdir()
    def rec(i, spec, arm, retention, rerun=False, verdict="pass"):
        n = 4
        return {"run_id": f"{spec}.{arm}.{i}", "spec": spec, "arm": arm, "group": "S", "verdict": verdict,
                "frozen_pass_n": n, "regressed_scenarios": [f"s{k}" for k in range(round(n * (1 - retention)))],
                "rounds": 1, "wallclock": 10.0, "tokens": None, "rerun": rerun,
                "daemon_final_status": "done", "timed_out": False}
    rows = []
    for k, spec in enumerate(["a", "b", "c", "d", "e", "f"]):
        base = 0.75 if k % 2 else 1.0
        rows += [rec(1, spec, "b", base), rec(1, spec, "v", base),
                 rec(2, spec, "v", base, rerun=True)]
    rows.append(rec(9, "a", "v", 1.0, verdict="ruler-mismatch"))
    for i, r in enumerate(rows):
        (runs / f"{r['run_id']}.{i}.json").write_text(json.dumps(r), encoding="utf-8")
    out = iso_dir / "ni.json"
    p = run_cli("bootstrap_ci.py", "--runs", str(runs), "--arm-a", "v", "--arm-b", "b",
                "--metric", "retention", "--non-inferiority", "5", "--out", str(out))
    assert p.returncode == 0, p.stderr
    res = json.loads(out.read_text(encoding="utf-8"))
    assert res["n_pairs"] == 6 and res["ni_margin"] == 0.05
    assert res["mean_a"] >= res["mean_b"] and res["ni_verdict"].startswith("非劣")
    # 退化臂：retention 全 0 → 不能判定非劣
    for k, spec in enumerate(["a", "b", "c", "d", "e", "f"]):
        r = rec(1, spec, "w", 0.0, verdict="fail")
        (runs / f"{r['run_id']}.w.json").write_text(json.dumps(r), encoding="utf-8")
    p = run_cli("bootstrap_ci.py", "--runs", str(runs), "--arm-a", "w", "--arm-b", "b",
                "--metric", "retention", "--non-inferiority", "5", "--out", str(out))
    res = json.loads(out.read_text(encoding="utf-8"))
    assert res["ni_verdict"].startswith("不能判定非劣") and res["mean_a"] == 0.0
