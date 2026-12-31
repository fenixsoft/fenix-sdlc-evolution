#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评测任务自动摄入管线：双任务源 → L1 候选全量清单（幂等）。

SPEC: add-eval-task-ingestion-pipeline（任务 1.1，design D3/D4/D6/D7）。

用法：
    python3 evaluation/ingest.py --source archive --fenixd-root <检出根> \
        [--out data/l1/l1_candidates.json]
    python3 evaluation/ingest.py --source l2a [--manifest data/l2a/l2a_manifest.json]

任务源（design D6：外部检出全程**只读**，候选只落本仓库）：
- ``archive``：fenixd 检出 ``<root>/spec/archive/``（相对路径见配置）→ L1 候选。
  每子目录 = 一条归档 SPEC；候选门槛 = 有引擎报告（``verification-report.md``
  或 ``engine_report.json``，缺者不产候选计入跳过）；era_flags 标时代风险
  （has_frozen_scenarios / has_engine_report / spec_created，口径同
  ``evaluation/backfill_archive.py``）；
- ``l2a``：读 ``data/l2a/l2a_manifest.json`` 现成清单（add-l2-featurebench-
  derivation 产物，仅含三端验证 valid 任务）→ L2-A 候选，**不现场重派生**
  （派生职责留在 07 号 SPEC）。manifest 缺失时报错退出（退出码 2）。

幂等（design D7）：候选 ID archive 源 = spec 名（幂等键 = spec 名 + 患者提交，
patient_commit 记入候选）、l2a 源 = ``task_id@base_commit``；``data/l1/
l1_candidates.json`` 为全量清单文件，重复合并同 ID 覆盖、ID 集不变；retired
条目保留在清单中不删除（versioned，人工审阅定夺）。

输出：
- ``data/l1/l1_candidates.json``：L1 候选全量清单（合并写）；
- stdout：一行 JSON 摘要（scanned / candidates / skipped / out 路径）。

退出码：0 成功；2 = 基架错误（fenixd 根 / 归档目录 / manifest 缺失）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML 为 run_replay 同款既有依赖
    yaml = None

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_CONFIG = EVAL_ROOT / "ingest_config.yaml"

ARCHIVE_DIR_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
CANDIDATES_SCHEMA = "l1-candidates"

# 引擎报告文件名（任一在场即 has_engine_report）：前者为 fenixd 归档现行
# 形态（data/path2/scan_archive.py 口径），后者为 SPEC 声明的显式文件名。
ENGINE_REPORT_NAMES = ("verification-report.md", "engine_report.json")


def utc_now_iso() -> str:
    """UTC ISO8601（秒粒度），运行时间戳与摘要 finished_at 口径。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_spec_yaml(path: Path) -> dict:
    """.spec.yaml 最小行解析（顶层标量键；schema/created/title/patient 等）。"""
    out: dict = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*?)\s*$", line)
            if m and not line.startswith((" ", "\t", "-")):
                out[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def parse_date(s) -> str | None:
    """日历日口径解析（同 backfill_archive.parse_date），失败返回 None。"""
    if not isinstance(s, str):
        return None
    try:
        datetime.fromisoformat(s.strip()[:10])
        return s.strip()[:10]
    except ValueError:
        return None


def has_frozen_scenarios(spec_dir: Path) -> bool:
    """归档 SPEC 是否含 specs/*/spec.md 冻结 WHEN/THEN（era_flags 口径）。"""
    specs = spec_dir / "specs"
    if not specs.is_dir():
        return False
    for p in sorted(specs.glob("*/spec.md")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "WHEN" in text and "THEN" in text:
            return True
    return False


def engine_report_in(spec_dir: Path) -> str | None:
    """归档目录内的引擎报告文件名（ENGINE_REPORT_NAMES 顺序探测）。"""
    for name in ENGINE_REPORT_NAMES:
        if (spec_dir / name).is_file():
            return name
    return None


