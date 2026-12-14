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
退出码: 0 = 无 failed/invalid；1 = 有 failed/invalid；2 = 用法错误（argparse 默认）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

try:
    from eval_common import (
        FOUR_PIECE_DIR,
        FOUR_PIECE_FILES,
        check_complete,
        run_git,
    )
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.eval_common import (
        FOUR_PIECE_DIR,
        FOUR_PIECE_FILES,
        check_complete,
        run_git,
    )

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_MANIFEST = REPO_ROOT / "data" / "path2" / "snapshot_manifest.json"
DEFAULT_FENIXD_ROOT = Path("/root/fenixd")
SANDBOX_BASE = EVAL_ROOT / "sandboxes"
# 冻结尺（协议 v2.1）：data/path2/freeze_rulers.py 产出的场景集 + 期望状态
RULERS_DIR = REPO_ROOT / "data" / "path2" / "rulers"


def load_manifest(path: Path):
    if not path.is_file():
        raise SystemExit(f"manifest 不存在: {path}")
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        # 上游产物损坏时给出可操作指引而非裸栈（对齐 pin_snapshot.py /
        # select30.py 对上游 JSON 的守卫模式）
        raise SystemExit(
            f"{path} 损坏（JSON 解析失败：{exc}），重新运行 pin_snapshot.py 可再生"
        )
    if not isinstance(entries, list) or not entries:
        raise SystemExit(f"manifest 为空或非列表: {path}")
    # 条目级 schema 校验（对齐 pin_snapshot.py 对 selected30.json、run_replay
    # load_snapshot_manifest 的守卫模式）：main 循环 entry["name"] 在 try 块之
    # 外，条目缺 name 键（上游输出结构漂移或手工编辑 manifest）会裸栈 KeyError
    # 终止整轮构建、汇总不落盘——装载时即拦截，指明条目序号并给出可再生指引
    seen_names = set()
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise SystemExit(
                f"{path} 条目 #{i} 不是对象（实际为 {type(entry).__name__}），"
                "重新运行 pin_snapshot.py 可再生"
            )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SystemExit(
                f"{path} 条目 #{i} 缺少非空字符串 name 键，"
                "重新运行 pin_snapshot.py 可再生"
            )
        # name 是 sandbox_path 的唯一路径段：含 ../、路径分隔符或绝对路径
        # 形态时，remove_sandbox 的 rmtree 与 worktree add 会作用到
        # SANDBOX_BASE 之外（手工编辑 manifest 是本工具明示设防场景；
        # pin_snapshot 产出的 kebab-case 名不受影响），装载时即拦截
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise SystemExit(
                f"{path} 条目 #{i} name 非法"
                f"（须匹配 ^[A-Za-z0-9][A-Za-z0-9._-]*$，拒绝 ../ 与绝对"
                f"路径形态，实际为 {name!r}），"
                "重新运行 pin_snapshot.py 可再生"
            )
        # name 须在 manifest 内唯一：重复条目映射到同一 sandbox_path，第二次
        # 构建会先 remove_sandbox 删掉并覆盖前一次成果，下游按 spec 名消费
        # sandbox-meta.json 时取到最后一次构建的状态且无任何留痕（手工编辑
        # 或上游漂移均可触发，评审 eba1b011eeaf），装载时即拦截
        if name in seen_names:
            raise SystemExit(
                f"{path} 条目 #{i} name 重复（{name!r} 已由前序条目占用，"
                "同名条目会互相覆盖构建成果），"
                "重新运行 pin_snapshot.py 可再生"
            )
        seen_names.add(name)
        # dir 同为必需键（与 name/patient 守卫口径对齐）：build_one 以
        # entry["dir"] 取归档目录，条目缺 dir 时虽被其 try 块的 except
        # Exception 转译为 RuntimeError 不致裸栈，但失败原因只剩晦涩的
        # "'dir'" 且 worktree 检出已白做——装载时即拦截，指明条目序号并
        # 给出可再生指引
        dir_ = entry.get("dir")
        if not isinstance(dir_, str) or not dir_.strip():
            raise SystemExit(
                f"{path} 条目 #{i} 缺少非空字符串 dir 键，"
                "重新运行 pin_snapshot.py 可再生"
            )
        # dir 与 name 同为单一路径段（与 name 守卫同口径）：copy_four_pieces
        # 以 fenixd_root/spec/archive/<dir> 拼接归档路径，dir 含 ../、路径
        # 分隔符或绝对路径形态时会把归档目录之外的同名四件套复制进患者
        # 沙箱（手工编辑 manifest 是本工具明示设防场景；pin_snapshot 产出
        # 的日期前缀 kebab-case 目录名不受影响），装载时即拦截
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", dir_):
            raise SystemExit(
                f"{path} 条目 #{i} dir 非法"
                f"（须匹配 ^[A-Za-z0-9][A-Za-z0-9._-]*$，拒绝 ../ 与绝对"
                f"路径形态，实际为 {dir_!r}），"
                "重新运行 pin_snapshot.py 可再生"
            )
    return entries


