#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SWE-bench Verified 执行器（Path 1：F2P/P2P 官方判定语义）。

SPEC: build-ablation-eval-harness（T3.1）。

外科医生/患者分离：
  - 患者 = SWE-bench 任务仓库的 base_commit worktree 检出
    （evaluation/sandboxes/swe/<instance_id>/，隔离沙箱）。
  - 外科医生 = fenixd 框架的 agent 车道形态（claude CLI 子进程，模型路由取
    fenixd 主树配置）：problem_statement 经「需求→SPEC→实现→验证」简化流程
    驱动实现，判定独立于外科医生（只读 pytest 产物）。

流程（单格）：
  1. base_commit worktree 检出到沙箱（上游仓经代理 clone 至本地裸仓缓存）；
  2. 按 environment_setup_commit 装配依赖（pip 装配，日志落沙箱 setup.log；
     Python 版本按任务 version 字段探测 python3.x 解释器（仅 3.x 形态），
     字段缺失/非该形态/解释器不可用时如实记录降级并回退系统 python3）；
  3. problem_statement → 沙箱 spec/changes/<instance>/ 四件套（需求文本即
     proposal、F2P/P2P 清单即 tasks）→ 外科医生 agent run 实现；
  4. git apply test_patch（官方测试补丁）→ pytest 判定：FAIL_TO_PASS 全过
     且 PASS_TO_PASS 零回归才 verdict=pass；
  5. 结果 JSON 写 evaluation/runs/<instance_id>.baseline.<ts>.json。

判定语义（与官方 log 解析器同构的结果 JSON）：verdict=pass ⇔ F2P 全部通过
且 P2P 无回归；verdict=fail ⇔ 至少一条 F2P 未通过（或 P2P 回归）。

用法:
  python3 evaluation/run_swebench.py --instance <instance_id>
      [--timeout <秒>] [--keep-sandbox] [--fenixd-root <path>]

退出码: 0=判定过 · 3=判定不过（有效信号） · 1=基架错误 · 2=infra 失败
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
    from eval_common import _terminate_proc_group
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.eval_common import _terminate_proc_group

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
SELECTED30 = REPO_ROOT / "data" / "path1" / "selected30.json"
RUNS_DIR = EVAL_ROOT / "runs"
SANDBOX_BASE = EVAL_ROOT / "sandboxes" / "swe"
DEFAULT_FENIXD_ROOT = Path("/root/fenixd")
# CLAUDE.md 网络访问规则的本地代理（playwright-cli 等直连外网工具同源）。
# 真相源是 ~/.claude/hooks/ddgs-proxy.json（CLAUDE.md 代理配置），硬编码会
# 随换机/配置漂移失效：解析顺序 环境变量 FENIX_EVAL_PROXY → 配置文件（只读）
# → 回落缺省值。
_PROXY_DEFAULT = "socks5://127.0.0.1:20122"
_PROXY_CONFIG = Path.home() / ".claude" / "hooks" / "ddgs-proxy.json"


def _resolve_proxy() -> str:
    env = os.environ.get("FENIX_EVAL_PROXY", "").strip()
    if env:
        return env
    try:
        cfg = json.loads(_PROXY_CONFIG.read_text(encoding="utf-8"))
        # 顶层为列表/标量等合法 JSON 非映射形态时 .get 抛 AttributeError，
        # 不在 (OSError, ValueError) 捕获面内：本函数在模块顶层求值（PROXY），
        # 异常发生在 argparse 之前，整个执行器以裸 traceback 收场——非映射
        # 按空配置处理，回落缺省值
        proxy = (cfg.get("proxy") or "").strip() if isinstance(cfg, dict) else ""
        if proxy:
            return proxy
    except (OSError, ValueError):
        pass
    return _PROXY_DEFAULT


PROXY = _resolve_proxy()


def run(args, cwd=None, check=True, timeout=None, env=None):
    proc = subprocess.run(
        args, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
        timeout=timeout, env=env,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"{' '.join(map(str, args[:3]))}… 失败 (rc={proc.returncode}): "
            f"{(proc.stderr or proc.stdout).strip()[-400:]}"
        )
    return proc


