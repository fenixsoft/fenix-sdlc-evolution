#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P0 度量聚合器（SPEC 级 + 周期级 + 预算对齐双口径）。

SPEC: build-ablation-eval-harness（T4.1）。

输入：--runs <目录>（run_replay.py / run_swebench.py 产出的运行记录 JSON，
带 arm 标签；支持 593 归档离线回填的同构记录——verdict/rounds/tokens 字段
在场的记录均可聚合）。run_replay --rejudge 的重判产物（<run_id>.rejudge.json）
非运行记录形态（同一格的复判结论，无 tokens 等运行字段），聚合时排除并向
stderr 提示排除数量，避免与原始记录双计同一格。

输出（--out <json>）：
  SPEC 级（按臂分组；非 infra 判据 = verdict 以 infra 开头或 timed_out=true，
  infra 类记录不进首轮通过率与 rework token 分布，仍计入总运行数）：
    first_pass_rate    首轮判定过占比（verdict=pass 的运行 / 有效运行总数；
                       有效 = verdict∈{pass,fail} 且非 infra；rerun 记录
                       不进首轮口径，只进 rerun 计数）
    rework_loop_tokens 判定不过格的 token 分布（{in,out} 的中位数与总和；
                       判定不过 = verdict=fail 且非 infra）
    attribution_dist   归因分布（来自运行记录 scenario_results 的 frozen/
                       replay 状态计数，Path 1 记录无此字段则空表）
    breaker_rate       熔断占比（daemon_final_status=blocked 或 error 字段
                       非空的运行占比）
  周期级 counts：
    total_runs / infra_failures / rerun_count / verdict_pass / verdict_fail /
    frozen_pass_n_zero（冻结尺无一 pass 场景的记录数；占比超阈值 stderr 告警）
  预算对齐双口径（按臂，tokens 以 in+out 求和，缺 token 的记录不计入）：
    pass_rate_at_equal_token  等 token 通过率（统一预算 B = 全部臂有效格 token
                              的全局中位数；各臂只计 token ≤ B 的格子通过率；
                              顶层 budget_aligned_comparison 输出）
    target_pass_rate + cost_per_pass  等通过率成本口径（目标通过率 P = 各臂
                              first_pass_rate 的最大值；cost_per_pass = 各臂
                              总 token/通过格数，达成同等通过率的成本端点）
  两口径均以字段输出（非单指标），供报告双口径并陈。spec_level.<arm>.
  budget_aligned 的臂内版本字段名为 pass_rate_at_arm_p50_budget（预算 =
  臂内有效格 token 中位数，非全局 B），与顶层全局 B 口径字段名已区分。

  v3 段（metrics_v3.v3_sections，SPEC add-metrics-v3-outcome-product-layers）：
  缺省输出在 v2.1 三段之外并陈 v3 四段 outcome_layer / product_layer /
  guardrails / diagnostics；handoff_* 交接质量四代理并入 outcome_layer。
  护栏事件源为运行产物目录 <run>.artifacts/（tests.diff / l3_window /
  l3_product_fix 标志文件，inject_artifact_flags 注入）；任一机制不在场时
  对应护栏字段输出 null（D2 纪律）。--schema v2 仅输出 v2.1 三段（旧形态
  逐字节兼容），--schema v3 仅输出 v3 四段。--state 可选传入 .fenix/STATE.md
  快照，为 v3 段并入 STATE 事件源（交接代理 STATE 通道、flow_wip、rework
  与自主完成分母）；不传则 v3 段仅由运行记录得出。

  自主级别并入（SPEC derive-autonomy-level-metric，task 1.2）：--fenixd-root
  在场时装载 <root>/.fenix/admin_alerts.json（metrics_v3.load_admin_alerts，
  fail-open：文件缺席 → None 通道缺席）传入 v3_sections，outcome_layer 并入
  autonomy_level（单 SPEC 级别映射）与 autonomy_distribution（项目级分布：
  按级别计数 + 缺证据类型计数；派生口径见 autonomy_level docstring——触点
  含审批，与 autonomous_completion_rate 的 D4 口径差异并存）。裁决台账 /
  approve_mode / reports 证据不在本聚合器输入面，全量派生走
  autonomy_level.py CLI。

  diagnostics 段已接通（SPEC add-diagnostics-aggregation）：诊断六键由
  diagnostics.diagnostics_section 计算（阶段归因/harness_tax ← <run>.
  artifacts/runs/ 转录 usage，门命中率 ← --fenixd-root 的 admin_state_
  history.json + hook_audit.jsonl + 运行记录，flaky/noise_floor ← 同格
  重复运行，oracle 分布 ← --rulers 冻结场景集，缺省 data/path2/rulers）；
  任一输入缺席时对应字段 null（不 0 伪装）。product_layer 仍为占位
  （L2 隐藏测试与静态分析，后续 SPEC 接通）。

