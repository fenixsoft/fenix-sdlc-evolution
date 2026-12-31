#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_evaluation.py — 评测集集成运行器（SPEC add-evaluation-integration-runner）。

一条命令把 L1（归档重放）/ L2（需求卡）/ L3（扰动 gym）× 臂串起来，经
aggregate_metrics（v3 + diagnostics + autonomy）→ report_html / report_index
→ tracking 产出可观测报告与运行库。

设计落点（design.md）：
- D1 配置为唯一事实源（层 / 格清单 / 臂 / 预算 / 超时），解析结果落
  ``reports/<eval_name>/eval_config_resolved.json``；
- D2 任何一层失败不阻断其他层，报告标注 layer_error；
- D3 报告区块依设计稿 §12.3（report_html 零改动复用），缺口显「—」；
- D4 依赖缺席降级：l2_card_exec / tracking 模块不可导入时该步按 D2 标
  layer_error / skipped，不自行造桩；autonomy_level 段由 aggregate_metrics
  自身的缺席语义产出 null 占位。

各层执行器零改动复用（design Goals）：run_evaluation 只做子进程分派与
产物收集，不侵入各执行器内部。

用法::

    python3 evaluation/run_evaluation.py --config evaluation/eval_config.yaml [--dry-run]
    python3 evaluation/run_evaluation.py --config <yaml> --reports-root <dir> --runs-root <dir>

--dry-run 只解析配置并打印「层 × 臂 × 格」计划（同时落
eval_config_resolved.json 供人工核对），不执行任何层、不产生运行记录。

退出码：0 全部层收口（层内格子失败属数据，见 layer/cell 标注）·
1 配置/计划非法（fail-closed 基架错误）· 2 存在 layer_error 层（收口不阻断，
显式退出码提示人看 eval_run_state.json 与层日志）。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
RUNS_DIR = EVAL_ROOT / "runs"
REPORTS_DIR = EVAL_ROOT / "reports"
FAULT_RUNS_DIR = EVAL_ROOT / "faults" / "runs"
RULERS_DIR = REPO_ROOT / "data" / "path2" / "rulers"

L2_ARMS = ("fenix", "bare_agent")
LAYER_TOOLS = ("run_batch", "l2_card_exec", "run_fault_batch")


class ConfigError(ValueError):
    """配置/计划非法（fail-closed，退出码 1）。"""


# ---------------------------------------------------------------------------
# 预算护栏（task 1.2）
# ---------------------------------------------------------------------------

def accumulate_cost(records: list) -> tuple:
    """按运行记录 cost_usd 累计成本。返回 (total, unknown_n)。

    口径（task 1.2）：记录缺 cost_usd 字段时按 0 计入并标 cost_unknown——
    实测 L1 部分历史记录（基架早期版本）与 L3 fault 记录无该字段；数值
    型才累加（bool/字符串/null/缺席都算 unknown，不猜测换算）。
    """
    total = 0.0
    unknown = 0
    for rec in records:
        v = rec.get("cost_usd") if isinstance(rec, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            total += float(v)
        else:
            unknown += 1
    return round(total, 6), unknown


def budget_check(budget: dict) -> bool:
    """True = 仍在预算内可继续派发；False = 超限（后续格 skipped，budget_capped）。

    超限判据为严格大于：cost_total_usd > cap_usd（恰好等于上限不触发，
    下一格的成本会把它推过线后再拦）。cap_usd 为 null = 不设护栏。
    """
    cap = budget.get("cap_usd")
    if cap is None:
        return True
    return not (float(budget["cost_total_usd"]) > float(cap))


# ---------------------------------------------------------------------------
# 配置解析与计划
# ---------------------------------------------------------------------------

def load_config(path: Path) -> dict:
    """读取并结构校验 eval 配置 YAML（D1：配置为唯一事实源）。"""
    try:
        import yaml
    except ImportError as e:  # pragma: no cover — 环境缺 pyyaml 属基架问题
        raise ConfigError(f"pyyaml 不可用（pip install pyyaml）: {e}") from e
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ConfigError(f"配置不可读: {path}: {e}") from e
    try:
        cfg = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ConfigError(f"配置 YAML 解析失败: {path}: {e}") from e
    if not isinstance(cfg, dict):
        raise ConfigError(f"配置须为映射: {path}")
    name = cfg.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ConfigError("配置缺非空 name（评估名，报告目录名）")
    layers = cfg.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ConfigError("配置缺非空 layers 列表")
    seen_ids = set()
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict):
            raise ConfigError(f"layers[{i}] 须为映射")
        tool = layer.get("tool")
        if tool not in LAYER_TOOLS:
            raise ConfigError(f"layers[{i}].tool 非法（{LAYER_TOOLS}）: {tool}")
        lid = layer.get("id") or tool
        if not isinstance(lid, str) or not lid.strip():
            raise ConfigError(f"layers[{i}].id 须为非空字符串")
        if lid in seen_ids:
            raise ConfigError(f"层 id 重复: {lid}")
        seen_ids.add(lid)
        _validate_layer_cells(tool, layer, f"layers[{i}]")
    return cfg


