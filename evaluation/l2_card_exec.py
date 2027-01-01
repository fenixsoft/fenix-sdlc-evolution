#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""l2_card_exec.py — L2 需求卡端到端执行器（SPEC add-l2-card-executor）。

对一张 L2 绿地需求卡（``data/l2b/cards/<id>/`` 或 ``tests/fixtures/<id>/``）
执行「卡 → SPEC → fenix 实现 → 判定」全链路：

  1. **建临时项目**（design D1）：``evaluation/sandboxes/l2b/<card>/``（gitignored，
     每格一次性重建）——``git init`` 空仓库 → 经 ``fenix_spec.py new`` 建 change
     脚手架 → 由卡确定性生成 SPEC 四件套（design D2，无 LLM 起草）→ 最小
     verify.yaml（按卡 family，build_sandboxes.py:435 先例）→ 初始提交。
  2. **fenix 臂**：以钉扎外科医生（arms.yaml ``surgeon_base_commit`` detach
     worktree）装配 ``.fenix/`` 软链与 config，SPEC 以 ready 态注册进状态机
     （复用 run_replay.prepare_surgeon / register_spec_ready），daemon 驱动至
     终态 done / blocked（预算与超时对齐 run_replay，复用 drive_daemon）。
  3. **bare_agent 臂**（design D4）：函数级复用 run_bare.py 的裸 agent 分发核心
     （run_bare_agent / agent_usage_stats / CLAUDE_CONFIG_DIR 隔离），不走
     cmd_bare 全流程（该入口要求 spec 注册于 snapshot_manifest 并锚定患者，
     L2 临时卡项目不满足且不应满足）。
  4. **判定**（design D3）：只用 l2b_validate 的隐藏测试与 NFR 测试（复用其
     load_card / safe_extract_tar / copy_test_files 与 L2B_NFR_BASELINE 握手），
     不读 fenix 自述。参考基线经 reference.tar 解包 + ``nfr_tests.py
     --emit-baseline`` 采集；隐藏测试与 NFR 直接在被测工作区（临时项目根，
     daemon done 即已合流回默认分支）执行。
  5. **运行记录**：``<card>.<arm>.<ts>.json`` 落 ``evaluation/runs/``，两臂同
     schema（键集合一致），字段命名对齐 l2b_validate 输出（hidden_passed /
     nfr_pass）并携带 tokens / wallclock / rounds / 终态，可直接进聚合器。

用法:
  python3 evaluation/l2_card_exec.py --card api-01 --arm fenix \\
      --surgeon-root /root/fenixd --timeout 3600 \\
      --env-file /root/fenixd/.fenix/systemd.env
  python3 evaluation/l2_card_exec.py --card l2b_card_mini --arm bare_agent \\
      --timeout 900 --agent-bin /tmp/mock_agent.py

退出码（与 evaluation 既有工具口径一致）: 0=判定过 · 3=判定不过（有效信号）·
1=基架错误 · 2=infra 失败（超时/agent 崩溃，协议允许替换重跑一次）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover — evaluation 工具族依赖 PyYAML（run_replay 同）
    yaml = None

try:
    from eval_common import run_git
    from l2b_validate import (
        NFR_BASELINE_ENV,
        ScaffoldError,
        clean_dangling_symlinks,
        copy_test_files,
        load_card,
        nfr_exclude_env,
        safe_extract_tar,
    )
    from run_batch import load_env_file
    from run_replay import (
        ARMS_LOAD_ERRORS,
        _to_int_or_none,
        deep_merge,
        drive_daemon,
        load_arms,
        prepare_surgeon,
        register_spec_ready,
        remove_surgeon_worktree,
    )
    from run_bare import (
        _prepare_isolated_config_dir,
        agent_usage_stats,
        run_bare_agent,
    )
except ImportError:  # 包式导入回退（脚本直跑 sys.path[0]=evaluation/ 之外）
    from evaluation.eval_common import run_git
    from evaluation.l2b_validate import (
        NFR_BASELINE_ENV,
        ScaffoldError,
        clean_dangling_symlinks,
        copy_test_files,
        load_card,
        nfr_exclude_env,
        safe_extract_tar,
    )
    from evaluation.run_batch import load_env_file
    from evaluation.run_replay import (
        ARMS_LOAD_ERRORS,
        _to_int_or_none,
        deep_merge,
        drive_daemon,
        load_arms,
        prepare_surgeon,
        register_spec_ready,
        remove_surgeon_worktree,
    )
    from evaluation.run_bare import (
        _prepare_isolated_config_dir,
        agent_usage_stats,
        run_bare_agent,
    )

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
RUNS_DIR = EVAL_ROOT / "runs"
# D1：临时项目根（evaluation/sandboxes/ 已 gitignore），每格一次性重建
PROJECTS_ROOT = EVAL_ROOT / "sandboxes" / "l2b"
# 卡检索根：正式池在前，fixture 在后（--cards-root 可覆盖）
CARD_ROOTS = (REPO_ROOT / "data" / "l2b" / "cards", REPO_ROOT / "tests" / "fixtures")
DEFAULT_SURGEON_ROOT = Path("/root/fenixd")
ARM_CHOICES = ("fenix", "bare_agent")
# 按卡 family 生成最小 serve 契约的族（design Risks：web/api 含潜在 HTTP 面；
# cli/lib/migration/cross 全部为 Python 工作区函数级交付，契约语义全省——
# 与 build_sandboxes.seed_verify_contract「纯 cli 场景集不生成文件」同口径）
SERVE_FAMILIES = {"web", "api"}
# 运行记录判定来源固化标记（specs/l2-card-executor 场景「fixture 卡运行」）
STATUS_SOURCE = "l2b_validate"