def scan_archive_source(root: Path, archive_dir: str) -> tuple[list[dict], int, dict]:
    """扫描 fenixd 归档 → (候选, scanned, skipped_by_reason)。

    目录名形如 ``YYYY-MM-DD-<spec 名>``（无日期前缀的目录归档日记 null）。
    缺 .spec.yaml 的目录容错跳过（malformed_archive + stderr 警告）；
    缺引擎报告的目录不产候选（missing_engine_report）。
    """
    archive = root / archive_dir
    if not archive.is_dir():
        print(f"错误: 归档目录不存在: {archive}", file=sys.stderr)
        sys.exit(2)
    candidates: list[dict] = []
    scanned = 0
    skipped: dict[str, int] = {}
    for d in sorted(p for p in archive.iterdir() if p.is_dir()):
        scanned += 1
        m = ARCHIVE_DIR_DATE.match(d.name)
        if m:
            archived_day, spec_name = m.group(1), m.group(2)
        else:
            archived_day, spec_name = None, d.name
        meta = parse_spec_yaml(d / ".spec.yaml")
        if not meta:
            skipped["malformed_archive"] = skipped.get("malformed_archive", 0) + 1
            print(f"警告: 跳过缺 .spec.yaml 的归档目录: {d.name}", file=sys.stderr)
            continue
        report_name = engine_report_in(d)
        if report_name is None:
            skipped["missing_engine_report"] = skipped.get("missing_engine_report", 0) + 1
            continue
        frozen = has_frozen_scenarios(d)
        patient = meta.get("patient") or meta.get("patient_commit") or None
        created = parse_date(meta.get("created"))
        era_flags = {
            "has_frozen_scenarios": frozen,
            "has_engine_report": True,
            "spec_created": created,
        }
        era_risks = []
        if not frozen:
            era_risks.append("no_frozen_scenarios")
        if not patient:
            era_risks.append("no_patient_commit")
        if created is None:
            era_risks.append("missing_spec_created")
        candidates.append({
            "id": spec_name,
            "source": "archive",
            "spec": spec_name,
            "archive_dir": d.name,
            "archived_date": archived_day,
            "spec_created": created,
            "title": meta.get("title"),
            "patient_commit": patient,
            "engine_report": report_name,
            "era_flags": era_flags,
            "era_risks": era_risks,
            "retired": False,
            "retire_ref": None,
        })
    return candidates, scanned, skipped


def scan_l2a_source(manifest_path: Path) -> tuple[list[dict], int, dict]:
    """读 l2a 现成清单 → (候选, scanned, skipped_by_reason)，不现场重派生。

    manifest 缺失：报错退出（design D4，退出码 2）。清单条目缺 task_id 或
    base_commit 的容错跳过（malformed_manifest_entry + stderr 警告）。
    """
    if not manifest_path.is_file():
        print(f"错误: l2a manifest 缺失: {manifest_path}", file=sys.stderr)
        sys.exit(2)
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"错误: l2a manifest 不可解析: {manifest_path} ({exc})", file=sys.stderr)
        sys.exit(2)
    tasks = data.get("tasks", []) if isinstance(data, dict) else []
    candidates: list[dict] = []
    skipped: dict[str, int] = {}
    for t in tasks:
        if not isinstance(t, dict) or not t.get("task_id") or not t.get("base_commit"):
            skipped["malformed_manifest_entry"] = skipped.get("malformed_manifest_entry", 0) + 1
            print("警告: 跳过缺 task_id/base_commit 的 manifest 条目", file=sys.stderr)
            continue
        task_id = str(t["task_id"])
        base_commit = str(t["base_commit"])
        # 任务包引用：manifest 同级的 tasks/<task_id>/（data/l2a/tasks/<id>/）
        package_dir = manifest_path.parent / "tasks" / task_id
        try:
            package_ref = str(package_dir.relative_to(REPO_ROOT))
        except ValueError:
            package_ref = str(package_dir)
        candidates.append({
            "id": f"{task_id}@{base_commit}",
            "source": "l2a",
            "task_id": task_id,
            "base_commit": base_commit,
            "repo_name": t.get("repo_name"),
            "family": t.get("family"),
            "difficulty": t.get("difficulty"),
            "validated_at": t.get("validated_at"),
            "task_package": package_ref,
            "hidden_test_path": t.get("hidden_test_path"),
            "p2p_test_path": t.get("p2p_test_path"),
            "manifest_ref": _rel_to_repo(manifest_path),
            "retired": False,
            "retire_ref": None,
        })
    return candidates, len(tasks), skipped


