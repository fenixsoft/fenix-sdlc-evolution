"""replay_job.py 黑盒 CLI 契约用例（SPEC add-monthly-replay-job 任务 1.2）。

锁定契约（禁触真实重放/真构建——全部经 --dry-run / --from-runs 离线面，
manifest / reports / runs 一律落在用例 tmp 隔离区，不触 evaluation/runs、
evaluation/reports 实验残留）：
- 确定性（design D5 / spec「可重复」场景）：同月 + 同池快照两次抽样输出
  逐字节一致；月份变入种子 → 抽中集合变化；
- 分层（design D3）：池内 group 占比分配（最大余数法，余量同值按组名字典
  序优先），30 格池（R/A/S 各 10）抽 10 → A4/R3/S3；
- 回归清单（spec「回归清单」场景）：verdict=fail 的格进 alert.json 的
  regressed 与报告回归清单；无回归时 regressed_n=0 不触发告警；
  缺运行记录的格归非有效信号，不计回归；
- 「被看见」通道（design D1）：批次目录落 metrics.json + report.html，
  report_index.py 目录发现自动收录 replay_<YYYY-MM>。
"""

from __future__ import annotations

import hashlib
import json

MONTH = "2026-12"
REGRESSED_CELL = "a-cell-02"  # 抽样固定（种子确定），回归格预先按清单对号


def _make_manifest(root):
    """30 格迷你池（R/A/S 各 10，字段形态对齐 data/path2/snapshot_manifest.json）。"""
    entries = []
    for gi, group in enumerate(("R", "A", "S")):
        for i in range(10):
            entries.append({
                "name": f"{group.lower()}-cell-{i:02d}",
                "group": group,
                "patient": f"{gi}{i}" * 8,
                "anchor_date": f"2026-0{gi + 1}-15T10:00:00+08:00",
            })
    path = root / "snapshot_manifest.json"
    path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return path


def _dry_run(run_cli, manifest, month=MONTH):
    p = run_cli("replay_job.py", "--month", month, "--dry-run",
                "--manifest", str(manifest))
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def _write_run_record(runs_dir, spec, verdict, ts="20261231T000000Z"):
    rec = {
        "run_id": f"{spec}.baseline.{ts}", "arm": "baseline", "spec": spec,
        "verdict": verdict,
        "frozen_pass_n": 5,
        "replay_pass_n": 4 if verdict == "fail" else 5,
        "regressed_scenarios": ["scen-x"] if verdict == "fail" else [],
        "reason": "冻结期望 pass 集未全保持" if verdict == "fail" else None,
        "ruler": {"status_source": "engine_report.json"},
        "wallclock": 100.0,
    }
    path = runs_dir / f"{spec}.baseline.{ts}.json"
    path.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return path


def _fill_runs(runs_dir, sampled_names, regressed=()):
    """按抽中清单造运行记录；缺省全 pass，regressed 里的格 verdict=fail。"""
    for name in sampled_names:
        _write_run_record(runs_dir, name,
                          "fail" if name in regressed else "pass")


def test_dry_run_deterministic_same_month(run_cli, iso_dir):
    """同月 + 同池快照两次抽样 → stdout JSON 逐字节一致（spec「可重复」场景）。"""
    manifest = _make_manifest(iso_dir)
    first = _dry_run(run_cli, manifest)
    second = _dry_run(run_cli, manifest)
    assert first == second
    assert len(first["sampled"]) == 10
    # 池 manifest sha256 入样（D5 报告溯源字段的数据源）
    assert first["manifest_sha256"] == hashlib.sha256(manifest.read_bytes()).hexdigest()


def test_dry_run_stratified_allocation(run_cli, iso_dir):
    """30 格池（R/A/S 各 10）抽 10 → 最大余数法 A4/R3/S3（design D3）。"""
    d = _dry_run(run_cli, _make_manifest(iso_dir))
    assert d["allocation"] == {"A": 4, "R": 3, "S": 3}
    counts = {}
    for s in d["sampled"]:
        counts[s["group"]] = counts.get(s["group"], 0) + 1
    assert counts == {"A": 4, "R": 3, "S": 3}
    names = [s["spec"] for s in d["sampled"]]
    assert len(names) == len(set(names)) == 10


def test_dry_run_month_changes_sample(run_cli, iso_dir):
    """月份入种子（sha256(month|manifest|spec)）：换月抽中集合变化（D5）。"""
    manifest = _make_manifest(iso_dir)
    dec = [s["spec"] for s in _dry_run(run_cli, manifest, "2026-12")["sampled"]]
    nov = [s["spec"] for s in _dry_run(run_cli, manifest, "2026-11")["sampled"]]
    assert dec != nov


def test_month_format_validation(run_cli):
    """非法月份（非 YYYY-MM）→ rc=1 + stderr 指向性报错，不产出任何东西。"""
    p = run_cli("replay_job.py", "--month", "2026-13", "--dry-run")
    assert p.returncode == 1
    assert "非法" in p.stderr


def test_manifest_missing_exit1(run_cli, iso_dir):
    """manifest 缺失 → rc=1 基架错误（不裸栈）。"""
    p = run_cli("replay_job.py", "--month", MONTH, "--dry-run",
                "--manifest", str(iso_dir / "absent.json"))
    assert p.returncode == 1
    assert "snapshot_manifest" in p.stderr


