#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评测任务自动摄入管线：双任务源 → L1 候选全量清单（幂等）。

SPEC: add-eval-task-ingestion-pipeline（任务 1.1/1.2/1.3，design D3-D8）。

用法：
    python3 evaluation/ingest.py --source archive --fenixd-root <检出根> \
        [--config evaluation/ingest_config.yaml] [--retire]
    python3 evaluation/ingest.py --source l2a [--manifest data/l2a/l2a_manifest.json]
    python3 evaluation/ingest.py --validate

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

退役标记（design D2/D5，``--retire``）：读配置的 benchmark_audit 报告
（缺省 ``evaluation/reports/benchmark_audit/health.json``，以
add-benchmark-audit-cadence 实际交付为准），候选命中不可解/需修复条目 →
``retired: true`` 并附审计报告引用；报告缺失或该 SPEC 未实现时退役阶段
跳过并在摘要计 ``skipped_by_reason.audit_unavailable``，不报错（退出码 0）。

季度刷新（design D8）：``refresh_cadence_days`` 配置刷新节律；距上一次
``last_run.json`` 的 ``finished_at`` 超过节律天数 → 本次运行摘要在候选清单
中标记 ``refresh_due: true``。

运行摘要（design D8）：逐源 ``scanned`` / ``candidates`` / ``skipped`` 计数
+ ``skipped_by_reason`` 分类 + ``started_at`` / ``finished_at`` /
``fenixd_root`` / ``config_fingerprint`` 落
``evaluation/reports/ingestion/last_run.json``。

输出：
- ``data/l1/l1_candidates.json``：L1 候选全量清单（合并写，含 refresh_due）；
- ``evaluation/reports/ingestion/last_run.json``：最近一次运行摘要；
- stdout：一行 JSON 摘要（scanned / candidates / skipped / out 路径）。

退出码：0 成功；2 = 基架错误（fenixd 根 / 归档目录 / manifest 缺失）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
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
LAST_RUN_SCHEMA = "ingest-last-run"

# 内建缺省配置（evaluation/ingest_config.yaml 覆写；键面即配置契约面）
DEFAULT_CONFIG_DATA: dict = {
    "schema": "ingest-config",
    "refresh_cadence_days": 90,
    "sources": {
        "archive": {"archive_dir": "spec/archive"},
        "l2a": {"manifest": "data/l2a/l2a_manifest.json"},
    },
    "retire": {
        "audit_report": "evaluation/reports/benchmark_audit/health.json",
        "actions": ["retire", "repair", "unsolvable"],
    },
    "out": {
        "candidates": "data/l1/l1_candidates.json",
        "last_run": "evaluation/reports/ingestion/last_run.json",
    },
}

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


