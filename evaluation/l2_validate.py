#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L2 任务三端自洽验证器（reference F2P / base fail / P2P 两端全过）。

SPEC: add-l2-featurebench-derivation（T2.1）。

对 data/l2a/tasks/<id>/ 任务包逐个做三端判定（与 l2_derive.py 的候选预筛
同判定语义；本工具是权威裁决，含加载修复/派生产物后的独立复跑口径）：
  1. reference F2P：hidden_tests.py 原样放回 hidden_test_path，在
     reference_commit 工作树运行 → 全过（passed>0 且零失败零错误）；
  2. base fail：同文件放回 base_commit 工作树运行 → 至少一个失败/错误
     （新行为测试在旧代码上必然不通过，否则任务不构成特性）；
  3. P2P 两端：p2p_tests.py 原样放回 p2p_test_path，base 与 reference 各
     运行一次 → 两端全过零回归。

invalid 任务标 invalid 并写判定记录（默认 evaluation/runs/l2_validate/<id>.json，
运行产物不入 git）；--update-manifest 重建 manifest 时 **仅含 valid 任务**
（invalid 不入 manifest，spec「自洽验证」Requirement 口径）。

仓库装载：--repo 显式指定优先；缺省用各任务 meta.repo（支持混合多仓验证，
克隆缓存 evaluation/sandboxes/l2/_repos/ 按仓库名共享）。

用法:
  python3 evaluation/l2_validate.py --tasks data/l2a/tasks [--repo <url|路径>]
      [--only l2a-01,l2a-02] [--timeout <秒>] [--python <解释器>]
      [--results evaluation/runs/l2_validate]
      [--manifest data/l2a/l2a_manifest.json --update-manifest]
  python3 evaluation/l2_validate.py --validate      # 环境自检

退出码: 0=本次验证任务全部 valid · 3=存在 invalid（判定不过，有效信号）
        · 1=基架错误（任务包/meta 损坏） · 2=infra 失败（克隆/检出崩溃）
        缺 required 参数走 argparse 标准 error（rc=2，与 run_swebench 同口径）。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from eval_common import resolve_proxy
    from l2_derive import (EVAL_ROOT, REPO_ROOT, DeriveError, InfraError,
                           checkout, collect_tests, drop_file, ensure_repo,
                           parse_meta, read_blob, run_pytest, sh, utc_now)
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.eval_common import resolve_proxy
    from evaluation.l2_derive import (EVAL_ROOT, REPO_ROOT, DeriveError,
                                      InfraError, checkout, collect_tests,
                                      drop_file, ensure_repo, parse_meta,
                                      read_blob, run_pytest, sh, utc_now)

DEFAULT_TASKS = REPO_ROOT / "data" / "l2a" / "tasks"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "l2a" / "l2a_manifest.json"
DEFAULT_RESULTS = EVAL_ROOT / "runs" / "l2_validate"
VALIDATOR = "evaluation/l2_validate.py"


def load_task(tasks_dir: Path, task_id: str) -> dict:
    """装载任务包：task.md + meta 块 + 两个测试文件字节。缺件 = 基架错误。"""
    tdir = tasks_dir / task_id
    md = tdir / "task.md"
    if not md.is_file():
        raise DeriveError(f"任务包缺 task.md: {tdir}")
    meta = parse_meta(md.read_text(encoding="utf-8"))
    files = {}
    for key, fname in (("hidden", "hidden_tests.py"), ("p2p", "p2p_tests.py")):
        p = tdir / fname
        if not p.is_file():
            raise DeriveError(f"任务包缺 {fname}: {tdir}")
        files[key] = p.read_bytes()
    return {"meta": meta, "files": files}


