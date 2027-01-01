#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""机器人维护者：轮询 fenix evo 条目 → PACE 序贯接受门裁决 → dry-run 结果卡 / --live POST。

SPEC: add-pace-acceptance-and-robot-maintainer（T3.1 / design D1-D4）。
研究稿 §6 / §13.2-14：评测器作为「机器人维护者」经既有外部接口驱动 fenix
自进化候选的接受裁决，不改 fenix gates；fenix 侧「允许框架自改进」保持关闭。

流程（每个轮询周期）：
  1. GET /api/evolution/items?project= → 过滤 status=pending 且 has_draft 的条目；
  2. GET /api/evolution/draft?item_id=&doc=proposal → 解析 `## Prediction`
     围栏 yaml（零核心 H-2 约定：metric/direction/magnitude/horizon/basis）；
     缺失 / 非法 → 结果卡标 unpredicted，跳过（dry-run 与 --live 均不发 POST）；
  3. 物化（design D4）：从草稿文档（design → proposal）提取 ```diff git diff
     围栏 → workspace/patches/<item_id>.patch，登记 robot_arms.yaml 候选臂视图
     （run_replay.load_arms 合并消费，与 meta-eval 臂视图同约定）；无 diff 围栏
     → 标 unmaterialized，跳过（不自动接受）；
  4. dev 子集评测（design D4：走既有批次机制，不为维护者新建运行器）：固定
     dev 子集 10 格（data/path1|path2 各 5 格，种子 42，缓存 dev_plan.json）
     × 两臂（robot_<item_id> 补丁臂 + baseline）配对 plan → 委托
     run_batch.py --plan 执行 → 从本批账本提取配对差向量与护栏；
     `--eval-cmd` 为注入缝（模板占位符 {item_id} {patch} {plan} {out}，输出
     同形态 JSON），供离线契约测试与替代评测通道；
  5. 差向量按预测方向符号化（improvement = 正向更好）并入累积序列
     （同格跨批次重复配对，e-process 累积，允许提前停）→
     acceptance.evaluate（护栏一票否决 → 序贯门 → 其余维度非劣）；
  6. 结果卡落 evaluation/results/<item_id>.json（D3，含 prediction / verified /
     unpredicted / unmaterialized 与证据轨迹）；
  7. 决策 commit →（--live）POST accept；护栏否决 →（--live）POST reject；
     其余 no-commit → hold 不发 POST（下轮继续累积）；dry-run（缺省）一律
     不发 POST。

预算：每批次 dev 子集 10 格；累积预算 --budget（默认 30 配对）耗尽仍无决定性
证据 → hold（如实申报，不追问 p 值）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import shlex
import statistics
import subprocess
import sys
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
RUNS_ROOT = EVAL_ROOT / "runs"
DEFAULT_RESULTS_DIR = EVAL_ROOT / "results"
DEFAULT_WORKSPACE = EVAL_ROOT / "robot_maintainer"
DATA_PATH1 = REPO_ROOT / "data" / "path1" / "selected30.json"
DATA_PATH2 = REPO_ROOT / "data" / "path2" / "selected30.json"

sys.path.insert(0, str(EVAL_ROOT))
from acceptance import evaluate as acceptance_evaluate  # noqa: E402
from acceptance import (  # noqa: E402
    DEFAULT_ALPHA, DEFAULT_BUDGET, DEFAULT_NI_MARGIN,
)

try:
    from fenix_client import FenixClient, FenixAPIError  # noqa: E402
except ImportError:  # 直接脚本执行（python3 evaluation/robot_maintainer.py）
    from evaluation.fenix_client import FenixClient, FenixAPIError  # noqa: E402

CARD_SCHEMA = "robot-maintainer-card/1"
PREDICTION_HEADING = "## Prediction"
# 非劣维度集（协议 §5.2 连续辅指标 + 场景级保持率）；符号 = 指标正向更好的方向
DEFAULT_NI_DIMS = ("retention", "rounds", "tokens_out", "wallclock")
METRIC_SIGN = {"retention": 1.0, "first_pass_rate": 1.0, "verdict": 1.0,
               "rounds": -1.0, "tokens_out": -1.0, "tokens": -1.0,
               "wallclock": -1.0, "cost_per_pass": -1.0}
# 预测 metric → 配对向量提取键（bootstrap_ci.paired_vectors 的 metric 词表）
SUPPORTED_ADJ_METRICS = {"first_pass_rate": "verdict", "retention": "retention",
                         "rounds": "rounds", "tokens_out": "tokens_out",
                         "tokens": "tokens", "wallclock": "wallclock"}


class EvalError(Exception):
    """dev 子集评测失败（批次非 0 退出 / 输出缺失 / 形态非法）。"""


# ── prediction 解析（零核心 H-2：草稿 proposal `## Prediction` 围栏 yaml）────