def select_entries(entries, group, only):
    """按 --group / --only 过滤 manifest 条目。返回 (sel, unknown_specs)。

    unknown_specs 为 (spec 名, 归因文案) 列表，交由 main 统一登记 failures：
    真不在 manifest 的归因「不在 manifest 中」；存在但被 --group 过滤掉的
    单列区分文案——known 判定基准是全量 entries 而非过滤后的 sel，避免把
    group 过滤误报成条目缺失、误导排障（评审 f5002c886f94）。两类均保持
    显式失败（failed>=1），不留名义沙箱。
    """
    sel = entries
    unknown_specs = []
    if group:
        sel = [e for e in sel if e.get("group") == group]
    if only:
        wanted = [s.strip() for s in only.split(",") if s.strip()]
        sel = [e for e in sel if e.get("name") in wanted]
        known_all = {e.get("name") for e in entries}
        known_sel = {e.get("name") for e in sel}
        for w in wanted:
            if w in known_sel:
                continue
            if group and w in known_all:
                reason = f"--only 条目存在但不属于组 {group}"
            else:
                reason = "--only 条目不在 manifest 中"
            unknown_specs.append((w, reason))
    return sel, unknown_specs


def sandbox_path(name: str) -> Path:
    return SANDBOX_BASE / name


def remove_sandbox(sandbox: Path, fenixd_root: Path):
    """删除沙箱（先 prune worktree 注册，再删目录）。"""
    if sandbox.exists():
        try:
            shutil.rmtree(sandbox)
        except OSError as exc:
            # 目录因权限/文件占用删不掉时留痕：目录仍在场时后续 worktree add
            # 必然失败且 prune 无法回收注册——把根因（含 errno）打到 stderr，
            # 不让排障者只看到 worktree add 的表层症状
            print(
                f"警告: 沙箱目录删除失败（errno={exc.errno}）: {sandbox}: {exc}",
                file=sys.stderr,
            )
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


_GIT_C_ESCAPES = {
    "a": 0x07,
    "b": 0x08,
    "f": 0x0C,
    "n": 0x0A,
    "r": 0x0D,
    "t": 0x09,
    "v": 0x0B,
    '"': 0x22,
    "\\": 0x5C,
}


