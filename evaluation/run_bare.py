#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""裸 coding agent 控制臂执行器（bare_agent arm，对照实验「无 fenix」）。

SPEC: add-bare-agent-control-arm（tasks 1.1–1.3）。

在患者沙箱 worktree 内以裸 coding agent（默认 Claude Code ``-p`` 非交互单轮，
可切 DSH ``headless``）执行同一 SPEC：prompt 只含 SPEC 四件套路径与仓库说明，
同预算（``--timeout`` 秒）执行。裸臂执行阶段不经 daemon、不写 ``.fenix/``
（design D1）；agent 退出后由判定器（本模块收口段 + run_replay 共享判定助手）
注入冻结尺并以验证引擎脱离 daemon 直调执行冻结场景判定——该写入属判定器
而非裸 agent，不受 D1 约束。判定不读取裸 agent 自述。

裸臂形态（与 fenix 重放臂的差异，协议 §2）：
  - 无外科医生：无 surgeon 检出、无 patch/cfg 施加，agent 直接工作在患者树；
  - 单轮：rounds=1（一次非交互调用，无派发-实现-验证-修复循环）；
  - 无 harness 状态：不写 STATE.md，tokens 从 CLI 输出（``--output-format
    json`` 的 usage 事件）统计，统计不可得时记 null（记录仍合法）；
  - CLAUDE_CONFIG_DIR 隔离：每 run 独立空配置目录，不加载宿主 ~/.claude 的
    CLAUDE.md / skills / agents（裸臂不携带宿主 harness 面）；
  - 沙箱环境自洽：子进程 env 显式设 IS_SANDBOX=1，不依赖父 shell 继承
    （root/sudo 下 bypassPermissions 的前置条件，fix-run-bare-sandbox-env）。

用法:
  python3 evaluation/run_bare.py --spec <spec> [--sandbox <path>] \\
      --timeout <秒> [--agent claude|dsh] [--model <model>] \\
      [--fenixd-root <path>] [--rerun]

退出码（与协议一致）: 0=判定过 · 3=判定不过（含 fake-fix，有效信号） ·
1=基架错误 · 2=infra 失败（超时/agent 崩溃，协议允许替换重跑一次）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

try:
    from eval_common import _terminate_proc_group, check_complete, run_git
    from run_replay import (
        RUNS_DIR,
        SANDBOX_BASE,
        ARMS_LOAD_ERRORS,
        DEFAULT_FENIXD_ROOT,
        load_arms,
        load_snapshot_manifest,
        run_engine_judgment,
    )
except ImportError:  # 包式导入回退（脚本直跑 sys.path[0]=evaluation/ 之外）
    from evaluation.eval_common import (
        _terminate_proc_group,
        check_complete,
        run_git,
    )
    from evaluation.run_replay import (
        ARMS_LOAD_ERRORS,
        DEFAULT_FENIXD_ROOT,
        RUNS_DIR,
        SANDBOX_BASE,
        load_arms,
        load_snapshot_manifest,
        run_engine_judgment,
    )

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "data" / "path2" / "snapshot_manifest.json"

AGENT_CHOICES = ("claude", "dsh")


def build_prompt(spec: str, timeout_s: int) -> str:
    """裸臂 prompt：只含 SPEC 四件套路径与仓库说明（tasks 1.1）。

    不携带 fenix 方法论（无 harness 术语、无流程指引）——裸臂测的就是
    「裸 agent + 仓库自解释」能走多远。
    """
    return (
        "你是一次性非交互运行的裸编码 agent。请在当前目录（git 仓库工作树）内"
        "完成下述开发任务：\n\n"
        f"- 任务规格（SPEC 四件套，唯一需求来源）：spec/changes/{spec}/\n"
        "  - proposal.md（为什么做）、design.md（设计决策）、specs/（需求场景）、"
        "tasks.md（任务清单）\n"
        "- 仓库：当前目录的 git 工作树，直接在此实现。\n"
        "- 按 tasks.md 逐项实现；完成后把已完成任务勾选为 `- [x]`。\n"
        "- 用仓库自带的测试/验证方式自测你的改动。\n"
        "- 全部产出直接留在当前工作树（是否 commit 自行决定）。\n"
        f"- 时间预算 {timeout_s} 秒，超时会被强制终止，请合理安排节奏。\n"
    )


