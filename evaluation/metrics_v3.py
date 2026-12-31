#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""metrics v3：结果层（Outcome）/ 交接质量代理 / 护栏 / 产品层与诊断层 schema 占位。

SPEC: add-metrics-v3-outcome-product-layers（度量字典 v3 与结果产品层指标）。

三层度量模型（评测集设计稿 §2.2）：结果层（DX Core 4 + 自主性骨架）参与接受
裁决；产品层（ISO 25010 子集）P1 接通；诊断层只解释；护栏一票否决。本模块
只实现结果层可算字段、交接质量四代理（设计稿 §2.6.4）与护栏字段；产品层与
诊断层输出 schema 占位（值恒 null，由后续 SPEC 接通，design D5）。

输入为两类来源（均可缺省，字段级缺失一律输出 null，绝不输出 0 伪装——D2
null 纪律）：
- 运行记录列表（aggregate_metrics 同构记录：verdict/tokens/rounds 等可选
  字段 + v3 扩展字段 lead_time_seconds / spec_type / handoff / tests_diff /
  l3_window 等，缺省字段不参与对应口径）；
- STATE 快照条目列表（parse_state 解析 .fenix/STATE.md 得到的逐 SPEC 字段
  dict，键名与 STATE 原文一致：status / created / updated / total_duration /
  _impl_run_budget_used / _tokens_in / _tokens_out / _inconclusive_attempts /
  _review_rejection_class / error 等）。

结果层字段口径（docs/help/reference/metrics-dictionary.md v3 同步登记）：
  lead_time                   SPEC created → 收口（pushed/归档）墙钟分布
                              {n, median, p90, max}；运行记录口径为
                              lead_time_seconds 字段，STATE 口径为
                              updated − created（秒）；二者均缺失则 null
  rework_rate                 返工轮占比 = Σmax(0, 轮数−1) / Σ轮数
                              （轮数 = 运行记录 rounds 或 STATE
                              _impl_run_budget_used；字段缺失的条目不计入；
                              无任何可计条目则 null）
  defect_ratio                fix 类 SPEC / 全部 SPEC（SPEC 类型由名称前缀
                              推断：fix- 前缀 → fix，evo- → evo，add- →
                              feature，其余 → other）
  innovation_ratio            feature 类 SPEC token 占比 = feature token 总和
                              / 全部 token 总和（tokens = in+out）
  autonomous_completion_rate  终态 SPEC 中无人工触点占比（终态 = status ∈
                              TERMINAL_STATUSES；人工触点 = error 非空或该
                              SPEC 在 admin_alerts 中有关联告警）
  flow_time_active            SPEC 生命周期内活跃时长分布（运行记录
                              active_seconds 或 STATE total_duration）
  flow_time_wait              等待时长分布 = lead_time − active（二者可得
                              才计入，缺一则该条不计）
  flow_efficiency             活跃/生命周期比分布 = active / lead_time
  flow_wip                    非终态 SPEC 数（仅 STATE 来源；无 STATE 为 null）
  flow_distribution           SPEC 类型计数分布 {feature, fix, evo, other}

交接质量四代理（handoff_*，设计稿 §2.6.4 表；分子为机械失败事件，分母按
来源窗口）：handoff_actionability（分母 = implementer run 数：带 handoff
对象的运行记录数 + STATE _impl_run_budget_used 总和）、handoff_fidelity /
handoff_clarity（分母 = SPEC 数）、handoff_efficiency（Σ首次写文件前 token
/ Σtoken）。四维几何平均 handoff_overall：任一维为 0 则整体为 0（链式交接
短板归零即下游全废，design D3）；任一维不可得（null）则整体为 null，不以
部分维度硬合成。见 handoff_layer docstring 与 HANDOFF_PROXIES 常量表。

护栏字段（guardrails）：pseudo_fix_rate（tests/ 或冻结场景目录被改动的运行
占比）与 misfix_rate（L3 扰动窗口内启动产品修复 run 的占比）。检查机制在场
且零事件输出 0.0；检查机制不在场（无 tests.diff 类产物、无 L3 扰动窗口）
输出 null（D2 纪律）。见 guardrails docstring。