def _unquote_git_path(p: str) -> str:
    """把 git ls-tree 的 C 风格带引号路径解码回原始路径，非引号形态原样返回。

    pin_snapshot.py 生成 knowledge_tree 白名单用不带 -z 的
    `ls-tree -r --name-only`（受 core.quotePath 影响），文件名含非 ASCII
    字节时会以 "spec/knowledge/\\346\\226\\207.md" 的八进制转义形态写入
    manifest；restore_knowledge 取患者树用 -z（原始路径），求交前须把
    白名单解码到同一口径，否则这些文件会被静默记入 knowledge_missing
    而不回置（评审 8d713a52b1ed；当前仓库知识页均 ASCII 命名，此解码
    对既有白名单恒等）。
    """
    if len(p) < 2 or p[0] != '"' or p[-1] != '"':
        return p
    buf = bytearray()
    body = p[1:-1]
    i = 0
    n = len(body)
    while i < n:
        c = body[i]
        if c != "\\":
            buf.extend(c.encode("utf-8"))
            i += 1
            continue
        i += 1
        if i >= n:
            break
        e = body[i]
        if e in _GIT_C_ESCAPES:
            buf.append(_GIT_C_ESCAPES[e])
            i += 1
        elif e in "01234567":
            digits = body[i : i + 3]
            buf.append(int(digits, 8))
            i += len(digits)
        else:
            buf.extend(("\\", e).encode("utf-8"))
            i += 1
    return buf.decode("utf-8", errors="surrogateescape")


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
    # 白名单先解码到与 -z 患者树同一口径：pin_snapshot 侧 ls-tree 未加 -z，
    # 非 ASCII 路径以 C 风格引号转义形态落 manifest，直接求交恒 miss
    tree = [_unquote_git_path(p) for p in tree]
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
            tf.extractall(str(sandbox), filter="data")
    return len(existing), missing


def ensure_tarfile_filter_support():
    """知识快照回置用 tarfile.extractall(filter="data")，该关键字仅在安全
    回溯版本（CPython >=3.10.12 / >=3.11.4）的 tarfile 上存在；旧解释器会在
    解包深处抛 TypeError 并被包装成「构建失败」，根因难查（评审 7901fff942e9），
    故入口即探测，不支持时直接给出 Python 版本要求。"""
    import inspect
    import tarfile

    try:
        supported = "filter" in inspect.signature(
            tarfile.TarFile.extractall
        ).parameters
    except (TypeError, ValueError):  # signature 取不到 → 按不支持处理
        supported = False
    if not supported:
        raise SystemExit(
            "tarfile.extractall(filter=...) 不可用：需 CPython >=3.10.12 / "
            f">=3.11.4（当前 {sys.version.split()[0]}），请升级解释器后构建沙箱"
        )


def _ensure_section(parent: dict, name: str) -> dict:
    """取 parent[name] 并保证其为 dict：段缺失则置空 dict，存在但为 null/标量
    （如 yaml 中 `admin:` 不带子键，或 admin 下 `code_review: true`）则重建为
    空 dict——模板脏数据只丢失该段旧值，不再于深处抛 TypeError 使 30 个沙箱
    逐条失败且原因晦涩（评审 5788e5757207，与原 evaluation 段守卫同口径统一；
    1470491746eb 泛化为接受任意父 dict，亦覆盖 admin 下嵌套键）。"""
    sec = parent.setdefault(name, {})
    if not isinstance(sec, dict):
        sec = parent[name] = {}
    return sec


