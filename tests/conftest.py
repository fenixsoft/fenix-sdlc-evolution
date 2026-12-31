"""tests/ 共享夹具：项目根定位 + tmp 隔离 + 黑盒 CLI subprocess 驱动。

套件形态：黑盒 CLI 契约测试（SPEC add-evaluation-regression-suite design D1）
——subprocess 驱动 ``python3 evaluation/<tool>.py ...``，断言退出码 / stderr
关键词 / stdout 产物，不作白盒 import 级单测。

环境继承策略（tasks 1.1 注明项）：
- subprocess 以**项目根为 cwd**：五个工具均以 ``__file__`` 锚定自身路径
  （EVAL_ROOT/REPO_ROOT），对 cwd 本身不敏感，但统一以项目根运行可复现
  真实使用姿态（README 用法示例均在根目录发起）；
- 环境变量**原样继承 os.environ**，不注入也不清洗 PYTHONPATH——被测工具
  为纯 stdlib + PyYAML、零第三方重依赖，且数据/臂表路径全部 ``__file__``
  相对解析，无需 PYTHONPATH 注入；显式传 ``env=dict(os.environ)`` 是为了
  冻结「继承语义」本身，防止未来默认行为漂移；
- 每个用例的 tmp 隔离走 pytest 内建 ``tmp_path``（``iso_dir`` 夹具）；
  夹具样本（runs 记录 JSON 等）由用例自造，绝不依赖 ``evaluation/runs/``
  实验残留（design D2：该目录内容随消融矩阵推进漂移）；
- 单次工具调用受 60s 硬超时约束（单用例墙钟 ≤10s 契约的兜底保险丝，
  design D3：任何用例超限即失败而非挂死整套件）。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# fixture 目录存放「组装迷你仓用的测试文件种子」（SPEC
# add-l2-featurebench-derivation T2.2），不是可执行用例：种子 import 的
# l2_mini 等宿主模块只在组装出的 tmp 迷你仓里存在，直接收集必然 collection
# error——整目录排除出收集面（种子仍以文件内容被用例读取）。
collect_ignore_glob = ["fixtures/**"]

# 单工具调用硬上界：契约用例的兜底保险丝（design D3 单用例 ≤10s 量级）
SUBPROCESS_TIMEOUT_S = 60


@pytest.fixture(scope="session")
def project_root() -> Path:
    """仓库根目录（tests/ 的父目录），subprocess 的 cwd。"""
    return PROJECT_ROOT


@pytest.fixture
def iso_dir(tmp_path: Path) -> Path:
    """用例级 tmp 隔离目录（pytest 内建 tmp_path 的语义别名）。

    需要多个隔离区（如 runs 目录与输出文件分开）时，在该目录下自建子目录，
    保证所有落盘都在 pytest 管理的 tmp 区、用例结束自动清理。
    """
    return tmp_path


@pytest.fixture
def run_cli(project_root: Path):
    """黑盒驱动 evaluation/<tool>.py 的 subprocess 封装。

    返回 ``_run(tool, *args) -> subprocess.CompletedProcess``；capture 双流、
    text 模式、cwd=项目根、环境原样继承（策略见模块 docstring）。
    """

    def _run(tool: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(project_root / "evaluation" / tool), *args],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=SUBPROCESS_TIMEOUT_S,
            env=dict(os.environ),
        )

    return _run