def _deep_merge(base: dict, over: dict) -> dict:
    """两级深合并（配置节 → 键），over 值优先。"""
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: Path | None) -> tuple[dict, str]:
    """读配置 → (生效配置, config_fingerprint)。

    缺省内建 DEFAULT_CONFIG_DATA；yaml 文件两级覆写。fingerprint = 生效配置
    JSON 的 sha256 前 16 位（卫生条件纪律：配置内容固化进运行摘要）。
    PyYAML 缺失或文件不可读时按内建缺省降级并 stderr 警告。
    """
    over: dict = {}
    if path is not None and path.is_file():
        if yaml is None:
            print("警告: PyYAML 不可用，配置按内建缺省处理", file=sys.stderr)
        else:
            try:
                loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    over = loaded
            except (OSError, ValueError) as exc:
                print(f"警告: 配置不可读，按内建缺省处理: {path} ({exc})",
                      file=sys.stderr)
    elif path is not None:
        print(f"提示: 配置文件不存在，按内建缺省处理: {path}", file=sys.stderr)
    effective = _deep_merge(DEFAULT_CONFIG_DATA, over)
    fingerprint = hashlib.sha256(
        json.dumps(effective, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    return effective, fingerprint


def parse_iso_ts(s) -> datetime | None:
    """ISO8601 时间戳解析（naive 视作 UTC），失败返回 None。"""
    if not isinstance(s, str):
        return None
    try:
        dt = datetime.fromisoformat(s.strip())
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def compute_refresh_due(prev_last_run: Path, cadence_days: int) -> bool:
    """刷新到期判定：距上次运行 finished_at 超过 cadence_days → True。

    上次摘要缺失或时间戳不可解析 → False（首跑基线不触发）。
    """
    if not prev_last_run.is_file() or cadence_days <= 0:
        return False
    try:
        data = json.loads(prev_last_run.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    prev = parse_iso_ts(data.get("finished_at") if isinstance(data, dict) else None)
    if prev is None:
        return False
    return datetime.now(timezone.utc) - prev > timedelta(days=cadence_days)


def write_last_run(path: Path, summary: dict) -> None:
    """运行摘要原子落盘（成为下一次运行的 refresh_due 判定基准）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_audit_index(audit_path: Path) -> dict | None:
    """读 benchmark_audit 审计报告 → {候选键: 审计条目} 索引。

    容错解析（design D2 松耦合：报告 schema 以 add-benchmark-audit-cadence
    实际交付为准，此处按宽松键面探测）：顶层 dict 的 ``results`` / ``tasks``
    / ``cards`` / ``entries`` 任一列表字段（或顶层即列表）逐条读取；每条以
    ``task_id`` / ``spec`` / ``id`` / ``name`` 在场键登记索引。文件缺失或
    不可解析返回 None（调用方计 audit_unavailable 降级跳过）。
    """
    if not audit_path.is_file():
        return None
    try:
        data = json.loads(audit_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"警告: 审计报告不可解析，退役阶段跳过: {audit_path} ({exc})",
              file=sys.stderr)
        return None
    entries: list = []
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        for key in ("results", "tasks", "cards", "entries"):
            if isinstance(data.get(key), list):
                entries = data[key]
                break
    index: dict = {}
    for e in entries:
        if not isinstance(e, dict):
            continue
        for k in ("task_id", "spec", "id", "name"):
            v = e.get(k)
            if isinstance(v, str) and v:
                index[v] = e
    return index


def apply_retirement(candidates: list[dict], retire_cfg: dict, repo_root: Path,
                     skipped: dict[str, int]) -> tuple[dict, dict[str, int], list[dict]]:
    """依据审计报告对候选打 retired 标记（design D5）→ (retire_stage, skipped, 候选)。

    报告缺失/不可解析 → 退役阶段跳过，计 ``skipped_by_reason.audit_unavailable``，
    不报错（design D2）。命中条目 action 在配置 actions 集 → ``retired: true``
    并附审计报告引用；退休条目保留在清单中不删除。候选与报告都已存在时的
    命中是幂等的（重复 --retire 重写同一结论）。
    """
    audit_rel = retire_cfg.get("audit_report", "")
    audit_path = (repo_root / audit_rel) if audit_rel else None
    actions = {str(a).strip().lower() for a in retire_cfg.get("actions", [])}
    retire_stage = {"ran": False, "audit_report": audit_rel or None, "marked": 0}
    if audit_path is None:
        return retire_stage, skipped, candidates
    index = load_audit_index(audit_path)
    if index is None:
        skipped["audit_unavailable"] = skipped.get("audit_unavailable", 0) + 1
        return retire_stage, skipped, candidates
    retire_stage["ran"] = True
    for c in candidates:
        if c.get("retired"):
            continue  # 既有退役结论保留（粘滞，人工审阅定夺）
        entry = None
        for key in (c.get("id"), c.get("spec"), c.get("task_id")):
            if key and index.get(key):
                entry = index[key]
                break
        if entry is None:
            continue
        action = str(entry.get("action") or entry.get("verdict") or "").strip().lower()
        if action in actions:
            c["retired"] = True
            c["retire_ref"] = {
                "report": audit_rel,
                "entry": entry.get("task_id") or entry.get("spec")
                or entry.get("id") or entry.get("name"),
                "action": action,
            }
            retire_stage["marked"] += 1
    return retire_stage, skipped, candidates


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


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="评测任务自动摄入管线（archive/l2a 双源 → L1 候选全量清单，幂等）")
    ap.add_argument("--source", default=None, choices=["archive", "l2a"],
                    help="任务源：archive（fenixd 归档）| l2a（现成清单）")
    ap.add_argument("--fenixd-root", default=None,
                    help="fenixd 检出根（archive 源必需，只读）")
    ap.add_argument("--manifest", default=None,
                    help="l2a manifest 路径覆盖（默认取配置）")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG),
                    help=f"配置文件路径（默认 {DEFAULT_CONFIG.name}）")
    ap.add_argument("--out", default=None,
                    help="候选清单输出路径覆盖（默认取配置）")
    ap.add_argument("--report", default=None,
                    help="运行摘要输出路径覆盖（默认取配置）")
    ap.add_argument("--retire", action="store_true",
                    help="依据 benchmark_audit 审计报告对候选打退役标记（D2/D5）")
    ap.add_argument("--validate", action="store_true",
                    help="自检模式：校验配置可读与内建缺省完整，不触发摄入")
    return ap


def validate_mode(args) -> int:
    """自检模式（契约套件口径）：配置可解析 + 缺省键面完整，零写入。"""
    config, fingerprint = load_config(Path(args.config) if args.config else None)
    missing = [k for k in ("refresh_cadence_days", "sources", "retire", "out")
               if k not in config]
    print(json.dumps({
        "validate": "ok" if not missing else "failed",
        "config": str(args.config),
        "config_fingerprint": fingerprint,
        "refresh_cadence_days": config.get("refresh_cadence_days"),
        "sources": sorted(config.get("sources", {}).keys()),
        "missing_keys": missing,
    }, ensure_ascii=False))
    return 0 if not missing else 1


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.validate:
        return validate_mode(args)

    if not args.source and not args.retire:
        print("错误: 需要 --source（或 --retire / --validate）", file=sys.stderr)
        return 2

    config, fingerprint = load_config(Path(args.config))
    out_cfg = config["out"]
    out_path = Path(args.out) if args.out else REPO_ROOT / out_cfg["candidates"]
    report_path = Path(args.report) if args.report else REPO_ROOT / out_cfg["last_run"]
    prev_report = report_path  # 上一次运行摘要即本次输出路径的既有内容
    cadence = int(config.get("refresh_cadence_days", 90))

    started_at = utc_now_iso()
    skipped: dict[str, int] = {}
    fenixd_root = None
    error = None
    fresh: list[dict] = []
    scanned = 0

    if args.source == "l2a":
        manifest = Path(args.manifest) if args.manifest else (
            REPO_ROOT / config["sources"]["l2a"]["manifest"])
        if not manifest.is_file():
            error = f"l2a manifest 缺失: {manifest}"
            skipped["manifest_missing"] = skipped.get("manifest_missing", 0) + 1
            print(f"错误: {error}", file=sys.stderr)
        else:
            fresh, scanned, skipped_l2a = scan_l2a_source(manifest)
            skipped.update(skipped_l2a)
    elif args.source == "archive":
        if not args.fenixd_root:
            error = "--source archive 需要 --fenixd-root"
            print(f"错误: {error}", file=sys.stderr)
        else:
            root = Path(args.fenixd_root)
            fenixd_root = str(root)
            if not root.is_dir():
                error = f"fenixd 根目录不存在: {root}"
                print(f"错误: {error}", file=sys.stderr)
            else:
                fresh, scanned, skipped = scan_archive_source(
                    root, config["sources"]["archive"]["archive_dir"])
    else:
        # 仅 --retire（无 --source）：不扫描新源，只对既有清单重跑退役阶段
        pass

    refresh_due = compute_refresh_due(prev_report, cadence)

    if error:
        # 基架错误也落摘要（排障取证），再以退出码 2 报错退出
        summary = {
            "schema": LAST_RUN_SCHEMA,
            "status": "error",
            "error": error,
            "started_at": started_at,
            "finished_at": utc_now_iso(),
            "sources": [],
            "skipped_by_reason": skipped,
            "fenixd_root": fenixd_root,
            "config_fingerprint": fingerprint,
            "refresh_cadence_days": cadence,
            "refresh_due": refresh_due,
            "retire": {"ran": False, "audit_report": None, "marked": 0},
            "candidates_file": _rel_to_repo(out_path),
            "candidates_total": len(load_candidates(out_path)),
        }
        write_last_run(report_path, summary)
        return 2

    existing = load_candidates(out_path)
    merged = merge_candidates(existing, fresh)
    write_candidates(out_path, merged, refresh_due=refresh_due)

    retire_stage = {"ran": False, "audit_report": None, "marked": 0}
    if args.retire:
        retire_stage, skipped, merged = apply_retirement(
            merged, config["retire"], REPO_ROOT, skipped)
        write_candidates(out_path, merged, refresh_due=refresh_due)

    summary = {
        "schema": LAST_RUN_SCHEMA,
        "status": "ok",
        "error": None,
        "started_at": started_at,
        "finished_at": utc_now_iso(),
        "sources": ([{
            "source": args.source,
            "fenixd_root": fenixd_root,
            "scanned": scanned,
            "candidates": len(fresh),
            "skipped": sum(v for k, v in skipped.items()
                           if k != "audit_unavailable"),
        }] if args.source else []),
        "skipped_by_reason": skipped,
        "fenixd_root": fenixd_root,
        "config_fingerprint": fingerprint,
        "refresh_cadence_days": cadence,
        "refresh_due": refresh_due,
        "retire": retire_stage,
        "candidates_file": _rel_to_repo(out_path),
        "candidates_total": len(merged),
    }
    write_last_run(report_path, summary)

    print(json.dumps({
        "source": args.source,
        "scanned": scanned,
        "candidates": len(fresh),
        "skipped": (summary["sources"][0]["skipped"] if summary["sources"] else 0),
        "skipped_by_reason": skipped,
        "refresh_due": refresh_due,
        "retired_marked": retire_stage["marked"],
        "total_in_list": len(merged),
        "fenixd_root": fenixd_root,
        "out": str(out_path),
        "report": str(report_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