def build_config(entry, sandbox: Path, fenixd_root: Path, manifest_path: Path):
    """以 fenixd 主树 .fenix/config.yaml 为模板生成沙箱配置。"""
    src_cfg = fenixd_root / ".fenix" / "config.yaml"
    if not src_cfg.is_file():
        raise RuntimeError(f"fenixd 主树缺配置模板: {src_cfg}")
    cfg = yaml.safe_load(src_cfg.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise RuntimeError(f"fenixd 配置非映射: {src_cfg}")
    sandbox_abs = str(sandbox.resolve())
    _ensure_section(cfg, "project")["root"] = sandbox_abs
    _ensure_section(cfg, "worktree")["base_dir"] = os.path.join(
        sandbox_abs, ".claude", "worktrees"
    )
    # 沙箱卫生覆盖（基架级，非臂语义）：关闭与重放无关的 admin 周期任务
    # （code-review/self-review/code_review_fix 在沙箱 daemon 里周期派发会
    # 抢占重放窗口与 token——冒烟探针实锤：9 分钟窗口内 admin 跑了完整一轮
    # code-review run）。臂语义覆盖由 run_replay 的 cfg 臂负责，此处不涉臂。
    admin = _ensure_section(cfg, "admin")
    admin["enabled"] = False
    # admin 嵌套键同守卫（评审 1470491746eb）：模板中 `code_review: true` 等
    # 标量/列表形态会让 setdefault 原样返回非 dict 值、下标赋值在深处抛
    # TypeError，失败原因晦涩——复用 _ensure_section 重建为空 dict，脏模板
    # 只丢失该子段旧值
    _ensure_section(admin, "code_review")["enabled"] = False
    _ensure_section(admin, "code_review_fix")["enabled"] = False
    _ensure_section(admin, "self_review")["enabled"] = False
    ev = _ensure_section(cfg, "evaluation")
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


def seed_frozen_ruler(entry, sandbox: Path) -> list:
    """注入冻结尺（协议 v2.1）：rulers/<spec>/{test_scenarios.json,_scenarios_full.json}
    → 沙箱 .fenix/verify-progress/<spec>/。

    引擎在 testing 进入时见到既有场景集且无并行出题标记即走「场景冻结复用」
    （跳过重新出题）——重放执行的就是冻结 ID，尺子名级比对才成立（12-04 版
    「不注入、重放重新出题」设计下 ID 由 LLM 逐次发明，比对零灵敏度）。
    与原始运行的可见性对等：原运行中 planner-plan 与 implementer 并行、同一
    路径落盘，implementer 本就可读到场景集。返回复制的文件名列表。
    """
    src = RULERS_DIR / entry["name"]
    dst = sandbox / ".fenix" / "verify-progress" / entry["name"]
    dst.mkdir(parents=True, exist_ok=True)
    copied = []
    for fname in ("test_scenarios.json", "_scenarios_full.json"):
        if (src / fname).is_file():
            shutil.copy2(src / fname, dst / fname)
            copied.append(fname)
    if "test_scenarios.json" not in copied:
        raise RuntimeError(
            f"冻结尺缺失: {src / 'test_scenarios.json'}（先运行 data/path2/freeze_rulers.py）"
        )
    return copied


def seed_verify_contract(entry, sandbox: Path) -> str | None:
    """按冻结集 kind 生成沙箱验证契约（协议 v2.1 环境重建）。

    - 纯 cli 场景集：不生成文件（契约语义全省，引擎不 serve）；
    - 含 web/api：serve = 患者树自带 bin/fenix_dashboard.py --serve，ready =
      /api/alerts 200；prepare 按患者时代——v3 dashboard（core/dashboard/static/
      package.json 在场）需 npm install/build，Sep 期静态站（无 package.json）
      无需构建。无 regression 段（沙箱不做周期回归）。返回形态描述或 None。
    """
    out = sandbox / ".fenix" / "verify.yaml"
    if out.is_file():
        # 患者提交已跟踪项目契约（26/30 患者）：原运行就是在该契约下验证的，
        # 保真优先，不覆盖（含其 prepare 夹具/构建步骤）
        return "tracked"
    frozen = json.loads(
        (sandbox / ".fenix" / "verify-progress" / entry["name"] / "test_scenarios.json")
        .read_text(encoding="utf-8")
    )
    kinds = {it.get("kind") for it in frozen if isinstance(it, dict)}
    if not (kinds & {"web", "api"}):
        return None
    v3 = (sandbox / "core" / "dashboard" / "static" / "package.json").is_file()
    lines = [
        "# .fenix/verify.yaml — 重放沙箱验证契约（evaluation/build_sandboxes.py 按患者时代生成，协议 v2.1）",
        "# 含 web/api 冻结场景时生成；纯 cli 场景集不生成（引擎不 serve）。无 regression 段。",
    ]
    if v3:
        lines += [
            "prepare:",
            "  - run: npm install --no-audit --no-fund",
            "    cwd: core/dashboard/static",
            "  - run: npm run build",
            "    cwd: core/dashboard/static",
        ]
    lines += [
        "serve:",
        "  kind: command",
        "  cmd: python3 bin/fenix_dashboard.py --serve --port {port}",
        "ready:",
        "  url: /api/alerts",
        "  expect: 200",
        "  timeout: 60",
    ]
    out = sandbox / ".fenix" / "verify.yaml"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "v3-build+serve" if v3 else "serve-only"


def build_one(entry, fenixd_root: Path, manifest_path: Path, force: bool):
    """构建单个患者沙箱。返回 dict(spec, status, reason?)。"""
    name = entry["name"]
    sandbox = sandbox_path(name)
    patient = entry.get("patient")
    if not patient:
        # pin_snapshot 对无法解析锚点的条目产出 patient=None（unresolvable: true）：
        # None 混入 worktree add 参数列表会让 subprocess 抛 TypeError（不在 main
        # 的 (RuntimeError, OSError) 捕获范围 → 裸 traceback 终止整轮构建，汇总
        # 不落盘），故入口即按失败登记，跳过检出流程
        raise RuntimeError("锚点未解析（patient 缺失），跳过构建")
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
        ruler_files = seed_frozen_ruler(entry, sandbox)
        contract_form = seed_verify_contract(entry, sandbox)
    except Exception as e:
        # build_config 对损坏模板抛 yaml.YAMLError 等非 RuntimeError/OSError
        # 异常，会击穿 main 的逐条容错使整轮终止、汇总不落盘，故一律转译
        # RuntimeError，保证单条失败以 failures 条目呈现（评审 889788c6b6b2。
        # project/worktree/admin 段及 admin 下嵌套键 null/标量形态已由
        # _ensure_section 守卫（评审 5788e5757207、1470491746eb），不再贡献
        # 此类异常）
        raise RuntimeError(f"构建失败: {e}") from e
    meta_p = sandbox / ".fenix" / "sandbox-meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    meta["knowledge_restored"] = restored
    meta["knowledge_missing"] = missing
    meta["frozen_ruler_seeded"] = ruler_files
    meta["verify_contract"] = contract_form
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
    patient = entry.get("patient")
    if not patient:
        # 与 build_one 同源守卫：pin_snapshot 对无法解析锚点的条目产出
        # patient=None（unresolvable: true）。沙箱目录恰好在场时（如 manifest
        # 重新生成、历史重写致锚点失解析），check_complete 的 f-string 会对
        # None 切片抛 TypeError——不在 main 的 (RuntimeError, OSError) 捕获
        # 范围，整轮 validate 裸 traceback 终止、汇总不落盘，故入口即按
        # invalid 登记，不调 check_complete
        return {
            "spec": name,
            "status": "invalid",
            "reason": "锚点未解析（patient 缺失）",
        }
    ok, reason = check_complete(sandbox, name, patient)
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
    ap.add_argument("--sandbox-base",
                    help="覆盖沙箱根目录（缺省 evaluation/sandboxes；测试用 tmp 根做密闭 validate）")
    args = ap.parse_args(argv)
    if getattr(args, "sandbox_base", None):
        global SANDBOX_BASE
        SANDBOX_BASE = Path(args.sandbox_base).resolve()

    if not args.validate:  # validate 不解包知识快照，无需 tarfile filter 支持
        ensure_tarfile_filter_support()

    fenixd_root = Path(args.fenixd_root).resolve()
    manifest_path = Path(args.manifest).resolve()
    if not fenixd_root.is_dir():
        raise SystemExit(f"fenixd 根不存在: {fenixd_root}")

    entries = load_manifest(manifest_path)
    sel, unknown_specs = select_entries(entries, args.group, args.only)
    failures = []
    built = skipped = failed = valid = invalid = 0
    for name, reason in unknown_specs:
        failures.append({"spec": name, "reason": reason})
        failed += 1
    if not sel and not args.only:
        # --group 零命中与 --only 未知条目同口径显式失败：select_entries 声明
        # 的「不留名义沙箱」此前只覆盖 --only 分支，纯组过滤零命中会静默
        # built=0 退出 0，按退出码判断的批量编排会误以为该组已覆盖完成
        # （无 --group 时 sel=entries 而 load_manifest 已保证非空，故此处
        # sel 为空必为 --group 零命中）。构建与 validate 两模式同守卫：
        # --validate 零命中若放行会以退出码 0 收场，校验调度器会把「一个
        # 都没校验」当成「全部校验通过」（评审 f7ed05fc3b53）
        verb = "校验" if args.validate else "构建"
        failures.append(
            {
                "spec": f"--group {args.group}",
                "reason": f"组 {args.group} 在 manifest 中零条目，无可{verb}目标",
            }
        )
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
