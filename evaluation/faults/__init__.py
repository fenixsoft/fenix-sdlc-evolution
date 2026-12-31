# -*- coding: utf-8 -*-
"""fault gym 包：扰动注入 gym 与恢复判定（SPEC add-fault-injection-gym）。

包目录为 fault gym（本 SPEC）与上下文扰动层（SPEC add-context-disturbance-layer，
``context_defects.py`` / ``context_batch.py``）共用：两族模块无交叠，包级公共
设施（fault id 解析、evaluation 根定位）收敛在本 ``__init__`` 单点维护（design D4）。
"""

from __future__ import annotations

from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = EVAL_ROOT.parent


def ensure_eval_root_on_path() -> None:
    """把 ``evaluation/`` 目录加入 sys.path（首次调用生效）。

    ``eval_common`` 等共享助手按既有约定以顶层名导入（run_replay 同款），
    脚本化运行 ``python3 evaluation/faults/run_fault_batch.py`` 时脚本目录
    是 faults/ 而非 evaluation/，需要本助手补一次路径。
    """
    import sys

    root = str(EVAL_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def parse_fault_id(fault_id: str) -> tuple[str, str]:
    """``"<layer>.<name>"`` → ``("layer", "name")``；非法 id 抛 ValueError。

    层名限定四层（api / tool / env / repo），name 限定该层目录内的扰动名。
    """
    parts = fault_id.split(".", 1)
    if len(parts) != 2 or not all(parts):
        raise ValueError(f"非法 fault id（应为 <layer>.<name>）: {fault_id!r}")
    layer, name = parts
    if layer not in ("api", "tool", "env", "repo"):
        raise ValueError(f"未知扰动层: {layer!r}（fault_id={fault_id!r}）")
    return layer, name


def fault_file_segment(fault_id: str) -> str:
    """fault id 的文件名段（``api.omission`` → ``api_omission``）。

    运行记录命名沿用 ``<spec>.<fault>.<ts>.json``（design D4）；fault id 含
    层分隔点，文件名段把点替换为下划线保持 ``.`` 分隔符无歧义。
    """
    return parse_fault_id(fault_id)[0] + "_" + parse_fault_id(fault_id)[1]