def load_instance(instance_id: str) -> dict:
    try:
        items = json.loads(SELECTED30.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        # 文件缺失/不可读（OSError）与 JSON 损坏（ValueError，含
        # JSONDecodeError）均按显式失败语义出仓（SystemExit → rc=1 基架
        # 错误档），不留裸 traceback 击穿退出码契约
        raise SystemExit(
            f"selected30 不可读或损坏（{SELECTED30}）: {e}；"
            "请先生成 data/path1/selected30.json 再运行"
        )
    if not isinstance(items, list):
        # 顶层为 dict（迭代出字符串键）/标量等结构漂移形态时，循环内
        # it.get 以 AttributeError/TypeError 裸栈——同 build_sandboxes/
        # run_replay 对上游 JSON 的顶层 isinstance(list) 守卫口径
        raise SystemExit(
            f"selected30 顶层不是列表（实际为 {type(items).__name__}，"
            f"{SELECTED30}）；请先生成 data/path1/selected30.json 再运行"
        )
    for it in items:
        if isinstance(it, dict) and it.get("instance_id") == instance_id:
            # 必需键装载时统一校验：problem_statement（write_mini_spec 写
            # proposal）与 test_patch（apply_test_patch/judge 直接取值）均
            # 无既有守卫，缺失会以裸 KeyError 击穿退出码契约——与 F2P/P2P
            # 在 write_mini_spec 的字段守卫同口径，一处装载一处校验。非
            # 字符串同按缺失处置（test_patch 为 None 会让 git apply 等
            # stdin 挂起而非显式失败）
            missing = [k for k in ("problem_statement", "test_patch")
                       if not isinstance(it.get(k), str)]
            if missing:
                raise SystemExit(
                    f"instance {instance_id} 缺少必需键（非字符串同缺失）: "
                    f"{', '.join(missing)}；请重新生成 data/path1/selected30.json"
                )
            return it
    raise SystemExit(f"instance 不在 selected30: {instance_id}")


def repo_cache(repo: str) -> Path:
    """上游仓裸仓缓存（partial clone，按需取 blob；经本地代理）。"""
    cache = SANDBOX_BASE / "_repos" / (repo.replace("/", "__") + ".git")
    if cache.is_dir():
        # 廉价完整性探测（本地 rev-parse，毫秒级）：clone 超时被强杀/中途
        # 断电等会残留已 init 但对象不全的半成品缓存，仅凭 is_dir() 当完整
        # 缓存复用会让后续 worktree add 报难以溯源的 git 错误按 rc=2 永久
        # 失败——一次网络超时即毒化该 repo 全部后续重放。探测不过删残骸
        # 重 clone（自愈），不留需人工删目录才能解开的死局。
        probe = run(["git", "-C", str(cache), "rev-parse", "--git-dir"], check=False)
        if probe.returncode == 0:
            return cache
        shutil.rmtree(cache, ignore_errors=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://github.com/{repo}.git"
    try:
        # -c 须置于 clone 之后：clone 形态的 -c 会写入新仓 config（置于 clone
        # 之前只是本次运行期一次性配置，不落盘）——partial clone 不含任何
        # blob，checkout_base 检出 base_commit 触发 promisor 远端按需拉 blob
        # 时才真正触网；代理不落盘则该步直连 GitHub，在本文件声明的仅代理
        # 环境里克隆成功而每次检出报网络错误按 rc=2 infra 失败，且自愈逻辑
        # 删缓存重 clone 后同点复发
        run(
            ["git", "clone",
             "-c", f"http.proxy={PROXY}", "-c", f"https.proxy={PROXY}",
             "--filter=blob:none", "--no-checkout", url, str(cache)],
            timeout=1800,
        )
    except (RuntimeError, subprocess.TimeoutExpired):
        # clone 失败（含 TimeoutExpired 强杀）不留半成品缓存目录：残骸会被
        # is_dir() 当完整缓存复用，毒化该 repo 后续全部重放；删除后上抛，
        # 异常语义（infra rc=2）与原行为一致
        shutil.rmtree(cache, ignore_errors=True)
        raise
    return cache


def checkout_base(cache: Path, sandbox: Path, base_commit: str):
    """base 检出（rerun 语义：已存在沙箱删除重建，保证从 base 出发）。"""
    if sandbox.exists():
        shutil.rmtree(sandbox, ignore_errors=True)
        run(["git", "worktree", "prune"], cwd=cache, check=False)
    sandbox.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "worktree", "add", "--detach", str(sandbox.resolve()), base_commit],
        cwd=cache)


def resolve_python(version) -> tuple[str, str]:
    """按任务 version 字段探测解释器；不可用/缺失时降级并如实记录。

    SWE-bench 的 version 字段多为任务仓产品版本号（Django 4.2、sympy
    1.12），并非 Python 版本：仅恰为 "3.x" 形态时才对应 python3.x 解释器
    名，其余形态不作解释器名构造（python3.4.2 之类不存在），直接降级系统
    python3 并如实记录，避免把产品版本号伪装成探测失败的证据。探测用
    shutil.which（无 shell，数据集字段不进入命令行）。
    """
    if version:
        m = re.fullmatch(r"3\.(\d+)", str(version))
        if m:
            cand = f"python3.{m.group(1)}"
            if shutil.which(cand):
                return cand, f"version={version} → {cand}"
            return "python3", f"version={version}（python3.x 形态）但 {cand} 不可用 → 降级系统 python3"
        return "python3", f"version={version} 非 Python 版本形态（任务仓产品版本号），直接降级系统 python3"
    return "python3", "version 字段缺失 → 降级系统 python3"