退出码：0 = 聚合成功；非 0 = runs 目录不存在或为空（输出明确错误）。
单条记录字段缺失/非法时跳过并向 stderr 警告（必填：verdict；tokens 在场
时须可聚合——对象形态且 in/out 值为数字，整体缺失仍合法）。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

try:
    from metrics_v3 import SCHEMA_VERSION, load_admin_alerts, parse_state, v3_sections
    import diagnostics as diagnostics_mod
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.metrics_v3 import (
        SCHEMA_VERSION, load_admin_alerts, parse_state, v3_sections)
    from evaluation import diagnostics as diagnostics_mod

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RULERS = REPO_ROOT / "data" / "path2" / "rulers"


def record_defect(rec) -> str | None:
    """校验单条运行记录必填字段，返回缺陷描述（合法记录返回 None）。

    必填：verdict（非空字符串）——run_replay / run_swebench 两条产码路径
    与 593 归档回填记录均无条件携带；缺失/非法的记录无法参与任何指标，
    按 docstring 契约跳过并向 stderr 警告。
    tokens 在场时须可聚合（对象形态，in/out 值若非空须为数字）：非法的
    tokens 会让 token 求和抛未捕获异常拖死整轮聚合，同样按契约跳过并
    警告；tokens 整体缺失仍合法（仅不计入 token 口径）。
    """
    verdict = rec.get("verdict")
    if not isinstance(verdict, str) or not verdict.strip():
        return "缺必填字段/字段非法: verdict（需非空字符串）"
    tokens = rec.get("tokens")
    if tokens is not None:
        if not isinstance(tokens, dict):
            return "字段非法: tokens（在场时需对象）"
        for side in ("in", "out"):
            v = tokens.get(side)
            if v is not None and not isinstance(v, (int, float)):
                return f"字段非法: tokens.{side}（需数字）"
    return None


def load_runs(runs_dir: Path):
    if not runs_dir.is_dir():
        print(f"错误: runs 目录不存在: {runs_dir}", file=sys.stderr)
        sys.exit(2)
    records = []
    n_rejudge = 0
    for p in sorted(runs_dir.glob("*.json")):
        if ".rejudge." in p.name:
            # run_replay --rejudge 产物（<run_id>.rejudge.json）：同一格的复判
            # 结论，非运行记录形态；verdict 在场可通过 record_defect 校验，混入
            # 聚合会与原始记录双计同一格，按坏记录容错同一契约排除并提示。
            n_rejudge += 1
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(rec, dict):
                raise ValueError("记录非对象")
            defect = record_defect(rec)
            if defect:
                raise ValueError(defect)
            records.append(rec)
        except (OSError, json.JSONDecodeError, ValueError) as e:
            print(f"警告: 跳过 {p.name}（{e}）", file=sys.stderr)
    if n_rejudge:
        print(f"提示: 排除 {n_rejudge} 个 rejudge 产物（*.rejudge.json，"
              f"非运行记录形态）", file=sys.stderr)
    if not records:
        print(f"错误: runs 目录为空（无有效运行记录）: {runs_dir}", file=sys.stderr)
        sys.exit(2)
    return records


def is_infra(rec) -> bool:
    """infra 类记录判据（与 run_replay 修复组统一约定）。

    verdict 以 infra 开头（如 infra_setup_failed）或 timed_out=true 的记录
    不进首轮通过率与 rework token 分布（docstring「非 infra」口径），
    但仍计入总运行数与周期级 infra 失败数。
    """
    return str(rec.get("verdict", "")).startswith("infra") or bool(rec.get("timed_out"))


