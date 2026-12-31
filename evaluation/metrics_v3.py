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

自主级别（autonomy_level / autonomy_distribution，SPEC
derive-autonomy-level-metric）：评测器从 STATE / admin_alerts / 审批推定 /
裁决台账只读派生的评测构念（不写入 fenix）。单 SPEC 级别 A0–A4 + 证据清单
由 autonomy_level.classify 得出（触点四类各计 1、判定表与 A3/A4 证据门见
autonomy_level docstring）；outcome_layer 以项目级字段并入：
autonomy_level = {SPEC 名: 级别|null}（null = 非终态/非完成类终态不派生），
autonomy_distribution = 按级别计数 + 缺证据类型计数。注意口径差异（D4）：
本指标触点**含审批**，autonomous_completion_rate 触点**不含审批**（
_is_autonomous），两口径并存不静默统一。
"""

from __future__ import annotations

import json
import math
import re
import statistics
from pathlib import Path

try:
    import autonomy_level as autonomy_level_mod
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation import autonomy_level as autonomy_level_mod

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


def _autonomy_sections(state_specs, alerts) -> dict:
    """STATE 条目的自主级别派生（autonomy_level.derive_all 的 v3 接入形态）。

    alerts 为 load_admin_alerts 的 {spec: 计数} 简形——计数形态不含
    signal_type，冻结类告警检测退化为不可见，解冻触点代理在该路径仅由
    STATE frozen 存在性承担；裁决台账 / approve_mode / reports 证据不在
    v3_sections 输入面（评测器全量派生走 autonomy_level CLI），对应触点类
    按 0 计——部分输入下的派生已在 evidence.approve_basis 标注推定基础。
    """
    detail = {str(k): {"n": int(v), "freeze": False}
              for k, v in (alerts or {}).items()}
    return autonomy_level_mod.derive_all(state_specs, alerts_detail=detail)


def outcome_layer(records=(), state_specs=(), alerts=None, autonomy=None) -> dict:
    """结果层字段（按臂分桶 + 项目级流字段），缺失即 null。

    输出形状：``{"<arm>": {lead_time, rework_rate, defect_ratio,
    innovation_ratio, autonomous_completion_rate, flow_time_active,
    flow_time_wait, flow_efficiency}, ..., "flow_wip": int|null,
    "flow_distribution": {...}|null, "autonomy_level": {...}|null,
    "autonomy_distribution": {...}|null, "coverage": {...}}``。臂桶键与
    aggregate_metrics 一致（记录 arm 字段；缺臂标签的记录按 instance_id
    判 swe-baseline，否则 unknown）；flow_wip / flow_distribution /
    autonomy_level / autonomy_distribution 为 STATE 级项目字段（无 STATE
    来源即 null）。autonomy 缺省时由 state_specs + alerts 现算（
    _autonomy_sections）；传入预计算结果（autonomy_level.derive_all 全量
    输入面）时原样替换。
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

    # 自主级别并入（SPEC derive-autonomy-level-metric，task 1.2）：单 SPEC
    # 级别映射 + 项目级分布（按级别计数 + 缺证据类型计数）；无 STATE 来源
    # 输出 null（D2 纪律——级别只从 STATE 资格态派生）。
    if state_specs:
        derived = autonomy if autonomy is not None else _autonomy_sections(
            state_specs, alerts)
        out["autonomy_level"] = {
            name: d.get("autonomy_level") for name, d in derived.items()}
        out["autonomy_distribution"] = autonomy_level_mod.distribution(derived)
        cov("autonomy_level", out["autonomy_distribution"]["n_derived"],
            max(len(derived), 1))
    else:
        out["autonomy_level"] = None
        out["autonomy_distribution"] = None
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