def _validate_layer_cells(tool: str, layer: dict, where: str) -> None:
    """按层工具校验格清单结构（fail-closed，不臆测执行器容错面）。"""
    if tool == "run_batch":
        cells = layer.get("cells")
        if not isinstance(cells, list) or not cells:
            raise ConfigError(f"{where}.cells 须为非空列表（run_batch 计划格）")
        for j, c in enumerate(cells):
            if not isinstance(c, dict) or not c.get("spec") or not c.get("arm"):
                raise ConfigError(f"{where}.cells[{j}] 须为含 spec/arm 的映射（replay 格）")
            if int(c.get("repeats", 1) or 1) < 1:
                raise ConfigError(f"{where}.cells[{j}].repeats 须 ≥1")
    elif tool == "l2_card_exec":
        cards = layer.get("cards")
        if not isinstance(cards, list) or not cards or not all(isinstance(c, str) and c.strip() for c in cards):
            raise ConfigError(f"{where}.cards 须为非空卡 id 列表")
        arms = layer.get("arms", list(L2_ARMS))
        if not isinstance(arms, list) or not arms or any(a not in L2_ARMS for a in arms):
            raise ConfigError(f"{where}.arms 只允许 {L2_ARMS}: {arms}")
    else:  # run_fault_batch
        for key in ("cells", "faults"):
            v = layer.get(key)
            if not isinstance(v, list) or not v or not all(isinstance(x, str) and x.strip() for x in v):
                raise ConfigError(f"{where}.{key} 须为非空字符串列表")


def resolve_config(cfg: dict) -> dict:
    """解析配置填充缺省值（纯函数，不触盘），产出落盘 eval_config_resolved.json 的对象。

    解析只做缺省填充与派生（层 × 臂 × 格清单），不改变调用方语义：
    environment / budget / aggregate 缺席时按缺省，格清单展开为执行器
    实际消费的格序列。
    """
    env = cfg.get("environment") or {}
    if not isinstance(env, dict):
        raise ConfigError("environment 须为映射")
    agg = cfg.get("aggregate") or {}
    if not isinstance(agg, dict):
        raise ConfigError("aggregate 须为映射")
    budget = cfg.get("budget") or {}
    if not isinstance(budget, dict):
        raise ConfigError("budget 须为映射")
    name = cfg["name"].strip()
    resolved_layers = []
    for layer in cfg["layers"]:
        tool = layer["tool"]
        lid = layer.get("id") or tool
        entry = {"id": lid, "tool": tool}
        if tool == "run_batch":
            entry["name"] = layer.get("name") or f"{name}_{lid}"
            entry["cells"] = [dict(c) for c in layer["cells"]]
            entry["timeout"] = int(layer.get("timeout") or 7200)
            arms = sorted({c["arm"] for c in entry["cells"]})
            entry["arms"] = arms
        elif tool == "l2_card_exec":
            entry["cards"] = list(layer["cards"])
            entry["arms"] = list(layer.get("arms") or L2_ARMS)
            entry["timeout"] = int(layer.get("timeout") or 3600)
            # 格序列：卡 × 臂（run_batch --layer l2b 同序）
            entry["cells"] = [{"card": c, "arm": a} for c in entry["cards"] for a in entry["arms"]]
        else:
            entry["name"] = layer.get("name") or f"{name}_{lid}"
            entry["cells"] = [{"cell": c, "fault": f}
                              for c in layer["cells"] for f in layer["faults"]]
            entry["timeout"] = int(layer.get("timeout") or 120)
        resolved_layers.append(entry)

    fenixd_root = env.get("fenixd_root")
    # 分派面依赖校验（fail-closed）：run_batch 必需 fenixd_root；l2 fenix 臂
    # 兼作 --surgeon-root（钉扎检出）同理。缺环境即拒跑，不产出半截计划。
    needs_fenixd = any(l["tool"] == "run_batch" or
                       (l["tool"] == "l2_card_exec" and "fenix" in l["arms"])
                       for l in resolved_layers)
    if needs_fenixd and not (fenixd_root and str(fenixd_root).strip()):
        raise ConfigError("environment.fenixd_root 缺失：run_batch / l2 fenix 臂需要钉扎检出路径")

    return {
        "name": name,
        "description": cfg.get("description"),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "spec": "add-evaluation-integration-runner",
        "environment": {
            "fenixd_root": str(fenixd_root) if fenixd_root else None,
            "env_file": str(env.get("env_file")) if env.get("env_file") else None,
            "parallel": int(env.get("parallel") or 2),
        },
        "budget": {"cap_usd": budget.get("cap_usd")},
        "aggregate": {
            "schema": agg.get("schema") or "both",
            "rulers": str(agg.get("rulers")) if agg.get("rulers") else None,
            "fenixd_root": str(agg.get("fenixd_root") or fenixd_root) if (agg.get("fenixd_root") or fenixd_root) else None,
        },
        "layers": resolved_layers,
    }


