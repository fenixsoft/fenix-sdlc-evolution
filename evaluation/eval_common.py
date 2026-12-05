#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evaluation 公共助手（build_sandboxes / run_replay 共享，Path 2 基架）。

判定与构建两侧共享的 git 助手与沙箱完整性判据收敛到本模块单点维护，
两个入口脚本统一导入（评审 1fa56fe82e93：消除 run_git / check_complete
双处逐字重复带来的复制粘贴漂移风险）。

模块级零第三方依赖（config_parsable 判据内的 yaml 按需导入），可独立导入。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

# 四件套：proposal.md / design.md / specs/(目录) / tasks.md
# （归档中另有 .spec.yaml 与 verification-report.md：前者是框架元数据，
#   后者是冻结尺——都不注入患者沙箱，尺子外在于患者。）
FOUR_PIECE_FILES = ("proposal.md", "design.md", "tasks.md")
FOUR_PIECE_DIR = "specs"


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