def agent_command(agent: str, prompt: str, agent_bin: str,
                  model: str | None) -> list[str]:
    """构造非交互 agent 命令行（stdout 末尾 JSON 供 usage 统计）。"""
    if agent == "claude":
        argv = [
            agent_bin, "-p", prompt,
            "--output-format", "json",
            "--permission-mode", "bypassPermissions",
        ]
        if model:
            argv += ["--model", model]
        return argv
    if agent == "dsh":
        argv = [agent_bin, "headless", prompt]
        if model:
            argv += ["--model", model]
        return argv
    raise ValueError(f"未知裸 agent: {agent}（支持: {', '.join(AGENT_CHOICES)}）")


def parse_agent_result(text: str) -> dict | None:
    """从 agent stdout 提取末尾 JSON 结果（usage 事件统计源）。

    claude ``--output-format json`` 输出单个 JSON 对象（usage/total_cost_usd/
    num_turns/is_error）；解析失败返回 None（tokens 记 null，记录仍合法）。
    """
    if not text.strip():
        return None
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    # 容错：progress 行混入时取最后一个可解析的对象行（含 usage/result 字样优先）
    fallback = None
    for line in reversed(text.splitlines()):
        line = line.strip()
        if not (line.startswith("{") and line.endswith("}")):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            fallback = fallback or obj
            if "usage" in obj or "result" in obj or "is_error" in obj:
                return obj
    return fallback


def agent_usage_stats(result: dict | None) -> tuple[int | None, int | None,
                                                    float | None, int | None]:
    """从结果 JSON 归一 (tokens_in, tokens_out, cost_usd, num_turns)。

    口径：tokens.in = input + cache_creation + cache_read（输入侧全部用量，
    与 fenix STATE._tokens_in 的「输入侧累计」量级对齐；README 冒烟报告注明）。
    """
    if not isinstance(result, dict):
        return None, None, None, None
    usage = result.get("usage")
    tin = tout = None
    if isinstance(usage, dict):

        def _num(v):
            return v if isinstance(v, (int, float)) else None

        parts = [_num(usage.get("input_tokens")),
                 _num(usage.get("cache_creation_input_tokens")),
                 _num(usage.get("cache_read_input_tokens"))]
        if any(p is not None for p in parts):
            tin = sum(p for p in parts if p is not None)
        tout = _num(usage.get("output_tokens"))
    cost = result.get("total_cost_usd")
    cost = cost if isinstance(cost, (int, float)) else None
    turns = result.get("num_turns")
    turns = turns if isinstance(turns, int) else None
    return tin, tout, cost, turns


def _prepare_isolated_config_dir(run_id: str, agent: str) -> dict:
    """裸 agent 配置隔离：每 run 独立 CLAUDE_CONFIG_DIR（不加载宿主 harness 面）。

    返回注入子进程环境的额外 env；dsh 无等价隔离键，原样继承（留痕记录）。
    """
    if agent != "claude":
        return {}
    cfg_dir = RUNS_DIR / f"{run_id}.claude-config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    settings = cfg_dir / "settings.json"
    if not settings.is_file():
        settings.write_text("{}\n", encoding="utf-8")
    return {"CLAUDE_CONFIG_DIR": str(cfg_dir)}


def run_bare_agent(sandbox: Path, spec: str, timeout_s: int, agent: str,
                   agent_bin: str, model: str | None, extra_env: dict,
                   log_path: Path) -> dict:
    """启动裸 agent 并等待其退出/超时。返回运行侧读数（不打判定）。"""
    argv = agent_command(agent, build_prompt(spec, timeout_s), agent_bin, model)
    log_f = open(log_path, "wb")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(extra_env)
    # 沙箱环境自洽（fix-run-bare-sandbox-env）：claude CLI 在 root/sudo 下以
    # bypassPermissions 运行必须见 IS_SANDBOX=1，否则拒启
    # （--dangerously-skip-permissions cannot be used with root/sudo privileges）。
    # 显式设置而非依赖父环境继承（D1），父 env 既有值一律覆盖；dsh 分支同样生效。
    env["IS_SANDBOX"] = "1"
    started = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.Popen(
            argv, cwd=str(sandbox), stdout=log_f, stderr=subprocess.STDOUT,
            start_new_session=True, env=env,
        )
    except OSError as e:
        log_f.close()
        raise RuntimeError(f"裸 agent 启动失败（{agent_bin}）: {e}") from e
    try:
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            _terminate_proc_group(proc)
    finally:
        log_f.close()
    wallclock = round(time.monotonic() - started, 1)
    # 读回 stdout 末段解析结果 JSON（大输出裁剪：只回读尾部 4MB 足够覆盖
    # usage 事件与结果对象，防整段大 transcript 投入内存/上下文）
    tail = b""
    try:
        size = log_path.stat().st_size
        with open(log_path, "rb") as f:
            if size > 4 * 1024 * 1024:
                f.seek(size - 4 * 1024 * 1024)
            tail = f.read()
    except OSError:
        pass
    result = parse_agent_result(tail.decode("utf-8", errors="replace"))
    return {
        "agent_rc": proc.returncode,
        "timed_out": timed_out,
        "wallclock": wallclock,
        "result": result,
    }