def plan_lines(resolved: dict) -> list:
    """「层 × 臂 × 格」计划行（--dry-run 打印面；格 id 与执行器账本口径一致）。"""
    lines = []
    name = resolved["name"]
    lines.append(f"评估 {name}: {len(resolved['layers'])} 层 · "
                 f"预算上限 {resolved['budget']['cap_usd'] if resolved['budget']['cap_usd'] is not None else '—'} USD")
    if resolved["description"]:
        lines.append(f"  说明: {resolved['description']}")
    lines.append(f"  环境: fenixd_root={resolved['environment']['fenixd_root']} "
                 f"env_file={resolved['environment']['env_file'] or '—'} "
                 f"parallel={resolved['environment']['parallel']}")
    for layer in resolved["layers"]:
        cell_ids = []
        if layer["tool"] == "run_batch":
            cell_ids = [f"{c['spec']}.{c['arm']}" + (f" ×{c['repeats']}" if int(c.get('repeats', 1) or 1) > 1 else "")
                        for c in layer["cells"]]
        elif layer["tool"] == "l2_card_exec":
            cell_ids = [f"l2b.{c['card']}.{c['arm']}" for c in layer["cells"]]
        else:
            cell_ids = [f"{c['cell']}×{c['fault']}" for c in layer["cells"]]
        lines.append(f"层 {layer['id']} [{layer['tool']}] batch={layer.get('name', '—')} "
                     f"timeout={layer['timeout']}s · {len(cell_ids)} 格")
        for cid in cell_ids:
            lines.append(f"  - {cid}")
    return lines


# ---------------------------------------------------------------------------
# 子进程分派（各层执行器零改动复用）
# ---------------------------------------------------------------------------