def setup_env(sandbox: Path, instance: dict, python_bin: str, setup_log: Path):
    """按 environment_setup_commit 装配依赖（pip 装配，日志落 setup.log）。"""
    lines = [
        f"# setup.log — {instance['instance_id']}",
        f"# environment_setup_commit: {instance['environment_setup_commit']}",
        f"# interpreter: {python_bin}（{resolve_python(instance.get('version'))[1]}）",
        f"# started: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
    ]
    venv = sandbox / ".venv-swe"
    try:
        # 全文件超时纪律的补口（同函数 pip 各步 timeout=1200、clone=1800）：
        # venv 创建是无 timeout 的唯一子进程调用，磁盘满/NFS 挂起等异常场景
        # 卡死会无限阻塞执行器，setup 降级路径永远不可达；TimeoutExpired 并
        # 入下方 venv 失败降级分支（venv=None 走隔离目录路径），退出码语义不变
        run([python_bin, "-m", "venv", str(venv)], cwd=sandbox, timeout=300)
        lines.append(f"venv ok: {venv}")
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        lines.append(f"venv 失败（降级：依赖装入沙箱隔离目录，不写系统环境）: {e}")
        venv = None
    if venv:
        py = str(venv / "bin" / "python")
        steps = [
            ("upgrade pip", [py, "-m", "pip", "install", "-q", "--upgrade", "pip"]),
            ("install repo editable", [py, "-m", "pip", "install", "-q", "-e", "."]),
            ("install pytest", [py, "-m", "pip", "install", "-q", "pytest"]),
        ]
    else:
        # 降级路径隔离：系统解释器只读复用（跑 pytest），依赖一律装入沙箱
        # 内隔离目录（--ignore-installed 连带依赖全量入隔离目录，不受系统/
        # 用户 site-packages 已装版本影响），MUST NOT 写系统 site-packages，
        # 也不对系统解释器做 pip 自升级——否则宿主全局包被改动，且不同
        # instance 的任务仓 editable 安装互相覆盖，判定依赖宿主被污染的
        # 残留状态。系统 python 经沙箱内包装脚本注入 PYTHONPATH（judge 侧
        # 签名不变，py 仍指向沙箱内解释器入口；判定跑 `-m pytest` 时 cwd
        # 即沙箱根，surgeon 对源码的修改优先于隔离目录内的仓副本）。
        target = sandbox / ".pip-target"
        bin_dir = target / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        py_real = shutil.which(python_bin) or python_bin
        wrapper = bin_dir / "python"
        wrapper.write_text(
            "#!/bin/sh\n"
            f'PYTHONPATH="{target}${{PYTHONPATH:+:$PYTHONPATH}}" '
            f'exec "{py_real}" "$@"\n',
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        py = str(wrapper)
        steps = [
            ("install repo → 沙箱隔离目录",
             [py, "-m", "pip", "install", "-q", "--ignore-installed",
              "--target", str(target), "."]),
            ("install pytest → 沙箱隔离目录",
             [py, "-m", "pip", "install", "-q", "--ignore-installed",
              "--target", str(target), "pytest"]),
        ]
    # pip 装配与 git 克隆同源走代理（HTTPS_PROXY/HTTP_PROXY 设同一 proxy 值），
    # 否则 pypi 直连不可达的环境里克隆成功而依赖装配全降级
    pip_env = dict(os.environ)
    pip_env["HTTPS_PROXY"] = pip_env["HTTP_PROXY"] = PROXY
    ok = True
    for name, cmd in steps:
        try:
            run(cmd, cwd=sandbox, timeout=1200, env=pip_env)
            lines.append(f"[ok] {name}: {' '.join(cmd[:4])}…")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            lines.append(f"[FAIL] {name}: {e}")
            ok = False
            break
    lines.append(f"# setup result: {'ok' if ok else 'degraded/failed'}")
    setup_log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return py, ok


def write_mini_spec(sandbox: Path, instance: dict):
    """需求→SPEC 简化：problem_statement 即需求文本，F2P/P2P 即验收任务。"""
    spec_dir = sandbox / "spec" / "changes" / instance["instance_id"]
    spec_dir.mkdir(parents=True, exist_ok=True)
    iid = instance["instance_id"]
    try:
        f2p = json.loads(instance["FAIL_TO_PASS"])
        p2p = json.loads(instance["PASS_TO_PASS"])
    except (KeyError, ValueError) as e:
        # 字段缺失（KeyError）或非 JSON 串（ValueError）按显式失败语义出仓
        # （SystemExit → rc=1 基架错误档 + stderr 说明），本函数在 main 的
        # try 网之外被调用，不守卫会以裸异常击穿退出码契约
        raise SystemExit(
            f"instance 字段异常（FAIL_TO_PASS/PASS_TO_PASS 缺失或非 JSON 串）: {e}"
        )
    (spec_dir / "proposal.md").write_text(
        f"# {iid}\n\n## 需求（SWE-bench problem_statement 原文）\n\n"
        f"{instance['problem_statement']}\n",
        encoding="utf-8",
    )
    (spec_dir / "tasks.md").write_text(
        f"# Tasks: {iid}\n\n验收（SWE-bench 官方判定语义）：\n\n"
        f"- FAIL_TO_PASS（须全部转通过）：\n"
        + "".join(f"  - {t}\n" for t in f2p)
        + f"- PASS_TO_PASS（零回归，共 {len(p2p)} 条）：\n"
        + "".join(f"  - {t}\n" for t in p2p[:10])
        + (f"  - …（其余 {max(0, len(p2p) - 10)} 条见结果 JSON）\n" if len(p2p) > 10 else ""),
        encoding="utf-8",
    )


def surgeon_impl_sweep(sandbox: Path, instance: dict, fenixd_root: Path,
                       timeout_s: int) -> dict:
    """实现：外科医生车道（fenixd agent 形态 = claude CLI 子进程，模型路由
    取 fenixd 主树配置）在患者沙箱按 mini-SPEC 实现。返回 tokens/模型路由。
    """
    cfg_path = fenixd_root / ".fenix" / "config.yaml"
    try:
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as e:
        # yaml.YAMLError 非 ValueError 子类须显式列出，文件缺失/不可读
        # （OSError）同理：均按基架错误语义出仓（SystemExit → rc=1 +
        # stderr 说明，同下方 agent 启动失败口径），不裸栈击穿退出码契约
        raise SystemExit(f"基架错误（fenixd config 不可读或损坏）: {cfg_path}: {e}")
    if not isinstance(cfg, dict):
        # 空文件（safe_load → None）/顶层列表等形态直接 .get 会以
        # AttributeError 逃出 main 的 (TimeoutExpired, OSError) 捕获面，
        # 同口径收口
        raise SystemExit(f"基架错误（fenixd config 顶层非映射）: {cfg_path}")
    agents = cfg.get("agents")
    # agents 段为列表/标量等非映射形态按缺失处理（回退默认模型路由，与
    # agents 段缺省同语义），避免 .get 以 AttributeError 逃出捕获面
    model = (agents.get("subagent_model") or "") if isinstance(agents, dict) else ""
    iid = instance["instance_id"]
    prompt = (
        f"你是实现者。读 {sandbox}/spec/changes/{iid}/proposal.md 与 tasks.md，"
        f"在本仓库（{sandbox}）内实现最小代码修改使 FAIL_TO_PASS 测试转通过，"
        f"且 MUST NOT 破坏 PASS_TO_PASS 既有测试。只改产品代码，不改测试文件，"
        f"不做任何 git 提交。完成后输出修改文件清单。"
    )
    started = time.monotonic()
    try:
        proc = subprocess.Popen(
            ["claude", "-p", prompt, "--model", model] if model else ["claude", "-p", prompt],
            cwd=str(sandbox), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,  # 独立进程组：超时收口 killpg 可传播到工具子进程
            # 剥离 PYTHONPATH（同 run_replay.drive_daemon 口径）：宿主条目在
            # sys.path 里排在沙箱 venv site-packages 之前，agent 会静默混入
            # 宿主同名包，实现环境随宿主状态漂移
            env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
        )
    except OSError as e:
        # 可执行缺失（FileNotFoundError）之外还有无执行位（PermissionError）、
        # 进程数受限等 OSError：按基架错误语义出仓（SystemExit → rc=1 +
        # stderr 说明，同 load_instance/write_mini_spec 口径），不裸栈击穿
        # 退出码契约
        raise SystemExit(f"基架错误（外科医生 agent 启动失败）: {e}")
    try:
        stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired as e:
        # 先收口整个进程组再透传超时（调用方按 infra 记 rc=2）；沙箱状态
        # 须在判定前冻结，不留孤儿继续写文件
        _terminate_proc_group(proc)
        # 超时路径仍把已缓冲的部分输出落盘（昂贵的一轮 agent 成果不丢失，
        # 同 run_replay 异常路径纪律）：下方正常落盘点（impl_log 写入）在
        # communicate 异常点之后不可达，不补写则调用方 infra 记录引用的
        # impl_log 无从检视。TimeoutExpired 携带的部分输出为 bytes（text
        # 模式亦然）或 None，统一按 str 容错解码
        partial_out = e.stdout if isinstance(e.stdout, str) else (e.stdout or b"").decode("utf-8", "replace")
        partial_err = e.stderr if isinstance(e.stderr, str) else (e.stderr or b"").decode("utf-8", "replace")
        (sandbox / "impl_agent.out").write_text(
            f"timeout={timeout_s}s\nmodel={model}\n"
            f"wallclock={round(time.monotonic() - started, 1)}\n\n"
            f"--- stdout (partial) ---\n{partial_out[-4000:]}\n"
            f"--- stderr (partial) ---\n{partial_err[-2000:]}",
            encoding="utf-8",
        )
        raise
    wall = round(time.monotonic() - started, 1)
    impl_log = sandbox / "impl_agent.out"
    impl_log.write_text(
        f"rc={proc.returncode}\nmodel={model}\nwallclock={wall}\n\n"
        f"--- stdout ---\n{stdout[-4000:]}\n--- stderr ---\n{stderr[-2000:]}",
        encoding="utf-8",
    )
    return {
        "rc": proc.returncode,
        "model": model,
        "wallclock": wall,
        "log": str(impl_log),
    }


def apply_test_patch(sandbox: Path, instance: dict) -> tuple[bool, list[str]]:
    """应用官方测试补丁；返回 (ok, 涉及测试文件集)。"""
    proc = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", "-"],
        cwd=str(sandbox), input=instance["test_patch"],
        capture_output=True, text=True,
    )
    files = [
        line[6:] for line in instance["test_patch"].splitlines()
        if line.startswith("+++ b/")
    ]
    return proc.returncode == 0, files