# 卡 spec.md 的 REQ 行（``- **REQ-x** 文本``）；tasks 由 REQ 列表生成编号分组（D2）
REQ_LINE_RE = re.compile(r"(?m)^\s*[-*]\s*\*\*(REQ-[A-Za-z0-9_.-]+)\*\*\s*(.+)$")
# l2b_validate hidden_tests.py 的 SUMMARY 行
SUMMARY_RE = re.compile(r"SUMMARY\s+passed=(\d+)\s+failed=(\d+)")

# 临时项目 .gitignore（与 fenixd templates/gitignore-fenix.txt 同口径的最小子集：
# 框架运行时产物不入库，实现产出全量入库）
PROJECT_GITIGNORE = """\
# ── Fenix Loop Engineering Framework（evaluation/l2_card_exec.py 生成）──
__pycache__/
*.pyc
.claude/
.fenix/*
!.fenix/verify.yaml
.playwright-cli/
"""

# 临时项目内建最小 config 基座（surgeon 根模板在场时深合并其上；模板缺失如
# 测试注入的 stub surgeon root 时单独可用，保证 ConfigLoader.REQUIRED_KEYS 全在）
BASE_CONFIG = {
    "project": {"type": "cli"},
    "schedule": {"poll_interval_minutes": 30, "stuck_threshold_minutes": 240},
    "agents": {},
    "worktree": {},
    "gates": {},
    "commands": {},
    "logging": {"dir": ".fenix/logs", "level": "INFO"},
}

# 临时项目 commands.test：绿地卡项目无仓库级测试契约（隐藏测试外在于被测
# 工作区，绝不下发），给 daemon 一个恒过中性命令防 pytest 缺测试误报
NEUTRAL_TEST_CMD = (
    "python3 -c \"print('l2b card project: no repo-level test contract')\""
)


# ---------------------------------------------------------------------------
# 卡定位与名称映射
# ---------------------------------------------------------------------------


def change_name_of(card_id: str) -> str:
    """卡 id → fenix change 名（kebab-case 单源校验兼容）。

    卡 id 形如 ``api-01``（池）或 ``l2b_card_mini``（fixture，下划线）；
    change 名只允许小写字母/数字/连字符且字母开头，逐字替换非法字符。
    """
    name = re.sub(r"[^a-z0-9-]+", "-", card_id.strip().lower()).strip("-")
    if not name:
        raise ScaffoldError(f"卡 id 无法映射为 kebab-case change 名: {card_id!r}")
    if name[0].isdigit():
        name = "card-" + name
    return name


def find_card(card_id: str, roots) -> Path:
    """按 id 在检索根序列定位卡目录（首个含 card.yaml 的命中）。"""
    for root in roots:
        cand = Path(root) / card_id
        if (cand / "card.yaml").is_file():
            return cand
    raise ScaffoldError(
        f"卡不存在: {card_id}（检索根: {', '.join(str(r) for r in roots)}）"
    )


def parse_reqs(spec_text: str) -> list:
    """从卡 spec.md 提取 REQ 列表 → [(req_id, 文本), ...]（tasks 生成的唯一输入）。"""
    return [(m.group(1), m.group(2).strip()) for m in REQ_LINE_RE.finditer(spec_text)]


# ---------------------------------------------------------------------------
# SPEC 四件套确定性生成（design D2：spec.md 原文入 specs/<cap>/spec.md；
# tasks 由 REQ 列表生成编号分组；不引入 LLM 起草）
# ---------------------------------------------------------------------------


def _proposal_md(card_id: str, change_name: str, reqs: list) -> str:
    return (
        "## Why\n\n"
        f"L2 绿地需求卡 `{card_id}`（{change_name}）由 evaluation/l2_card_exec.py "
        "从卡确定性生成（design D2，无 LLM 起草）。需求全文（含固定契约、REQ 全集、"
        "非功能约束）见 specs/" + change_name + "/spec.md（卡 spec.md 原文，唯一需求"
        "真相源）；行为以满足 REQ 全集为准，由评测侧隐藏测试最终验收。\n\n"
        "## What Changes\n\n"
        f"- 实现 REQ 全集（{'、'.join(r[0] for r in reqs)}，见 specs/{change_name}/spec.md）。\n"
        "- 满足卡内非功能约束（可维护性 / 安全 / 性能，阈值相对参考实现）。\n\n"
        "## Capabilities\n\n"
        "### New Capabilities\n"
        f"- {change_name}: 绿地交付（按卡固定契约）\n\n"
        "### Modified Capabilities\n\n"
        "（无既有能力的 spec 级需求变更。）\n\n"
        "## Impact\n\n"
        "- 绿地新增交付（空仓库起步），无既有文件改动。\n"
    )