def test_from_runs_regressed_lists_cell_and_alert(run_cli, iso_dir):
    """fixture 1 格回归 → alert.json 列该格、报告含回归清单（spec「回归清单」场景）。

    另造一份该格的 .rejudge.json（verdict=pass）验证记录发现排除 rejudge
    修正件——若误取 rejudge，回归将被静默吞掉。
    """
    manifest = _make_manifest(iso_dir)
    sampled = [s["spec"] for s in _dry_run(run_cli, manifest)["sampled"]]
    assert REGRESSED_CELL in sampled  # 抽样确定性保证回归格在清单内
    runs_dir = iso_dir / "runs"
    runs_dir.mkdir()
    _fill_runs(runs_dir, sampled, regressed={REGRESSED_CELL})
    (runs_dir / f"{REGRESSED_CELL}.baseline.20261231T000000Z.rejudge.json").write_text(
        json.dumps({"verdict": "pass", "regressed_scenarios": []}), encoding="utf-8")

    reports_root = iso_dir / "reports"
    p = run_cli("replay_job.py", "--month", MONTH, "--from-runs",
                "--manifest", str(manifest), "--reports-root", str(reports_root),
                "--runs-dir", str(runs_dir))
    assert p.returncode == 0, p.stderr

    alert = json.loads((reports_root / f"replay_{MONTH}" / "alert.json").read_text(encoding="utf-8"))
    # D1 最小 schema：字段恰为六键，不增删
    assert set(alert) == {"month", "era", "sampled", "regressed", "regressed_n", "generated_at"}
    assert alert["month"] == MONTH
    assert alert["sampled"] == sampled
    assert alert["regressed"] == [REGRESSED_CELL]
    assert alert["regressed_n"] == 1

    batch = reports_root / f"replay_{MONTH}"
    assert (batch / "report.html").is_file()  # D1：report.html + metrics.json 在场（索引发现判据）
    assert (batch / "metrics.json").is_file()
    metrics = json.loads((batch / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["counts"] == {"total": 10, "pass": 9, "regressed": 1, "non_signal": 0}
    md = (batch / "report.md").read_text(encoding="utf-8")
    assert f"`{REGRESSED_CELL}`" in md, "回归格未列入报告"
    assert "已触发告警" in md
    assert "{{" not in md, "模板占位符残留"


def test_from_runs_no_regress_alert_zero(run_cli, iso_dir):
    """全 pass → 告警不触发（regressed_n=0），alert.json 仍按 D1 落盘。"""
    manifest = _make_manifest(iso_dir)
    sampled = [s["spec"] for s in _dry_run(run_cli, manifest)["sampled"]]
    runs_dir = iso_dir / "runs"
    runs_dir.mkdir()
    _fill_runs(runs_dir, sampled)
    reports_root = iso_dir / "reports"
    p = run_cli("replay_job.py", "--month", MONTH, "--from-runs",
                "--manifest", str(manifest), "--reports-root", str(reports_root),
                "--runs-dir", str(runs_dir))
    assert p.returncode == 0, p.stderr
    alert = json.loads((reports_root / f"replay_{MONTH}" / "alert.json").read_text(encoding="utf-8"))
    assert alert["regressed"] == [] and alert["regressed_n"] == 0
    md = (reports_root / f"replay_{MONTH}" / "report.md").read_text(encoding="utf-8")
    assert "未触发" in md


def test_from_runs_missing_record_is_non_signal(run_cli, iso_dir):
    """缺运行记录的格 → 非有效信号单列（不计回归、不伪装 pass）。"""
    manifest = _make_manifest(iso_dir)
    sampled = [s["spec"] for s in _dry_run(run_cli, manifest)["sampled"]]
    runs_dir = iso_dir / "runs"
    runs_dir.mkdir()
    _fill_runs(runs_dir, sampled[1:])  # 首格故意缺记录
    reports_root = iso_dir / "reports"
    p = run_cli("replay_job.py", "--month", MONTH, "--from-runs",
                "--manifest", str(manifest), "--reports-root", str(reports_root),
                "--runs-dir", str(runs_dir))
    assert p.returncode == 0, p.stderr
    metrics = json.loads((reports_root / f"replay_{MONTH}" / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["counts"]["non_signal"] == 1
    assert metrics["counts"]["regressed"] == 0
    md = (reports_root / f"replay_{MONTH}" / "report.md").read_text(encoding="utf-8")
    assert sampled[0] in md and "运行记录缺失" in md


def test_batch_dir_discovered_by_report_index(run_cli, iso_dir):
    """design D1「被看见」通道：批次目录含 metrics.json/report.html，
    report_index.py 目录发现把 replay_<YYYY-MM> 收录进跨批索引。"""
    manifest = _make_manifest(iso_dir)
    sampled = [s["spec"] for s in _dry_run(run_cli, manifest)["sampled"]]
    runs_dir = iso_dir / "runs"
    runs_dir.mkdir()
    _fill_runs(runs_dir, sampled)
    reports_root = iso_dir / "reports"
    p = run_cli("replay_job.py", "--month", MONTH, "--from-runs",
                "--manifest", str(manifest), "--reports-root", str(reports_root),
                "--runs-dir", str(runs_dir))
    assert p.returncode == 0, p.stderr
    pi = run_cli("report_index.py", "--reports-dir", str(reports_root),
                 "--out", str(reports_root / "index.html"))
    assert pi.returncode == 0, pi.stderr
    index_html = (reports_root / "index.html").read_text(encoding="utf-8")
    assert f"replay_{MONTH}" in index_html
