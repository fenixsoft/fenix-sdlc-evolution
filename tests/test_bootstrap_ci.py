"""bootstrap_ci.py 黑盒 CLI 契约用例（design D2 矩阵第 4-5 行）。

锁定契约（知识页 bootstrap-statistics + 工具文件头）：
- ``--demo`` → 退出码 0，输出含点估计（point_estimate）与 95% CI（ci95），
  并带预注册判定行——工具自身冒烟通道；
- ``--demo`` 重复两次 → stdout 逐字节一致（B=10000、种子 42 的幂等契约，
  同一输入重复运行结果一致）。
"""

from __future__ import annotations

import json


def test_demo_exit0_with_point_estimate_and_ci(run_cli):
    p = run_cli("bootstrap_ci.py", "--demo")
    assert p.returncode == 0
    assert p.stderr == ""

    # stdout 前半是结果 JSON（indent=2），后半是「预注册判定」人类可读行
    marker = "预注册判定"
    assert marker in p.stdout, "缺少预注册判定行"
    payload = json.loads(p.stdout.split(marker)[0])
    assert "point_estimate" in payload, "输出缺点估计"
    assert "ci95" in payload, "输出缺 95% CI"
    assert payload["b"] == 10000, "B=10000 契约"
    assert payload["seed"] == 42, "种子 42 契约"
    assert payload["verdict"], "输出缺预注册判定结论"


def test_demo_idempotent_byte_identical(run_cli):
    """--demo 重复两次 stdout 逐字节一致（B=10000 种子 42 幂等契约）。"""
    p1 = run_cli("bootstrap_ci.py", "--demo")
    p2 = run_cli("bootstrap_ci.py", "--demo")
    assert p1.returncode == 0
    assert p2.returncode == 0
    assert p1.stdout == p2.stdout, "固定种子下重复运行输出必须逐字节一致"