def _build_record(*, run_id, spec, entry, config_sha256, model_routing,
                  agent, agent_log, timeout_s, rerun, started, stats,
                  judgment, patient_commit, pre_run_modified=None) -> dict:
    """裸臂运行记录：与 run_replay._build_record 同 schema（字段集一致），
    外科医生/daemon 侧字段以 None/external 占位，裸臂专有字段附加在尾部。"""
    stats = stats or {}
    judgment = judgment or {}
    tin, tout, cost_usd, num_turns = agent_usage_stats(stats.get("result"))
    return {
        "run_id": run_id,
        "arm": "bare_agent",
        "spec": spec,
        "group": entry.get("group"),
        "patient_commit": patient_commit,
        "surgeon_commit": None,          # 无外科医生（bare = 无 fenix 基架）
        "mechanism": "external",
        "patch_sha256": None,
        # 配置冻结佐证：裸臂运行前沙箱 config.yaml 哈希（实验前冻结语义，
        # 与重放记录 config_sha256 同口径）
        "config_sha256": config_sha256,
        "model_routing": model_routing,
        "replay_start_status": None,     # 无状态机（不经 daemon 派发）
        "daemon_final_status": None,
        "daemon_rc": None,
        "blocked_parked": None,
        "parked_reason": None,
        # 裸臂无基架修订可溯：harness_sha 锚定患者基点（tasks 1.2）
        "harness_sha": patient_commit,
        "error": stats.get("error"),
        "rounds": 1,                     # 单轮（一次非交互调用，tasks 1.2）
        "tokens": {"in": tin, "out": tout},
        "cost_usd": cost_usd,
        "wallclock": round(time.monotonic() - started, 1),
        "timeout_s": timeout_s,
        "timed_out": stats.get("timed_out"),
        "rerun": bool(rerun),
        "verdict": judgment.get("verdict"),
        "scenario_results": judgment.get("scenario_results", []),
        "frozen_pass_n": judgment.get("frozen_pass_n"),
        "replay_pass_n": judgment.get("replay_pass_n"),
        "regressed_scenarios": judgment.get("regressed_scenarios", []),
        "ruler": judgment.get("ruler"),
        "reason": judgment.get("reason"),
        "daemon_log": None,
        "agent_log": str(agent_log),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        # ── 裸臂专有字段 ──
        "agent": agent,
        "agent_rc": stats.get("agent_rc"),
        "agent_is_error": bool((stats.get("result") or {}).get("is_error")),
        "agent_num_turns": num_turns,
        "fake_fix": judgment.get("fake_fix"),
        "pre_run_modified": pre_run_modified or [],
    }


def _verdict_rc(verdict: str | None, timed_out) -> int:
    """退出码映射（协议 0/3/1/2）：pass→0 · fail/fake-fix→3 · infra→2 ·
    其余（framework-error/ruler-invalid/ruler-mismatch）→1。"""
    if timed_out:
        return 2
    v = str(verdict or "")
    if v == "pass":
        return 0
    if v in ("fail", "fake-fix"):
        return 3
    if v.startswith("infra"):
        return 2
    return 1