# SWE-bench 测试名 → pytest verbose 行映射判定。
# 官方 FAIL_TO_PASS/PASS_TO_PASS 形态（selected30 实测）：
#   unittest 风格: "test_inputs (template_tests.filter_tests.test_floatformat.FunctionTests)"
#   裸函数名:     "test_as_set"（sympy）
#   参数化:       "test_foo[param-1]"（xarray/astropy/matplotlib 等实测，
#                比对前剥离 [param] 后缀再匹配）
#   数据杂项:     "#15789"（django 实例 P2P 中存在的非测试名条目，官方 log
#                解析器同样匹配不上 → 剔除不参与判定，如实标 unmatched）
# pytest -v 输出行: "<文件路径>::<类>::<函数> PASSED|FAILED|ERROR|SKIPPED|XPASS|XFAIL"

# pytest verbose 状态词表（单一常量源）：结果行的状态交替与「形似结果行」
# unparsed 检测共用同一词表，避免两处漂移再漏状态。XPASS = 非严格 xfail
# 转通过（该测试实际通过，按 passed 语义入表，见 _pytest_status）；XFAIL
# 保持独立状态不计 pass——F2P 须真转通过（预期失败不算转通过），P2P 中
# 出现 XFAIL 即基线可通过的测试如今失败（被 xfail 标记掩盖的回归），按
# 回归计（见 judge 的零回归判据，宁可误报不漏报）。
PYTEST_STATUSES = ("PASSED", "FAILED", "ERROR", "SKIPPED", "XPASS", "XFAIL")


def _pytest_status(raw: str) -> str:
    """verbose 状态 → 结果行状态值：XPASS（非严格 xfail 转通过）按 passed
    语义入表（该测试实际通过），其余原样小写。"""
    return "passed" if raw == "XPASS" else raw.lower()


def _cls_of(raw) -> str:
    """verbose 行类段（"TestOuter::TestInner::" 形态，可多级；无类时为
    None/空串）→ 结果行 cls 值：去尾部 "::" 后按 "." 拼接（多级嵌套得
    "TestOuter.TestInner"，单级退化为原单类名），与 _match_test_name 的
    cls.endswith(官方名末段类名) 消歧语义兼容。"""
    return (raw or "").rstrip(":").replace("::", ".")


