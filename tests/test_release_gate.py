"""tests/test_release_gate.py — release_gate.py + 发布门面板 黑盒契约用例
（SPEC add-canary-release-gate 任务 2.2 / 2.3）。

锁定契约（capability spec「发布门」两场景 + design D2/D3）：
- fail-closed（spec 场景 1）：fixture 金丝雀结果回归 2 格 → 报告 ``gate: fail``
  并列回归格（6 格集翻转带容许 1 格，2 格超带）；
- 池不足（spec 场景 2）：可用金丝雀格数不足集合规模 → ``gate: fail`` 标注
  ``insufficient``；
- 三路输入缺任一路即 fail（missing_input:*），门报告落
  ``reports/gate/<批次>/gate_report.json``（D3）且合入
  ``evaluation/reports/release_gate_schema.json`` 的结构契约；
- 门判定口径（D2）：翻转带 max(1, floor(n×1/6))；保持率均值跌幅 > 2σ
  （0.204）即 fail；报告含 MDE；
- 发布门面板（任务 2.3）：report_html 读最新门报告渲染 v3 区块；无门报告
  或字段缺口显「—」（协议 §5.4 口径纪律）。

夹具纪律：set.json / 运行结果 / alert 由用例在 tmp 自造（set.json 形态对齐
canary.py 产物），不触真实 evaluation/canary/set.json 与 reports/。
"""

from __future__ import annotations

import json
from pathlib import Path

MEMBERS = ["c-01", "c-02", "c-03", "c-04", "c-05", "c-06"]  # 6 格 → 带容许 1 格


def _make_set(tmp: Path) -> Path:
    """迷你金丝雀集（形态对齐 canary.py 产物；D1 只含 ID 与哈希）。"""
    path = tmp / "set.json"
    path.write_text(json.dumps({
        "schema": 1, "kind": "canary_set", "generated_at": "2026-12-31T00:00:00Z",
        "quarter": "2026-Q4", "size": len(MEMBERS), "seed_text": "fixture",
        "pool_manifest_sha256": {"l1": "0" * 64, "l2a": "0" * 64, "l2b": "0" * 64},
        "members": [{"id": c, "source": "l1", "stratum": "l1:S",
                     "content_sha256": "0" * 64, "status": "active",
                     "added_quarter": "2026-Q4"} for c in MEMBERS],
        "active_n": len(MEMBERS), "released_n": 0,
    }, ensure_ascii=False), encoding="utf-8")
    return path


def _fill_results(root: Path, verdicts: dict, *, retention=None) -> Path:
    """金丝雀格运行结果目录（frozen/replay pass n 支撑保持率口径）。"""
    d = root / "canary_results"
    d.mkdir(parents=True, exist_ok=True)
    for cell, verdict in verdicts.items():
        rec = {"spec": cell, "arm": "baseline", "verdict": verdict,
               "frozen_pass_n": 5, "replay_pass_n": 5,
               "regressed_scenarios": [] if verdict == "pass" else ["s1"]}
        if retention is not None:
            rec["replay_pass_n"] = retention[cell]
        (d / f"{cell}.baseline.json").write_text(json.dumps(rec, ensure_ascii=False),
                                                 encoding="utf-8")
    return d


def _make_alert(reports_root: Path, *, month="2026-12", sampled_n=6,
                regressed=()) -> Path:
    d = reports_root / f"replay_{month}"
    d.mkdir(parents=True, exist_ok=True)
    alert = {"month": month, "era": "—", "sampled": [f"m{i:02d}" for i in range(sampled_n)],
             "regressed": list(regressed), "regressed_n": len(regressed),
             "generated_at": "2026-12-31T00:00:00Z"}
    path = d / "alert.json"
    path.write_text(json.dumps(alert, ensure_ascii=False), encoding="utf-8")
    return path


def _make_l0(root: Path, n=10, fails=()) -> Path:
    d = root / "l0_results"
    d.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        iid = f"inst-{i:02d}"
        (d / f"{iid}.baseline.json").write_text(json.dumps({
            "instance_id": iid, "verdict": "fail" if iid in fails else "pass"}),
            encoding="utf-8")
    return d