def _error_text(rec) -> str | None:
    """error 字段的空值归一：基架早期版本把 STATE 的 ``null`` 字面量原样记成字符串 "null"
    （read_spec_state 已修），历史记录仍可能带该形态——按空处理，否则 breaker_rate 把
    每格都计为熔断（P1 实证恒 1）。"""
    v = rec.get("error")
    if v is None or (isinstance(v, str) and v.strip().lower() in ("", "null", "none")):
        return None
    return str(v)


def token_total(rec) -> int | None:
    t = rec.get("tokens") or {}
    i, o = t.get("in"), t.get("out")
    if isinstance(i, (int, float)) or isinstance(o, (int, float)):
        return int(i or 0) + int(o or 0)
    return None


def _dist(values) -> dict | None:
    """数值分布 {n, median, p90, max}（P1 协议 v2.1：rounds/wallclock 聚合口径）；空返回 None。"""
    vals = sorted(v for v in values if isinstance(v, (int, float)))
    if not vals:
        return None
    p90 = statistics.quantiles(vals, n=10)[8] if len(vals) >= 10 else max(vals)
    return {"n": len(vals), "median": round(statistics.median(vals), 1),
            "p90": round(p90, 1), "max": round(max(vals), 1)}


def retention_fraction(rec) -> float | None:
    """场景级保持率 = 1 - 回归场景数 / 期望 pass 数（verdict 可判定格才有意义）。"""
    if rec.get("verdict") not in ("pass", "fail"):
        return None
    n = rec.get("frozen_pass_n")
    if not n:
        return None
    return round(1 - len(rec.get("regressed_scenarios") or []) / n, 4)


def spec_level(records) -> tuple[dict, dict]:
    by_arm: dict[str, list] = {}
    for rec in records:
        # run_replay 记录带 arm 字段；run_swebench 记录（Path 1）缺臂标签，
        # 按 instance_id 判为 swe-baseline（Path 1 冒烟仅 baseline 臂）。
        arm = rec.get("arm") or ("swe-baseline" if rec.get("instance_id") else "unknown")
        by_arm.setdefault(arm, []).append(rec)

    out = {}
    # 各臂有效格 (token, 是否通过)：verdict∈{pass,fail} 且非 infra 且 token
    # 可聚合的格子，与臂内预算口径同一份分母，供顶层 budget_aligned_comparison
    # 以全局 B 重算。
    tok_cells: dict[str, list] = {}
    for arm, recs in by_arm.items():
        first = [r for r in recs if not r.get("rerun")]
        valid = [r for r in first
                 if r.get("verdict") in ("pass", "fail") and not is_infra(r)]
        n_pass = sum(1 for r in valid if r["verdict"] == "pass")
        first_pass_rate = round(n_pass / len(valid), 4) if valid else None

        fail_tokens = []
        for r in first:
            if r.get("verdict") == "fail" and not is_infra(r):
                t = token_total(r)
                if t is not None:
                    fail_tokens.append(t)
        rework = {
            "n": len(fail_tokens),
            "median": statistics.median(fail_tokens) if fail_tokens else None,
            "sum": sum(fail_tokens) if fail_tokens else 0,
        }

        attribution: dict[str, int] = {}
        for r in first:
            for sc in r.get("scenario_results") or []:
                if not isinstance(sc, dict):
                    continue
                for key in ("frozen", "replay"):
                    st = sc.get(key)
                    if st:
                        attribution[f"{key}:{st}"] = attribution.get(f"{key}:{st}", 0) + 1

        breaker_n = sum(
            1 for r in first
            if r.get("daemon_final_status") in ("blocked",)
            or _error_text(r)
        )
        breaker_rate = round(breaker_n / len(first), 4) if first else None

        # 预算对齐的成本口径（跨臂统一预算在 budget_aligned_comparison 顶层算）
        tok_pass = sorted(
            ((token_total(r), 1 if r.get("verdict") == "pass" else 0)
             for r in valid if token_total(r) is not None),
        )
        tok_cells[arm] = tok_pass
        if tok_pass:
            budget = statistics.median([t for t, _ in tok_pass])
            within = [p for t, p in tok_pass if t <= budget]
            pass_rate_at_arm_p50_budget = round(
                sum(within) / len(within), 4) if within else None
            total_tok = sum(t for t, _ in tok_pass)
            n_pass_tok = sum(p for _, p in tok_pass)
            cost_per_pass = round(total_tok / n_pass_tok, 1) if n_pass_tok else None
        else:
            budget = None
            pass_rate_at_arm_p50_budget = None
            cost_per_pass = None

        # 分组分桶（R 重放修复 / A 人工裁决 / S 基线）：按组给通过率与格数
        by_group: dict[str, list] = {}
        for r in valid:
            by_group.setdefault(str(r.get("group") or "?"), []).append(r)
        group_rates = {
            g: {"n": len(rs),
                "first_pass_rate": round(sum(1 for r in rs if r["verdict"] == "pass") / len(rs), 4)}
            for g, rs in sorted(by_group.items())
        }
        rets = [retention_fraction(r) for r in valid]
        rets = [x for x in rets if x is not None]
        out[arm] = {
            "n_runs": len(recs),
            "n_valid": len(valid),
            "first_pass_rate": first_pass_rate,
            "group_breakdown": group_rates,
            "scenario_retention_mean": round(sum(rets) / len(rets), 4) if rets else None,
            "rounds": _dist(r.get("rounds") for r in first),
            "wallclock": _dist(r.get("wallclock") for r in first),
            "tokens": _dist(token_total(r) for r in first),
            "blocked_parked_n": sum(1 for r in first if r.get("blocked_parked")),
            "ruler_mismatch_n": sum(1 for r in first if r.get("verdict") == "ruler-mismatch"),
            "rework_loop_tokens": rework,
            "attribution_dist": attribution,
            "breaker_rate": breaker_rate,
            "budget_aligned": {
                "token_budget_p50": budget,
                "pass_rate_at_arm_p50_budget": pass_rate_at_arm_p50_budget,
                "cost_per_pass": cost_per_pass,
            },
        }
    return out, tok_cells


