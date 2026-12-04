#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""患者沙箱构建器（Path 2 重放基架，SPEC build-ablation-eval-harness T1）。

患者只读纪律（外科医生/患者分离，design.md §总体架构）：
  患者树 = fenixd 历史合并提交的父提交检出（git worktree @patient commit），
  注入归档 SPEC 四件套后即被测任务环境。构建完成后患者树不得手改——
  一切改动经外科医生车道（run_replay.py 驱动 fenixd daemon 在沙箱上完成
  SPEC 派发-实现-验证-合流）。
  冻结尺 = 归档 verification-report.md 场景集。它不注入沙箱（防答案泄漏），
  判定器由 run_replay.py 从 fenixd 主树归档目录直接读取。

知识快照回置策略（卫生条件 4：知识态钉扎）：
  按条目 knowledge_tree 白名单从 **patient 提交**（P 期起点）提取回置，
  不用 anchor（合并后）知识态——anchor 树可能已含本 SPEC 的蒸馏结论，
  用它回置等于给患者发答案（泄漏）。patient 提交缺失的白名单文件记录进
  sandbox-meta.json，不回退 anchor。knowledge_n=0 的 Sep 患者写
  knowledge_absent: true 跳过回置。

用法:
  python3 evaluation/build_sandboxes.py [--group R|A|S] [--only s1,s2]
      [--force] [--validate] [--fenixd-root /root/fenixd]
      [--manifest data/path2/snapshot_manifest.json]

输出: stdout 摘要 JSON
  {"built": n, "skipped": n, "failed": n, "validate": n,
   "invalid": n, "failures": [{"spec":..., "reason":...}]}
退出码: 0 = 无 failed（validate 模式无 invalid）；1 = 有 failed/invalid 或用法错误。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

# 四件套：proposal.md / design.md / specs/(目录) / tasks.md
# （归档中另有 .spec.yaml 与 verification-report.md：前者是框架元数据，
#   后者是冻结尺——都不注入患者沙箱，尺子外在于患者。）
FOUR_PIECE_FILES = ("proposal.md", "design.md", "tasks.md")
FOUR_PIECE_DIR = "specs"

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_MANIFEST = REPO_ROOT / "data" / "path2" / "snapshot_manifest.json"
DEFAULT_FENIXD_ROOT = Path("/root/fenixd")
SANDBOX_BASE = EVAL_ROOT / "sandboxes"


def run_git(args, cwd=None, check=True):
    """运行 git 命令，返回 stdout 文本；check=True 时失败抛 RuntimeError。"""
    proc = subprocess.run(
        ["git"] + args, cwd=cwd, capture_output=True, text=True
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} 失败 (rc={proc.returncode}): "
            f"{proc.stderr.strip()[:400]}"
        )
    return proc.stdout


def load_manifest(path: Path):
    if not path.is_file():
        raise SystemExit(f"manifest 不存在: {path}")
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise SystemExit(f"manifest 为空或非列表: {path}")
    return entries


def select_entries(entries, group, only):
    """按 --group / --only 过滤 manifest 条目。"""
    sel = entries
    if group:
        sel = [e for e in sel if e.get("group") == group]
    if only:
        wanted = [s.strip() for s in only.split(",") if s.strip()]
        sel = [e for e in sel if e.get("name") in wanted]
        known = {e.get("name") for e in sel}
        for w in wanted:
            if w not in known:
                # 交由 main 统一以 failures 登记不存在条目
                select_entries.unknown_specs.append(w)
    return sel


select_entries.unknown_specs = []


def sandbox_path(name: Path) -> Path:
    return SANDBOX_BASE / name


def four_pieces_ok(changes_dir: Path) -> bool:
    if not changes_dir.is_dir():
        return False
    for f in FOUR_PIECE_FILES:
        if not (changes_dir / f).is_file():
            return False
    if not (changes_dir / FOUR_PIECE_DIR).is_dir():
        return False
    return True


def config_parsable(sandbox: Path) -> bool:
    cfg = sandbox / ".fenix" / "config.yaml"
    if not cfg.is_file():
        return False
    try:
        data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    except Exception:
        return False
    return isinstance(data, dict)


def check_complete(sandbox: Path, name: str, patient_commit: str):
    """完整性 = HEAD 指向患者提交 + 四件套存在 + config 可解析。返回 (ok, reason)。"""
    if not sandbox.is_dir():
        return False, "沙箱目录不存在"
    try:
        head = run_git(["rev-parse", "HEAD"], cwd=str(sandbox)).strip()
    except RuntimeError as e:
        return False, f"HEAD 不可解析: {e}"
    if head != patient_commit:
        return False, f"HEAD {head[:10]} != 患者 {patient_commit[:10]}"
    if not four_pieces_ok(sandbox / "spec" / "changes" / name):
        return False, f"四件套缺失（{sandbox / 'spec' / 'changes' / name}）"
    if not config_parsable(sandbox):
        return False, "沙箱 .fenix/config.yaml 缺失或不可解析"
    return True, "ok"