def _design_md(card_id: str, change_name: str, card_dir: Path, reqs: list) -> str:
    return (
        "## Context\n\n"
        f"L2 评测绿地任务：由需求卡 {card_id} 经 evaluation/l2_card_exec.py 生成；"
        "本文件为执行器确定性生成的设计骨架（不引入 LLM 起草）。\n\n"
        "## Goals\n\n"
        f"- 实现 REQ 全集（{'、'.join(r[0] for r in reqs)}）：specs/{change_name}/spec.md "
        "为唯一需求真相源（卡 spec.md 原文，含固定契约与 NFR）。\n"
        "- 仅 Python 3 标准库（卡约束，禁第三方依赖）。\n\n"
        "## Decisions\n\n"
        f"- D1 需求原文零改写：specs/{change_name}/spec.md 即卡 spec.md 原文。\n"
        "- D2 交付包结构以卡「固定契约（隐藏测试绑定面）」为准；行为细节以 REQ "
        "描述为准，边界情况按最合理解释。\n"
    )


def _tasks_md(card_id: str, change_name: str, reqs: list) -> str:
    lines = [
        f"# Tasks: {change_name} — L2 需求卡 {card_id}",
        "",
        "## 1. 需求实现（REQ 全集）",
        "",
    ]
    for i, (req_id, text) in enumerate(reqs, start=1):
        text = re.sub(r"\s+", " ", text)
        lines.append(f"- [ ] 1.{i} {req_id} {text}")
    lines += [
        "",
        "## 验收",
        "",
        "- 行为以满足 REQ 全集为准，由评测侧隐藏测试最终验收（隐藏测试不在本仓"
        "出现，禁止探测或模拟其判定）。",
        "- 非功能约束（可维护性 / 安全 / 性能）见 specs/"
        + change_name
        + "/spec.md，同样由评测侧最终验收。",
        "",
    ]
    return "\n".join(lines)


def build_four_pieces(card_id: str, card_dir: Path) -> dict:
    """卡 → SPEC 四件套内容映射 {相对路径: 文本}（确定性，无 LLM）。"""
    spec_text = (card_dir / "spec.md").read_text(encoding="utf-8")
    reqs = parse_reqs(spec_text)
    if not reqs:
        raise ScaffoldError(f"卡 spec.md 无 REQ 列表（无法生成 tasks）: {card_dir}")
    change_name = change_name_of(card_id)
    return {
        "proposal.md": _proposal_md(card_id, change_name, reqs),
        "design.md": _design_md(card_id, change_name, card_dir, reqs),
        f"specs/{change_name}/spec.md": spec_text,  # 原文入 specs/<cap>/（D2）
        "tasks.md": _tasks_md(card_id, change_name, reqs),
    }


# ---------------------------------------------------------------------------
# 临时项目构建（D1 每格一次性）
# ---------------------------------------------------------------------------


def spec_new(surgeon_root: Path, project: Path, change_name: str) -> str:
    """建 change 脚手架：优先 ``fenix_spec.py new``（proposal 契约），框架
    不可用时（stub surgeon root / bin 缺件）以同形兜底（目录 + .spec.yaml，
    与 core.spec_gen.new_change 落盘形状一致）。返回实际使用的路径。"""
    cli = Path(surgeon_root) / "bin" / "fenix_spec.py"
    if cli.is_file():
        try:
            proc = subprocess.run(
                [sys.executable, str(cli), "new", change_name,
                 "--project", str(project)],
                capture_output=True, text=True, timeout=60,
            )
            if proc.returncode == 0:
                for line in reversed(proc.stdout.strip().splitlines()):
                    if line.strip().startswith("{"):
                        payload = json.loads(line)
                        if isinstance(payload, dict) and payload.get("ok"):
                            return str(cli)
                        break
        except (OSError, subprocess.SubprocessError, ValueError):
            pass  # 落同形兜底
    change_dir = project / "spec" / "changes" / change_name
    change_dir.mkdir(parents=True, exist_ok=True)
    (change_dir / ".spec.yaml").write_text(
        f"schema: spec-driven\ncreated: {time.strftime('%Y-%m-%d')}\nlocale: zh\n",
        encoding="utf-8",
    )
    return "fallback"


def generate_verify_contract(card: dict, project: Path) -> str | None:
    """按卡 family 生成最小验证契约（design Risks；build_sandboxes.py:435 先例）。

    web/api 族：最小 command 形态静态供给（目录 listing 200），保证验证引擎
    的 web/api 场景不因缺 serve 契约整轮 env_error；无 regression 段（判定
    只在评测侧隐藏/NFR 测试，项目不做周期回归）。其余族不生成文件（契约
    语义全省，引擎不 serve）。返回形态描述或 None。
    """
    family = card["yaml"].get("family")
    if family not in SERVE_FAMILIES:
        return None
    fenix_dir = project / ".fenix"
    fenix_dir.mkdir(parents=True, exist_ok=True)
    (fenix_dir / "verify.yaml").write_text(
        "# .fenix/verify.yaml — L2 卡项目最小验证契约"
        "（evaluation/l2_card_exec.py 按卡 family 生成）\n"
        "# web/api 族给验证引擎一个最小静态供给（目录 listing）；无 regression 段。\n"
        "serve:\n"
        "  kind: command\n"
        "  cmd: python3 -m http.server {port} --bind 127.0.0.1\n"
        "ready:\n"
        "  url: /\n"
        "  expect: 200\n"
        "  timeout: 30\n",
        encoding="utf-8",
    )
    return "serve-only"