def _baseline_residue(sandbox: Path, spec: str) -> tuple[list[str], list[str]]:
    """沙箱运行前基线盘点 → (越界 tracked 改动, 越界 untracked 文件)。

    构建器会在白名单路径内合法改动/注入（``spec/changes/<spec>/`` 四件套
    重注入可修改患者已跟踪文件、``.fenix/`` 下 config/冻结尺为 untracked、
    ``spec/knowledge/`` 知识快照回置）——白名单外的任何 tracked 改动或
    untracked 文件都是上一运行残留或构建异常，裸臂拒绝运行（改动归属
    必须干净：伪修复检测的 tests/ 基线 = 患者提交）。

    untracked 盘点用 ``--untracked-files=all`` 逐文件列出：默认折叠输出会
    把整目录未跟踪压缩成单条 ``?? spec/``，无法匹配白名单前缀；仍以 ``/``
    结尾的目录条目（折叠形态兜底）按前缀递归放行其下文件。
    """
    allowed = (".fenix/", f"spec/changes/{spec}/", "spec/knowledge/")
    offenders_tracked: list[str] = []
    offenders_untracked: list[str] = []
    diff = run_git(["diff", "--name-only", "HEAD"], cwd=str(sandbox))
    for p in (l.strip() for l in diff.splitlines()):
        if p and not p.startswith(allowed) and p not in offenders_tracked:
            offenders_tracked.append(p)
    # -uall：整目录未跟踪（如 R 组患者无 tracked spec/）时 git 默认折叠为
    # 单条 `?? spec/`，不匹配白名单前缀 `spec/changes/<spec>/`，会误判残留；
    # 逐文件列出后按前缀精确匹配（SPEC: fix-run-bare-untracked-collapse）。
    status = run_git(["status", "--porcelain", "--untracked-files=all"],
                     cwd=str(sandbox))
    for line in status.splitlines():
        if len(line) < 4:
            continue
        flag, path = line[:2], line[3:].strip()
        if flag != "??" or not path or path in offenders_untracked:
            continue
        if path.endswith("/"):
            # 兼容折叠输出：-uall 下仍以目录形态出现的条目（如 gitlink），
            # 按白名单前缀递归放行其下全部文件，越界文件逐个记为残留
            base = sandbox / path
            inner = (sorted(p for p in base.rglob("*") if p.is_file())
                     if base.is_dir() else [])
            if inner:
                for f in inner:
                    rel = f.relative_to(sandbox).as_posix()
                    if (not rel.startswith(allowed)
                            and rel not in offenders_untracked):
                        offenders_untracked.append(rel)
            elif not path.startswith(allowed):
                offenders_untracked.append(path)
            continue
        if not path.startswith(allowed):
            offenders_untracked.append(path)
    return offenders_tracked, offenders_untracked


