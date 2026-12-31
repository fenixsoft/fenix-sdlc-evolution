"""ingest.py 黑盒 CLI 契约用例。

SPEC: add-eval-task-ingestion-pipeline（T2.1）。锁定契约（specs/task-ingestion/
spec.md 场景基线）：
- 候选产出（archive 源）：fixture 归档 3 条（1 条缺引擎报告）→ 候选 2 条、
  skipped 1（missing_engine_report），每条含 era_flags；
- 幂等：同源运行两次 → 候选 ID 集合相同；
- L2-A 源：fixture manifest（3 条 valid 任务）→ 候选 3 条，每条含任务包引用
  与幂等键（task_id + base_commit）；
- 退役标记：审计报告存在且 1 条候选被判不可解 → 该候选 retired: true 并附
  审计报告引用且不从清单删除；报告缺失 → 退役阶段跳过、摘要计
  audit_unavailable、退出码 0；
- 刷新到期：refresh_cadence_days: 90 且距上次 finished_at 超 90 天 →
  refresh_due: true；
- 运行摘要：sources 逐源 scanned/candidates/skipped + skipped_by_reason +
  started_at/finished_at/fenixd_root/config_fingerprint；
- 入参契约：--validate 自检 rc=0、manifest 缺失 rc=2 且摘要计
  manifest_missing、缺 --source/--retire rc=2。

禁触清单遵守（tests/ 准入标准）：零网络、不触真实 fenixd 检出（fixture 归档
组装进 pytest tmp 的 fenixd 根）、夹具样本自造于 pytest tmp（候选清单 /
运行摘要 / 审计报告全部 iso_dir 内），单用例墙钟 10s 量级。
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from conftest import PROJECT_ROOT

FIXTURE_ARCHIVE = PROJECT_ROOT / "tests" / "fixtures" / "ingest_archive"
FIXTURE_L2A = PROJECT_ROOT / "tests" / "fixtures" / "ingest_l2a" / "l2a_manifest.json"

AUDIT_ACTIONS = "actions: [retire, repair, unsolvable]"


def build_fenixd_root(iso_dir: Path) -> Path:
    """把 fixture 归档（3 条）组装进 tmp fenixd 根的 spec/archive/（真实布局）。"""
    root = iso_dir / "fenixd-root"
    archive = root / "spec" / "archive"
    archive.mkdir(parents=True)
    for d in sorted(p for p in FIXTURE_ARCHIVE.iterdir() if p.is_dir()):
        shutil.copytree(d, archive / d.name)
    return root


def write_config(iso_dir: Path, *, audit_report: str | None = None,
                 cadence: int = 90) -> Path:
    """tmp 内建最小配置（retire.audit_report 缺省指向 tmp 缺失路径）。"""
    cfg = {
        "schema": "ingest-config",
        "refresh_cadence_days": cadence,
        "retire": {
            "audit_report": audit_report or str(iso_dir / "missing_audit.json"),
            "actions": ["retire", "repair", "unsolvable"],
        },
    }
    p = iso_dir / "ingest_config.yaml"
    p.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return p


def run_ingest(run_cli, iso_dir: Path, *args: str):
    out = iso_dir / "l1_candidates.json"
    report = iso_dir / "last_run.json"
    full = (*args, "--out", str(out), "--report", str(report))
    proc = run_cli("ingest.py", *full)
    return proc, out, report


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ---- 自检与入参契约 ----

def test_validate_selfcheck(run_cli, iso_dir):
    """--validate 自检模式：rc=0、零写入、配置键面完整。"""
    cfg = write_config(iso_dir)
    proc, out, report = run_ingest(run_cli, iso_dir, "--validate", "--config", str(cfg))
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["validate"] == "ok"
    assert payload["missing_keys"] == []
    assert not out.exists() and not report.exists()  # 自检零写入


def test_missing_source_arg(run_cli, iso_dir):
    """缺 --source/--retire → rc=2 基架错误。"""
    proc, _, _ = run_ingest(run_cli, iso_dir)
    assert proc.returncode == 2
    assert "--source" in proc.stderr


# ---- 归档源：候选产出 / 跳过计数 / era_flags（spec「候选产出」「摘要字段完备」场景）----

def test_archive_candidates_and_skips(run_cli, iso_dir):
    """fixture 归档 3 条（1 缺报告）→ 候选 2 条、skipped 1、每条含 era_flags。"""
    root = build_fenixd_root(iso_dir)
    proc, out, report = run_ingest(
        run_cli, iso_dir, "--source", "archive", "--fenixd-root", str(root))
    assert proc.returncode == 0, proc.stderr

    summary = load(report)
    (src,) = summary["sources"]
    assert src["source"] == "archive"
    assert src["scanned"] == 3
    assert src["candidates"] == 2
    assert src["skipped"] == 1
    assert summary["skipped_by_reason"]["missing_engine_report"] == 1
    assert summary["fenixd_root"] == str(root)
    assert summary["started_at"] and summary["finished_at"]
    assert summary["config_fingerprint"]

    listing = load(out)
    by_id = {c["id"]: c for c in listing["candidates"]}
    assert set(by_id) == {"sample-a", "sample-c"}
    for c in by_id.values():
        assert c["source"] == "archive"
        assert set(c["era_flags"]) >= {"has_frozen_scenarios", "has_engine_report"}
        assert isinstance(c["era_flags"]["spec_created"], str)
        assert c["era_flags"]["has_engine_report"] is True
    # 时代风险标注：缺患者提交/冻结场景的候选带对应风险项
    assert "no_patient_commit" in by_id["sample-c"]["era_risks"]
    assert by_id["sample-a"]["patient_commit"].startswith("e1ef63b7")
    # 双引擎报告形态探测：sample-a=engine_report.json、sample-c=verification-report.md
    assert by_id["sample-a"]["engine_report"] == "engine_report.json"
    assert by_id["sample-c"]["engine_report"] == "verification-report.md"


def test_archive_root_missing(run_cli, iso_dir):
    """fenixd 根不存在 → rc=2 基架错误。"""
    proc, _, _ = run_ingest(
        run_cli, iso_dir, "--source", "archive",
        "--fenixd-root", str(iso_dir / "no-such-root"))
    assert proc.returncode == 2


# ---- 幂等（spec「幂等」场景，design D7）----

def test_idempotent_rerun(run_cli, iso_dir):
    """同源运行两次 → 候选 ID 集合相同。"""
    root = build_fenixd_root(iso_dir)
    proc1, out, _ = run_ingest(
        run_cli, iso_dir, "--source", "archive", "--fenixd-root", str(root))
    assert proc1.returncode == 0, proc1.stderr
    ids1 = [c["id"] for c in load(out)["candidates"]]

    proc2, out2, _ = run_ingest(
        run_cli, iso_dir, "--source", "archive", "--fenixd-root", str(root))
    assert proc2.returncode == 0, proc2.stderr
    ids2 = [c["id"] for c in load(out2)["candidates"]]

    assert ids1 == ids2
    assert len(ids1) == len(set(ids1))  # ID 唯一


# ---- L2-A 源（spec「L2-A 候选产出」场景，design D4）----

def test_l2a_candidates(run_cli, iso_dir):
    """fixture manifest（3 条 valid）→ 候选 3 条，含任务包引用与幂等键。"""
    proc, out, report = run_ingest(
        run_cli, iso_dir, "--source", "l2a", "--manifest", str(FIXTURE_L2A))
    assert proc.returncode == 0, proc.stderr

    summary = load(report)
    (src,) = summary["sources"]
    assert (src["scanned"], src["candidates"], src["skipped"]) == (3, 3, 0)

    listing = load(out)
    assert len(listing["candidates"]) == 3
    for c in listing["candidates"]:
        assert c["source"] == "l2a"
        # 幂等键：task_id + base_commit（候选 ID 逐字拼合 + 字段双登记）
        assert c["id"] == f"{c['task_id']}@{c['base_commit']}"
        assert c["base_commit"] and c["task_id"]
        # 任务包引用
        assert c["task_package"].startswith("tests/fixtures/ingest_l2a/tasks/")
        assert c["hidden_test_path"] and c["p2p_test_path"]


def test_l2a_manifest_missing(run_cli, iso_dir):
    """manifest 缺失 → rc=2 报错退出（D4），摘要计 manifest_missing。"""
    proc, _, report = run_ingest(
        run_cli, iso_dir, "--source", "l2a",
        "--manifest", str(iso_dir / "no-such-manifest.json"))
    assert proc.returncode == 2
    assert "manifest 缺失" in proc.stderr
    summary = load(report)
    assert summary["status"] == "error"
    assert summary["skipped_by_reason"]["manifest_missing"] == 1


# ---- 退役标记（spec「依据审计报告退役」「审计报告缺失降级」场景，design D2/D5）----

def _seed_l2a_candidates(run_cli, iso_dir, out, report):
    proc, _, _ = run_ingest(run_cli, iso_dir, "--source", "l2a",
                            "--manifest", str(FIXTURE_L2A),
                            "--out", str(out), "--report", str(report))
    assert proc.returncode == 0, proc.stderr


def test_retire_marks_candidate(run_cli, iso_dir):
    """审计报告存在且 1 条候选被判不可解 → retired: true + 引用 + 不删除。"""
    out = iso_dir / "l1.json"
    report = iso_dir / "run.json"
    _seed_l2a_candidates(run_cli, iso_dir, out, report)

    audit = iso_dir / "audit.json"
    audit.write_text(json.dumps({
        "schema": "benchmark-audit-health",
        "results": [
            {"task_id": "l2a-f01", "action": "unsolvable", "note": "参考上不可解"},
            {"task_id": "l2a-f02", "action": "ok"},
        ],
    }, ensure_ascii=False), encoding="utf-8")
    cfg = write_config(iso_dir, audit_report=str(audit))

    proc, out2, report2 = run_ingest(run_cli, iso_dir, "--retire",
                                     "--config", str(cfg),
                                     "--out", str(out), "--report", str(report))
    assert proc.returncode == 0, proc.stderr

    listing = load(out2)
    by_task = {c["task_id"]: c for c in listing["candidates"]}
    assert len(listing["candidates"]) == 3  # 退休条目保留在清单中不删除
    hit = by_task["l2a-f01"]
    assert hit["retired"] is True
    assert hit["retire_ref"]["action"] == "unsolvable"
    assert hit["retire_ref"]["entry"] == "l2a-f01"
    assert audit.name in hit["retire_ref"]["report"]
    assert by_task["l2a-f02"]["retired"] is False
    assert by_task["l2a-f03"]["retired"] is False

    summary = load(report2)
    assert summary["retire"]["ran"] is True
    assert summary["retire"]["marked"] == 1


def test_retire_audit_missing_degrades(run_cli, iso_dir):
    """配置的审计报告缺失 → 退役阶段跳过、摘要计 audit_unavailable、退出码 0。"""
    out = iso_dir / "l1.json"
    report = iso_dir / "run.json"
    _seed_l2a_candidates(run_cli, iso_dir, out, report)
    cfg = write_config(iso_dir, audit_report=str(iso_dir / "no-such-audit.json"))

    proc, out2, report2 = run_ingest(run_cli, iso_dir, "--retire",
                                     "--config", str(cfg),
                                     "--out", str(out), "--report", str(report))
    assert proc.returncode == 0, proc.stderr
    summary = load(report2)
    assert summary["skipped_by_reason"]["audit_unavailable"] == 1
    assert summary["retire"]["ran"] is False
    assert all(c["retired"] is False for c in load(out2)["candidates"])


def test_retire_sticky_across_rescan(run_cli, iso_dir):
    """retired 粘滞：后续无退役结论的重扫不抹除既有 retired（D5 保留不删除）。"""
    out = iso_dir / "l1.json"
    report = iso_dir / "run.json"
    _seed_l2a_candidates(run_cli, iso_dir, out, report)
    audit = iso_dir / "audit.json"
    audit.write_text(json.dumps(
        {"results": [{"task_id": "l2a-f01", "action": "retire"}]}), encoding="utf-8")
    cfg = write_config(iso_dir, audit_report=str(audit))
    proc, _, _ = run_ingest(run_cli, iso_dir, "--retire", "--config", str(cfg),
                            "--out", str(out), "--report", str(report))
    assert proc.returncode == 0, proc.stderr

    # 无审计报告（降级跳过）的后续重扫：retired 保持
    cfg2 = write_config(iso_dir, audit_report=str(iso_dir / "absent.json"))
    proc, out2, _ = run_ingest(run_cli, iso_dir, "--retire", "--config", str(cfg2),
                               "--out", str(out), "--report", str(report))
    assert proc.returncode == 0, proc.stderr
    hit = [c for c in load(out2)["candidates"] if c["task_id"] == "l2a-f01"][0]
    assert hit["retired"] is True


# ---- 季度刷新（spec「刷新到期标记」场景，design D8）----

def test_refresh_due_after_cadence(run_cli, iso_dir):
    """距上次 finished_at 超 90 天 → 候选清单标记 refresh_due: true。"""
    root = build_fenixd_root(iso_dir)
    cfg = write_config(iso_dir, cadence=90)
    base = ("--config", str(cfg))

    proc, out, _ = run_ingest(run_cli, iso_dir, *base, "--source", "archive",
                              "--fenixd-root", str(root))
    assert proc.returncode == 0, proc.stderr
    assert load(out)["refresh_due"] is False  # 首跑基线不触发

    # 伪造上一次运行摘要：finished_at = 100 天前
    report = iso_dir / "last_run.json"
    summary = load(report)
    summary["finished_at"] = (
        datetime.now(timezone.utc) - timedelta(days=100)).isoformat(timespec="seconds")
    report.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")

    proc, out, report2 = run_ingest(run_cli, iso_dir, *base, "--source", "archive",
                                    "--fenixd-root", str(root))
    assert proc.returncode == 0, proc.stderr
    assert load(out)["refresh_due"] is True
    assert load(report2)["refresh_due"] is True
    assert load(report2)["refresh_cadence_days"] == 90


# ---- 合并（design D7：全量清单、双源并入）----

def test_merge_both_sources(run_cli, iso_dir):
    """archive 与 l2a 先后运行并入同一全量清单，ID 集稳定且双源并存。"""
    root = build_fenixd_root(iso_dir)
    proc, out, _ = run_ingest(run_cli, iso_dir, "--source", "archive",
                              "--fenixd-root", str(root))
    assert proc.returncode == 0, proc.stderr
    proc, out, _ = run_ingest(run_cli, iso_dir, "--source", "l2a",
                              "--manifest", str(FIXTURE_L2A))
    assert proc.returncode == 0, proc.stderr

    listing = load(out)
    sources = {c["source"] for c in listing["candidates"]}
    assert sources == {"archive", "l2a"}
    assert listing["counts"]["by_source"] == {"archive": 2, "l2a": 3}
    assert listing["counts"]["total"] == 5
    ids = [c["id"] for c in listing["candidates"]]
    assert len(ids) == len(set(ids))