def remove_sandbox(sandbox: Path, fenixd_root: Path):
    """删除沙箱（先 prune worktree 注册，再删目录）。"""
    if sandbox.exists():
        shutil.rmtree(sandbox, ignore_errors=True)
    # 清理 fenixd 主仓残留的 worktree 注册（目录已删时 prune 即回收）
    subprocess.run(
        ["git", "worktree", "prune"], cwd=str(fenixd_root), capture_output=True
    )


def copy_four_pieces(archive_dir: Path, changes_dir: Path):
    """复制四件套（不含 verification-report.md / .spec.yaml）。"""
    changes_dir.mkdir(parents=True, exist_ok=True)
    for f in FOUR_PIECE_FILES:
        src = archive_dir / f
        if not src.is_file():
            raise RuntimeError(f"归档缺 {f}: {archive_dir}")
        shutil.copy2(src, changes_dir / f)
    src_dir = archive_dir / FOUR_PIECE_DIR
    if not src_dir.is_dir():
        raise RuntimeError(f"归档缺 {FOUR_PIECE_DIR}/ 目录: {archive_dir}")
    dst_dir = changes_dir / FOUR_PIECE_DIR
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    shutil.copytree(src_dir, dst_dir)


def restore_knowledge(entry, sandbox: Path, fenixd_root: Path):
    """按 knowledge_tree 白名单从 patient 提交回置 P 期知识快照。

    返回 (restored_n, missing_list)。patient 上缺失的文件不回退 anchor
    （防泄漏），如实记录。
    """
    tree = entry.get("knowledge_tree") or []
    if entry.get("knowledge_n", 0) == 0 or not tree:
        return 0, []
    patient = entry["patient"]
    # 一次取患者树全路径集（~500 文件级），与白名单求交
    proc = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "-z", patient],
        cwd=str(fenixd_root),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git ls-tree {patient[:10]} 失败: {proc.stderr[:200]}")
    present = {p for p in proc.stdout.split("\0") if p}
    existing = [p for p in tree if p in present]
    missing = [p for p in tree if p not in present]
    if existing:
        proc = subprocess.run(
            ["git", "archive", patient, "--"] + existing,
            cwd=str(fenixd_root),
            capture_output=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git archive 知识快照失败: {proc.stderr[:200]}")
        import tarfile
        import io

        with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tf:
            tf.extractall(str(sandbox))
    return len(existing), missing


def build_config(entry, sandbox: Path, fenixd_root: Path, manifest_path: Path):
    """以 fenixd 主树 .fenix/config.yaml 为模板生成沙箱配置。"""
    src_cfg = fenixd_root / ".fenix" / "config.yaml"
    if not src_cfg.is_file():
        raise RuntimeError(f"fenixd 主树缺配置模板: {src_cfg}")
    cfg = yaml.safe_load(src_cfg.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise RuntimeError(f"fenixd 配置非映射: {src_cfg}")
    sandbox_abs = str(sandbox.resolve())
    cfg.setdefault("project", {})["root"] = sandbox_abs
    cfg.setdefault("worktree", {})["base_dir"] = os.path.join(
        sandbox_abs, ".claude", "worktrees"
    )
    # 沙箱卫生覆盖（基架级，非臂语义）：关闭与重放无关的 admin 周期任务
    # （code-review/self-review/code_review_fix 在沙箱 daemon 里周期派发会
    # 抢占重放窗口与 token——冒烟探针实锤：9 分钟窗口内 admin 跑了完整一轮
    # code-review run）。臂语义覆盖由 run_replay 的 cfg 臂负责，此处不涉臂。
    cfg.setdefault("admin", {})["enabled"] = False
    cfg["admin"].setdefault("code_review", {})["enabled"] = False
    cfg["admin"].setdefault("code_review_fix", {})["enabled"] = False
    cfg["admin"].setdefault("self_review", {})["enabled"] = False
    ev = cfg.setdefault("evaluation", {})
    if not isinstance(ev, dict):
        ev = cfg["evaluation"] = {}
    ev["source_spec"] = entry["name"]
    ev["group"] = entry.get("group")
    ev["patient_commit"] = entry["patient"]
    ev["anchor_commit"] = entry.get("anchor_commit")
    ev["knowledge_absent"] = entry.get("knowledge_n", 0) == 0
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    ev["manifest_sha256"] = manifest_sha
    out = sandbox / ".fenix" / "config.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    # 沙箱元数据（判定器与调度器消费）
    meta = {
        "spec": entry["name"],
        "group": entry.get("group"),
        "archive_dir": entry.get("dir"),
        "patient_commit": entry["patient"],
        "anchor_commit": entry.get("anchor_commit"),
        "knowledge_n": entry.get("knowledge_n", 0),
        "knowledge_absent": entry.get("knowledge_n", 0) == 0,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "builder": "evaluation/build_sandboxes.py",
    }
    (sandbox / ".fenix" / "sandbox-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def build_one(entry, fenixd_root: Path, manifest_path: Path, force: bool):
    """构建单个患者沙箱。返回 dict(spec, status, reason?)。"""
    name = entry["name"]
    sandbox = sandbox_path(name)
    patient = entry["patient"]
    ok, reason = check_complete(sandbox, name, patient)
    if ok and not force:
        return {"spec": name, "status": "skipped", "reason": "已存在且完整"}
    if sandbox.exists():
        remove_sandbox(sandbox, fenixd_root)
    # 患者检出：git worktree add --detach @父提交。force 重建时序下主仓
    # worktree 注册可能残留（prune 后短窗内仍可见），失败补 prune 重试一次。
    sandbox.parent.mkdir(parents=True, exist_ok=True)
    try:
        run_git(
            ["worktree", "add", "--detach", str(sandbox.resolve()), patient],
            cwd=str(fenixd_root),
        )
    except RuntimeError:
        subprocess.run(
            ["git", "worktree", "prune"], cwd=str(fenixd_root), capture_output=True
        )
        time.sleep(0.5)
        run_git(
            ["worktree", "add", "--detach", str(sandbox.resolve()), patient],
            cwd=str(fenixd_root),
        )
    try:
        copy_four_pieces(
            fenixd_root / "spec" / "archive" / entry["dir"],
            sandbox / "spec" / "changes" / name,
        )
        restored, missing = restore_knowledge(entry, sandbox, fenixd_root)
        build_config(entry, sandbox, fenixd_root, manifest_path)
    except RuntimeError as e:
        raise RuntimeError(f"构建失败: {e}") from e
    meta_p = sandbox / ".fenix" / "sandbox-meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    meta["knowledge_restored"] = restored
    meta["knowledge_missing"] = missing
    meta_p.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # 构建后终检
    ok, reason = check_complete(sandbox, name, patient)
    if not ok:
        raise RuntimeError(f"构建后终检未过: {reason}")
    return {"spec": name, "status": "built", "knowledge_restored": restored}


def validate_one(entry):
    name = entry["name"]
    sandbox = sandbox_path(name)
    ok, reason = check_complete(sandbox, name, entry["patient"])
    return {"spec": name, "status": "valid" if ok else "invalid", "reason": reason}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="患者沙箱构建器（Path 2）：manifest → worktree@父提交 + 四件套 + 知识快照"
    )
    ap.add_argument("--group", choices=["R", "A", "S"], help="只构建该组")
    ap.add_argument("--only", help="逗号分隔的 spec 名单（覆盖 --group 的进一步过滤）")
    ap.add_argument("--force", action="store_true", help="删除重建已存在沙箱")
    ap.add_argument(
        "--validate", action="store_true", help="校验已有沙箱完整性，不构建"
    )
    ap.add_argument("--fenixd-root", default=str(DEFAULT_FENIXD_ROOT))
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    args = ap.parse_args(argv)

    fenixd_root = Path(args.fenixd_root).resolve()
    manifest_path = Path(args.manifest).resolve()
    if not fenixd_root.is_dir():
        raise SystemExit(f"fenixd 根不存在: {fenixd_root}")

    entries = load_manifest(manifest_path)
    select_entries.unknown_specs = []
    sel = select_entries(entries, args.group, args.only)
    failures = []
    built = skipped = failed = valid = invalid = 0
    for name in select_entries.unknown_specs:
        failures.append({"spec": name, "reason": "--only 条目不在 manifest 中"})
        failed += 1

    for entry in sel:
        name = entry["name"]
        try:
            if args.validate:
                r = validate_one(entry)
                if r["status"] == "valid":
                    valid += 1
                else:
                    invalid += 1
                    failures.append({"spec": name, "reason": r["reason"]})
            else:
                r = build_one(entry, fenixd_root, manifest_path, args.force)
                if r["status"] == "built":
                    built += 1
                else:
                    skipped += 1
        except (RuntimeError, OSError) as e:
            failed += 1
            failures.append({"spec": name, "reason": str(e)[:300]})

    summary = {
        "built": built,
        "skipped": skipped,
        "failed": failed,
        "validate": valid,
        "invalid": invalid,
        "failures": failures,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if (failed or invalid) else 0


if __name__ == "__main__":
    sys.exit(main())