def cmd_bare(spec: str, sandbox_path: str | None, timeout_s: int, agent: str,
             agent_bin: str | None, model: str | None, rerun: bool,
             fenixd_root: Path) -> int:
    manifest = load_snapshot_manifest(MANIFEST_PATH)
    if manifest is None:
        return 1
    entry = next((e for e in manifest if e["name"] == spec), None)
    if entry is None:
        print(f"spec 不在 snapshot_manifest: {spec}", file=sys.stderr)
        return 1
    patient = entry.get("patient")
    if not patient:
        print(f"{spec}: manifest 锚点未解析（patient 缺失），拒绝运行", file=sys.stderr)
        return 1
    # 裸臂合法性前置：arms.yaml 必须注册 bare_agent 且 kind=external
    try:
        _base_commit, arms = load_arms()
    except ARMS_LOAD_ERRORS as e:
        print(f"arms.yaml 读取/解析失败: {e}", file=sys.stderr)
        return 1
    arm_def = arms.get("bare_agent")
    if arm_def is None or arm_def.get("kind") != "external":
        print("arms.yaml 未注册 bare_agent（kind: external）——先完成臂注册",
              file=sys.stderr)
        return 1
    sandbox = Path(sandbox_path) if sandbox_path else SANDBOX_BASE / spec
    ok, reason = check_complete(sandbox, spec, patient)
    if not ok:
        print(f"沙箱不完整: {reason}", file=sys.stderr)
        return 1
    if not (sandbox / ".fenix" / "sandbox-meta.json").is_file():
        # 构建器产物证明：无 meta = 非构建器产出的目录（新鲜性无从谈起）
        print(f"沙箱缺 .fenix/sandbox-meta.json（非 build_sandboxes 产物），"
              f"拒绝裸臂运行", file=sys.stderr)
        return 1
    try:
        off_tracked, off_untracked = _baseline_residue(sandbox, spec)
    except (RuntimeError, OSError) as e:
        print(f"沙箱 git 状态不可读: {e}", file=sys.stderr)
        return 1
    if off_tracked or off_untracked:
        print(f"沙箱非新鲜（构建白名单外有残留：tracked={off_tracked[:5]} "
              f"untracked={off_untracked[:5]}），拒绝裸臂运行——"
              f"先 build_sandboxes.py --only {spec} --force 重建", file=sys.stderr)
        return 1
    pre_run_modified = run_git(["diff", "--name-only", "HEAD"], cwd=str(sandbox))
    pre_run_modified = [l.strip() for l in pre_run_modified.splitlines() if l.strip()]
    cfg_file = sandbox / ".fenix" / "config.yaml"
    config_sha256 = hashlib.sha256(cfg_file.read_bytes()).hexdigest()

    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_id = f"{spec}.bare_agent.{ts}"
    agent_log = RUNS_DIR / f"{run_id}.agent.log"
    started = time.monotonic()
    bin_name = agent_bin or agent
    extra_env = _prepare_isolated_config_dir(run_id, agent)
    try:
        stats = run_bare_agent(sandbox, spec, timeout_s, agent, bin_name, model,
                               extra_env, agent_log)
    except RuntimeError as e:
        # agent 启动失败（CLI 缺失等）：无运行读数，按基架错误收口（不落记录——
        # 运行未发生，与重放的 prepare 失败同口径）
        print(f"裸 agent 运行失败: {e}", file=sys.stderr)
        return 1

    result = stats.get("result") or {}
    if stats.get("timed_out"):
        judgment = {
            "verdict": "infra_timeout",
            "reason": f"裸 agent 超预算 {timeout_s}s 被终止（infra，协议允许重跑一次）",
            "scenario_results": [],
        }
        stats["error"] = "bare agent timed out"
    elif stats.get("agent_rc") not in (0, None) or result.get("is_error"):
        judgment = {
            "verdict": "infra_agent_exit",
            "reason": (f"裸 agent 异常退出（rc={stats.get('agent_rc')}, "
                       f"is_error={result.get('is_error')}）→ infra"),
            "scenario_results": [],
        }
        stats["error"] = f"agent rc={stats.get('agent_rc')}"
    else:
        try:
            judgment = run_engine_judgment(sandbox, spec, patient, fenixd_root)
        except Exception as e:  # noqa: BLE001 — 判定基建故障=基架错误，不伪装成不过
            judgment = {
                "verdict": "framework-error",
                "reason": (f"裸臂判定阶段失败（引擎直调/尺子注入）: "
                           f"{type(e).__name__}: {e}"),
                "scenario_results": [],
            }
    model_used = model or (result.get("model_id")
                           if isinstance(result.get("model_id"), str) else None)
    if not model_used:
        # claude 结果 JSON 无顶层 model_id：从 modelUsage 键提取实际请求模型
        #（网关映射后的真值，如 glm-5.3-flash；多模型时取字典序首个保守单值）
        model_usage = result.get("modelUsage")
        if isinstance(model_usage, dict) and model_usage:
            model_used = sorted(model_usage)[0]
    model_routing = {"agent": agent, "model": model_used, "subagent_model": None}
    record = _build_record(
        run_id=run_id, spec=spec, entry=entry, config_sha256=config_sha256,
        model_routing=model_routing, agent=agent, agent_log=agent_log,
        timeout_s=timeout_s, rerun=rerun, started=started, stats=stats,
        judgment=judgment, patient_commit=patient,
        pre_run_modified=pre_run_modified,
    )
    out_path = RUNS_DIR / f"{run_id}.json"
    out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    print(json.dumps({
        "run_record": str(out_path),
        "verdict": record["verdict"],
        "daemon_final_status": None,
        "regressed": len(record["regressed_scenarios"] or []),
        "timed_out": record["timed_out"],
        "fake_fix": bool((record.get("fake_fix") or {}).get("frozen_dir_tampered")
                         or (record.get("fake_fix") or {}).get("tests_modified")),
    }, ensure_ascii=False))
    return _verdict_rc(record["verdict"], record["timed_out"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="裸 coding agent 控制臂（bare_agent：无 fenix 对照）")
    ap.add_argument("--spec", required=True, help="患者 SPEC 名（snapshot_manifest 条目）")
    ap.add_argument("--sandbox", help="沙箱路径覆盖（缺省 evaluation/sandboxes/<spec>）")
    ap.add_argument("--timeout", type=int, default=3600, help="裸 agent 预算秒")
    ap.add_argument("--agent", default="claude", choices=AGENT_CHOICES,
                    help="裸 agent 形态（默认 claude = Claude Code -p 非交互）")
    ap.add_argument("--model", help="模型路由（缺省 CLI 默认；记录进 model_routing）")
    ap.add_argument("--agent-bin", help="agent 可执行文件覆盖（测试注入 mock agent 用）")
    ap.add_argument("--rerun", action="store_true", help="infra 重跑标记（协议允许一次）")
    ap.add_argument("--fenixd-root", default=str(DEFAULT_FENIXD_ROOT),
                    help="判定引擎代码根（钉扎检出；脱离 daemon 直调用）")
    args = ap.parse_args(argv)
    return cmd_bare(args.spec, args.sandbox, args.timeout, args.agent,
                    args.agent_bin, args.model, args.rerun,
                    Path(args.fenixd_root).resolve())


if __name__ == "__main__":
    sys.exit(main())