def parse_prediction(proposal_md: str | None) -> dict | None:
    """解析 proposal 的 `## Prediction` 段内首个 ```yaml 围栏。

    返回 {"metric","direction","magnitude","horizon","basis"} 或 None（无段 /
    无围栏 / 解析失败 / 字段校验不过——一律按 unpredicted 处理，附 reason）。
    """
    if not proposal_md or PREDICTION_HEADING not in proposal_md:
        return None
    section = proposal_md.split(PREDICTION_HEADING, 1)[1]
    section = section.split("\n## ", 1)[0]  # 段止于下一个二级标题
    m = re.search(r"```yaml\s*\n(.*?)```", section, re.DOTALL)
    if not m:
        return None
    try:
        import yaml

        data = yaml.safe_load(m.group(1))
    except Exception:  # noqa: BLE001 —— 围栏 yaml 解析失败按无预测处理
        return None
    if not isinstance(data, dict):
        return None
    metric = data.get("metric")
    direction = data.get("direction")
    if not (isinstance(metric, str) and metric.strip()
            and direction in ("up", "down")):
        return None
    pred = {"metric": metric.strip(), "direction": direction,
            "magnitude": str(data.get("magnitude") or ""),
            "horizon": str(data.get("horizon") or ""),
            "basis": str(data.get("basis") or "")}
    if not pred["magnitude"] or not pred["horizon"]:
        return None
    return pred


# ── 物化（design D4：草稿 ```diff 围栏 → 补丁臂）────────────────────────────

_DIFF_FENCE = re.compile(r"```diff\s*\n(.*?)```", re.DOTALL)


def extract_diff_fences(docs_md) -> str | None:
    """依序拼接文档中所有 ```diff 围栏；须为 git diff 形态，否则视为不可物化。"""
    parts = []
    for doc in docs_md:
        if not doc:
            continue
        for m in _DIFF_FENCE.finditer(doc):
            body = m.group(1).strip("\n")
            if body.startswith("diff --git "):
                parts.append(body if body.endswith("\n") else body + "\n")
    return "\n".join(parts) if parts else None


def _sanitize_id(item_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", item_id)


def materialize(item_id: str, docs_md, workspace: Path) -> dict:
    """草稿物化为候选补丁臂：写 patch 文件 + 登记 robot 臂视图。

    返回 {"status": "materialized"|"unmaterialized", "patch": path|null,
          "sha256": str|null, "arm": str|null, "reason": str|null}。
    """
    diff = extract_diff_fences(docs_md)
    if not diff:
        return {"status": "unmaterialized", "patch": None, "sha256": None,
                "arm": None, "reason": "no_git_diff_fence"}
    safe = _sanitize_id(item_id)
    patches_dir = workspace / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)
    patch_path = patches_dir / f"{safe}.patch"
    patch_path.write_text(diff, encoding="utf-8")
    arm = f"robot_{safe}"
    sha = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    register_robot_arm(arm, patch_path.resolve(), item_id, workspace)
    return {"status": "materialized", "patch": str(patch_path), "sha256": sha,
            "arm": arm, "reason": None}