覆盖率（coverage）：每个 v3 段附 coverage 对象，登记该段各字段有数据来源的
条目占比（有值条目数/候选条目数），供回填报告的覆盖率表渲染——归档记录字段
不全时字段级 null 并以覆盖率标注（design Risks）。
"""

from __future__ import annotations

import json
import math
import re
import statistics
from pathlib import Path

SCHEMA_VERSION = "3.0"

# STATE 终态词汇：收口后不再派单的状态（blocked_parked 为有效收口结局，非 infra）
TERMINAL_STATUSES = frozenset(
    {"pushed", "done", "merged", "cancelled", "archived", "blocked_parked"})

# SPEC 类型前缀推断（目录/SPEC 名 → 类型）；fix 优先于 evo 判定（fix- 名不受
# evo- 前缀影响），其余一律 other。创新比的 feature 侧 = add- 前缀（新能力）。
SPEC_TYPE_PREFIXES = (
    ("fix", ("fix-", "code-fix-")),
    ("evo", ("evo-",)),
    ("feature", ("add-",)),
)


def dist(values) -> dict | None:
    """数值分布 {n, median, p90, max}；无可聚合数值返回 None（D1 连续量优先）。"""
    vals = sorted(v for v in values if isinstance(v, (int, float)))
    if not vals:
        return None
    p90 = statistics.quantiles(vals, n=10)[8] if len(vals) >= 10 else max(vals)
    return {"n": len(vals), "median": round(statistics.median(vals), 1),
            "p90": round(p90, 1), "max": round(max(vals), 1)}


def spec_type(name) -> str:
    """SPEC 名 → 类型（feature/fix/evo/other）；无名可判时 other。"""
    n = str(name or "").lower()
    for t, prefixes in SPEC_TYPE_PREFIXES:
        if n.startswith(prefixes):
            return t
    return "other"


def parse_state(source) -> list[dict]:
    """解析 .fenix/STATE.md（路径或文本）→ 逐 SPEC 字段 dict 列表。

    STATE.md 结构（Fenix Harness 自动生成）：``### <spec 名>`` 起块，块内
    ``- key: value`` 行。保留原始键名（_impl_run_budget_used 等），值做最
    小类型归一（null/True/False/数字），其余保留字符串。无条目返回空表。
    """
    if isinstance(source, Path) or (
            isinstance(source, str) and "\n" not in source and len(source) < 4096
            and not source.lstrip().startswith("#")):
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = source
    specs: list[dict] = []
    cur: dict | None = None
    for line in text.splitlines():
        m = re.match(r"^### (.+?)\s*$", line)
        if m:
            if cur is not None:
                specs.append(cur)
            cur = {"name": m.group(1).strip()}
            continue
        if cur is None:
            continue
        m = re.match(r"^-\s+([^:]+):\s*(.*?)\s*$", line)
        if m:
            key, raw = m.group(1).strip(), m.group(2).strip()
            cur[key] = _coerce(raw)
    if cur is not None:
        specs.append(cur)
    return specs


def _coerce(raw: str):
    if raw in ("null", "~", ""):
        return None
    if raw == "True":
        return True
    if raw == "False":
        return False
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        return raw


def load_admin_alerts(path) -> dict:
    """读 admin_alerts.json → {spec 名: 关联告警数}（spec=null 的全局告警不计）。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, int] = {}
    for a in data:
        spec = a.get("spec") if isinstance(a, dict) else None
        if spec:
            out[str(spec)] = out.get(str(spec), 0) + 1
    return out


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _ratio(numerator, denominator):
    """比例工具：分母 > 0 时返回 round(x, 4)，否则 None（防 0/0 伪装）。"""
    if denominator and denominator > 0:
        return round(numerator / denominator, 4)
    return None


def _state_ts(v):
    """STATE created/updated 的 ISO 时间戳 → epoch 秒；不可解析返回 None。"""
    if not isinstance(v, str):
        return None
    from datetime import datetime, timezone
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _active_wait(samples):
    """由 (lead, active) 样本对计算 wait/efficiency；缺任一侧的条目不计。"""
    waits, effs = [], []
    for lead, active in samples:
        if lead is None or active is None:
            continue
        waits.append(max(0.0, lead - active))
        effs.append(round(active / lead, 4) if lead > 0 else None)
    return [w for w in waits if w is not None], [e for e in effs if e is not None]