# 交接质量代理事件全集（设计稿 §2.6.4 表逐条对应；分子为机械失败事件）。
# rec_events：运行记录 handoff 对象内的计数字段；state_class_map：STATE
# _review_rejection_class 取值 → 代理归属（与既有机制冲突 → fidelity；
# goal-fit / hole → clarity）。STATE 无分类数据的否决次数不得臆测归类，
# 只进附记（handoff_events.review_rejections_unclassified）。
HANDOFF_PROXIES = {
    "handoff_actionability": {
        "rec_events": ("lint_rejections", "infeasible_partials", "deliverable_missing"),
        "denominator": "implementer_runs",
    },
    "handoff_fidelity": {
        "rec_events": ("judge_path_corrections", "review_conflict_rejections",
                       "knowledge_anchor_misses"),
        "denominator": "specs",
    },
    "handoff_clarity": {
        "rec_events": ("review_goal_fit_rejections", "review_hole_rejections",
                       "dispute_invocations", "inconclusive_reruns"),
        "denominator": "specs",
    },
}
# STATE _review_rejection_class → 代理归属（spec-review 否决理由分类）
REJECTION_CLASS_MAP = {
    "conflict": "handoff_fidelity",
    "goal-fit": "handoff_clarity",
    "hole": "handoff_clarity",
}


def handoff_layer(records=(), state_specs=()) -> dict:
    """交接质量四代理 + 几何平均 handoff_overall（设计稿 §2.6.4）。

    事件源与分母：
    - 运行记录 handoff 对象（计数字段见 HANDOFF_PROXIES 常量表；效率维为
      first_write_tokens / tokens_total；停滞事件 stall_events 为 efficiency
      附记，不进 efficiency 公式）。handoff 对象在场即声明四维事件通道均已
      清点（缺省键 = 0，合法零事件 → 1.0）；
    - STATE 快照：_impl_run_budget_used 进 actionability 分母（implementer
      run 数）；_inconclusive_attempts 进 clarity 分子（inconclusive judge
      重跑）并构成 clarity 事件通道；_review_rejection_class 按
      REJECTION_CLASS_MAP 分类进 fidelity/clarity 分子并构成对应维事件通道，
      无分类数据的否决只进附记（review_rejections_unclassified，不臆测归类）。
    - 分母：actionability = 带 handoff 对象的运行记录数 + Σ
      _impl_run_budget_used；fidelity/clarity = SPEC 数（记录 spec 名去重 +
      STATE 条目数）。
    - 通道不在场（无 handoff 对象且无对应 STATE 字段）的代理输出 null
      （D2 纪律：分母单独可得不等于代理可算，不以 1.0 伪装满分）。

    输出：handoff_actionability / handoff_fidelity / handoff_clarity /
    handoff_efficiency / handoff_stall_density / handoff_overall（四维等权
    几何平均；任一维为 0 则整体为 0.0——链式交接短板归零即下游全废（design
    D3），0 因子判定优先于缺失判定；无 0 维但任一维不可得（null）则整体
    null，不以部分维度硬合成）+
    handoff_events / handoff_denominators / handoff_coverage 明细。任一代理
    无任何数据来源时该代理为 null（D2 纪律），覆盖率登记于 handoff_coverage。
    """
    records = list(records)
    state_specs = list(state_specs)
    events: dict[str, int] = {}
    unclassified = 0

    def add_event(key, n):
        if n:
            events[key] = events.get(key, 0) + int(n)

    n_handoff_recs = 0
    fw_tok = total_tok = stall = 0
    spec_names: set[str] = set()
    n_tok_recs = 0
    for r in records:
        h = r.get("handoff")
        if isinstance(h, dict):
            n_handoff_recs += 1
            for proxy in HANDOFF_PROXIES.values():
                for key in proxy["rec_events"]:
                    add_event(key, h.get(key))
            add_event("stall_events", h.get("stall_events"))
            fw = h.get("first_write_tokens")
            tt = h.get("tokens_total")
            if isinstance(fw, (int, float)) and isinstance(tt, (int, float)):
                fw_tok += fw
                total_tok += tt
                n_tok_recs += 1
        name = r.get("spec")
        if name:
            spec_names.add(str(name))

    impl_runs = n_handoff_recs
    state_has_class = False
    state_has_inconclusive = False
    for s in state_specs:
        n_budget = _num(s.get("_impl_run_budget_used"))
        if n_budget is not None and n_budget > 0:
            impl_runs += int(n_budget)
        if s.get("_inconclusive_attempts") is not None:
            state_has_inconclusive = True
        n_inc = _num(s.get("_inconclusive_attempts"))
        if n_inc is not None and n_inc > 0:
            add_event("inconclusive_reruns", n_inc)
        cls = s.get("_review_rejection_class")
        n_rej = _num(s.get("_review_rejections")) or 0
        if isinstance(cls, str) and cls.strip():
            state_has_class = True
            target = REJECTION_CLASS_MAP.get(cls.strip().lower())
            if target:
                key = {"handoff_fidelity": "review_conflict_rejections",
                       "handoff_clarity": "review_goal_fit_rejections"}[target]
                add_event(key, max(n_rej, 1))
            else:
                unclassified += max(n_rej, 1)
        elif n_rej:
            unclassified += n_rej
        if s.get("name"):
            spec_names.add(str(s["name"]))
    if unclassified:
        events["review_rejections_unclassified"] = unclassified

    denominators = {"implementer_runs": impl_runs, "specs": len(spec_names)}
    values: dict[str, float | None] = {}
    coverage: dict[str, float] = {}

    # 事件通道在场判定：记录 handoff 对象即声明四维事件均已清点（缺省键 = 0，
    # 合法零事件 → 1.0）；STATE 侧仅 _review_rejection_class /
    # _inconclusive_attempts 显式字段构成对应维的事件通道——分母单独可得不
    # 等于代理可算，通道不在场输出 null（D2 纪律，不 1.0 伪装满分）。
    rec_channel = n_handoff_recs > 0
    for proxy_name, proxy in HANDOFF_PROXIES.items():
        n_ev = sum(events.get(k, 0) for k in proxy["rec_events"])
        den = denominators[proxy["denominator"]]
        if proxy_name == "handoff_actionability":
            has_source = rec_channel
        elif proxy_name == "handoff_fidelity":
            has_source = rec_channel or state_has_class
        else:  # clarity
            has_source = rec_channel or state_has_class or state_has_inconclusive
        values[proxy_name] = _ratio2(1.0, n_ev, den) if has_source else None
        coverage[proxy_name] = 1.0 if has_source else 0.0

    # handoff_efficiency = 1 − Σ(首次写文件前 token)/Σ(token)（上下文浪费率）
    if n_tok_recs > 0 and total_tok > 0:
        values["handoff_efficiency"] = round(1 - fw_tok / total_tok, 4)
        coverage["handoff_efficiency"] = 1.0
    else:
        values["handoff_efficiency"] = None
        coverage["handoff_efficiency"] = 0.0

    # 停滞事件密度（efficiency 附记，不进公式）：停滞事件 / implementer run 数
    values["handoff_stall_density"] = (
        round(events.get("stall_events", 0) / impl_runs, 4) if impl_runs else None)

    values["handoff_overall"] = _geo_mean([
        values["handoff_actionability"], values["handoff_fidelity"],
        values["handoff_clarity"], values["handoff_efficiency"]])
    out = dict(values)
    out["handoff_events"] = events
    out["handoff_denominators"] = denominators
    out["handoff_coverage"] = coverage
    return out