def _gate(run_cli, tmp, batch="gate-fixture", *, extra=()):
    return run_cli("release_gate.py", "--batch", batch,
                   "--candidate", "cand-a", "--set", str(tmp / "set.json"),
                   "--canary-results", str(tmp / "canary_results"),
                   "--l0-results", str(tmp / "l0_results"),
                   "--reports-root", str(tmp / "reports"), *extra)


def _report(tmp, batch="gate-fixture") -> dict:
    return json.loads((tmp / "reports" / "gate" / batch / "gate_report.json")
                      .read_text(encoding="utf-8"))


# ── schema 结构契约（纯 stdlib 迷你校验，套件零第三方依赖） ────────────────

SCHEMA_REQUIRED = {"schema_version", "kind", "batch", "generated_at", "gate",
                   "reasons", "insufficient", "noise_band", "canary", "replay",
                   "l0", "mde"}
CANARY_REQUIRED = {"set_path", "set_sha256", "active_n", "results_n", "covered_n",
                   "missing_n", "regressed", "regressed_n", "allowed_regressions",
                   "unresolved", "off_set_cells", "retention"}


def _assert_schema(report: dict) -> None:
    assert SCHEMA_REQUIRED <= set(report.keys()), "门报告缺 schema 必填键"
    assert report["schema_version"] == "1.0" and report["kind"] == "release_gate"
    assert report["gate"] in ("pass", "fail")
    assert isinstance(report["reasons"], list)
    assert isinstance(report["insufficient"], bool)
    assert CANARY_REQUIRED <= set(report["canary"].keys())
    assert report["canary"]["set_sha256"] and len(report["canary"]["set_sha256"]) == 64
    assert report["mde"]["retention"] == 0.204
    for key in ("replay", "l0"):
        assert isinstance(report[key], dict)


# ── 门 pass 路径 ────────────────────────────────────────────────────────────


def test_gate_pass_all_inputs_green(run_cli, iso_dir):
    """三路输入全绿 → rc=0，gate=pass，报告落 D3 落点且合 schema 结构。"""
    _make_set(iso_dir)
    _fill_results(iso_dir, {c: "pass" for c in MEMBERS})
    _make_alert(iso_dir / "reports")
    _make_l0(iso_dir)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 0, p.stderr
    rep = _report(iso_dir)
    _assert_schema(rep)
    assert rep["gate"] == "pass" and rep["reasons"] == []
    assert rep["insufficient"] is False
    assert rep["canary"]["active_n"] == 6 and rep["canary"]["covered_n"] == 6
    assert rep["canary"]["allowed_regressions"] == 1   # max(1, floor(6×1/6))
    assert rep["replay"]["month"] == "2026-12"
    assert rep["noise_band"]["cell_flip_band"] == 0.1667


# ── capability spec 场景 1：回归 2 格 → fail 并列回归格 ─────────────────────


def test_gate_fail_on_two_regressed_cells(run_cli, iso_dir):
    """fixture 金丝雀结果回归 2 格 → gate=fail，报告列回归格（fail-closed）。"""
    _make_set(iso_dir)
    verdicts = {c: "pass" for c in MEMBERS}
    verdicts["c-02"] = verdicts["c-05"] = "fail"
    _fill_results(iso_dir, verdicts)
    _make_alert(iso_dir / "reports")
    _make_l0(iso_dir)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3, f"回归超带须 rc=3（实际 {p.returncode}）"
    rep = _report(iso_dir)
    assert rep["gate"] == "fail"
    assert "canary_regressed" in rep["reasons"]
    assert sorted(rep["canary"]["regressed"]) == ["c-02", "c-05"]  # 列回归格


# ── capability spec 场景 2：池不足 → fail + insufficient ────────────────────