def _run_logged(cmd: list, log_path: Path, timeout_s: int | None = None) -> subprocess.Popen:
    """派发子进程，stdout/stderr 流入日志文件（长输出不入对话）。返回 Popen。

    层级墙钟超时为兜底护栏（内层工具各有格级超时；超时按进程组收口，
    run_batch 对 SIGTERM 有「停止派发、等待在飞格收口」的既有处理）。
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lf = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), stdout=lf,
                            stderr=subprocess.STDOUT, start_new_session=True)
    proc._log_fh = lf  # 等待收口后关闭（避免文件句柄泄漏）
    return proc


def _wait_logged(proc: subprocess.Popen, log_path: Path, timeout_s: int | None) -> tuple:
    """等待子进程收口；墙钟超时按进程组 SIGTERM→SIGKILL 收口。返回 (rc, timed_out)。"""
    try:
        rc = proc.wait(timeout=timeout_s)
        return rc, False
    except subprocess.TimeoutExpired:
        try:
            from eval_common import _terminate_proc_group
        except ImportError:  # 以 evaluation.run_evaluation 模块形态被导入时
            from evaluation.eval_common import _terminate_proc_group
        _terminate_proc_group(proc)
        rc = proc.returncode
        return rc, True
    finally:
        fh = getattr(proc, "_log_fh", None)
        if fh is not None:
            try:
                fh.close()
            except OSError:
                pass


def _last_json_with_run_record(log_path: Path) -> dict | None:
    """从层日志尾部解析工具最后一行 JSON 摘要（run_replay/l2_card_exec 契约）。"""
    try:
        text = log_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{") and '"run_record"' in line:
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return None


def _snapshot(root: Path) -> set:
    """目录内现有 *.json 记录集合（分派前后差集 = 本次产出）。"""
    if not root.is_dir():
        return set()
    return {p for p in root.glob("*.json")}


def _load_records(paths) -> list:
    out = []
    for p in paths:
        try:
            rec = json.loads(Path(p).read_text(encoding="utf-8"))
            if isinstance(rec, dict):
                out.append(rec)
        except (OSError, json.JSONDecodeError) as e:
            print(f"警告: 运行记录不可读（跳过）: {p}: {e}", file=sys.stderr)
    return out


def _dispatch_run_batch(layer: dict, ctx: dict) -> dict:
    """L1 层：run_batch --plan（bare_agent 臂由 run_batch 既有 external 臂分派接管）。"""
    eval_dir: Path = ctx["eval_dir"]
    env = ctx["resolved"]["environment"]
    plan = {"name": layer["name"], "cells": layer["cells"]}
    plan_file = eval_dir / f"plan_{layer['id']}.json"
    plan_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    cmd = [sys.executable, str(EVAL_ROOT / "run_batch.py"), "--plan", str(plan_file),
           "--fenixd-root", env["fenixd_root"], "--parallel", str(env["parallel"]),
           "--timeout", str(layer["timeout"])]
    if env.get("env_file"):
        cmd += ["--env-file", env["env_file"]]
    if ctx["runs_root"] != RUNS_DIR:
        cmd += ["--runs-root", str(ctx["runs_root"])]
    if ctx["reports_root"] != REPORTS_DIR:
        cmd += ["--reports-root", str(ctx["reports_root"])]
    log = eval_dir / "logs" / f"{layer['id']}.log"
    wall = sum(int(c.get("timeout", layer["timeout"]) or layer["timeout"]) * int(c.get("repeats", 1) or 1)
               for c in layer["cells"]) + 1800
    print(f"[层 {layer['id']}] 分派 run_batch（日志 {log}，墙钟上限 {wall}s）", flush=True)
    started = time.monotonic()
    proc = _run_logged(cmd, log, wall)
    rc, timed_out = _wait_logged(proc, log, wall)
    batch_dir = ctx["runs_root"] / f"batch_{layer['name']}"
    rows = []
    ledger = batch_dir / "progress.jsonl"
    if ledger.is_file():
        try:
            rows = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
        except (OSError, json.JSONDecodeError) as e:
            print(f"警告: 批次账本不可读: {ledger}: {e}", file=sys.stderr)
    record_paths = [r["run_record"] for r in rows
                    if r.get("run_record") and Path(r["run_record"]).is_file()]
    status = "ok" if rc == 0 else "layer_error"
    if timed_out:
        status = "layer_error"
    detail = {"rc": rc, "timed_out": timed_out, "batch_dir": str(batch_dir),
              "ledger_rows": len(rows), "records": len(record_paths),
              "plan_file": str(plan_file), "wallclock": round(time.monotonic() - started, 1)}
    if rc == 1:
        detail["stderr_tail"] = _tail(log)
    print(f"[层 {layer['id']}] run_batch 收口 rc={rc} 账本 {len(rows)} 行 "
          f"记录 {len(record_paths)} 条 · {detail['wallclock']}s", flush=True)
    return {"layer": layer["id"], "tool": layer["tool"], "status": status,
            "record_paths": record_paths, "detail": detail}


def _tail(log_path: Path, n: int = 600) -> str:
    try:
        return log_path.read_text(encoding="utf-8", errors="ignore")[-n:]
    except OSError:
        return ""


def _dispatch_l2(layer: dict, ctx: dict) -> dict:
    """L2 层：逐格分派 l2_card_exec（卡 × 臂），格间可插入护栏检查。"""
    eval_dir: Path = ctx["eval_dir"]
    env = ctx["resolved"]["environment"]
    record_paths, cell_rows = [], []
    layer_error = False
    for cell in layer["cells"]:
        if not budget_check(ctx["budget"]):
            cell_rows.append({"cell": f"l2b.{cell['card']}.{cell['arm']}", "status": "skipped",
                              "reason": "budget_capped",
                              "cost_total_usd": ctx["budget"]["cost_total_usd"]})
            continue
        card, arm = cell["card"], cell["arm"]
        cmd = [sys.executable, str(EVAL_ROOT / "l2_card_exec.py"),
               "--card", card, "--arm", arm, "--timeout", str(layer["timeout"]),
               "--runs-root", str(ctx["runs_root"])]
        if env.get("fenixd_root"):
            cmd += ["--surgeon-root", env["fenixd_root"]]
        if env.get("env_file"):
            cmd += ["--env-file", env["env_file"]]
        if ctx["projects_root"]:
            cmd += ["--projects-root", str(ctx["projects_root"])]
        log = eval_dir / "logs" / f"{layer['id']}.{card}.{arm}.log"
        wall = layer["timeout"] + 900
        print(f"[层 {layer['id']}] 格 l2b.{card}.{arm} 分派（日志 {log}）", flush=True)
        before = _snapshot(ctx["runs_root"])
        proc = _run_logged(cmd, log, wall)
        rc, timed_out = _wait_logged(proc, log, wall)
        summary = _last_json_with_run_record(log)
        rec_path = None
        if summary and summary.get("run_record") and Path(summary["run_record"]).is_file():
            rec_path = summary["run_record"]
        else:
            new = sorted(_snapshot(ctx["runs_root"]) - before)
            if new:
                rec_path = str(new[-1])
        if rec_path:
            record_paths.append(rec_path)
            # 逐格即时刷新累计成本（层内护栏粒度：下一格入口检查用最新值）
            ctx.setdefault("collected_records", []).append(rec_path)
            _refresh_budget(ctx, ctx["collected_records"])
        cell_status = "ok" if rc == 0 else ("fail" if rc == 3 else
                                            ("infra" if rc == 2 or timed_out else "layer_error"))
        if rc == 1 and not rec_path:
            layer_error = True
        cell_rows.append({"cell": f"l2b.{card}.{arm}", "rc": rc, "timed_out": timed_out,
                          "status": cell_status, "record": rec_path,
                          "verdict": (summary or {}).get("verdict"),
                          "log": str(log)})
        print(f"[层 {layer['id']}] 格 l2b.{card}.{arm} 收口 rc={rc} "
              f"verdict={(summary or {}).get('verdict')}", flush=True)
    status = "layer_error" if layer_error else "ok"
    capped = [c for c in cell_rows if c.get("reason") == "budget_capped"]
    detail = {"cells": len(cell_rows), "records": len(record_paths)}
    if capped:
        detail["budget_capped"] = True
        detail["skipped_cells"] = [c["cell"] for c in capped]
    return {"layer": layer["id"], "tool": layer["tool"], "status": status,
            "record_paths": record_paths, "cells": cell_rows,
            "detail": detail}


def _dispatch_l3(layer: dict, ctx: dict) -> dict:
    """L3 层：run_fault_batch 扰动矩阵批（builtin worker，夹具格零外部依赖）。

    fault 运行记录落 evaluation/faults/runs/（ADR-006 目录隔离，不进共享
    evaluation/runs/、不进 aggregate_metrics 输入面），本层只收集记录路径
    与批报告位置，矩阵结局属数据。
    """
    eval_dir: Path = ctx["eval_dir"]
    cmd = [sys.executable, str(EVAL_ROOT / "faults" / "run_fault_batch.py"),
           "--batch", layer["name"],
           "--cells", ",".join(_unique_cells(layer)),
           "--faults", ",".join(sorted({c["fault"] for c in layer["cells"]})),
           "--timeout", str(layer["timeout"])]
    if ctx["fault_runs_root"] != FAULT_RUNS_DIR:
        cmd += ["--runs-root", str(ctx["fault_runs_root"])]
    if ctx["reports_root"] != REPORTS_DIR:
        cmd += ["--reports-root", str(ctx["reports_root"])]
    log = eval_dir / "logs" / f"{layer['id']}.log"
    n_cells = len(_unique_cells(layer))
    n_faults = len({c["fault"] for c in layer["cells"]})
    wall = n_cells * n_faults * (layer["timeout"] + 60) + 600
    print(f"[层 {layer['id']}] 分派 run_fault_batch {n_cells} 格 × {n_faults} 扰动"
          f"（日志 {log}）", flush=True)
    before = _snapshot(ctx["fault_runs_root"])
    started = time.monotonic()
    proc = _run_logged(cmd, log, wall)
    rc, timed_out = _wait_logged(proc, log, wall)
    new_records = sorted(_snapshot(ctx["fault_runs_root"]) - before)
    status = "ok" if (rc == 0 and not timed_out) else "layer_error"
    detail = {"rc": rc, "timed_out": timed_out, "records": len(new_records),
              "fault_runs_dir": str(ctx["fault_runs_root"]),
              "report_dir": str(ctx["reports_root"] / layer["name"]),
              "wallclock": round(time.monotonic() - started, 1)}
    if status == "layer_error":
        detail["stderr_tail"] = _tail(log)
    print(f"[层 {layer['id']}] run_fault_batch 收口 rc={rc} 新记录 {len(new_records)} 条", flush=True)
    return {"layer": layer["id"], "tool": layer["tool"], "status": status,
            "record_paths": [str(p) for p in new_records], "detail": detail}


def _unique_cells(layer: dict) -> list:
    """格名去重保序（cells 清单是「格 × 扰动」展开前的格维度）。"""
    seen, out = set(), []
    for c in layer["cells"]:
        if c["cell"] not in seen:
            seen.add(c["cell"])
            out.append(c["cell"])
    return out


_DISPATCHERS = {
    "run_batch": _dispatch_run_batch,
    "l2_card_exec": _dispatch_l2,
    "run_fault_batch": _dispatch_l3,
}


def _refresh_budget(ctx: dict, record_paths: list) -> None:
    """从已收集运行记录重算累计成本（幂等：全量重算而非增量）。"""
    budget = ctx["budget"]
    total, unknown = accumulate_cost(_load_records(record_paths))
    budget["cost_total_usd"] = total
    budget["cost_unknown"] = unknown


def _budget_skip_layer(layer: dict, ctx: dict) -> dict:
    """层入口预算超限：整层跳过，逐格标注 budget_capped（不改执行器）。"""
    cells = []
    for c in layer["cells"]:
        cid = (f"{c['spec']}.{c['arm']}" if layer["tool"] == "run_batch"
               else f"l2b.{c['card']}.{c['arm']}" if layer["tool"] == "l2_card_exec"
               else f"{c['cell']}×{c['fault']}")
        cells.append({"cell": cid, "status": "skipped", "reason": "budget_capped"})
    return {"layer": layer["id"], "tool": layer["tool"], "status": "skipped",
            "reason": "budget_capped", "record_paths": [], "cells": cells,
            "detail": {"cost_total_usd": ctx["budget"]["cost_total_usd"],
                       "cap_usd": ctx["budget"]["cap_usd"]}}


# ---------------------------------------------------------------------------
# 聚合 / 报告 / tracking（fail-open 报告链）
# ---------------------------------------------------------------------------

def _report_chain(resolved: dict, record_paths: list, ctx: dict) -> dict:
    """归档本评估运行记录 → aggregate_metrics → report_html → report_index。

    任一步失败只记 stderr 与返回值，不阻断其余步（D2 fail-open）；metrics
    未产出时 report_html 跳过（与 run_batch.finalize_reports 同口径）。
    """
    eval_dir: Path = ctx["eval_dir"]
    py = sys.executable
    steps: dict = {}
    runs_dest = eval_dir / "runs"
    runs_dest.mkdir(parents=True, exist_ok=True)
    archived = 0
    for p in record_paths:
        src = Path(p)
        if not src.is_file():
            continue
        shutil.copy2(src, runs_dest / src.name)
        archived += 1
    steps["archive_runs"] = archived
    agg_cmd = [py, str(EVAL_ROOT / "aggregate_metrics.py"), "--runs", str(runs_dest),
               "--out", str(eval_dir / "metrics.json"), "--schema", resolved["aggregate"]["schema"]]
    if resolved["aggregate"].get("rulers"):
        agg_cmd += ["--rulers", resolved["aggregate"]["rulers"]]
    elif RULERS_DIR.is_dir():
        agg_cmd += ["--rulers", str(RULERS_DIR)]
    if resolved["aggregate"].get("fenixd_root"):
        agg_cmd += ["--fenixd-root", resolved["aggregate"]["fenixd_root"]]
    steps["aggregate_metrics"] = _run_step("aggregate_metrics", agg_cmd)
    if (eval_dir / "metrics.json").is_file():
        steps["report_html"] = _run_step(
            "report_html",
            [py, str(EVAL_ROOT / "report_html.py"), "--metrics", str(eval_dir / "metrics.json"),
             "--runs", str(runs_dest), "--out", str(eval_dir / "report.html"),
             "--batch", resolved["name"]])
    else:
        print("警告: metrics.json 未产出，跳过 report_html 渲染", file=sys.stderr)
        steps["report_html"] = False
    steps["report_index"] = _run_step(
        "report_index",
        [py, str(EVAL_ROOT / "report_index.py"), "--reports-dir", str(ctx["reports_root"]),
         "--out", str(ctx["reports_root"] / "index.html")])
    return steps


def _run_step(name: str, cmd: list, timeout_s: int = 900) -> bool:
    try:
        p = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=timeout_s)
        if p.returncode != 0:
            print(f"警告: 报告步骤 {name} 退出码 {p.returncode}\n  {p.stderr.strip()[-500:]}",
                  file=sys.stderr)
            return False
        return True
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"警告: 报告步骤 {name} 失败（{e}）", file=sys.stderr)
        return False


def _track_records(record_paths: list, ctx: dict) -> dict:
    """L1/L2 运行记录写入 MLflow 运行库（fail-open，D4 缺席即 skipped 不造桩）。

    L3 fault 记录不写 tracking（ADR-006 目录隔离同一纪律：扰动结局不进
    共享运行面）。run_batch 已写入过的记录由 log_run 的 run_id 幂等去重。
    """
    out = {"attempted": 0, "written": 0, "duplicate": 0, "skipped": 0, "available": False}
    try:
        try:
            from tracking import log_run
        except ImportError:  # 以 evaluation.run_evaluation 模块形态被导入时
            from evaluation.tracking import log_run
        out["available"] = True
    except Exception as e:  # noqa: BLE001 — D4：依赖缺席降级，不造桩
        print(f"警告: tracking 模块不可用（{e}）；tracking 写入 skipped（不阻断）", file=sys.stderr)
        out["reason"] = f"tracking 模块不可用: {type(e).__name__}: {e}"
        return out
    for p in record_paths:
        try:
            record = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"警告: tracking 跳过（记录不可读 {p}）: {e}", file=sys.stderr)
            out["skipped"] += 1
            continue
        out["attempted"] += 1
        try:
            result = log_run(record, tracking_uri=ctx.get("tracking_uri"))
        except Exception as e:  # noqa: BLE001 — fail-open
            print(f"警告: tracking.log_run 异常（{e}）；不阻断", file=sys.stderr)
            out["skipped"] += 1
            continue
        if result is False:
            out["skipped"] += 1
        elif isinstance(result, dict) and result.get("duplicate"):
            out["duplicate"] += 1
        else:
            out["written"] += 1
    return out


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def write_state(ctx: dict) -> None:
    """run 状态渐进落盘（每层收口后重写，报告 budget_capped / layer_error 标注）。"""
    path = ctx["eval_dir"] / "eval_run_state.json"
    state = {
        "eval": ctx["resolved"]["name"],
        "dry_run": bool(ctx.get("dry_run")),
        "started_at": ctx["started_at"],
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "finished_at": ctx.get("finished_at"),
        "budget_capped": bool((ctx.get("budget") or {}).get("budget_capped")),
        "budget": ctx.get("budget"),
        "layers": ctx.get("layer_results", []),
        "reports": ctx.get("report_steps"),
        "tracking": ctx.get("tracking"),
    }
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="评测集集成运行器（L1/L2/L3 × 臂 → 聚合 → 报告 → tracking）")
    ap.add_argument("--config", required=True, help="评估配置 YAML（层 / 臂 / 格 / 预算 / 超时唯一事实源）")
    ap.add_argument("--dry-run", action="store_true", help="只解析配置并打印「层 × 臂 × 格」计划，不执行")
    ap.add_argument("--runs-root", help="运行记录根覆盖（缺省 evaluation/runs；测试隔离用）")
    ap.add_argument("--reports-root", help="报告包根覆盖（缺省 evaluation/reports；测试隔离用）")
    ap.add_argument("--projects-root", help="L2 临时项目根覆盖（缺省 evaluation/sandboxes/l2b；测试隔离用）")
    ap.add_argument("--tracking-uri", default=None, help="MLflow tracking URI 覆盖（缺省 evaluation/tracking.db）")
    args = ap.parse_args(argv)

    try:
        cfg = load_config(Path(args.config))
        resolved = resolve_config(cfg)
    except ConfigError as e:
        print(f"配置不可用: {e}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as e:
        print(f"配置不可用: {e}", file=sys.stderr)
        return 1

    name = resolved["name"]
    reports_root = Path(args.reports_root) if args.reports_root else REPORTS_DIR
    runs_root = Path(args.runs_root) if args.runs_root else RUNS_DIR
    eval_dir = reports_root / name
    eval_dir.mkdir(parents=True, exist_ok=True)
    resolved["reports_dir"] = str(eval_dir)
    (eval_dir / "eval_config_resolved.json").write_text(
        json.dumps(resolved, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n".join(plan_lines(resolved)))
    if args.dry_run:
        print("dry-run：未执行（eval_config_resolved.json 已落盘供核对）。")
        return 0

    ctx = {
        "resolved": resolved, "eval_dir": eval_dir, "runs_root": runs_root,
        "reports_root": reports_root, "projects_root": args.projects_root,
        "fault_runs_root": FAULT_RUNS_DIR, "tracking_uri": args.tracking_uri,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "layer_results": [], "dry_run": False,
        "budget": {"cap_usd": resolved["budget"]["cap_usd"], "cost_total_usd": 0.0,
                   "cost_unknown": 0, "budget_capped": False},
    }
    write_state(ctx)

    # 依序分派各层（D2：任何一层失败不阻断其他层；task 1.2：超 cap 跳过后续格）
    ctx["collected_records"] = []
    record_paths = ctx["collected_records"]
    for layer in resolved["layers"]:
        if not budget_check(ctx["budget"]):
            result = _budget_skip_layer(layer, ctx)
            ctx["budget"]["budget_capped"] = True
            print(f"[层 {layer['id']}] 预算超限（累计 ${result['detail']['cost_total_usd']} > "
                  f"cap ${result['detail']['cap_usd']}）：整层 {len(result['cells'])} 格 skipped", flush=True)
        else:
            try:
                result = _DISPATCHERS[layer["tool"]](layer, ctx)
            except Exception as e:  # noqa: BLE001 — D2：层分派异常不阻断其他层
                print(f"警告: 层 {layer['id']} 分派异常（{type(e).__name__}: {e}）；标 layer_error 继续",
                      file=sys.stderr)
                result = {"layer": layer["id"], "tool": layer["tool"], "status": "layer_error",
                          "record_paths": [], "detail": {"error": f"{type(e).__name__}: {e}"}}
        ctx["layer_results"].append(result)
        record_paths.extend(p for p in (result.get("record_paths") or []) if p not in record_paths)
        _refresh_budget(ctx, record_paths)
        if any(c.get("reason") == "budget_capped" for r in ctx["layer_results"]
               for c in (r.get("cells") or [])):
            ctx["budget"]["budget_capped"] = True
        write_state(ctx)

    # 聚合 → 报告 → tracking（fail-open 报告链）。L3 fault 记录不进归档聚合面
    # 与 tracking（ADR-006 目录隔离同一纪律：不写共享 evaluation/runs/，也不进
    # 共享运行面；预算累计仍计入，仅作 cost_unknown 标注）。
    fault_tools = {"run_fault_batch"}
    run_records = [p for r in ctx["layer_results"] if r.get("tool") not in fault_tools
                   for p in (r.get("record_paths") or [])]
    ctx["report_steps"] = _report_chain(resolved, run_records, ctx)
    write_state(ctx)
    ctx["tracking"] = _track_records(run_records, ctx)

    ctx["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    write_state(ctx)
    errors = [r for r in ctx["layer_results"] if r["status"] == "layer_error"]
    summary = {"eval": name, "layers": len(ctx["layer_results"]), "layer_errors": len(errors),
               "budget_capped": ctx["budget"]["budget_capped"],
               "cost_total_usd": ctx["budget"]["cost_total_usd"],
               "cost_unknown": ctx["budget"]["cost_unknown"],
               "records": len(record_paths), "reports": ctx["report_steps"],
               "tracking": ctx["tracking"], "finished_at": ctx["finished_at"]}
    print(json.dumps(summary, ensure_ascii=False))
    if errors:
        print("layer_error 层（收口不阻断，人看 eval_run_state.json 与层日志）: "
              + ", ".join(r["layer"] for r in errors), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