def budget_aligned_comparison(spec: dict, tok_cells: dict) -> dict:
    """预算对齐双口径（跨臂，预算对齐比较的统一视点）：

    - 等 token 通过率：统一预算 B = 全部臂有效格 token 的全局中位数
      （有效格 = verdict∈{pass,fail} 且 token 可聚合的格子，与 SPEC 级
      同一份格子集合）；各臂只计 token ≤ B 的格子通过率（预算内通过率，
      无效格不进分母），由该全局 B 统一重算，而非透传 SPEC 级臂内 p50
      预算口径（pass_rate_at_arm_p50_budget）。
    - 等通过率成本：目标通过率 P = 各臂 first_pass_rate 的最大值；
      各臂 cost_per_pass（总 token/通过格数）——达成同等通过率的
      成本端点口径，两值并陈不互相替代。
    """
    all_tokens = [t for cells in tok_cells.values() for t, _ in cells]
    B = statistics.median(all_tokens) if all_tokens else None
    rates = [s["first_pass_rate"] for s in spec.values()
             if s["first_pass_rate"] is not None]
    P = max(rates) if rates else None

    # 用全局 B 重算各臂预算内通过率（token ≤ B 的格子）；无有效格的臂输出 None
    pass_at_budget = {}
    for arm, cells in tok_cells.items():
        within = [p for t, p in cells if t <= B]
        pass_at_budget[arm] = round(sum(within) / len(within), 4) if within else None
    return {
        "token_budget_global_p50": B,
        "target_pass_rate": P,
        "pass_rate_at_equal_token": {
            arm: pass_at_budget.get(arm) for arm in spec
        },
        "cost_per_pass": {
            arm: s["budget_aligned"]["cost_per_pass"]
            for arm, s in spec.items()
        },
    }


def period_level(records) -> dict:
    return {
        "total_runs": len(records),
        "infra_failures": sum(1 for r in records if is_infra(r)),
        "rerun_count": sum(1 for r in records if r.get("rerun")),
        "verdict_pass": sum(1 for r in records if r.get("verdict") == "pass"),
        "verdict_fail": sum(1 for r in records if r.get("verdict") == "fail"),
        "frozen_pass_n_zero": sum(
            1 for r in records if r.get("frozen_pass_n") == 0),
        # 协议 v2.1 新增结局类：尺子不可比对 / 尺子无效 / blocked 停靠（有效结局非 infra）
        "verdict_ruler_mismatch": sum(1 for r in records if r.get("verdict") == "ruler-mismatch"),
        "verdict_ruler_invalid": sum(1 for r in records if r.get("verdict") == "ruler-invalid"),
        "verdict_framework_error": sum(1 for r in records if r.get("verdict") == "framework-error"),
        "blocked_parked": sum(1 for r in records if r.get("blocked_parked")),
        "daemon_final_status_dist": _status_dist(records),
    }


