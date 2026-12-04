"""run_swebench.py 黑盒 CLI 契约用例（design D2 矩阵第 9 行）。

锁定契约：缺 ``--instance`` 等关键参数 → 退出码 2（argparse required 缺参
标准 error 行为，评审实测 rc=2；README 退出码约定 2=infra 失败档——断言
锁定工具实际行为而非文档宣称的 1）且**不触发真实任务执行**（argparse/入参
契约层即失败，SWE-bench 真实路径严禁在本套件触达，design D3）。
"""

from __future__ import annotations


def test_missing_instance_exit2_argparse_required(run_cli):
    p = run_cli("run_swebench.py")
    assert p.returncode == 2, "缺 required 参数走 argparse 标准 error（rc=2）"
    assert "--instance" in p.stderr, "argparse 报错须点名缺失参数"
    assert p.stdout == "", "入参契约层失败不得产出任何任务执行产物"