def _parse_pytest_verbose(out: str) -> list:
    """pytest -v 输出 → [{path, class, func, status}]。

    兼容两种形态（冒烟 django 实测）：
      逐行 verbose: "<path>::<Class>::<func> PASSED|FAILED|ERROR|SKIPPED|XPASS|XFAIL"
      短摘要行:     "PASSED|FAILED|ERROR <path>::<Class>::<func>"（无后缀形态）
    类段支持多级嵌套（如 path::TestOuter::TestInner::test_foo）：func 取最后
    一个 :: 段，cls 取其余段以 "." 拼接——单段形态退化为原行为，多段形态
    不再整行落 unparsed（否则相关官方测试名映射不到结果行 → unmatched →
    F2P 假阴性判 fail）。
    函数段可带 [param] 参数化后缀（如 test_foo[param-1] PASSED）；参数内容
    可含 /、逗号等任意非空白非冒号字符（xarray/astropy 参数化实测），故
    函数段按非空白非冒号贪婪匹配，不用受限字符类（漏匹配会把对应结果行
    静默丢弃，官方名落 unmatched → F2P 假阴性判 fail）。
    形似结果行但未被解析的行计数告警（stderr），不静默丢行。状态词表与
    unparsed 检测共用 PYTEST_STATUSES 常量（防两处词表漂移）。
    """
    rows = []
    unparsed = 0
    status_alt = "|".join(PYTEST_STATUSES)
    # 类段 = 至少一级 "<段>::"（允许多级嵌套），func 段不含冒号取末段
    cls_seg = rf"((?:[\w\.]+::)+)?"
    for line in out.splitlines():
        s = line.strip()
        m = re.match(
            rf"^([\w/\.-]+\.py)::{cls_seg}([^\s:]+)\s+"
            rf"({status_alt})\b", s)
        if not m:
            m = re.match(
                rf"^({status_alt})\s+"
                rf"([\w/\.-]+\.py)::{cls_seg}([^\s:]+)\s*$", s)
            if m:
                g = m.groups()
                rows.append({"path": g[1], "cls": _cls_of(g[2]),
                             "func": g[3], "status": _pytest_status(g[0])})
                continue
            if "::" in s and re.search(rf"\b(?:{status_alt})\b", s):
                unparsed += 1
            continue
        rows.append({"path": m.group(1), "cls": _cls_of(m.group(2)),
                     "func": m.group(3), "status": _pytest_status(m.group(4))})
    if unparsed:
        print(f"警告: {unparsed} 行 pytest verbose 结果行未被解析"
              "（正则盲区，相关官方测试名将落 unmatched）", file=sys.stderr)
    return rows


def _match_test_name(name: str, rows: list):
    """官方测试名 → 结果行。返回 (匹配行列表, 形态标签)。"""
    m = re.match(r"^([\w\.]+)\s*\(([\w\.]+)\)$", name)
    if m:  # unittest 风格 func (module.Class)
        func, module_cls = m.group(1), m.group(2)
        cls = module_cls.rsplit(".", 1)[-1]
        module_tail = module_cls.rsplit(".", 1)[0].rsplit(".", 1)[-1]
        hits = [r for r in rows if r["func"] == func and (not cls or r["cls"].endswith(cls))]
        # module 段消歧（文件路径含模块末段，如 test_floatformat.py）
        narrow = [r for r in hits if module_tail and module_tail in r["path"]]
        return (narrow or hits), "unittest-style"
    # 参数化名（官方名与 verbose 行函数段均可带 [param] 后缀，如
    # test_separable[compound_model6-result6]）：先按含后缀全名精确锁定
    # 参数行，未命中再剥离 [param] 后缀比对（门槛按剥离后的 core 判定，
    # 兼容参数内容含 / 等字符的条目）
    core = re.sub(r"\[[^\]]*\]", "", name)
    if re.match(r"^[\w\.]+$", core):  # 裸函数名 / 点路径 / 参数化形态
        exact = [r for r in rows if r["func"] == name.rsplit(".", 1)[-1]]
        tail = core.rsplit(".", 1)[-1]
        hits = exact or [r for r in rows
                         if re.sub(r"\[[^\]]*\]", "", r["func"]) == tail]
        return hits, "bare-name"
    return [], "non-test-entry"  # #15789 等杂项