def _rel_to_repo(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def load_candidates(path: Path) -> list[dict]:
    """读现有全量清单（缺失/损坏容错：空清单 + stderr 警告）。"""
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data.get("candidates", []) if isinstance(data, dict) else []
        return [c for c in items if isinstance(c, dict) and c.get("id")]
    except (OSError, ValueError) as exc:
        print(f"警告: 现有候选清单不可读，按空清单处理: {path} ({exc})", file=sys.stderr)
        return []


def merge_candidates(existing: list[dict], fresh: list[dict]) -> list[dict]:
    """按 ID 合并（同 ID 覆盖），retired 状态粘滞（退休条目保留不删除）。"""
    by_id = {c["id"]: dict(c) for c in existing}
    for c in fresh:
        old = by_id.get(c["id"])
        if old and old.get("retired") and not c.get("retired"):
            # 本次运行未携退役结论：继承既有 retired 粘滞标记（design D5）
            c["retired"] = True
            c["retire_ref"] = old.get("retire_ref")
        by_id[c["id"]] = c
    return sorted(by_id.values(), key=lambda c: (c.get("source", ""), c["id"]))


def write_candidates(path: Path, merged: list[dict], refresh_due: bool) -> None:
    """全量清单原子落盘（重复运行重写后 ID 集不变，design D7）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": CANDIDATES_SCHEMA,
        "updated_at": utc_now_iso(),
        "refresh_due": refresh_due,
        "counts": {
            "total": len(merged),
            "by_source": {
                src: sum(1 for c in merged if c.get("source") == src)
                for src in sorted({c.get("source", "") for c in merged})
            },
        },
        "candidates": merged,
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="评测任务自动摄入管线（archive/l2a 双源 → L1 候选全量清单，幂等）")
    ap.add_argument("--source", required=True, choices=["archive", "l2a"],
                    help="任务源：archive（fenixd 归档）| l2a（现成清单）")
    ap.add_argument("--fenixd-root", default=None,
                    help="fenixd 检出根（archive 源必需，只读）")
    ap.add_argument("--manifest", default=None,
                    help="l2a manifest 路径覆盖（默认取配置/内建缺省）")
    ap.add_argument("--out", default=None,
                    help="候选清单输出路径（默认 data/l1/l1_candidates.json）")
    args = ap.parse_args(argv)

    out_path = Path(args.out) if args.out else REPO_ROOT / "data" / "l1" / "l1_candidates.json"

    started_at = utc_now_iso()
    if args.source == "archive":
        if not args.fenixd_root:
            print("错误: --source archive 需要 --fenixd-root", file=sys.stderr)
            return 2
        root = Path(args.fenixd_root)
        if not root.is_dir():
            print(f"错误: fenixd 根目录不存在: {root}", file=sys.stderr)
            return 2
        fresh, scanned, skipped = scan_archive_source(root, "spec/archive")
        fenixd_root = str(root)
    else:
        manifest = Path(args.manifest) if args.manifest else (
            REPO_ROOT / "data" / "l2a" / "l2a_manifest.json")
        fresh, scanned, skipped = scan_l2a_source(manifest)
        fenixd_root = None

    existing = load_candidates(out_path)
    merged = merge_candidates(existing, fresh)
    write_candidates(out_path, merged, refresh_due=False)

    print(json.dumps({
        "source": args.source,
        "scanned": scanned,
        "candidates": len(fresh),
        "skipped": sum(skipped.values()),
        "skipped_by_reason": skipped,
        "total_in_list": len(merged),
        "fenixd_root": fenixd_root,
        "out": str(out_path),
        "started_at": started_at,
        "finished_at": utc_now_iso(),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