def build_config(surgeon_root: Path, project: Path, card: dict,
                 change_name: str) -> Path:
    """生成临时项目 .fenix/config.yaml（build_config 先例：surgeon 根模板深
    合并 + 沙箱级覆盖）。模板缺失（stub surgeon root）时内建最小基座单独可用
    （REQUIRED_KEYS 全在）。返回写盘路径。"""
    project_abs = str(project.resolve())
    cfg = dict(BASE_CONFIG)
    cfg = deep_merge(cfg, {
        "project": {"name": change_name, "root": project_abs},
        "worktree": {"base_dir": os.path.join(project_abs, ".claude", "worktrees")},
        # 与 build_sandboxes 同口径：关闭 admin 周期任务（抢窗口与 token）
        "admin": {"enabled": False, "code_review": {"enabled": False},
                  "code_review_fix": {"enabled": False},
                  "self_review": {"enabled": False}},
        "evaluation": {
            "source": "l2_card_exec",
            "card": card["id"],
            "family": card["yaml"].get("family"),
            "tier": card["yaml"].get("tier"),
            "patient_commit": None,  # 绿地：无患者基点
        },
        "commands": {"test": NEUTRAL_TEST_CMD},
    })
    template = Path(surgeon_root) / ".fenix" / "config.yaml"
    if template.is_file():
        loaded = yaml.safe_load(template.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg = deep_merge(cfg, loaded)
    # 模板残留覆盖（fenixd 生产模板的 project/commands 描述的是 fenixd 自身，
    # 对卡项目全部失真）：项目身份按卡重写，测试/启动命令换中性值
    family = card["yaml"].get("family")
    project_type = {"web": "web", "api": "api", "lib": "library"}.get(family, "cli")
    cfg["project"]["name"] = change_name
    cfg["project"]["type"] = project_type
    cfg["project"]["root"] = project_abs
    cfg["worktree"]["base_dir"] = os.path.join(project_abs, ".claude", "worktrees")
    admin = cfg.get("admin")
    if isinstance(admin, dict):
        admin["enabled"] = False
    commands = cfg.get("commands")
    if isinstance(commands, dict):
        commands["test"] = NEUTRAL_TEST_CMD
        # web/api 供给走 verify.yaml serve 契约；模板的 dashboard 启动命令对卡
        # 项目是失效路径，置空（admin 已禁用，无消费方）
        commands["start"] = ""
    out = project / ".fenix" / "config.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
                   encoding="utf-8")
    return out


def build_project(card: dict, card_dir: Path, change_name: str, project: Path,
                  surgeon_root: Path, with_harness: bool) -> None:
    """建临时项目（每格一次性）：rmtree 重建 → git init → 四件套 → 最小
    verify 契约 → 初始提交 →（fenix 臂）.fenix/config.yaml。

    四件套与 .gitignore 作为初始提交入库：daemon 的实现 worktree 从 HEAD
    分叉，SPEC 必须在 worktree 内可读；空仓库（零提交）无法建 worktree，
    初始提交即绿地项目的「空」语义（除需求外零代码）。
    """
    if project.exists():
        shutil.rmtree(project)
    project.mkdir(parents=True)
    run_git(["init", "-b", "master"], project)
    run_git(["config", "user.name", "fenix-l2b-exec"], project)
    run_git(["config", "user.email", "fenix-l2b-exec@eval.local"], project)
    (project / ".gitignore").write_text(PROJECT_GITIGNORE, encoding="utf-8")
    spec_new(surgeon_root, project, change_name)
    for rel, content in build_four_pieces(card["id"], card_dir).items():
        path = project / "spec" / "changes" / change_name / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    generate_verify_contract(card, project)
    run_git(["add", "-A"], project)
    run_git(["commit", "-m", f"[l2b] 需求卡 {card['id']} 初始导入"
                             f"（SPEC 四件套，evaluation/l2_card_exec.py 生成）"], project)
    if with_harness:
        build_config(surgeon_root, project, card, change_name)


# ---------------------------------------------------------------------------
# 判定（design D3：只用 l2b_validate 的隐藏 / NFR 测试，不读 fenix 自述）
# ---------------------------------------------------------------------------


def _run_cmd(cmd: list, cwd: Path, timeout: int, extra_env: dict | None = None):
    """l2b_validate._run 同语义的最小子进程执行（受控超时 124 / OSError 127）。"""
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                              timeout=timeout, env=env)
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
        err = e.stderr or b""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return 124, out, f"[timeout {timeout}s] {err}"
    except OSError as e:
        return 127, "", f"[oserror] {e}"