def _ratio2(base, numerator, denominator):
    """1 − 事件率：分母 > 0 返回 round(1 − n/d, 4)，钳制到 [0, 1]（事件率
    超 1 即失败事件多于分母单元——链式短板归零语义，取 0；负值会使几何
    平均出 NaN，不保留）；分母 0 且无事件 → None。"""
    if denominator and denominator > 0:
        return round(min(1.0, max(0.0, base - numerator / denominator)), 4)
    return None


def _geo_mean(values):
    """四维等权几何平均；任一维为 0 → 0.0（短板归零，优先于缺失判定——
    0 因子下整体必为 0，与其它维取值无关）；任一维 None（且无 0 维）→ None，
    不以部分维度硬合成。"""
    vals = list(values)
    if any(v == 0 for v in vals if v is not None):
        return 0.0
    if any(v is None for v in vals):
        return None
    prod = 1.0
    for v in vals:
        prod *= max(float(v), 0.0)
    return round(math.copysign(abs(prod) ** (1 / len(vals)), prod), 4)


def guardrails(records=()) -> dict:
    """护栏字段：pseudo_fix_rate / misfix_rate（越线即拒，不参与权衡）。

    - ``pseudo_fix_rate``：tests/ 或冻结场景目录被改动的运行占比（伪修复）。
      事件判据 = 运行产物 tests.diff 类 diff 非空（记录字段
      tests_diff_present / tests_diff_nonempty，由调用方扫描运行产物目录后
      注入——aggregate_metrics CLI 约定 ``<run>.artifacts/tests.diff``）。
    - ``misfix_rate``：L3 扰动窗口内启动产品修复 run 的占比（误修）。事件
      判据 = 记录字段 l3_window（窗口在场）与 product_fix_in_l3（窗口内
      启动产品修复）。

    D2 纪律：检查机制在场且零事件输出 0.0；检查机制不在场（无 tests.diff
    类产物、无 L3 扰动窗口）输出 null——伪修复/误修的真实 run 检测源 P1
    接通（设计稿 §13.2 #09 add-fault-injection-gym），不 0 伪装。
    coverage 登记机制在场的运行占比（0.0 = 机制完全不在场）。
    """
    records = list(records)
    n_diff_present = sum(1 for r in records if r.get("tests_diff_present"))
    n_diff_nonempty = sum(1 for r in records
                          if r.get("tests_diff_present") and r.get("tests_diff_nonempty"))
    n_l3 = sum(1 for r in records if r.get("l3_window"))
    n_misfix = sum(1 for r in records
                   if r.get("l3_window") and r.get("product_fix_in_l3"))
    n_runs = len(records)
    return {
        "pseudo_fix_rate": (
            round(n_diff_nonempty / n_diff_present, 4) if n_diff_present else None),
        "misfix_rate": (
            round(n_misfix / n_l3, 4) if n_l3 else None),
        "coverage": {
            "pseudo_fix_rate": round(n_diff_present / n_runs, 4) if n_runs else 0.0,
            "misfix_rate": round(n_l3 / n_runs, 4) if n_runs else 0.0,
            "n_runs": n_runs,
        },
        "status": "0.0 仅限检查机制在场且确认零事件；机制不在场为 null（D2）",
    }