def test_gate_insufficient_pool(run_cli, iso_dir):
    """可用金丝雀格数不足集合规模（6 格只覆盖 3）→ gate=fail 标注 insufficient。"""
    _make_set(iso_dir)
    _fill_results(iso_dir, {c: "pass" for c in MEMBERS[:3]})
    _make_alert(iso_dir / "reports")
    _make_l0(iso_dir)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3
    rep = _report(iso_dir)
    _assert_schema(rep)
    assert rep["gate"] == "fail"
    assert rep["insufficient"] is True
    assert "insufficient" in rep["reasons"]
    assert rep["canary"]["missing_n"] == 3


# ── fail-closed：三路输入缺任一路 ───────────────────────────────────────────


def test_gate_fail_closed_on_missing_inputs(run_cli, iso_dir):
    """无 replay alert、无 L0 结果 → missing_input:* fail（不猜不补）。"""
    _make_set(iso_dir)
    _fill_results(iso_dir, {c: "pass" for c in MEMBERS})
    (iso_dir / "reports").mkdir(parents=True)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3
    rep = _report(iso_dir)
    assert "missing_input:replay" in rep["reasons"]
    assert "missing_input:l0" in rep["reasons"]
    assert rep["gate"] == "fail"


def test_gate_non_signal_verdicts_not_in_denominator(run_cli, iso_dir):
    """非有效信号（infra / framework-error）不计分母、如实单列为覆盖缺口。"""
    _make_set(iso_dir)
    verdicts = {c: "pass" for c in MEMBERS}
    verdicts["c-06"] = "infra-timeout"
    _fill_results(iso_dir, verdicts)
    _make_alert(iso_dir / "reports")
    _make_l0(iso_dir)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3
    rep = _report(iso_dir)
    assert rep["insufficient"] is True
    assert any(x.startswith("c-06:") for x in rep["canary"]["unresolved"])


# ── 门判定口径（D2）：replay 带 / L0 带 / 保持率 2σ ────────────────────────


def test_gate_replay_and_l0_bands(run_cli, iso_dir):
    """replay 回归 2 格（带容许 1）→ replay_regressed；L0 回归在带内不触发。"""
    _make_set(iso_dir)
    _fill_results(iso_dir, {c: "pass" for c in MEMBERS})
    _make_alert(iso_dir / "reports", sampled_n=6, regressed=["m01", "m02"])
    _make_l0(iso_dir, n=12, fails=["inst-00"])  # 12 格容许 2，1 格在带内
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3
    rep = _report(iso_dir)
    assert "replay_regressed" in rep["reasons"]
    assert "l0_regressed" not in rep["reasons"]
    assert rep["l0"]["regressed_n"] == 1


def test_gate_retention_drop_over_two_sigma(run_cli, iso_dir):
    """全部 pass 但保持率均值跌 0.3（> 2σ=0.204）→ canary_retention_drop。"""
    _make_set(iso_dir)
    retention = {c: 4 for c in MEMBERS}   # 4/5 = 0.8 → drop 0.2 ≤ 0.204 不触发
    retention["c-01"] = 3                  # 拉低均值 → drop > 0.204
    _fill_results(iso_dir, {c: "pass" for c in MEMBERS}, retention=retention)
    _make_alert(iso_dir / "reports")
    _make_l0(iso_dir)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3
    rep = _report(iso_dir)
    assert "canary_retention_drop" in rep["reasons"]
    assert rep["canary"]["retention"]["mean"] is not None


# ── 基架错误面（rc=1） ──────────────────────────────────────────────────────


def test_gate_infra_errors(run_cli, iso_dir):
    """set.json 缺失 / --batch 非法 → rc=1（基架错误，非门判定）。"""
    p = run_cli("release_gate.py", "--batch", "b1", "--set", str(iso_dir / "nope.json"),
                "--canary-results", str(iso_dir), "--reports-root", str(iso_dir / "r"))
    assert p.returncode == 1
    _make_set(iso_dir)
    p = run_cli("release_gate.py", "--batch", "bad/batch", "--set", str(iso_dir / "set.json"),
                "--canary-results", str(iso_dir), "--reports-root", str(iso_dir / "r"))
    assert p.returncode == 1


# ── 发布门面板（任务 2.3）：report_html 读最新门报告渲染 v3 区块 ───────────


