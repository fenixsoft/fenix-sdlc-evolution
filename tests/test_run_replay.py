"""run_replay.py 黑盒 CLI 契约用例（design D2 矩阵第 7-8 行）。

锁定契约：
- ``--list-arms`` → 退出码 0，输出含 arms.yaml（消融臂唯一事实源）的全部
  臂名（当前矩阵 6 臂，README 臂表在案）；
- 缺 ``--arm``/``--spec`` 关键参数 → 退出码 1（工具自检 usage/配对提示）
  且**不触发真实重放**（重放真实路径严禁在本套件触达，design D3）。
"""

from __future__ import annotations

import yaml

EXPECTED_ARM_COUNT = 8  # 消融矩阵 6 臂 + agents_v2a（prompt 实验臂族）+ bare_agent（裸 agent 对照臂，add-bare-agent-control-arm）


def _arms_from_yaml(project_root):
    arms_path = project_root / "evaluation" / "arms" / "arms.yaml"
    return yaml.safe_load(arms_path.read_text(encoding="utf-8"))["arms"]


def test_list_arms_exit0_lists_all_arms(run_cli, project_root):
    arms = _arms_from_yaml(project_root)
    assert len(arms) == EXPECTED_ARM_COUNT, "arms.yaml 臂数漂移时本契约须同步修订"

    p = run_cli("run_replay.py", "--list-arms")
    assert p.returncode == 0
    for name in arms:
        assert f"- {name}" in p.stdout, f"--list-arms 输出缺臂名: {name}"


def test_no_mode_args_exit1_usage_hint(run_cli):
    """无任何模式参数 → 工具自检 usage 提示，rc=1，不触发真实重放。"""
    p = run_cli("run_replay.py")
    assert p.returncode == 1
    assert "usage" in (p.stdout + p.stderr).lower()


def test_arm_without_spec_exit1_no_replay(run_cli):
    """``--arm`` 缺 ``--spec`` 配对 → rc=1 + stderr 配对提示；cmd_replay
    不可达（入参契约层即拒绝），真实重放路径未被触达。"""
    p = run_cli("run_replay.py", "--arm", "baseline")
    assert p.returncode == 1
    assert "--arm 需要配对 --spec" in p.stderr