def register_robot_arm(arm: str, patch_abs: Path, item_id: str,
                       workspace: Path) -> Path:
    """登记 robot_arms.yaml 臂视图（run_replay.load_arms 合并消费；幂等覆盖）。"""
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover —— 项目基线含 PyYAML
        raise EvalError(f"PyYAML 不可用，无法登记候选臂视图: {exc}") from exc
    view_path = workspace / "robot_arms.yaml"
    data = {"version": 1, "batch": "robot_maintainer", "arms": {}}
    if view_path.is_file():
        try:
            loaded = yaml.safe_load(view_path.read_text(encoding="utf-8")) or {}
            if isinstance(loaded, dict) and isinstance(loaded.get("arms"), dict):
                data["arms"] = loaded["arms"]
        except Exception:  # noqa: BLE001 —— 视图损坏按重建处理（候选臂幂等覆盖）
            pass
    data["arms"][arm] = {
        "description": f"机器人维护者候选臂（evo 条目 {item_id} 草稿物化）",
        "mechanism_off": [],
        "config_overrides": None,
        "patch": str(patch_abs),
        "patch_semantics": "evo 候选草稿 ```diff 围栏物化；sha256 见结果卡 materialization 段",
        "applicable_task_sets": ["dev 子集 10 格"],
    }
    header = ("# robot_arms.yaml — 机器人维护者候选臂视图（runtime 生成，不入库）\n"
              "# 由 robot_maintainer.materialize 幂等覆盖维护；patch 为绝对路径，\n"
              "# run_replay.load_arms 合并消费（臂名冲突以 arms.yaml 为准）。\n")
    view_path.write_text(header + yaml.safe_dump(data, allow_unicode=True,
                                                 sort_keys=False), encoding="utf-8")
    return view_path


# ── dev 子集（design D4：固定 10 格，自 data/path1|path2 选格，种子 42）──────

def dev_subset_plan_cells(n_per_side: int = 5, seed: int = 42,
                          workspace: Path = DEFAULT_WORKSPACE) -> list:
    """固定 dev 子集格模板（不带臂）：path1 5 格 SWE-bench + path2 5 格重放。

    确定性（种子 42 + 排序后抽样）且缓存 workspace/dev_plan.json：同一仓
    永远同一批实例（序贯门要求候选与现任在同一批实例上配对比较）。
    """
    cache = workspace / "dev_plan.json"
    if cache.is_file():
        try:
            cached = json.loads(cache.read_text(encoding="utf-8"))
            if cached.get("n_per_side") == n_per_side and cached.get("cells"):
                return cached["cells"]
        except (json.JSONDecodeError, OSError):
            pass
    p1 = json.loads(DATA_PATH1.read_text(encoding="utf-8"))
    p2 = json.loads(DATA_PATH2.read_text(encoding="utf-8"))
    ids1 = sorted(x["instance_id"] for x in p1 if isinstance(x, dict) and x.get("instance_id"))
    names2 = sorted(x["name"] for x in p2 if isinstance(x, dict) and x.get("name"))
    rng = random.Random(seed)
    pick1 = rng.sample(ids1, min(n_per_side, len(ids1)))
    pick2 = rng.sample(names2, min(n_per_side, len(names2)))
    cells = [{"tool": "swebench", "instance": iid, "repeats": 1, "timeout": 7200,
              "group": "dev"} for iid in pick1]
    cells += [{"tool": "replay", "spec": name, "repeats": 1, "timeout": 7200,
               "group": "dev"} for name in pick2]
    workspace.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"seed": seed, "n_per_side": n_per_side,
                                 "sources": [str(DATA_PATH1), str(DATA_PATH2)],
                                 "cells": cells}, ensure_ascii=False, indent=2),
                     encoding="utf-8")
    return cells