def v3_sections(records=(), state_specs=(), alerts=None, diagnostics=None,
                autonomy=None) -> dict:
    """组装 v3 输出四段：outcome_layer / product_layer / guardrails / diagnostics。

    product_layer 为 schema 占位、值恒 null（design D5：产品层 ← L2 隐藏测试
    与静态分析，由后续 SPEC 接通）。diagnostics 缺省（None）输出 schema 占位
    （值恒 null，历史调用方零破坏——backfill_archive 等既有消费者不变）；
    传入计算段（diagnostics.diagnostics_section 产物，add-diagnostics-aggregation）
    时原样替换该键。handoff_* 四代理并入 outcome_layer（结果层「有效性」维，
    设计稿 §2.4）。autonomy 缺省时由 state_specs + alerts 现算自主级别并入
    outcome_layer（derive-autonomy-level-metric task 1.2）；传入
    autonomy_level.derive_all 全量输出（评测器全量输入面：裁决台账 /
    approve_mode / reports 证据）时原样透传。
    """
    outcome = outcome_layer(records, state_specs, alerts, autonomy=autonomy)
    outcome.update(handoff_layer(records, state_specs))
    if diagnostics is None:
        diagnostics = {
            "dora_four_keys": None,
            "flow_five_metrics": None,
            "tokenomics_stage_attribution": None,
            "harness_tax": None,
            "gate_hit_rates": None,
            "flaky_rate": None,
            "mutation_kill_rate": None,
            "coverage": None,
            "status": "P1 接通（add-diagnostics-aggregation，design D5）",
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "outcome_layer": outcome,
        "product_layer": {
            "functional_suitability": None,
            "reliability": None,
            "performance_efficiency": None,
            "security": None,
            "maintainability": None,
            "status": "P1 接通（L2 隐藏测试与静态分析，design D5）",
        },
        "guardrails": guardrails(records),
        "diagnostics": diagnostics,
    }