def judge(py: str, sandbox: Path, instance: dict, timeout: int) -> dict:
    """官方判定语义：F2P 全过且 P2P 零回归才 pass。

    跑 test_patch 涉及的测试文件（pytest -v），解析 verbose 行得结果表，
    F2P/P2P 按名字映射。F2P unmatched/failed/error → 判 fail；
    P2P unmatched 剔除（与官方 log 解析器同口径），其余非 passed 即回归。
    """
    ok, test_files = apply_test_patch(sandbox, instance)
    if not ok:
        raise RuntimeError("test_patch 应用失败")
    if not test_files:
        # 补丁非标准（空补丁/二进制段等）时目标集为空，pytest 无位置参数会
        # 全仓收集、几乎必然超时，把基架缺陷伪装成 infra 超时——报基架错误
        # （main 对含 test_patch 的 RuntimeError 记退出码 1）并附补丁头部排查。
        raise RuntimeError(
            "test_patch 目标测试文件提取为空（补丁非标准或缺 '+++ b/' 行），"
            f"不整仓收集；test_patch 头部: {instance['test_patch'][:200]!r}"
        )
    f2p = json.loads(instance["FAIL_TO_PASS"])
    p2p = json.loads(instance["PASS_TO_PASS"])
    # 仓库级测试环境（冒烟 django 实测缺陷修复）：Django 仓测试需要官方
    # settings 模块（tests/test_sqlite.py）；-v 必须带且不得叠加 -q（-q 会
    # 吞掉逐行 verbose 状态行，只剩无后缀摘要行）。
    # 剥离 PYTHONPATH（同 run_replay.drive_daemon 口径，确需注入时改为显式
    # 白名单指向沙箱路径）：宿主条目在 sys.path 里排在沙箱 venv
    # site-packages 之前，与任务仓依赖同名/版本漂移时静默混入宿主包版本，
    # F2P/P2P 结果随宿主状态漂移、可复现性受损
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    if (sandbox / "tests" / "test_sqlite.py").is_file():
        # 直接覆盖而非 setdefault：判定环境须与宿主解耦，宿主残留的
        # DJANGO_SETTINGS_MODULE（指向宿主项目）会让 pytest 在沙箱内加载
        # 错误 settings，F2P 大面积报错且现象随宿主环境漂移
        env["DJANGO_SETTINGS_MODULE"] = "tests.test_sqlite"
    proc = subprocess.run(
        [py, "-m", "pytest", "-v", "--tb=no", "-p", "no:cacheprovider", *test_files],
        cwd=str(sandbox), capture_output=True, text=True, timeout=timeout, env=env,
    )
    rows = _parse_pytest_verbose(proc.stdout)

    def map_names(names):
        result = {}
        for n in names:
            hits, kind = _match_test_name(n, rows)
            if kind == "non-test-entry" or not hits:
                result[n] = "unmatched"
            elif any(h["status"] != hits[0]["status"] for h in hits):
                result[n] = "ambiguous"
            else:
                result[n] = hits[0]["status"]
        return result

    f2p_r = map_names(f2p)
    p2p_r = map_names(p2p)
    f2p_all_pass = bool(f2p_r) and all(v == "passed" for v in f2p_r.values())
    # P2P：unmatched 剔除（官方口径），其余零回归（XFAIL ≠ passed，按回归
    # 计——裁决见 PYTEST_STATUSES 词表注释）
    p2p_effective = {k: v for k, v in p2p_r.items() if v != "unmatched"}
    p2p_no_regress = all(v == "passed" for v in p2p_effective.values())
    verdict = "pass" if (f2p_all_pass and p2p_no_regress) else "fail"
    return {
        "verdict": verdict,
        "fail_to_pass_result": f2p_r,
        "pass_to_pass_result": p2p_r,
        "f2p_all_pass": f2p_all_pass,
        "p2p_no_regress": p2p_no_regress,
        "p2p_unmatched": [k for k, v in p2p_r.items() if v == "unmatched"],
        "pytest_rc": proc.returncode,
    }