def _render_report_html(run_cli, iso_dir, *, with_gate=True):
    from tests.test_report_html import make_run, write_metrics
    runs = iso_dir / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "s1.baseline.json").write_text(
        json.dumps(make_run("s1", "baseline", "pass", 1)), encoding="utf-8")
    metrics = write_metrics(iso_dir / "metrics.json", ["baseline"])
    out = iso_dir / "report.html"
    extra = []
    if with_gate:
        extra = ["--gate-report", str(iso_dir / "reports" / "gate" / "gate-fixture"
                                       / "gate_report.json")]
    r = run_cli("report_html.py", "--metrics", str(metrics), "--runs", str(runs),
                "--out", str(out), "--b-iters", "200", *extra)
    return r, out


def test_panel_renders_gate_report(run_cli, iso_dir):
    """门报告在场 → v3 发布门区块渲染判定徽标 / 金丝雀计数 / 回归格 / MDE。"""
    _make_set(iso_dir)
    verdicts = {c: "pass" for c in MEMBERS}
    verdicts["c-02"] = verdicts["c-05"] = "fail"   # 2 格超带 → gate fail
    _fill_results(iso_dir, verdicts)
    _make_alert(iso_dir / "reports")
    _make_l0(iso_dir)
    p = _gate(run_cli, iso_dir)
    assert p.returncode == 3
    r, out = _render_report_html(run_cli, iso_dir)
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    assert 'id="release-gate"' in html_text                     # v3 区块在场
    assert 'data-field="gate.judgment">fail' in html_text       # 判定徽标
    assert 'data-field="gate.canary.active_n">6' in html_text   # 金丝雀计数
    assert "c-02" in html_text                                  # 回归格清单
    assert "canary_regressed" in html_text                      # fail 原因
    assert "0.204" in html_text                                 # MDE 可检出效应


def test_panel_em_dash_without_gate_report(run_cli, iso_dir):
    """无门报告 → 区块照常渲染，缺口显「—」而非 0（§5.4 口径纪律）。"""
    r, out = _render_report_html(run_cli, iso_dir, with_gate=False)
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    assert 'id="release-gate"' in html_text
    assert 'data-field="gate.judgment">—<' in html_text
    assert 'data-field="gate.canary.active_n">—<' in html_text


def test_panel_autodiscovers_latest_gate_report(run_cli, iso_dir):
    """缺省无 --gate-report → 按 reports 根下 gate/*/ 自动发现最新一份
    （generated_at 排序）。"""
    from tests.test_report_html import make_run, write_metrics
    batch = iso_dir / "reports" / "batch_x"
    (batch / "runs").mkdir(parents=True)
    (batch / "runs" / "s1.baseline.json").write_text(
        json.dumps(make_run("s1", "baseline", "pass", 1)), encoding="utf-8")
    metrics = write_metrics(batch / "metrics.json", ["baseline"])
    for name, ts, judgment in (("gate-old", "2026-01-01T00:00:00Z", "pass"),
                               ("gate-new", "2026-06-01T00:00:00Z", "fail")):
        d = iso_dir / "reports" / "gate" / name
        d.mkdir(parents=True)
        d.joinpath("gate_report.json").write_text(json.dumps({
            "schema_version": "1.0", "kind": "release_gate", "batch": name,
            "candidate": None, "generated_at": ts, "gate": judgment,
            "reasons": [] if judgment == "pass" else ["canary_regressed"],
            "insufficient": False,
            "canary": {"active_n": 6, "covered_n": 6, "regressed_n": 0,
                       "allowed_regressions": 1, "regressed": [],
                       "retention": {"mean": None}},
        }, ensure_ascii=False), encoding="utf-8")
    out = iso_dir / "report.html"
    r = run_cli("report_html.py", "--metrics", str(metrics), "--out", str(out),
                "--b-iters", "200")
    assert r.returncode == 0, r.stderr
    html_text = out.read_text(encoding="utf-8")
    assert 'data-field="gate.judgment">fail' in html_text     # 取最新（gate-new）
    assert 'data-field="gate.batch">gate-new' in html_text