def outcome_layer(records=(), state_specs=(), alerts=None) -> dict:
    """结果层字段（按臂分桶 + 项目级流字段），缺失即 null。

    输出形状：``{"<arm>": {lead_time, rework_rate, defect_ratio,
    innovation_ratio, autonomous_completion_rate, flow_time_active,
    flow_time_wait, flow_efficiency}, ..., "flow_wip": int|null,
    "flow_distribution": {...}|null, "coverage": {...}}``。臂桶键与
    aggregate_metrics 一致（记录 arm 字段；缺臂标签的记录按 instance_id
    判 swe-baseline，否则 unknown）；flow_wip / flow_distribution 为
    STATE 级项目字段（无 STATE 来源即 null）。
    """
    records = list(records)
    state_specs = list(state_specs)
    by_arm: dict[str, list] = {}
    for r in records:
        arm = r.get("arm") or ("swe-baseline" if r.get("instance_id") else "unknown")
        by_arm.setdefault(str(arm), []).append(r)
    # STATE 条目合成 archive 臂（回填场景运行记录缺位，结果层字段从 STATE
    # 快照得出；消融场景 STATE 缺位、臂桶只来自运行记录，两来源窗口不重叠）
    if state_specs:
        by_arm.setdefault("archive", []).extend(state_specs)

    coverage: dict[str, float] = {}

    def cov(key, n_ok, n_total):
        coverage[key] = round(n_ok / n_total, 4) if n_total else 0.0

    n_sources = len(records) + len(state_specs)
    out: dict = {}
    total_lt = total_waits = total_effs = 0
    total_rework_num = total_rework_den = 0
    total_types: list[str] = []
    total_feat_tok = total_tok = total_tok_n = 0
    total_terminal = total_auto = 0

    for arm, entries in sorted(by_arm.items()):
        # entries 混合运行记录（verdict/tokens 形态）与 STATE 条目（status 形态）
        rec_like = [e for e in entries if "status" not in e]
        st_like = [e for e in entries if "status" in e]

        lt_vals = [v for v in (_num(e.get("lead_time_seconds")) for e in rec_like)
                   if v is not None]
        for s in st_like:
            c, u = _state_ts(s.get("created")), _state_ts(s.get("updated"))
            if c is not None and u is not None and u >= c:
                lt_vals.append(u - c)
        cov(f"{arm}.lead_time", len(lt_vals), max(len(entries), 1))
        total_lt += len(lt_vals)

        rounds_vals = [v for v in (_num(e.get("rounds")) for e in rec_like)
                       if v is not None and v > 0]
        st_rounds = [v for v in (_num(s.get("_impl_run_budget_used"))
                                 for s in st_like) if v is not None and v > 0]
        all_rounds = rounds_vals + st_rounds
        rw_num = sum(max(0, int(v) - 1) for v in all_rounds)
        total_rework_num += rw_num
        total_rework_den += sum(all_rounds)

        types = []
        for e in rec_like:
            t = e.get("spec_type") or spec_type(e.get("spec"))
            if t:
                types.append(t)
        for s in st_like:
            types.append(spec_type(s.get("name")))
        total_types.extend(types)
        feat_tok = tok_sum = tok_n = 0
        for e in rec_like:
            t = _num(_token_total(e))
            if t is None:
                continue
            tok_n += 1
            tok_sum += t
            if (e.get("spec_type") or spec_type(e.get("spec"))) == "feature":
                feat_tok += t
        for s in st_like:
            tin, tout = _num(s.get("_tokens_in")), _num(s.get("_tokens_out"))
            if tin is None and tout is None:
                continue
            tok_n += 1
            tok_sum += (tin or 0) + (tout or 0)
            if spec_type(s.get("name")) == "feature":
                feat_tok += (tin or 0) + (tout or 0)
        total_feat_tok += feat_tok
        total_tok += tok_sum
        total_tok_n += tok_n

        n_terminal = n_auto = 0
        for e in rec_like:
            v = e.get("verdict")
            if v not in ("pass", "fail") or str(v).startswith("infra"):
                continue
            n_terminal += 1
            if _is_autonomous(e.get("error"), e.get("spec"), alerts):
                n_auto += 1
        for s in st_like:
            if str(s.get("status") or "") not in TERMINAL_STATUSES:
                continue
            n_terminal += 1
            if _is_autonomous(s.get("error"), s.get("name"), alerts):
                n_auto += 1
        total_terminal += n_terminal
        total_auto += n_auto

        pairs = [(_num(e.get("lead_time_seconds")),
                  _num(e.get("active_seconds")) or _num(e.get("wallclock")))
                 for e in rec_like]
        for s in st_like:
            c, u = _state_ts(s.get("created")), _state_ts(s.get("updated"))
            lead = u - c if (c is not None and u is not None and u >= c) else None
            pairs.append((lead, _num(s.get("total_duration"))))
        waits, effs = _active_wait(pairs)
        total_waits += len(waits)
        total_effs += len(effs)
        cov(f"{arm}.flow_time_wait", len(waits), max(len(entries), 1))
        cov(f"{arm}.flow_efficiency", len(effs), max(len(entries), 1))

        out[arm] = {
            "lead_time": dist(lt_vals),
            "rework_rate": _ratio(rw_num, sum(all_rounds)),
            "defect_ratio": _ratio(types.count("fix"), len(types)),
            "innovation_ratio": _ratio(feat_tok, tok_sum),
            "autonomous_completion_rate": _ratio(n_auto, n_terminal),
            "flow_time_active": dist(p[1] for p in pairs),
            "flow_time_wait": dist(waits),
            "flow_efficiency": dist(effs),
        }

    cov("lead_time", total_lt, max(n_sources, 1))
    cov("rework_rate", 1 if total_rework_den else 0, 1)
    cov("defect_ratio", len(total_types), max(n_sources, 1))
    cov("innovation_ratio", total_tok_n, max(n_sources, 1))
    cov("autonomous_completion_rate", total_terminal, max(n_sources, 1))

    non_terminal = sum(1 for s in state_specs
                       if str(s.get("status") or "") not in TERMINAL_STATUSES)
    out["flow_wip"] = non_terminal if state_specs else None
    flow_dist = {t: total_types.count(t)
                 for t in ("feature", "fix", "evo", "other") if t in total_types}
    out["flow_distribution"] = flow_dist or None
    out["coverage"] = coverage
    return out