def _parse_baseline(out: str):
    """nfr_tests.py --emit-baseline 输出末行 JSON → dict（失败 None）。"""
    for line in reversed((out or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                return None
    return None


def judge_workspace(card_dir: Path, workspace: Path, work_root: Path,
                    timeout: int) -> dict:
    """对被测工作区跑隐藏测试与 NFR（l2b_validate 判定语义的产物侧复用）。

    参考基线：reference.tar 安全解包 + ``nfr_tests.py --emit-baseline``；
    隐藏测试：``hidden_tests.py``（L2B_NFR_BASELINE 握手，SUMMARY 行解析）；
    NFR：``nfr_tests.py``（默认模式，阈值相对参考基线）。判定注入发生在
    daemon/agent 收口之后（判定器写入，非被测实现的一部分）。
    """
    result = {
        "nfr_baseline": None,
        "hidden_passed": None,
        "hidden_passed_n": None,
        "hidden_total": None,
        "nfr_pass": None,
        "nfr_detail": None,
        "reasons": [],
        "hidden_output_tail": "",
        "cleaned_symlinks": [],
    }
    ref_ws = work_root / "l2b_ref_baseline"
    ref_ws.mkdir(parents=True, exist_ok=True)
    try:
        safe_extract_tar(card_dir / "reference.tar", ref_ws)
        copy_test_files(card_dir, ref_ws)
    except (ScaffoldError, tarfile.TarError, OSError) as e:
        result["reasons"].append(f"reference.tar 解包失败: {e}")
        return result
    rc, out, err = _run_cmd([sys.executable, "nfr_tests.py", "--emit-baseline"],
                            ref_ws, timeout, nfr_exclude_env())
    baseline = _parse_baseline(out) if rc == 0 else None
    if baseline is None:
        result["reasons"].append(
            f"NFR 参考基线采集失败 rc={rc}: {(err or out).strip()[:300]}")
        return result
    result["nfr_baseline"] = baseline
    baseline_env = {NFR_BASELINE_ENV: json.dumps(baseline, ensure_ascii=False)}

    # 隐藏功能测试（被测工作区）
    copy_test_files(card_dir, workspace)
    # 运行时目录不入 NFR 扫描（SPEC fix-l2-card-exec-nfr-scan-scope，design
    # D1/D2 防御双保险）：fenix 臂 .fenix/ 注入的外科医生软链在判定启动前已随
    # remove_surgeon_worktree 悬空，卡内 nfr_tests 的 rglob 逐文件读源会
    # FileNotFoundError（rc=1）——先摘悬空链；再统一注入排除集环境
    # L2B_NFR_EXCLUDE_DIRS（两臂判定路径同口径，单源 l2b_validate.nfr_exclude_env）
    result["cleaned_symlinks"] = clean_dangling_symlinks(workspace)
    judge_env = {**baseline_env, **nfr_exclude_env()}
    rc, out, err = _run_cmd([sys.executable, "hidden_tests.py"], workspace,
                            timeout, judge_env)
    m = SUMMARY_RE.search(out)
    if m:
        passed, failed = int(m.group(1)), int(m.group(2))
        result["hidden_passed_n"] = passed
        result["hidden_total"] = passed + failed
        result["hidden_passed"] = failed == 0 and rc == 0
        if result["hidden_passed"] is not True:
            fail_names = [
                line.split()[2] if len(line.split()) > 2 else line
                for line in out.splitlines() if line.startswith("FAIL")
            ]
            result["reasons"].append(
                f"隐藏测试未全绿（failed={failed}: {', '.join(fail_names[:6])}）")
    else:
        result["hidden_passed"] = False
        result["reasons"].append(
            f"hidden_tests.py 无 SUMMARY 行 rc={rc}: {(err or out).strip()[-300:]}")
    result["hidden_output_tail"] = (out or err).strip()[-600:]

    # NFR 黑盒测试（阈值相对参考基线；与 l2b_validate 同口径：rc==0 且末行 JSON
    # 可解析才算过）
    rc, out, err = _run_cmd([sys.executable, "nfr_tests.py"], workspace,
                            timeout, judge_env)
    detail = _parse_baseline(out) if rc == 0 else None
    result["nfr_detail"] = detail
    result["nfr_pass"] = rc == 0 and detail is not None
    if not result["nfr_pass"]:
        reason_txt = (detail or {}).get("reason") if isinstance(detail, dict) else ""
        result["reasons"].append(
            f"nfr_tests.py 未过 rc={rc}: {reason_txt or (err or out).strip()[-300:]}")
    return result


# ---------------------------------------------------------------------------
# 两臂
# ---------------------------------------------------------------------------


def _harness_sha() -> str | None:
    """evaluation 仓 HEAD 短哈希（运行记录溯源；非 git 仓/异常返回 None）。"""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             cwd=str(REPO_ROOT), capture_output=True, text=True,
                             timeout=10)
        return out.stdout.strip() or None if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def frozen_model_routing(project: Path) -> dict:
    """实验前冻结时点的模型路由读数（config_sha256 同一时点的 config）。"""
    model = sub = None
    try:
        cfg = yaml.safe_load((project / ".fenix" / "config.yaml")
                             .read_text(encoding="utf-8"))
        if isinstance(cfg, dict):
            agents = cfg.get("agents")
            if isinstance(agents, dict):
                sub = agents.get("subagent_model") or None
            providers = (cfg.get("llm") or {}).get("providers") if isinstance(
                cfg.get("llm"), dict) else None
            if isinstance(providers, list) and providers:
                first = providers[0]
                if isinstance(first, dict):
                    model = first.get("model") or None
    except (OSError, yaml.YAMLError):
        pass
    return {"agent": "fenixd", "model": model, "subagent_model": sub}


def run_fenix_arm(card: dict, change_name: str, project: Path, opts,
                  surgeon_root: Path):
    """fenix 臂：钉扎外科医生装配 → ready 注册 → daemon 驱动至终态/超时。

    返回 (stats, timed_out, model_routing, surgeon_commit, daemon_log)。
    基架失败（外科医生装配 / SPEC 注册 / arms.yaml 不可用）抛 ScaffoldError。
    """
    try:
        base_commit, arms = load_arms()
    except ARMS_LOAD_ERRORS as e:
        raise ScaffoldError(f"arms.yaml 读取/解析失败: {e}")
    arm = arms.get("baseline")
    if not isinstance(arm, dict):
        raise ScaffoldError("arms.yaml 缺 baseline 臂定义，fenix 臂无法装配外科医生")
    remotes = subprocess.run(["git", "remote"], cwd=str(surgeon_root),
                             capture_output=True, text=True).stdout.split()
    if remotes:
        print(f"警告: --surgeon-root 配置了 remote {remotes}：钉扎 worktree "
              f"approve_mode=manual 不自动 push，但请核查检出卫生", file=sys.stderr)
    surgeon = prepare_surgeon("baseline", arm, project, surgeon_root, base_commit)
    try:
        surgeon_code_root = (Path(surgeon["surgeon_checkout"])
                             if surgeon.get("surgeon_checkout") else surgeon_root)
        register_spec_ready(project, change_name, surgeon_code_root)
        daemon_log = Path(opts.runs_root) / "logs" / f"{change_name}.{opts.card}.fenix.daemon.log"
        daemon_log.parent.mkdir(parents=True, exist_ok=True)
        stats, timed_out = drive_daemon(project, change_name, opts.timeout, daemon_log)
    except BaseException:
        # 中断/失败收口：回收本次钉扎 surgeon worktree（防检出目录与主仓
        # worktree 注册跨 run 累积；与 run_replay.cmd_replay finally 同口径）
        remove_surgeon_worktree(surgeon.get("surgeon_checkout"), surgeon_root)
        raise
    remove_surgeon_worktree(surgeon.get("surgeon_checkout"), surgeon_root)
    # config_sha256 取 prepare_surgeon 的实验前冻结值（daemon 具备配置写入能力，
    # run 后重算可被改写污染——与 run_replay 冻结口径一致）
    return (stats, timed_out, frozen_model_routing(project),
            surgeon.get("surgeon_base_commit"), daemon_log,
            surgeon.get("config_sha256"))


def run_bare_arm(card_id: str, change_name: str, project: Path, opts,
                 runs_dir: Path, run_id: str):
    """bare_agent 臂（design D4）：函数级复用 run_bare.py 裸 agent 分发核心。

    不走 cmd_bare 全流程（该入口硬性要求 spec 注册于 snapshot_manifest 并锚定
    患者、沙箱含 sandbox-meta 且零残留——L2 临时卡项目是空仓库语义，不满足且
    不应满足）。返回 (stats, model_routing, agent_log)。
    """
    agent_log = runs_dir / f"{change_name}.{card_id}.bare_agent.agent.log"
    agent_log.parent.mkdir(parents=True, exist_ok=True)
    extra_env = _prepare_isolated_config_dir(run_id, opts.agent)
    bin_name = opts.agent_bin or opts.agent
    stats = run_bare_agent(project, change_name, opts.timeout, opts.agent,
                           bin_name, opts.model, extra_env, agent_log)
    result = stats.get("result") or {}
    model_used = opts.model or (result.get("model_id")
                                if isinstance(result.get("model_id"), str) else None)
    if not model_used:
        model_usage = result.get("modelUsage")
        if isinstance(model_usage, dict) and model_usage:
            model_used = sorted(model_usage)[0]
    model_routing = {"agent": opts.agent, "model": model_used, "subagent_model": None}
    return stats, model_routing, agent_log


# ---------------------------------------------------------------------------
# 运行记录（两臂同 schema：键集合一致）
# ---------------------------------------------------------------------------


def run_id_for(card_id: str, arm: str, ts: str) -> str:
    """run id：``<card>.<arm>.<ts>``（文件名同形：``<card>.fenix.<ts>.json``）。"""
    return f"{card_id}.{arm}.{ts}"


def _build_record(*, run_id, card_id, change_name, arm, card, started, timeout_s,
                  rerun, stats, timed_out, model_routing, config_sha256,
                  surgeon_commit, judgment, run_log, project, error=None) -> dict:
    """两臂共用构造（防漂移）：字段集完全一致，臂差异只体现在取值来源。"""
    stats = stats or {}
    judgment = judgment or {}
    if arm == "fenix":
        tokens = {"in": _to_int_or_none(stats.get("tokens_in")),
                  "out": _to_int_or_none(stats.get("tokens_out"))}
        cost = _to_int_or_none(stats.get("cost_usd"))
        rounds = _to_int_or_none(stats.get("rounds"))
        final_status = stats.get("final_status")
        blocked_parked = stats.get("blocked_parked")
        parked_reason = stats.get("parked_reason")
    else:
        tin, tout, cost, _turns = agent_usage_stats(stats.get("result"))
        tokens = {"in": tin, "out": tout}
        rounds = 1  # 单轮（一次非交互调用，与 run_bare 记录口径一致）
        final_status = None
        blocked_parked = None
        parked_reason = None
    return {
        "run_id": run_id,
        "card": card_id,
        "spec": change_name,
        "arm": arm,
        "family": card["yaml"].get("family"),
        "tier": card["yaml"].get("tier"),
        "title": card["yaml"].get("title"),
        "status_source": STATUS_SOURCE,
        "verdict": judgment.get("verdict"),
        "reason": judgment.get("reason"),
        "hidden_passed": judgment.get("hidden_passed"),
        "hidden_passed_n": judgment.get("hidden_passed_n"),
        "hidden_total": judgment.get("hidden_total"),
        "nfr_pass": judgment.get("nfr_pass"),
        "nfr_detail": judgment.get("nfr_detail"),
        "nfr_baseline": judgment.get("nfr_baseline"),
        "hidden_output_tail": judgment.get("hidden_output_tail"),
        "reasons": judgment.get("reasons", []),
        "tokens": tokens,
        "cost_usd": cost,
        "wallclock": round(time.monotonic() - started, 1),
        "rounds": rounds,
        "final_status": final_status,
        "timed_out": timed_out,
        "blocked_parked": blocked_parked,
        "parked_reason": parked_reason,
        "timeout_s": timeout_s,
        "rerun": bool(rerun),
        # 绿地语义：无患者基点；surgeon/config 冻结佐证仅 fenix 臂有值
        "patient_commit": None,
        "surgeon_commit": surgeon_commit,
        "config_sha256": config_sha256,
        "model_routing": model_routing,
        "harness_sha": _harness_sha(),
        "error": error or stats.get("error"),
        "project_dir": str(project),
        "run_log": str(run_log) if run_log else None,
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generated_by": "evaluation/l2_card_exec.py",
    }


def _verdict_rc(verdict: str | None, timed_out) -> int:
    """退出码映射（协议 0/3/1/2）：pass→0 · fail→3 · infra→2 · 其余→1。"""
    if timed_out:
        return 2
    v = str(verdict or "")
    if v == "pass":
        return 0
    if v == "fail":
        return 3
    if v.startswith("infra"):
        return 2
    return 1


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def cmd_exec(opts) -> int:
    started = time.monotonic()
    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    run_id = run_id_for(opts.card, opts.arm, ts)
    runs_dir = Path(opts.runs_root) if opts.runs_root else RUNS_DIR
    runs_dir.mkdir(parents=True, exist_ok=True)
    projects_root = Path(opts.projects_root) if opts.projects_root else PROJECTS_ROOT
    card_roots = ([Path(p) for p in opts.cards_root] if opts.cards_root
                  else list(CARD_ROOTS))
    surgeon_root = (Path(opts.surgeon_root).resolve() if opts.surgeon_root
                    else DEFAULT_SURGEON_ROOT)
    # 项目路径按臂隔离（<card>.<arm>/，扁平命名）：run_batch 同卡两臂并行派发
    # 时各自重建互不踩踏——共用单目录会让并发 rmtree/git init 撞出 config.lock
    # FileNotFoundError（l2b_exec_smoke 实证）。扁平名同时保证 prepare_surgeon
    # 的临时 surgeon worktree 名（取 sandbox.name）逐卡逐臂唯一，嵌套 <card>/<arm>
    # 会让所有 fenix 臂的 worktree 同名为 fenix、同秒并行互撞
    project = projects_root / f"{opts.card}.{opts.arm}"
    work_root = runs_dir / f"{run_id}.work"
    work_root.mkdir(parents=True, exist_ok=True)

    # 环境文件合并进本进程环境（daemon / 裸 agent 子进程继承；与 run_batch 同口径）
    if opts.env_file:
        env_extra = load_env_file(Path(opts.env_file))
        os.environ.update(env_extra)
        if opts.arm == "fenix" and (
                "ANTHROPIC_BASE_URL" not in os.environ
                or "ANTHROPIC_AUTH_TOKEN" not in os.environ):
            print("警告: --env-file 未提供 ANTHROPIC_BASE_URL/ANTHROPIC_AUTH_TOKEN，"
                  "daemon 的 agent 车道探针可能不可判定", file=sys.stderr)

    card_dir = find_card(opts.card, card_roots)
    card = load_card(card_dir)
    if card["problems"]:
        raise ScaffoldError(
            f"卡结构问题（先跑 l2b_validate.py --card {opts.card} 对账）: "
            + "; ".join(card["problems"]))
    change_name = change_name_of(opts.card)

    # 1. 建临时项目（每格一次性；fenix 臂带 .fenix harness 面）
    build_project(card, card_dir, change_name, project, surgeon_root,
                  with_harness=(opts.arm == "fenix"))

    # 2. 臂执行
    stats = None
    timed_out = None
    surgeon_commit = None
    config_sha256 = None
    run_log = None
    model_routing = {"agent": None, "model": None, "subagent_model": None}
    verdict = None
    if opts.arm == "fenix":
        stats, timed_out, model_routing, surgeon_commit, run_log, config_sha256 = \
            run_fenix_arm(card, change_name, project, opts, surgeon_root)
        daemon_rc = stats.get("daemon_rc")
        if (daemon_rc is not None and daemon_rc != 0
                and stats.get("final_status") not in ("done", "pushed")):
            verdict = "infra_daemon_exit"
    else:
        stats, model_routing, run_log = run_bare_arm(opts.card, change_name,
                                                     project, opts, runs_dir,
                                                     run_id)
        timed_out = stats.get("timed_out")
        result = stats.get("result") or {}
        if timed_out:
            verdict = "infra_timeout"
        elif stats.get("agent_rc") not in (0, None) or result.get("is_error"):
            verdict = "infra_agent_exit"

    # 3. 判定（D3：只用 l2b_validate 隐藏/NFR；infra 臂跳过判定不伪装信号）
    judgment = {}
    if verdict is None:
        try:
            judgment = judge_workspace(card_dir, project, work_root,
                                       opts.judge_timeout)
        except (ScaffoldError, OSError) as e:
            judgment = {"verdict": "framework-error",
                        "reason": f"判定阶段基架失败: {type(e).__name__}: {e}",
                        "reasons": [str(e)]}
        if timed_out:
            # daemon/agent 超预算：判定读数留作证据，verdict 按 infra 收口
            #（协议允许替换重跑一次，不伪装成有效失败信号）
            verdict = "infra_timeout"
            judgment["verdict"] = verdict
            judgment["reason"] = (f"{'daemon' if opts.arm == 'fenix' else '裸 agent'}"
                                  f" 超预算 {opts.timeout}s 被终止（infra）；"
                                  "隐藏/NFR 读数为终止前快照")
        else:
            judgment["verdict"] = (
                "pass" if judgment.get("hidden_passed") and judgment.get("nfr_pass")
                else "fail")
            judgment.setdefault("reason", "; ".join(judgment.get("reasons", [])) or None)
    else:
        judgment = {"verdict": verdict,
                    "reason": {"infra_timeout": "超预算被终止（infra）",
                               "infra_agent_exit": "裸 agent 异常退出（infra）",
                               "infra_daemon_exit": "daemon 先行退出且未达终态（infra）"
                               }.get(verdict, verdict),
                    "reasons": []}

    record = _build_record(
        run_id=run_id, card_id=opts.card, change_name=change_name, arm=opts.arm,
        card=card, started=started, timeout_s=opts.timeout, rerun=opts.rerun,
        stats=stats, timed_out=timed_out, model_routing=model_routing,
        config_sha256=config_sha256, surgeon_commit=surgeon_commit,
        judgment=judgment, run_log=run_log, project=project,
    )
    out_path = runs_dir / f"{run_id}.json"
    out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    print(json.dumps({
        "run_record": str(out_path),
        "verdict": record["verdict"],
        "card": opts.card,
        "arm": opts.arm,
        "final_status": record["final_status"],
        "hidden_passed": record["hidden_passed"],
        "nfr_pass": record["nfr_pass"],
        "timed_out": record["timed_out"],
    }, ensure_ascii=False))
    return _verdict_rc(record["verdict"], record["timed_out"])


def parse_args(argv: list) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="L2 需求卡端到端执行器（卡 → SPEC → fenix/bare 实现 → l2b_validate 判定）")
    ap.add_argument("--card", required=True, help="卡 id（data/l2b/cards 或 tests/fixtures 下）")
    ap.add_argument("--arm", required=True, choices=ARM_CHOICES,
                    help="fenix=钉扎 daemon 全流程；bare_agent=裸 agent 单轮（复用 run_bare 核心）")
    ap.add_argument("--surgeon-root", default=str(DEFAULT_SURGEON_ROOT),
                    help="钉扎 fenix 检出路径（config 模板 / fenix_spec.py / 外科医生装配来源）")
    ap.add_argument("--timeout", type=int, default=3600,
                    help="单臂预算秒（fenix=daemon 驱动上限；bare=agent 会话上限；缺省对齐 run_replay）")
    ap.add_argument("--judge-timeout", type=int, default=300,
                    help="判定阶段每段子进程超时秒（缺省 300）")
    ap.add_argument("--cards-root", action="append", default=None,
                    help="卡检索根覆盖（可重复；缺省 data/l2b/cards + tests/fixtures）")
    ap.add_argument("--runs-root", help="运行记录根目录覆盖（缺省 evaluation/runs）")
    ap.add_argument("--projects-root", help="临时项目根覆盖（缺省 evaluation/sandboxes/l2b）")
    ap.add_argument("--env-file", help="KEY=value 环境文件（生产 daemon systemd.env 形态），"
                                       "合并进 daemon/agent 子进程环境")
    ap.add_argument("--agent", default="claude", choices=("claude", "dsh"),
                    help="bare_agent 臂裸 agent 形态（默认 claude = Claude Code -p 非交互）")
    ap.add_argument("--model", help="模型路由（bare 臂记录进 model_routing）")
    ap.add_argument("--agent-bin", help="裸 agent 可执行文件覆盖（测试注入 mock agent 用）")
    ap.add_argument("--rerun", action="store_true", help="infra 重跑标记（协议允许一次）")
    return ap.parse_args(argv)


def main(argv: list | None = None) -> int:
    opts = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return cmd_exec(opts)
    except (ScaffoldError, *ARMS_LOAD_ERRORS) as e:
        print(f"[scaffold] {e}", file=sys.stderr)
        return 1
    except (RuntimeError, OSError, ValueError) as e:
        print(f"[scaffold] 基架错误: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