def _status_dist(records) -> dict:
    d: dict[str, int] = {}
    for r in records:
        k = str(r.get("daemon_final_status"))
        d[k] = d.get(k, 0) + 1
    return dict(sorted(d.items(), key=lambda kv: -kv[1]))


# 冻结尺健康度探针：run_replay judge 在冻结尺无一 pass 场景（渲染器格式漂移/
# 状态词汇变化）时 verdict 无条件 pass——回归检测静默失效，仅 judge 侧
# stderr 提示，无人值守批量重放必然无人查看。聚合侧统计 frozen_pass_n=0 的
# 记录占比，超阈值向 stderr 告警（与 data/path2/scan_archive.py 报告解析
# 健康度同口径：占比超阈值告警，只走 stderr，不改记录形态）。frozen_pass_n
# 缺失的记录（run_swebench / infra 收口）不进分母——探针只覆盖真正做过
# 冻结尺比对的记录。
FROZEN_SCALE_DEGRADE_THRESHOLD = 0.2


def warn_frozen_scale_degenerate(period: dict, records) -> None:
    """frozen_pass_n=0 占比超阈值时 stderr 告警（冻结尺格式漂移健康度探针）。"""
    n_judged = sum(1 for r in records if r.get("frozen_pass_n") is not None)
    n_zero = period.get("frozen_pass_n_zero", 0)
    if n_judged and n_zero / n_judged > FROZEN_SCALE_DEGRADE_THRESHOLD:
        print(f"警告: 冻结尺疑似退化——{n_zero}/{n_judged} 条记录 frozen_pass_n=0"
              f"（占比超阈值 {FROZEN_SCALE_DEGRADE_THRESHOLD:.0%}），冻结尺可能"
              f"格式漂移/状态词汇变化，judge verdict=pass 的回归检测已失效",
              file=sys.stderr)


def inject_artifact_flags(records, runs_dir: Path) -> None:
    """为 v3 护栏字段注入运行产物标志（就地修改记录）。

    约定：runs 目录下 ``<run>.artifacts/tests.diff`` 为伪修复检测源（tests/
    或冻结场景目录改动 diff）——文件在场 → tests_diff_present=True（检查
    机制在场），内容非空 → tests_diff_nonempty=True（伪修复事件）；
    ``<run>.artifacts/l3_window`` 在场 → l3_window=True（L3 扰动窗口在场），
    ``<run>.artifacts/l3_product_fix`` 在场 → product_fix_in_l3=True（窗口
    内启动产品修复 run，误修事件）。标志文件任一缺席即对应机制不在场，
    guardrails 输出 null（D2 纪律，不 0 伪装）。
    """
    for rec in records:
        run_id = str(rec.get("run_id") or rec.get("id") or "").strip()
        if not run_id:
            continue
        art = runs_dir / f"{run_id}.artifacts"
        diff = art / "tests.diff"
        if diff.is_file():
            rec["tests_diff_present"] = True
            try:
                if diff.stat().st_size > 0:
                    rec["tests_diff_nonempty"] = True
            except OSError:
                pass
        if (art / "l3_window").is_file():
            rec["l3_window"] = True
            if (art / "l3_product_fix").is_file():
                rec["product_fix_in_l3"] = True