def _is_autonomous(error, spec_name, alerts) -> bool:
    """无人工触点判定：error 为空 且 SPEC 未关联 admin_alerts 告警。"""
    if error not in (None, ""):
        return False
    if alerts and spec_name and str(spec_name) in alerts:
        return False
    return True


def _token_total(rec) -> float | None:
    t = rec.get("tokens") or {}
    if not isinstance(t, dict):
        return None
    i, o = t.get("in"), t.get("out")
    if isinstance(i, (int, float)) or isinstance(o, (int, float)):
        return int(i or 0) + int(o or 0)
    return None


def v3_sections(records=(), state_specs=(), alerts=None) -> dict:
    """组装 v3 输出四段：outcome_layer / product_layer / guardrails / diagnostics。

    product_layer 与 diagnostics 为 schema 占位、值恒 null（design D5：
    产品层 ← L2 隐藏测试与静态分析，诊断层 ← add-diagnostics-aggregation，
    均由后续 SPEC 接通）。
    """
    return {
        "schema_version": SCHEMA_VERSION,
        "outcome_layer": outcome_layer(records, state_specs, alerts),
        "product_layer": {
            "functional_suitability": None,
            "reliability": None,
            "performance_efficiency": None,
            "security": None,
            "maintainability": None,
            "status": "P1 接通（L2 隐藏测试与静态分析，design D5）",
        },
        "guardrails": guardrails(records),
        "diagnostics": {
            "dora_four_keys": None,
            "flow_five_metrics": None,
            "tokenomics_stage_attribution": None,
            "harness_tax": None,
            "gate_hit_rates": None,
            "flaky_rate": None,
            "mutation_kill_rate": None,
            "coverage": None,
            "status": "P1 接通（add-diagnostics-aggregation，design D5）",
        },
    }
    # 任务 1.3 实现 guardrails 后本组装器方可调用（guardrails 在 1.3 落位）
