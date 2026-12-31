#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evaluation 公共助手（build_sandboxes / run_replay / run_swebench 共享）。

判定与构建两侧共享的 git 助手、沙箱完整性判据与子进程组收口收敛到本模块
单点维护，入口脚本统一导入（评审 1fa56fe82e93：消除 run_git / check_complete
双处逐字重复带来的复制粘贴漂移风险，进程组收口同理）。

模块级零第三方依赖（config_parsable 判据内的 yaml 按需导入），可独立导入。
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
from pathlib import Path

# 四件套：proposal.md / design.md / specs/(目录) / tasks.md
# （归档中另有 .spec.yaml 与 verification-report.md：前者是框架元数据，
#   后者是冻结尺——都不注入患者沙箱，尺子外在于患者。）
FOUR_PIECE_FILES = ("proposal.md", "design.md", "tasks.md")
FOUR_PIECE_DIR = "specs"

# 本地代理缺省值与配置真相源（CLAUDE.md 网络访问规则）。run_swebench 保留
# 其私有副本不动；新增工具（L2 派生/验证）一律走本单点，避免第三处逐字副本。
_PROXY_DEFAULT = "socks5://127.0.0.1:20122"
_PROXY_CONFIG = Path.home() / ".claude" / "hooks" / "ddgs-proxy.json"


def resolve_proxy() -> str:
    """本地网络代理解析：环境变量 FENIX_EVAL_PROXY → 配置文件 → 缺省值。

    配置文件缺失/不可读/非映射形态时按空配置处理回落缺省值（不抛异常，
    调用方在 clone 时才真正消费该值）。
    """
    env = os.environ.get("FENIX_EVAL_PROXY", "").strip()
    if env:
        return env
    try:
        cfg = json.loads(_PROXY_CONFIG.read_text(encoding="utf-8"))
        proxy = (cfg.get("proxy") or "").strip() if isinstance(cfg, dict) else ""
        if proxy:
            return proxy
    except (OSError, ValueError):
        pass
    return _PROXY_DEFAULT


def run_git(args, cwd=None, check=True):
    """运行 git 命令，返回 stdout 文本；check=True 时失败抛 RuntimeError。

    合并两侧入口原实现语义：cwd 接受 str/Path/None（None = 继承当前目录）；
    错误消息取两侧更完备的 400 字符截断。
    """
    proc = subprocess.run(
        ["git"] + args,
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} 失败 (rc={proc.returncode}): "
            f"{proc.stderr.strip()[:400]}"
        )
    return proc.stdout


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
    import yaml  # 按需导入：保持本模块顶层零第三方依赖

    cfg = sandbox / ".fenix" / "config.yaml"
    if not cfg.is_file():
        return False
    try:
        data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    except Exception:
        return False
    return isinstance(data, dict)


def check_complete(sandbox: Path, name: str, patient_commit: str):
    """完整性 = HEAD 指向患者提交 + 四件套存在 + config 可解析 + 冻结尺已注入。返回 (ok, reason)。

    冻结尺注入（协议 v2.1）：``.fenix/verify-progress/<name>/test_scenarios.json``
    须在场——引擎走「场景冻结复用」路径执行冻结 ID，尺子名级比对才成立；
    未注入的沙箱（12-04 版构建）会退回重新出题，ID 与尺子无关，verdict 无意义。
    """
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
    if not (sandbox / ".fenix" / "verify-progress" / name / "test_scenarios.json").is_file():
        return False, "冻结尺未注入（协议 v2.1：需 build_sandboxes.py --force 重建沙箱）"
    return True, "ok"


def _terminate_proc_group(proc: subprocess.Popen) -> None:
    """子进程组收口（本模块单点维护，入口脚本统一导入，不再各持逐字副本）：
    先向其进程组 SIGTERM（start_new_session 独立成组，claude/daemon 派生的
    bash 等工具子进程一并收到传播，不留孤儿继续占用资源/污染患者沙箱），
    宽限 30s 后 SIGKILL 兜底；进程组不可达时回落到主进程 terminate/kill。"""
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        proc.terminate()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