def validate_task(task_id: str, pkg: dict, repo_override: str | None,
                  python: str, timeout: int, pythonpath=None) -> dict:
    """三端判定。返回判定记录（含逐端摘要）；不抛判定类失败（valid=false），
    只抛基架/infra 类异常（由调用方分类退出码）。"""
    meta = pkg["meta"]
    repo = repo_override or meta["repo"]
    clone, _pinned = ensure_repo(repo, meta.get("ref"), timeout * 3)
    base, ref = meta["base_commit"], meta["reference_commit"]
    hp, pp = meta["hidden_test_path"], meta["p2p_test_path"]
    hidden, p2p = pkg["files"]["hidden"], pkg["files"]["p2p"]

    def ends_ok(step: dict) -> bool:
        return (not step["timeout"] and step["failed"] == 0
                and step["errors"] == 0 and step["passed"] > 0)

    summaries = {}
    # ---- base 端：hidden（期望 ≥1 败）+ p2p（期望全过）----
    checkout(clone, base)
    drop_file(clone, hp, hidden)
    drop_file(clone, pp, p2p)
    summaries["hidden_base"] = run_pytest(python, clone, [hp], timeout,
                                          pythonpath)
    summaries["p2p_base"] = run_pytest(python, clone, [pp], timeout,
                                       pythonpath)
    # ---- reference 端：hidden（期望全过）+ p2p（期望全过）----
    checkout(clone, ref)
    drop_file(clone, hp, hidden)
    drop_file(clone, pp, p2p)
    summaries["hidden_reference"] = run_pytest(python, clone, [hp], timeout,
                                               pythonpath)
    summaries["p2p_reference"] = run_pytest(python, clone, [pp], timeout,
                                            pythonpath)

    checks = {
        "reference_f2p_pass": ends_ok(summaries["hidden_reference"]),
        "base_fail": (not summaries["hidden_base"]["timeout"]) and
                     (summaries["hidden_base"]["failed"] +
                      summaries["hidden_base"]["errors"] >= 1),
        "p2p_base_pass": ends_ok(summaries["p2p_base"]),
        "p2p_reference_pass": ends_ok(summaries["p2p_reference"]),
    }
    return {
        "task_id": task_id, "repo": repo,
        "base_commit": base, "reference_commit": ref,
        "family": meta.get("family"),
        "checks": checks,
        "valid": all(checks.values()),
        "summaries": {k: {kk: v[kk] for kk in
                          ("passed", "failed", "errors", "collected", "timeout")}
                      for k, v in summaries.items()},
        "validator": VALIDATOR, "validated_at": utc_now(),
    }


def write_result(results_dir: Path, record: dict):
    results_dir.mkdir(parents=True, exist_ok=True)
    out = results_dir / f"{record['task_id']}.json"
    out.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    return out