def _load_gate_sources(fenixd_root):
    """读 diagnostics 门命中率事件源（fail-open：缺文件/坏行降级为通道缺席）。

    返回 (state_history, hook_audit)：``<root>/.fenix/admin_state_history.json``
    整对象（晋升计数 / lint 拒绝标记）与 ``<root>/.fenix/hook_audit.jsonl``
    行对象列表（hook 失败附记）。fenixd_root 未传或文件缺席 → (None, [])。
    """
    if not fenixd_root:
        return None, []
    root = Path(fenixd_root) / ".fenix"
    state_history = None
    sh = root / "admin_state_history.json"
    if sh.is_file():
        try:
            state_history = json.loads(sh.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"警告: admin_state_history.json 不可读（lint 门通道按缺席）: {e}",
                  file=sys.stderr)
    hook_audit = []
    ha = root / "hook_audit.jsonl"
    if ha.is_file():
        try:
            for line in ha.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    hook_audit.append(obj)
        except OSError as e:
            print(f"警告: hook_audit.jsonl 不可读（hook 附记按缺席）: {e}",
                  file=sys.stderr)
    return state_history, hook_audit


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="P0 度量聚合器（runs 目录 → metrics JSON）")
    ap.add_argument("--runs", required=True, help="运行记录目录")
    ap.add_argument("--out", required=True, help="输出 metrics.json 路径")
    ap.add_argument("--schema", choices=("both", "v2", "v3"), default="both",
                    help="输出 schema：both=缺省，v2.1 三段 + v3 四段并存"
                         "（旧消费方零破坏）；v2=仅 v2.1 三段；v3=仅 v3 四段"
                         "（outcome_layer/product_layer/guardrails/diagnostics）")
    ap.add_argument("--state", default=None,
                    help="可选 .fenix/STATE.md 快照路径（v3 段的 STATE 事件源："
                         "交接代理 STATE 通道 / flow_wip / rework 与自主完成分母；"
                         "不传则 v3 段仅由运行记录得出，与既有调用零差异）")
    ap.add_argument("--rulers", default=None,
                    help="可选冻结场景集目录（diagnostics.oracle_strength_dist "
                         "输入；不传则该字段 null——封闭性缺省，真实批次由 "
                         "run_batch 报告链显式传入）")
    ap.add_argument("--fenixd-root", default=None,
                    help="可选检出路径（diagnostics 门命中率事件源：读 <root>/."
                         "fenix/admin_state_history.json 与 hook_audit.jsonl；"
                         "v3 自主级别告警源：admin_alerts.json（load_admin_alerts"
                         "，缺席按通道缺席）；不传则对应通道按缺席输出 null）")
    args = ap.parse_args(argv)

    records = load_runs(Path(args.runs))
    inject_artifact_flags(records, Path(args.runs))
    state_specs = []
    if args.state:
        try:
            state_specs = parse_state(Path(args.state))
        except OSError as e:
            print(f"错误: STATE 快照不可读: {e}", file=sys.stderr)
            return 2
    spec, tok_cells = spec_level(records)
    period = period_level(records)
    warn_frozen_scale_degenerate(period, records)
    metrics: dict = {}
    if args.schema in ("both", "v2"):
        metrics.update({
            "spec_level": spec,
            "period_level": period,
            "budget_aligned_comparison": budget_aligned_comparison(spec, tok_cells),
        })
    if args.schema in ("both", "v3"):
        # admin_alerts 装载（derive-autonomy-level-metric task 1.2）：告警处置
        # 触点/告警关联口径的告警源（自主完成率的关联告警 + 自主级别派生）；
        # fail-open——fenixd-root 未传或文件缺席 → None（通道缺席，不 0 伪装）。
        alerts = None
        if args.fenixd_root:
            alerts_path = Path(args.fenixd_root) / ".fenix" / "admin_alerts.json"
            if alerts_path.is_file():
                alerts = load_admin_alerts(alerts_path)
            else:
                print(f"提示: admin_alerts.json 缺席（告警通道按缺席）: "
                      f"{alerts_path}", file=sys.stderr)
        sections = v3_sections(records, state_specs=state_specs, alerts=alerts)
        # diagnostics 段接通（add-diagnostics-aggregation）：缺输入字段 null，
        # 不阻断聚合主链——转录/门事件源读取失败一律降级为对应通道缺席。
        state_history, hook_audit = _load_gate_sources(args.fenixd_root)
        # rulers 不自动探测仓内目录：CLI 缺省保持封闭性（契约测试不依赖
        # data/ 实验残留）；真实批次由 run_batch 报告链显式传 --rulers。
        sections["diagnostics"] = diagnostics_mod.diagnostics_section(
            records, runs_dir=Path(args.runs), rulers_dir=args.rulers,
            state_history=state_history, hook_audit=hook_audit)
        metrics.update(sections)
    metrics["source_dir"] = str(args.runs)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "out": str(out),
        "schema": args.schema,
        "schema_version": SCHEMA_VERSION,
    }
    if "period_level" in metrics:
        summary["total_runs"] = metrics["period_level"]["total_runs"]
        summary["arms"] = sorted(metrics["spec_level"])
    else:
        summary["arms"] = sorted(
            k for k, v in metrics.get("outcome_layer", {}).items()
            if isinstance(v, dict))
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