def build_batch_plan(item_id: str, arm: str, cells: list, batch_name: str,
                     workspace: Path) -> Path:
    """候选臂 × baseline 两臂配对 plan（cells × 2，写入 workspace/plans/）。"""
    plan_cells = []
    for c in cells:
        for a in (arm, "baseline"):
            row = dict(c)
            row["arm"] = a
            plan_cells.append(row)
    plan = {"name": batch_name, "protocol": "robot-maintainer dev 子集两臂配对",
            "cells": plan_cells}
    plans_dir = workspace / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    path = plans_dir / f"{_sanitize_id(batch_name)}.plan.json"
    path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ── 评测通道：内置 dev 批次 / --eval-cmd 注入缝 ──────────────────────────────

def run_eval_cmd(cmd_template: str, *, item_id: str, patch_path: str | None,
                 plan_path: str | None, out_path: Path) -> dict:
    """注入缝评测通道：模板占位符 {item_id} {patch} {plan} {out}，输出 JSON。"""
    cmd = (cmd_template.replace("{item_id}", item_id)
           .replace("{patch}", patch_path or "")
           .replace("{plan}", plan_path or "")
           .replace("{out}", str(out_path)))
    proc = subprocess.run(shlex.split(cmd), capture_output=True, text=True)
    if proc.returncode != 0:
        raise EvalError(f"eval-cmd 退出码 {proc.returncode}: {proc.stderr[-300:]}")
    if not out_path.is_file():
        raise EvalError(f"eval-cmd 未产出输出文件 {out_path}")
    try:
        data = json.loads(out_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EvalError(f"eval-cmd 输出非法 JSON: {exc}") from exc
    return _validate_eval_output(data)


def _validate_eval_output(data: dict) -> dict:
    if not isinstance(data, dict):
        raise EvalError("eval 输出须为对象")
    adj = data.get("adjudication") or {}
    if not isinstance(adj, dict):
        raise EvalError("eval 输出 adjudication 段须为对象")
    return data


def internal_eval(item_id: str, patch_path: str, *, workspace: Path,
                  dev_cells: int, runs_root: Path = RUNS_ROOT) -> dict:
    """内置 dev 批次评测：物化臂登记 → 两臂配对 plan → run_batch 委托 → 提取向量。

    design D4：走既有批次机制（run_batch.py --plan），不为维护者新建运行器。
    """
    if not patch_path or not Path(patch_path).is_file():
        raise EvalError(f"候选补丁缺失: {patch_path}")
    cells = dev_subset_plan_cells(n_per_side=max(dev_cells // 2, 1),
                                  workspace=workspace)
    arm = f"robot_{_sanitize_id(item_id)}"
    batch_name = f"robot_{_sanitize_id(item_id)}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    plan_path = build_batch_plan(item_id, arm, cells, batch_name, workspace)
    proc = subprocess.run(
        [sys.executable, str(EVAL_ROOT / "run_batch.py"), "--plan", str(plan_path)],
        cwd=str(REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise EvalError(f"run_batch 退出码 {proc.returncode}: "
                        f"{(proc.stderr or proc.stdout)[-300:]}")
    records = _load_batch_records(runs_root / f"batch_{batch_name}")
    return _vectors_from_records(records, arm=arm, baseline="baseline")


def _load_batch_records(batch_dir: Path) -> list:
    """从批次账本提取本批运行记录（只取本批，避免共享 runs 目录历史污染）。"""
    ledger = batch_dir / "progress.jsonl"
    if not ledger.is_file():
        raise EvalError(f"批次账本缺失: {ledger}")
    records = []
    for line in ledger.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        rec_path = row.get("run_record")
        if not rec_path:
            continue
        p = Path(rec_path)
        if p.is_file():
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(rec, dict):
                    records.append(rec)
            except (json.JSONDecodeError, OSError):
                continue
    if not records:
        raise EvalError(f"批次 {batch_dir.name} 无可用运行记录")
    return records


def _metric_value(rec: dict, key: str):
    """与 bootstrap_ci.paired_vectors 同口径的单格取值（非 rerun / 非 infra）。"""
    from aggregate_metrics import is_infra, retention_fraction, token_total

    if rec.get("rerun") or is_infra(rec) or rec.get("verdict") not in ("pass", "fail"):
        return None
    if key == "verdict":
        return 1.0 if rec["verdict"] == "pass" else 0.0
    if key == "retention":
        return retention_fraction(rec)
    if key == "rounds":
        return rec.get("rounds")
    if key == "wallclock":
        return rec.get("wallclock")
    if key == "tokens_out":
        return (rec.get("tokens") or {}).get("out")
    if key == "tokens_in":
        return (rec.get("tokens") or {}).get("in")
    if key == "tokens":
        return token_total(rec)
    return None


def _paired_diffs(records: list, *, arm: str, baseline: str, key: str,
                  sign: float = 1.0) -> list:
    """本批两臂按格配对差（improvement 符号化：正 = 更好），格序稳定。"""
    per: dict = {}
    for r in records:
        arm_r = r.get("arm") or "swe-baseline"
        if arm_r not in (arm, baseline):
            continue
        v = _metric_value(r, key)
        if v is None:
            continue
        per.setdefault((r.get("spec") or r.get("instance_id"), arm_r), []).append(float(v))
    specs = sorted({sp for (sp, a) in per if a == arm}
                   & {sp for (sp, a) in per if a == baseline})
    diffs = []
    for sp in specs:
        a = statistics.mean(per[(sp, arm)])
        b = statistics.mean(per[(sp, baseline)])
        diffs.append(sign * (a - b))
    return diffs


def _vectors_from_records(records: list, *, arm: str, baseline: str,
                          adj_metric: str | None = None,
                          adj_direction: str | None = None,
                          ni_dims=DEFAULT_NI_DIMS) -> dict:
    """本批记录 → eval 输出形态（adjudication / ni_dims / guardrails，raw 差未符号化）。"""
    out: dict = {"adjudication": {"metric": adj_metric, "diffs": [],
                                  "reason": None},
                 "ni_dims": {}, "guardrails": {}, "n_records": len(records)}
    if adj_metric is None:
        out["adjudication"]["reason"] = "metric_unspecified"
    elif adj_metric not in SUPPORTED_ADJ_METRICS:
        out["adjudication"]["reason"] = "metric_unsupported"
    else:
        key = SUPPORTED_ADJ_METRICS[adj_metric]
        out["adjudication"]["diffs"] = _paired_diffs(records, arm=arm,
                                                     baseline=baseline, key=key)
    for dim in ni_dims:
        sign = METRIC_SIGN.get(dim, 1.0)
        if dim not in SUPPORTED_ADJ_METRICS:
            out["ni_dims"][dim] = {"diffs": [], "reason": "metric_unsupported"}
            continue
        out["ni_dims"][dim] = {"diffs": _paired_diffs(
            records, arm=arm, baseline=baseline,
            key=SUPPORTED_ADJ_METRICS[dim], sign=sign)}
    try:
        from metrics_v3 import guardrails as m3_guardrails
        cand = [r for r in records if (r.get("arm") or "swe-baseline") == arm]
        g = m3_guardrails(cand)
        out["guardrails"] = {"pseudo_fix_rate": g.get("pseudo_fix_rate"),
                             "misfix_rate": g.get("misfix_rate")}
        out["guardrails_coverage"] = g.get("coverage")
    except ImportError:
        out["guardrails"] = {"pseudo_fix_rate": None, "misfix_rate": None}
    return out


def _sign_diffs(diffs, direction: str | None, metric: str | None) -> list:
    """raw 差 → improvement 差（预测方向即更好方向；无方向时按词表符号）。"""
    if direction in ("up", "down"):
        sign = 1.0 if direction == "up" else -1.0
    else:
        sign = METRIC_SIGN.get(metric or "", 1.0)
    return [sign * d for d in diffs]


# ── 结果卡（design D3：evaluation/results/<item_id>.json）───────────────────

def _new_card(item_id: str, item: dict, mode: str) -> dict:
    return {"schema": CARD_SCHEMA, "item_id": item_id,
            "project": item.get("project"), "title": item.get("title"),
            "mode": mode, "status": "hold", "posted": False, "post_result": None,
            "prediction": None, "verified": None, "materialization": None,
            "accumulated": {"adjudication_metric": None, "adjudication_diffs": [],
                            "ni_dims": {}, "n_pairs": 0, "eval_batches": [],
                            "scale": 1.0},
            "decision": None, "history": []}


def _card_path(results_dir: Path, item_id: str) -> Path:
    return results_dir / f"{_sanitize_id(item_id)}.json"


def load_card(results_dir: Path, item_id: str, item: dict, mode: str) -> dict:
    card = _new_card(item_id, item, mode)
    path = _card_path(results_dir, item_id)
    if path.is_file():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(saved, dict) and saved.get("schema") == CARD_SCHEMA:
                card = saved
        except (json.JSONDecodeError, OSError):
            pass  # 卡损坏按新卡重建（累积序列丢失如实从头累积）
    card["mode"] = mode
    card["project"] = item.get("project")
    card["title"] = item.get("title")
    return card


def process_item(client, item: dict, *, mode: str, results_dir: Path,
                 workspace: Path, budget: int, alpha: float, ni_margin: float,
                 dev_cells: int, eval_cmd: str | None) -> dict:
    """处理单条 pending 条目：prediction → 物化 → 评测 → 裁决 → 卡 / POST。"""
    item_id = item.get("id") or ""
    card = load_card(results_dir, item_id, item, mode)
    results_dir.mkdir(parents=True, exist_ok=True)
    final_statuses = {"accepted", "rejected", "unpredicted", "unmaterialized"}
    if card.get("status") in final_statuses:
        card["history"].append({"cycle": _now_iso(), "mode": mode,
                                "status": card["status"], "note": "终态卡跳过重处理"})
        _write_card(card, results_dir, item_id)
        return card

    # ── 1. prediction（缺 → unpredicted，任何模式都不发 POST）────────────────
    try:
        draft_resp = client.draft(item_id, "proposal")
        proposal = draft_resp.get("content") if draft_resp.get("found") else None
    except (FenixAPIError, ValueError) as exc:
        card["status"] = "eval_failed"
        card["history"].append({"cycle": _now_iso(), "mode": mode,
                                "status": "eval_failed",
                                "note": f"proposal 拉取失败: {exc}"})
        _write_card(card, results_dir, item_id)
        return card
    pred = parse_prediction(proposal)
    card["prediction"] = pred
    if pred is None:
        card["status"] = "unpredicted"
        card["history"].append({"cycle": _now_iso(), "mode": mode,
                                "status": "unpredicted",
                                "note": "草稿无 `## Prediction` 围栏（或字段校验不过）"})
        _write_card(card, results_dir, item_id)
        return card

    # ── 2. 物化（无 git diff 围栏 → unmaterialized）──────────────────────────
    try:
        design_resp = client.draft(item_id, "design")
        design = design_resp.get("content") if design_resp.get("found") else None
    except (FenixAPIError, ValueError):
        design = None
    mat = materialize(item_id, [design, proposal], workspace)
    card["materialization"] = mat
    if mat["status"] != "materialized":
        card["status"] = "unmaterialized"
        card["history"].append({"cycle": _now_iso(), "mode": mode,
                                "status": "unmaterialized",
                                "note": mat["reason"]})
        _write_card(card, results_dir, item_id)
        return card

    # ── 3. dev 子集评测（预算耗尽不再新增批次，e-process 直接复算）───────────
    acc = card["accumulated"]
    acc["adjudication_metric"] = pred["metric"]
    ran_eval = False
    if len(acc["adjudication_diffs"]) < budget:
        try:
            if eval_cmd:
                out_path = workspace / "eval_out" / f"{_sanitize_id(item_id)}.json"
                out_path.parent.mkdir(parents=True, exist_ok=True)
                raw = run_eval_cmd(eval_cmd, item_id=item_id,
                                   patch_path=mat["patch"], plan_path=None,
                                   out_path=out_path)
            else:
                raw = internal_eval(item_id, mat["patch"], workspace=workspace,
                                    dev_cells=dev_cells)
        except EvalError as exc:
            card["status"] = "eval_failed"
            card["history"].append({"cycle": _now_iso(), "mode": mode,
                                    "status": "eval_failed", "note": str(exc)})
            _write_card(card, results_dir, item_id)
            return card
        ran_eval = True
        adj_raw = raw.get("adjudication") or {}
        acc["adjudication_diffs"] += _sign_diffs(
            adj_raw.get("diffs") or [], pred["direction"], pred["metric"])
        if adj_raw.get("reason"):
            acc["adjudication_reason"] = adj_raw["reason"]
        for dim, spec in (raw.get("ni_dims") or {}).items():
            diffs = spec.get("diffs") if isinstance(spec, dict) else spec
            reason = spec.get("reason") if isinstance(spec, dict) else None
            entry = acc["ni_dims"].setdefault(dim, {"diffs": [], "reason": None})
            entry["diffs"] += diffs or []
            entry["reason"] = reason or entry.get("reason")
        card.setdefault("guardrails", {})
        card["guardrails"] = dict(raw.get("guardrails") or {})
        if raw.get("guardrails_coverage") is not None:
            card["guardrails_coverage"] = raw["guardrails_coverage"]
        batch_label = raw.get("batch") or ("dev-batch" if not eval_cmd else "eval-cmd")
        acc["eval_batches"].append({"cycle": _now_iso(), "label": str(batch_label),
                                    "new_pairs": len(adj_raw.get("diffs") or [])})

    # ── 4. PACE 序贯接受门裁决（护栏否决 → 序贯 → 非劣）──────────────────────
    ni_spec = {dim: {"diffs": e.get("diffs") or []}
               for dim, e in acc["ni_dims"].items()}
    decision = acceptance_evaluate(
        {"metric": pred["metric"], "diffs": acc["adjudication_diffs"]},
        ni_dims=ni_spec, guardrails=card.get("guardrails") or {},
        alpha=alpha, ni_margin=ni_margin, budget=budget)
    card["decision"] = decision
    mean_diff = (statistics.mean(acc["adjudication_diffs"])
                 if acc["adjudication_diffs"] else 0.0)
    card["verified"] = (True if decision["decision"] == "accept" and mean_diff > 0
                        else False if decision["decision"] == "accept" else None)
    status_map = {"accept": "accepted", "reject": "rejected", "hold": "hold"}
    card["status"] = status_map[decision["decision"]]

    # ── 5. 执行（dry-run 一律不发 POST；--live 按决策调用既有 accept/reject）──
    card["posted"] = False
    card["post_result"] = None
    if mode == "live" and card["status"] in ("accepted", "rejected"):
        try:
            if card["status"] == "accepted":
                resp = client.accept(item_id)
            else:
                resp = client.reject(item_id)
            card["posted"] = True
            card["post_result"] = resp
        except (FenixAPIError, ValueError) as exc:
            card["post_result"] = {"ok": False, "error": str(exc)}
    card["history"].append({"cycle": _now_iso(), "mode": mode,
                            "status": card["status"],
                            "stage": decision.get("stage"),
                            "n_pairs": len(acc["adjudication_diffs"]),
                            "ran_eval": ran_eval, "posted": card["posted"]})
    _write_card(card, results_dir, item_id)
    return card


def _write_card(card: dict, results_dir: Path, item_id: str) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    path = _card_path(results_dir, item_id)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ── 轮询周期与 CLI ────────────────────────────────────────────────────────────

def run_cycle(client: "FenixClient", *, project: str | None, mode: str,
              results_dir: Path, workspace: Path, budget: int, alpha: float,
              ni_margin: float, dev_cells: int, eval_cmd: str | None,
              max_items: int | None) -> dict:
    """一个轮询周期：items → 过滤 pending+draft → 逐条处理 → 周期摘要。"""
    items = client.items(project=project)
    pending = [i for i in items
               if isinstance(i, dict) and i.get("status") == "pending"
               and i.get("has_draft")]
    if max_items is not None:
        pending = pending[:max_items]
    processed = []
    for item in pending:
        try:
            card = process_item(client, item, mode=mode, results_dir=results_dir,
                                workspace=workspace, budget=budget, alpha=alpha,
                                ni_margin=ni_margin, dev_cells=dev_cells,
                                eval_cmd=eval_cmd)
            processed.append({"item_id": item.get("id"), "status": card["status"],
                              "posted": card["posted"]})
        except Exception as exc:  # noqa: BLE001 —— 单条目异常不阻断周期其余条目
            processed.append({"item_id": item.get("id"), "status": "error",
                              "error": str(exc)[:200]})
    return {"cycle": _now_iso(), "mode": mode, "items_seen": len(items),
            "pending_with_draft": len(pending), "processed": processed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="机器人维护者（PACE 序贯接受门裁决 evo 候选；dry-run 缺省，--live 才发 POST）")
    ap.add_argument("--base-url", required=True, help="fenix dashboard 基址")
    ap.add_argument("--project", help="项目过滤（透传 items?project=）")
    ap.add_argument("--live", action="store_true",
                    help="生产化开关：按决策 POST accept/reject（缺省 dry-run 零 POST，D2）")
    ap.add_argument("--cycles", type=int, default=1, help="轮询周期数（默认 1；>1 时按 --interval 休眠）")
    ap.add_argument("--interval", type=float, default=60.0, help="周期间隔秒数（默认 60）")
    ap.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR),
                    help="结果卡落点（D3：evaluation/results/<item_id>.json）")
    ap.add_argument("--workspace", default=str(DEFAULT_WORKSPACE),
                    help="维护者工作区（patches / plans / robot_arms.yaml / dev_plan.json）")
    ap.add_argument("--eval-cmd", help="评测注入缝：命令模板（占位符 {item_id} {patch} {plan} {out}），"
                                        "缺省走内置 dev 批次评测（run_batch 委托）")
    ap.add_argument("--max-items", type=int, help="单周期处理条目上限")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help=f"累积配对预算（默认 {DEFAULT_BUDGET}）")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA, help=f"假提交水平（默认 {DEFAULT_ALPHA}）")
    ap.add_argument("--ni-margin", type=float, default=DEFAULT_NI_MARGIN,
                    help=f"非劣界 m（默认 {DEFAULT_NI_MARGIN}）")
    ap.add_argument("--dev-cells", type=int, default=10, help="dev 子集格数（默认 10）")
    ap.add_argument("--out", help="周期摘要 JSON 落盘路径")
    args = ap.parse_args(argv)

    mode = "live" if args.live else "dry-run"
    client = FenixClient(args.base_url)
    results_dir = Path(args.results_dir)
    workspace = Path(args.workspace)
    summaries = []
    for cycle_no in range(max(args.cycles, 1)):
        summary = run_cycle(client, project=args.project, mode=mode,
                            results_dir=results_dir, workspace=workspace,
                            budget=args.budget, alpha=args.alpha,
                            ni_margin=args.ni_margin, dev_cells=args.dev_cells,
                            eval_cmd=args.eval_cmd, max_items=args.max_items)
        summary["cycle_no"] = cycle_no + 1
        summaries.append(summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        if cycle_no + 1 < max(args.cycles, 1):
            time.sleep(max(args.interval, 0))
    if args.out:
        Path(args.out).write_text(json.dumps(summaries, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