def rebuild_manifest(manifest_path: Path, tasks_dir: Path, results_dir: Path):
    """manifest 终稿重建：扫任务包全集 + 判定记录全集，仅 valid 任务入册
    （invalid 不入 manifest）。无判定记录的任务不入册（诚实口径：未验证
    ≠ 有效）。返回 (manifest, total_packages, valid_ids)。"""
    entries = {}
    if tasks_dir.is_dir():
        for d in sorted(tasks_dir.iterdir()):
            if not d.is_dir():
                continue
            try:
                meta = parse_meta((d / "task.md").read_text(encoding="utf-8"))
            except (OSError, DeriveError):
                continue  # 包损坏：不入册（判定记录里会呈现 invalid/错误）
            entries[meta["task_id"]] = meta
    valid_ids = set()
    if results_dir.is_dir():
        for f in sorted(results_dir.glob("*.json")):
            try:
                rec = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if rec.get("valid"):
                valid_ids.add(rec["task_id"])
    tasks = []
    for tid in sorted(entries):
        if tid not in valid_ids:
            continue
        m = entries[tid]
        tasks.append({
            "task_id": tid, "repo": m.get("repo"), "repo_name": m.get("repo_name"),
            "family": m.get("family"), "family_source": m.get("family_source"),
            "difficulty": m.get("difficulty"),
            "base_commit": m.get("base_commit"),
            "reference_commit": m.get("reference_commit"),
            "span_commits": m.get("span_commits"),
            "hidden_test_path": m.get("hidden_test_path"),
            "p2p_test_path": m.get("p2p_test_path"),
            "hidden_test_count": m.get("hidden_test_count"),
            "p2p_test_count": m.get("p2p_test_count"),
            "hidden_test_ids": m.get("hidden_test_ids"),
            "validated_at": utc_now(),
        })
    manifest = {
        "spec": "add-l2-featurebench-derivation",
        "generated_at": utc_now(),
        "generator": f"{VALIDATOR} --update-manifest（仅含三端验证 valid 任务；"
                     "invalid 与未验证任务不入册）",
        "valid_count": len(tasks),
        "tasks": tasks,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return manifest, len(entries), sorted(valid_ids)


def selfcheck(args) -> dict:
    """--validate：环境自检（git / pytest / 代理配置可解析 / 任务包目录在场）。"""
    checks = {}
    checks["git"] = sh(["git", "--version"], check=False, timeout=15).returncode == 0
    checks["pytest"] = sh([sys.executable, "-m", "pytest", "--version"],
                          check=False, timeout=30).returncode == 0
    checks["proxy_config"] = bool(resolve_proxy())
    tasks = Path(args.tasks) if args.tasks else DEFAULT_TASKS
    checks["tasks_dir"] = tasks.is_dir()
    return checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="L2 任务三端自洽验证器（reference F2P / base fail / P2P）")
    ap.add_argument("--tasks", default=str(DEFAULT_TASKS), help="任务包目录")
    ap.add_argument("--repo", default=None,
                    help="覆盖任务包 meta.repo 的仓库 URL/路径（缺省逐任务用 meta）")
    ap.add_argument("--only", default=None, help="逗号分隔任务 id 清单")
    ap.add_argument("--timeout", type=int, default=120,
                    help="单次 pytest / 克隆 硬超时（秒）")
    ap.add_argument("--python", default=sys.executable,
                    help="运行目标仓测试的解释器")
    ap.add_argument("--src-subdir", default=None,
                    help="src-layout 仓的源码子目录（注入 PYTHONPATH 使历史"
                         "工作树优先于已安装包，如 src）")
    ap.add_argument("--results", default=str(DEFAULT_RESULTS),
                    help="判定记录输出目录（运行产物，不入 git）")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST),
                    help="manifest 路径（配合 --update-manifest 重建）")
    ap.add_argument("--update-manifest", action="store_true",
                    help="验证后重建 manifest（仅 valid 任务入册）")
    ap.add_argument("--validate", action="store_true", help="环境自检模式")
    args = ap.parse_args(argv)

    if args.validate:
        checks = selfcheck(args)
        print(json.dumps({"validate": "ok" if all(checks.values()) else "failed",
                          "checks": checks}, ensure_ascii=False))
        return 0 if all(checks.values()) else 1

    tasks_dir = Path(args.tasks)
    if not tasks_dir.is_dir():
        print(f"基架错误: 任务包目录不存在（{tasks_dir}）", file=sys.stderr)
        return 1
    ids = sorted(d.name for d in tasks_dir.iterdir() if d.is_dir())
    if args.only:
        want = {x.strip() for x in args.only.split(",") if x.strip()}
        ids = [i for i in ids if i in want]
    if not ids:
        print("基架错误: 没有可验证的任务包（目录为空或 --only 全部未命中）",
              file=sys.stderr)
        return 1

    records, malformed = [], []
    try:
        for tid in ids:
            try:
                pkg = load_task(tasks_dir, tid)
                print(f"[validate] {tid} …", file=sys.stderr)
                repo = args.repo or pkg["meta"]["repo"]
                srcpath = None
                if args.src_subdir:
                    clone_dir, _ = ensure_repo(repo, None, args.timeout * 3)
                    srcpath = clone_dir / args.src_subdir
                rec = validate_task(tid, pkg, args.repo, args.python,
                                    args.timeout, srcpath)
            except DeriveError as e:
                malformed.append({"task_id": tid, "error": str(e)})
                continue
            write_result(Path(args.results), rec)
            records.append(rec)
            print(f"[validate] {tid}: valid={rec['valid']} "
                  f"{rec['checks']}", file=sys.stderr)
    except InfraError as e:
        print(f"infra 失败: {e}", file=sys.stderr)
        return 2

    if malformed:
        for m in malformed:
            print(f"基架错误: {m['task_id']}: {m['error']}", file=sys.stderr)
        return 1

    invalid = [r["task_id"] for r in records if not r["valid"]]
    if args.update_manifest:
        manifest, total, valid_ids = rebuild_manifest(
            Path(args.manifest), tasks_dir, Path(args.results))
        print(f"[manifest] valid_count={manifest['valid_count']} "
              f"(任务包 {total}，判定记录 valid {len(valid_ids)}) → "
              f"{args.manifest}", file=sys.stderr)
    print(json.dumps({
        "validated": len(records),
        "valid": [r["task_id"] for r in records if r["valid"]],
        "invalid": invalid,
        "manifest_updated": bool(args.update_manifest),
    }, ensure_ascii=False))
    return 3 if invalid else 0


if __name__ == "__main__":
    sys.exit(main())