def _base_record(iid: str, instance: dict, py_note: str, args, *,
                 setup_ok: bool, verdict: str, wallclock: float, ts: str,
                 judge_timeout_s: int) -> dict:
    """运行记录公共字段单一来源（schema 核对表）：各路径在其返回值上增量
    补键（infra 标注 / impl 摘要 / 判定实值），增改字段只改此处，避免多份
    dict 字面量人工同步漂移。

    字段清单（消费侧 aggregate_metrics 按字段识别）：
      - 外部契约必含：instance_id / fail_to_pass_result / pass_to_pass_result
        / verdict / tokens / wallclock / setup_commit（infra 轮 f2p/p2p 以空
        映射占位，判定轮由调用方补实值）
      - infra 剔除判据：verdict 以 "infra" 开头（is_infra）——infra 路径须
        以 infra_* verdict + infra=True 标注键收口（rc=2 口径；判定层
        test_patch 缺陷按 judge 内注释记基架错误 rc=1，记录形态同 infra）
      - 其余公共键：run_id / repo / base_commit / interpreter / setup_ok /
        impl_timeout_s / judge_timeout_s / recorded_at
    """
    return {
        "run_id": f"{iid}.baseline.{ts}",
        "instance_id": iid,
        "repo": instance["repo"],
        "base_commit": instance["base_commit"],
        "setup_commit": instance["environment_setup_commit"],
        "interpreter": py_note,
        "setup_ok": setup_ok,
        "verdict": verdict,
        "fail_to_pass_result": {},
        "pass_to_pass_result": {},
        # claude -p 无 token 回传通道，如实记 null（缺数字 token 的记录不进
        # token 口径，不影响判定口径）
        "tokens": {"in": None, "out": None},
        "wallclock": wallclock,
        "impl_timeout_s": args.timeout,
        # judge_timeout_s 由调用方显式传入（main 单次求值，与传给 judge 的
        # 实参同源），本函数不再独立计算——双处求值漂移会使记录字段与实际
        # 判定超时不一致且无告警
        "judge_timeout_s": judge_timeout_s,
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _write_infra_record(*, iid: str, instance: dict, py_note: str, args,
                        setup_ok: bool, verdict: str, started: float,
                        judge_timeout_s: int,
                        extras: dict, stderr_note: str, rc: int,
                        stderr_detail: str = "",
                        keep_impl_log: Path | None = None,
                        keep_setup_log: Path | None = None) -> int:
    """infra 退出路径「建记录-落凭证-落盘-打印-退出码」收口单一来源。

    四个 infra 路径（setup 降级 / impl 超时 / impl 非零退出 / judge 失败）
    的同构收口收敛于此，各路径只传 verdict 与差异键（extras 附加键 /
    stderr 文案 / 退出码），增改字段或口径只改此处，避免四处人工同步漂移
    （infra=True 漏标会使消费侧 aggregate_metrics 把该轮误入有效指标分母）。

    keep_impl_log / keep_setup_log：沙箱内 impl_agent.out / setup.log 在落
    记录前先复制进 RUNS_DIR（run 级命名，同判定成功路径口径），record 引用
    副本——rerun 语义下 checkout_base 会删除重建沙箱，引用沙箱内路径的凭证
    随沙箱销毁悬空，该轮花费无从对账。复制失败（源缺失/不可读等 OSError）
    退回引用沙箱内原路径（本轮沙箱仍在）：台账留痕优先于凭证检视，不因
    凭证复制失败击穿退出码契约。
    """
    wallclock = round(time.monotonic() - started, 1)
    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    record = _base_record(iid, instance, py_note, args, setup_ok=setup_ok,
                          verdict=verdict, wallclock=wallclock, ts=ts,
                          judge_timeout_s=judge_timeout_s)
    record.update(extras)
    if keep_impl_log is not None:
        kept_impl_log = RUNS_DIR / f"{iid}.baseline.{ts}.impl.log"
        try:
            shutil.copyfile(keep_impl_log, kept_impl_log)
        except OSError:
            pass  # 源缺失/不可读：退回引用沙箱内原路径（见 docstring）
        else:
            record["impl_log"] = str(kept_impl_log)
            # impl_agent 摘要内嵌的 log 同步指副本（impl_failed/judge 路径
            # 与判定成功路径同口径；timeout 路径 impl_agent 为 None 无此键）
            if isinstance(record.get("impl_agent"), dict):
                record["impl_agent"]["log"] = str(kept_impl_log)
    if keep_setup_log is not None:
        kept_setup_log = RUNS_DIR / f"{iid}.baseline.{ts}.setup.log"
        try:
            shutil.copyfile(keep_setup_log, kept_setup_log)
        except OSError:
            pass  # 同上：退回引用沙箱内原路径
        else:
            record["setup_log"] = str(kept_setup_log)
    out_path = RUNS_DIR / f"{iid}.baseline.{ts}.json"
    out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{stderr_note}，判定无效，记录: {out_path}）{stderr_detail}",
          file=sys.stderr)
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="SWE-bench Verified 执行器（Path 1）")
    ap.add_argument("--instance", required=True)
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--keep-sandbox", action="store_true",
                    help="run 后保留沙箱（默认清理 worktree 检出）")
    ap.add_argument("--fenixd-root", default=str(DEFAULT_FENIXD_ROOT))
    args = ap.parse_args(argv)

    fenixd_root = Path(args.fenixd_root).resolve()
    instance = load_instance(args.instance)
    iid = instance["instance_id"]
    sandbox = SANDBOX_BASE / iid
    started = time.monotonic()
    # judge 超时单一来源：main 只求值一次，同一实参既传 judge 又经
    # _base_record/_write_infra_record 写入记录的 judge_timeout_s 字段
    judge_timeout_s = max(300, args.timeout // 2)

    # 1. base 检出
    try:
        cache = repo_cache(instance["repo"])
        checkout_base(cache, sandbox, instance["base_commit"])
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"infra 失败（检出）: {e}", file=sys.stderr)
        return 2

    # 2. 环境装配
    python_bin, py_note = resolve_python(instance.get("version"))
    setup_log = sandbox / "setup.log"
    try:
        py, setup_ok = setup_env(sandbox, instance, python_bin, setup_log)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"infra 失败（环境装配）: {e}", file=sys.stderr)
        return 2

    # 2.5 环境装配降级（setup_ok=False）：不进入正常判定（impl/judge 一律
    # 跳过）——依赖装配不完整时 F2P 大面积 unmatched 会把环境故障伪造成
    # 机制失败（verdict=fail 计入有效指标）。按退出码约定记 infra（rc=2），
    # record 显式携带 infra 语义（setup_ok=false + verdict 非 pass/fail 标注）
    # 供消费侧 aggregate_metrics 识别剔除（不进 first_pass_rate 分母与
    # rework_loop_tokens）；沙箱保留供检视（同其余 infra 退出路径，rerun
    # 语义下 checkout_base 会删除重建）。
    if not setup_ok:
        return _write_infra_record(
            iid=iid, instance=instance, py_note=py_note, args=args,
            setup_ok=False, verdict="infra_setup_failed", started=started,
            judge_timeout_s=judge_timeout_s,
            extras={"infra": True, "setup_log": str(setup_log)},
            stderr_note="infra 失败（环境装配降级", rc=2)

    # 3. 需求→SPEC（简化）+ 外科医生实现
    write_mini_spec(sandbox, instance)
    try:
        impl = surgeon_impl_sweep(sandbox, instance, fenixd_root, args.timeout)
    except subprocess.TimeoutExpired:
        # 实现超时是至多 timeout 秒模型时间的一档常见 infra 形态且最贵：
        # 与下方 impl rc≠0（3.5）同口径落 infra=True 记录（verdict=
        # infra_impl_timeout）供消费侧 aggregate_metrics 识别剔除（不进
        # first_pass_rate 分母），台账无痕则该轮花费无法对账。impl 字典本
        # 轮不存在，impl_rc/impl_agent 按同形态置空；impl_log（超时部分
        # 输出）由 surgeon_impl_sweep 的超时路径落沙箱，落记录前复制进
        # RUNS_DIR 引用副本（rerun 语义下 checkout_base 会删除重建沙箱，
        # 副本才是持久引用，同判定成功路径口径）
        return _write_infra_record(
            iid=iid, instance=instance, py_note=py_note, args=args,
            setup_ok=setup_ok, verdict="infra_impl_timeout", started=started,
            judge_timeout_s=judge_timeout_s,
            extras={"infra": True, "impl_rc": None, "impl_agent": None,
                    "impl_log": str(sandbox / "impl_agent.out")},
            stderr_note="infra 失败（实现超时", rc=2,
            keep_impl_log=sandbox / "impl_agent.out")
    except OSError as e:
        # FileNotFoundError（可执行缺失）是其子类；无执行位/资源受限等其余
        # OSError 同按基架错误 rc=1 收口，不裸栈击穿退出码契约（agent 启动
        # 本身已在 surgeon_impl_sweep 内按 SystemExit 收口，此处兜住车道
        # 其余 OSError，如 fenixd config 不可读/不可写日志等）
        print(f"基架错误（外科医生 agent 启动失败）: {e}", file=sys.stderr)
        return 1

    # 3.5 实现 agent 非零退出（claude CLI 认证失效/限流/模型名错误等）：不
    # 进入判定——无代码修改会让 F2P 全 unmatched 把 agent 故障伪造成机制
    # 失败（verdict=fail 计入有效指标）。与上方 setup_ok 闸同口径：落 infra
    # 标记记录（附加 impl_rc 字段）并按退出码约定记 infra（rc=2）；impl_log
    # 落记录前复制进 RUNS_DIR 引用副本（rerun 语义下沙箱会删除重建）。
    if impl["rc"] != 0:
        return _write_infra_record(
            iid=iid, instance=instance, py_note=py_note, args=args,
            setup_ok=setup_ok, verdict="infra_impl_failed", started=started,
            judge_timeout_s=judge_timeout_s,
            extras={"infra": True, "impl_rc": impl["rc"], "impl_agent": impl,
                    "impl_log": impl["log"]},
            stderr_note=f"infra 失败（实现 agent 非零退出 rc={impl['rc']}",
            rc=2, keep_impl_log=sandbox / "impl_agent.out")

    # 4. 官方测试补丁 + 判定（judge 内部应用 test_patch）
    try:
        judgment = judge(py, sandbox, instance, timeout=judge_timeout_s)
    except (subprocess.TimeoutExpired, RuntimeError) as e:
        # 判定层失败（test_patch 应用失败 / pytest 超时）同样是一轮 impl
        # agent 已完整跑完（至多 timeout 秒模型时间）的基架/infra 形态：与
        # 上方三个 infra 路径同口径落 infra=True 记录（verdict=
        # infra_judge_failed，附判定失败原因与 impl 摘要）供消费侧
        # aggregate_metrics 识别剔除——台账无痕则该轮花费无法对账。退出码
        # 维持本路径既有口径：test_patch 缺陷=基架错误 rc=1（见 judge 内
        # 注释），pytest 超时=infra 失败 rc=2；记录形态与三个 infra 路径
        # 同构（infra_* verdict），impl 日志连同 setup.log 在落记录前复制进
        # RUNS_DIR 引用副本（rerun 语义下 checkout_base 会删除重建沙箱，
        # 副本才是持久引用，同判定成功路径口径）。
        return _write_infra_record(
            iid=iid, instance=instance, py_note=py_note, args=args,
            setup_ok=setup_ok, verdict="infra_judge_failed", started=started,
            judge_timeout_s=judge_timeout_s,
            extras={"infra": True, "impl_rc": impl["rc"], "impl_agent": impl,
                    "impl_log": impl["log"], "judge_error": str(e)},
            stderr_note="判定失败（test_patch/pytest 层",
            stderr_detail=f": {e}",
            rc=1 if "test_patch" in str(e) else 2,
            keep_impl_log=sandbox / "impl_agent.out",
            keep_setup_log=setup_log)

    wallclock = round(time.monotonic() - started, 1)
    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    # 沙箱凭证留存：第 5 步默认（无 --keep-sandbox）worktree remove 会删除
    # 整个沙箱，impl_agent.out 与 setup.log 随之消失——impl 日志是 record 的
    # impl_agent.log 引用的唯一可检视实现凭证，悬空后 agent 是否真实按
    # mini-SPEC 实现无从审计。判定后先复制到 RUNS_DIR（run 级命名，同
    # instance 多轮互不覆盖；--keep-sandbox 下同样复制——rerun 语义下
    # checkout_base 仍会删除重建沙箱，副本才是持久引用），record 引用副本。
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    kept_impl_log = RUNS_DIR / f"{iid}.baseline.{ts}.impl.log"
    kept_setup_log = RUNS_DIR / f"{iid}.baseline.{ts}.setup.log"
    shutil.copyfile(sandbox / "impl_agent.out", kept_impl_log)
    shutil.copyfile(setup_log, kept_setup_log)
    impl["log"] = str(kept_impl_log)
    record = _base_record(iid, instance, py_note, args, setup_ok=setup_ok,
                          verdict=judgment["verdict"], wallclock=wallclock, ts=ts,
                          judge_timeout_s=judge_timeout_s)
    record.update(
        fail_to_pass_result=judgment["fail_to_pass_result"],
        pass_to_pass_result=judgment["pass_to_pass_result"],
        f2p_all_pass=judgment["f2p_all_pass"],
        p2p_no_regress=judgment["p2p_no_regress"],
        impl_agent=impl,
        setup_log=str(kept_setup_log),
    )
    out_path = RUNS_DIR / f"{iid}.baseline.{ts}.json"
    out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "run_record": str(out_path),
        "verdict": record["verdict"],
        "f2p": judgment["f2p_all_pass"],
        "p2p_no_regress": judgment["p2p_no_regress"],
        "wallclock": wallclock,
    }, ensure_ascii=False))

    # 5. 沙箱清理（默认；--keep-sandbox 保留供检视）
    if not args.keep_sandbox:
        run(["git", "worktree", "remove", "--force", str(sandbox.resolve())],
            cwd=cache, check=False)
        run(["git", "worktree", "prune"], cwd=cache, check=False)

    return 0 if record["verdict"] == "pass" else 3


if __name__ == "__main__":
    sys.exit(main())
