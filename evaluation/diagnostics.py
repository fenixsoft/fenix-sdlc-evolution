#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diagnostics.py — 诊断层聚合（阶段成本归因 / 组件成本 / 门命中率 / flaky / oracle / 噪声底线）。

SPEC: add-diagnostics-aggregation（评测集设计稿 §13.2 #12，诊断层只解释不裁决）。

输入面（design D4，均可缺省，缺输入对应字段输出 null，绝不 0 伪装——D2 null 纪律）：
- 运行记录列表（aggregate_metrics 同构记录）；
- per-run 转录：runs 目录下 ``<run>.artifacts/runs/*.jsonl``（run_batch
  ``_archive_artifacts`` 归档的沙箱 ``.fenix/runs/*.jsonl`` 尾部转录，本 SPEC
  1.3 新增输入面）。转录事件形态（daemon 契约，测试以 fixture 钉住）：
  ``assistant`` / ``user`` 事件的 ``message.usage`` 携带 ``input_tokens`` /
  ``output_tokens``（仅 input/output 总量，无组件细分）；
- 冻结场景集：rulers 目录（``data/path2/rulers/<spec>/test_scenarios.json`` +
  ``rulers_index.json``，data/path2/freeze_rulers.py 产物）；
- 门事件源：``.fenix/admin_state_history.json``（``{spec: {last_status,
  changes: [[ts, status], …]}}``，晋升计数）、``.fenix/hook_audit.jsonl``
  （hook 执行审计附记）、运行记录 ``daemon_final_status`` / ``blocked_parked``
  （blocked-env 门）、运行记录 ``gates`` 对象（完成度/交付物/零变更门计数，
  handoff 对象同款声明式通道，daemon 写侧 P1 接通）。

字段口径（docs/help/reference/metrics-dictionary.md 同步登记）：
  tokenomics_stage_attribution  车道→阶段映射的 token 归因（按会话/事件
                                agent_type 归入 planning / implementation /
                                verification / review / repair / distillation /
                                evolution / other 八阶段；未识别车道归 other
                                保证 Σ stage = 总量不变式恒成立）；usage 缺失
                                或全 0 → null
  harness_tax                   组件成本：system prompt / 工具定义 / 累积上下文
                                按「相邻调用差分」近似拆分（D2：usage 无组件
                                细分）——fixed_component_est 取全会话输入下界
                                （≈system prompt+工具定义），context_growth_
                                total 取相邻调用输入正增量之和（新增上下文毛额），
                                context_reshare_total 取第 2 轮起输入之和（历史
                                逐轮重发量）；usage 缺失或全 0 → null
  gate_hit_rates                各类门的命中次数与率（declaration_lint /
                                completion / deliverables / zero_change /
                                blocked_env）；事件通道不在场的门类为 null
  flaky_rate                    同格（spec×arm）≥2 次可判定重复运行中 verdict
                                不一致的格占比（= 1 − cell_verdict_agreement）；
                                无重复格 → null
  oracle_strength_dist          冻结场景集断言三档分布（D1 简化版：弱=仅存在
                                性/状态码；中=含具体期望文本；强=json_path+
                                expected / file_content / 多断言组合）；无冻结
                                场景 → null
  noise_floor                   批次噪声底线（同格重复运行离散度：retention/
                                rounds/wallclock 组内 SD + 组间 SD，公式单源复
                                用 repeatability.analyze）；无重复格 → null

dora_four_keys / flow_five_metrics 不在本段重复接（outcome_layer 已承载
lead_time 与 flow_*，design D3）；mutation_kill_rate / coverage 依赖
add-fault-injection-gym 的 L3 机制，保持 null——段内 status 注明各自来源 SPEC。

退出码：0 = 产出（含缺输入的 null 形态）· 2 = runs 目录不存在。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RULERS = REPO_ROOT / "data" / "path2" / "rulers"

# 车道（agent_type / run id 前缀）→ 阶段映射（设计稿 §2.4 车道词汇；
# 按最长前缀匹配，未识别车道归 other——保证 Σ stage = 总量不变式恒成立）。
STAGE_OF_LANE = {
    "planning": ("planner-plan", "planner", "pm-engine"),
    "implementation": ("implementer", "impl", "fast-track"),
    "verification": ("verifier", "tester"),
    "review": ("planner-judge", "judge", "spec-review", "code-review",
               "self-review", "dispute-judge", "supervision-judge", "arbiter"),
    "repair": ("code-fix", "code-review-fix", "repair"),
    "distillation": ("knowledge-distill",),
    "evolution": ("evolution",),
}
STAGES = ("planning", "implementation", "verification", "review", "repair",
          "distillation", "evolution", "other")

# oracle 三档断言分类表（design D1 简化版）：
# - 强：结构化精确期望（json_path+expected / file_content / json_schema）
# - 弱：仅存在性/状态码（元素在不在、退出码、状态码）
# - 中：其余携带具体期望值的断言（文本/属性/阈值）；无期望值的检查按弱档
STRONG_ASSERTION_TYPES = frozenset({"json_path", "file_content", "json_schema"})
WEAK_ASSERTION_TYPES = frozenset({"element_exists", "element_visible",
                                  "element_not_exist", "element_count",
                                  "status_code", "exit_code"})
ORACLE_TIERS = ("weak", "medium", "strong")

# state history changes 条目上的声明 lint 拒绝标记（读侧契约先行冻结：
# 当前生产写侧仅登记 ready/implementing 迁移，lint 拒绝标记写入点 P1 接通；
# 在场即计分子，不在场 declaration_lint 输出 null，不 0 伪装）。
LINT_REJECTED_MARKERS = frozenset({"lint_rejected", "declaration_lint_rejected",
                                   "promotion_lint_rejected"})

# 运行记录 gates 对象内各门拒绝计数字段（声明式通道，handoff 对象同款约定：
# 对象在场即声明该通道已清点，缺省键 = 0，合法零事件 → 0.0 率）。
GATE_COUNT_KEYS = {
    "declaration_lint": "declaration_lint_rejections",
    "completion": "completion_gate_rejections",
    "deliverables": "deliverable_gate_rejections",
    "zero_change": "zero_change_rejections",
}


def stage_of_lane(lane) -> str:
    """车道名 → 阶段（最长前缀匹配；空/未识别 → other）。"""
    lane = str(lane or "").strip().lower()
    if not lane:
        return "other"
    best_stage, best_len = "other", 0
    for stage, tokens in STAGE_OF_LANE.items():
        for tok in tokens:
            if lane == tok or lane.startswith(tok + "-") or lane.startswith(tok + "_"):
                if len(tok) > best_len:
                    best_stage, best_len = stage, len(tok)
    return best_stage


def lane_from_session_name(name: str) -> str | None:
    """转录文件名（沙箱 run id：``<车道>-<spec>-<ts>[-a1]``）→ 车道名。"""
    for lane in ("planner-plan", "planner-judge", "knowledge-distiller",
                 "knowledge-distill", "code-review-fix", "code-review",
                 "spec-review", "self-review", "dispute-judge",
                 "supervision-judge", "code-fix", "implementer", "verifier",
                 "evolution", "arbiter", "repair", "judge", "impl", "tester"):
        if name.startswith(lane + "-") or name.startswith(lane + "_"):
            return lane
    return None


def parse_transcript(path: Path) -> dict:
    """解析单条 run jsonl 转录 → {lane, calls, cache_read_total}。

    calls 为按文件顺序的逐调用 (input, output, event_lane) 列表：取
    ``assistant`` / ``user`` 事件 ``message.usage`` 的 input/output 总量；
    usage 缺两侧数值的事件不计（不虚构调用）。result / run_metrics 等汇总
    事件不计（避免与会话内逐调用双计）。
    """
    lane = None
    calls: list = []
    cache_read = 0
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return {"lane": None, "calls": [], "cache_read_total": 0}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue
        if lane is None:
            t = ev.get("agent_type") or ev.get("lane")
            if isinstance(t, str) and t.strip():
                lane = t.strip()
        if ev.get("type") in ("assistant", "user"):
            msg = ev.get("message")
            usage = msg.get("usage") if isinstance(msg, dict) else None
            if isinstance(usage, dict):
                it, ot = usage.get("input_tokens"), usage.get("output_tokens")
                if isinstance(it, (int, float)) or isinstance(ot, (int, float)):
                    ev_lane = ev.get("agent_type")
                    calls.append({
                        "in": int(it or 0), "out": int(ot or 0),
                        "lane": (ev_lane.strip() if isinstance(ev_lane, str)
                                 and ev_lane.strip() else None),
                    })
                cr = usage.get("cache_read_input_tokens")
                if isinstance(cr, (int, float)):
                    cache_read += int(cr)
    if lane is None:
        lane = lane_from_session_name(path.stem)
    return {"lane": lane, "calls": calls, "cache_read_total": cache_read}


def collect_transcripts(runs_dir: Path) -> list[dict]:
    """收集 runs 目录下 per-run 转录：``<run>.artifacts/runs/*.jsonl``。"""
    out: list[dict] = []
    if not runs_dir.is_dir():
        return out
    for art in sorted(runs_dir.glob("*.artifacts")):
        tdir = art / "runs"
        if not tdir.is_dir():
            continue
        run_id = art.name[: -len(".artifacts")]
        for p in sorted(tdir.glob("*.jsonl")):
            out.append({"run_id": run_id, "path": p})
    return out


def _has_nonzero_usage(calls) -> bool:
    return any(c["in"] > 0 or c["out"] > 0 for c in calls)


def stage_attribution(sessions: list) -> dict | None:
    """车道→阶段 token 归因（design D4）。

    sessions 为 collect_transcripts 条目（附 parsed 解析结果）。归因粒度：
    会话级（lane → stage）；会话内逐调用携带显式 event_lane 时按调用归
    （fixture/未来事件级细分的容纳面）。未识别车道归 other，保证
    Σ stage_tokens = total 恒成立（不变式，验收场景「和等于总」）。
    usage 缺失或全 0 → None（不 0 伪装）。
    """
    stages = {s: {"in": 0, "out": 0, "total": 0, "sessions": 0} for s in STAGES}
    per_run: dict = {}
    n_runs: dict = {}
    total_in = total_out = n_sessions = 0
    for s in sessions:
        parsed = s.get("parsed") or parse_transcript(s["path"])
        calls = parsed["calls"]
        if not calls or not _has_nonzero_usage(calls):
            continue
        session_stage = stage_of_lane(parsed["lane"])
        run_buckets: dict = {}
        for c in calls:
            stage = stage_of_lane(c.get("lane") or parsed["lane"]) \
                if c.get("lane") else session_stage
            stages[stage]["in"] += c["in"]
            stages[stage]["out"] += c["out"]
            stages[stage]["total"] += c["in"] + c["out"]
            total_in += c["in"]
            total_out += c["out"]
            run_buckets[stage] = run_buckets.get(stage, 0) + c["in"] + c["out"]
        stages[session_stage]["sessions"] += 1
        n_sessions += 1
        rid = str(s.get("run_id") or "?")
        n_runs[rid] = n_runs.get(rid, 0) + 1
        for st, t in run_buckets.items():
            per_run.setdefault(rid, {}).setdefault("stages", {})
            per_run[rid]["stages"][st] = per_run[rid]["stages"].get(st, 0) + t
            per_run[rid]["total"] = per_run[rid].get("total", 0) + t
    if not n_sessions:
        return None
    for rid, d in per_run.items():
        d["sessions"] = n_runs[rid]
    return {
        "stages": {k: v for k, v in stages.items() if v["total"] or v["sessions"]},
        "total_in": total_in,
        "total_out": total_out,
        "total": total_in + total_out,
        "n_sessions": n_sessions,
        "n_transcript_runs": len(per_run),
        "per_run": per_run,
    }


def harness_tax(sessions: list) -> dict | None:
    """组件成本（HarnessTax，design D2 相邻调用差分近似）。

    usage 事件仅 input/output 总量（无组件细分），三组件按下式近似：
    - system_prompt_tool_defs_est：全会话输入下界之和（≈system prompt +
      工具定义等全程恒定部分的保守估计，标注 est）；
    - context_growth_total：相邻调用输入正增量之和（新增上下文毛额，含上轮
      输出与新工具结果）；
    - context_reshare_total：第 2 轮起每次调用输入之和（历史上下文逐轮重发
      量，harness 税主体）。
    usage 缺失或全 0 → None（与阶段归因同一判据，design D4）。
    """
    n_sessions = n_calls = 0
    input_total = output_total = cache_read = 0
    fixed_est = growth_total = reshare_total = 0
    for s in sessions:
        parsed = s.get("parsed") or parse_transcript(s["path"])
        calls = parsed["calls"]
        if not calls or not _has_nonzero_usage(calls):
            continue
        inputs = [c["in"] for c in calls]
        n_sessions += 1
        n_calls += len(calls)
        input_total += sum(inputs)
        output_total += sum(c["out"] for c in calls)
        cache_read += parsed.get("cache_read_total", 0)
        fixed_est += min(inputs)
        growth_total += sum(max(0, inputs[k] - inputs[k - 1])
                            for k in range(1, len(inputs)))
        reshare_total += sum(inputs[1:])
    if not n_sessions:
        return None
    return {
        "n_sessions": n_sessions,
        "n_calls": n_calls,
        "input_total": input_total,
        "output_total": output_total,
        "system_prompt_tool_defs_est": fixed_est,
        "context_growth_total": growth_total,
        "context_reshare_total": reshare_total,
        "cache_read_total": cache_read,
        "approx": "相邻调用差分近似（design D2：usage 无组件细分；est 为下界估计）",
    }


def classify_scenario(sc: dict) -> str | None:
    """冻结场景 → oracle 三档（D1 简化版）；无断言 → None（不计入分布）。"""
    assertions = [a for a in (sc.get("assertions") or []) if isinstance(a, dict)]
    if not assertions:
        return None
    if len(assertions) >= 2:
        return "strong"  # 多断言组合（design D1）
    a = assertions[0]
    atype = str(a.get("type") or "").strip()
    expected = a.get("expected")
    has_expected = expected is not None and str(expected).strip() != ""
    if atype in STRONG_ASSERTION_TYPES and has_expected:
        return "strong"  # json_path+expected / file_content
    if atype in WEAK_ASSERTION_TYPES:
        return "weak"  # 仅存在性/状态码
    if has_expected:
        return "medium"  # 含具体期望文本/阈值
    return "weak"  # 无期望值的存在性/状态类检查


def oracle_strength_dist(scenarios=None, rulers_dir=None) -> dict | None:
    """冻结场景集 oracle 三档分布；无场景集 → None。

    scenarios 直传场景 dict 列表（测试/上游已装载面）；否则读 rulers_dir
    （freeze_rulers 产物：``<spec>/test_scenarios.json``，有 rulers_index.json
    时只取 ruler_valid 条目）。分布按场景计（场景档 = 其断言的最强档）。
    """
    if scenarios is None:
        scenarios = _load_ruler_scenarios(rulers_dir)
    if not scenarios:
        return None
    dist = {t: 0 for t in ORACLE_TIERS}
    unclassified = 0
    for sc in scenarios:
        if not isinstance(sc, dict):
            continue
        tier = classify_scenario(sc)
        if tier is None:
            unclassified += 1
        else:
            dist[tier] += 1
    n = sum(dist.values())
    if not n:
        return None
    return {
        "weak": dist["weak"],
        "medium": dist["medium"],
        "strong": dist["strong"],
        "unclassified": unclassified,
        "n_scenarios": n + unclassified,
    }


def _load_ruler_scenarios(rulers_dir) -> list:
    if not rulers_dir:
        return []
    root = Path(rulers_dir)
    if not root.is_dir():
        return []
    scenarios: list = []
    index_path = root / "rulers_index.json"
    spec_dirs: list = []
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            index = {}
        for e in index.get("entries") or []:
            if not isinstance(e, dict) or e.get("ruler_valid") is False:
                continue
            name = e.get("name") or e.get("dir")
            if name:
                spec_dirs.append(root / str(name))
    else:
        spec_dirs = sorted(p.parent for p in root.glob("*/test_scenarios.json"))
    for d in spec_dirs:
        f = d / "test_scenarios.json"
        if not f.is_file():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, list):
            scenarios.extend(x for x in data if isinstance(x, dict))
        elif isinstance(data, dict):
            scenarios.extend(x for x in (data.get("scenarios") or [])
                             if isinstance(x, dict))
    return scenarios


def _norm_change(e):
    """state history changes 条目归一：``[ts, status]`` / dict 两形态。"""
    if isinstance(e, (list, tuple)) and len(e) >= 2:
        return {"ts": e[0], "status": e[1], "gate": None}
    if isinstance(e, dict):
        status = e.get("status") or e.get("event") or e.get("to_status")
        gate = e.get("gate")
        return {"ts": e.get("ts") or e.get("time"), "status": status,
                "gate": str(gate).strip() if isinstance(gate, str) else None}
    return None


def _promotions_from_history(state_history) -> int | None:
    """晋升计数：changes 中 status == "ready" 的迁移数（D4 指定分母源）；
    state_history 缺席/无合法形态 → None（通道不在场）。"""
    if not isinstance(state_history, dict):
        return None
    n = 0
    for rec in state_history.values():
        changes = rec.get("changes") if isinstance(rec, dict) else None
        if not isinstance(changes, list):
            continue
        for e in changes:
            c = _norm_change(e)
            if c and str(c["status"] or "").strip() == "ready":
                n += 1
    return n


def _lint_hits_from_history(state_history) -> int | None:
    """声明 lint 拒绝计数：changes 条目带 LINT_REJECTED_MARKERS 标记（status/
    event 值）或 dict 条目 gate == "declaration_lint" 的拒绝事件。无任何标记
    条目 → None（通道不在场，不 0 伪装——生产写侧标记 P1 接通）。"""
    if not isinstance(state_history, dict):
        return None
    n = 0
    seen = False
    for rec in state_history.values():
        changes = rec.get("changes") if isinstance(rec, dict) else None
        if not isinstance(changes, list):
            continue
        for e in changes:
            c = _norm_change(e)
            if not c:
                continue
            marker = str(c["status"] or "").strip().lower()
            is_rejection = marker in LINT_REJECTED_MARKERS or (
                c["gate"] == "declaration_lint" and marker.endswith("rejected"))
            if is_rejection:
                seen = True
                n += 1
    return n if seen else None


def gate_hit_rates(records=(), state_history=None, hook_audit=(),
                   promotions=None, lint_rejections=None) -> dict:
    """各类门的命中次数与率（声明 lint / 完成度 / 交付物 / 零变更 / blocked-env）。

    事件通道（design D4；通道不在场的门类输出 null，不 0 伪装）：
    - declaration_lint：分母 = 晋升计数（显式 promotions 或
      admin_state_history.json changes 的 ready 迁移数）；分子 = 声明 lint
      拒绝（显式 lint_rejections / 运行记录 gates.declaration_lint_rejections /
      changes 条目 lint 拒绝标记——写侧 P1，fixture 契约先行冻结）。两通道
      齐备才出率，任一缺席 → null。
    - completion / deliverables / zero_change：运行记录 ``gates`` 对象声明式
      通道（handoff 对象同款：对象在场即声明已清点，缺省键 = 0 → 0.0 率）；
      分母 = 带 gates 对象的运行数。无任何 gates 对象 → null。
    - blocked_env：分子 = daemon_final_status=blocked 或 blocked_parked 在场
      的运行；分母 = 两字段任一在场的运行（通道在场判据）。通道不在场 → null。
    - hook_failures 附记：hook_audit.jsonl 中 status=failure 的 hook 执行数
      （门侧 hook 失败信号，不计率）。
    """
    records = list(records)
    gated = [r for r in records if isinstance(r.get("gates"), dict)]
    n_gated = len(gated)

    # 晋升分母与 lint 分子（显式入参优先，文件源次之）
    promo = promotions if isinstance(promotions, int) else _promotions_from_history(state_history)
    lint = lint_rejections if isinstance(lint_rejections, int) else None
    if lint is None and any(GATE_COUNT_KEYS["declaration_lint"] in r["gates"]
                            for r in gated):
        lint = sum(int(r["gates"].get(GATE_COUNT_KEYS["declaration_lint"]) or 0)
                   for r in gated)
    if lint is None:
        lint = _lint_hits_from_history(state_history)

    out: dict = {}
    # declaration_lint：两通道齐备才出率
    if promo is not None and lint is not None:
        out["declaration_lint"] = {
            "hits": lint, "total": promo,
            "rate": round(lint / promo, 4) if promo > 0 else None,
        }
    else:
        out["declaration_lint"] = None

    # gates 声明式通道三门（对象在场即清点，缺省键 = 0 → 合法 0.0 率；
    # 键恒在场，无通道输出 null——消费方零键探测）
    for gate, key in GATE_COUNT_KEYS.items():
        if gate == "declaration_lint":
            continue
        if not n_gated:
            out[gate] = None
            continue
        hits = sum(int(r["gates"].get(key) or 0) for r in gated)
        out[gate] = {"hits": hits, "total": n_gated,
                     "rate": round(hits / n_gated, 4) if n_gated else None}

    # blocked-env：运行记录 daemon_final_status / blocked_parked（D4）
    channel = [r for r in records
               if "daemon_final_status" in r or "blocked_parked" in r]
    if channel:
        hits = sum(1 for r in channel
                   if r.get("daemon_final_status") == "blocked"
                   or r.get("blocked_parked"))
        out["blocked_env"] = {
            "hits": hits, "total": len(channel),
            "rate": round(hits / len(channel), 4) if channel else None,
        }
    else:
        out["blocked_env"] = None

    # hook_audit 附记（D4 第三源：hook 执行审计；不计率）
    hook_failures = 0
    for line in hook_audit:
        if isinstance(line, dict) and line.get("status") == "failure":
            hook_failures += 1
    events: dict = {}
    if promo is not None:
        events["promotions"] = promo
    if lint is not None:
        events["lint_rejections"] = lint
    if n_gated:
        events["gated_runs"] = n_gated
    if hook_failures:
        events["hook_failures"] = hook_failures
    out["gate_events"] = events
    out["status"] = (
        "declaration_lint=晋升计数×lint 拒绝标记（写侧 P1）；completion/"
        "deliverables/zero_change=运行记录 gates 对象声明式通道（写侧 P1）；"
        "blocked_env=运行记录 daemon_final_status/blocked_parked；"
        "hook_failures=hook_audit 附记；通道不在场的门类为 null，不 0 伪装")
    return out


def flaky_rate(records) -> float | None:
    """同格重复运行 verdict 不一致格占比（= 1 − cell_verdict_agreement）。

    公式单源复用 repeatability.analyze（懒导入：aggregate_metrics ↔
    repeatability 经此模块无环）。无重复格 → None。
    """
    try:
        from repeatability import analyze
    except ImportError:
        from evaluation.repeatability import analyze
    report = analyze(list(records))
    n = report.get("n_cells_repeated") or 0
    if not n:
        return None
    agreement = report.get("cell_verdict_agreement")
    if agreement is None:
        return None
    return round(1.0 - agreement, 4)


def noise_floor(records) -> dict | None:
    """批次噪声底线（同格重复运行离散度，协议 §5.3 口径）。

    公式单源复用 repeatability.analyze；MDE（可检出最小效应）由报告侧按
    within_sd 与格数推导，本段只落离散度底线。无重复格 → None。
    """
    try:
        from repeatability import analyze
    except ImportError:
        from evaluation.repeatability import analyze
    report = analyze(list(records))
    if not (report.get("n_cells_repeated") or 0):
        return None
    return {
        "n_cells_repeated": report.get("n_cells_repeated"),
        "retention_within_sd": report.get("retention_within_sd"),
        "retention_between_sd": report.get("retention_between_sd"),
        "rounds_within_sd": report.get("rounds_within_sd"),
        "wallclock_within_sd": report.get("wallclock_within_sd"),
    }


def diagnostics_section(records=(), runs_dir=None, rulers_dir=None,
                        state_history=None, hook_audit=()) -> dict:
    """组装诊断层段（metrics v3 ``diagnostics`` 段形态，design D3 十键）。

    缺输入的字段为 null（不 0 伪装）；dora_four_keys / flow_five_metrics /
    mutation_kill_rate / coverage 恒 null，段内 status 注明各自来源 SPEC。
    """
    records = list(records)
    sessions = []
    if runs_dir is not None:
        for t in collect_transcripts(Path(runs_dir)):
            sessions.append({**t, "parsed": parse_transcript(t["path"])})
    return {
        "dora_four_keys": None,
        "flow_five_metrics": None,
        "tokenomics_stage_attribution": stage_attribution(sessions),
        "harness_tax": harness_tax(sessions),
        "gate_hit_rates": gate_hit_rates(records, state_history, hook_audit),
        "flaky_rate": flaky_rate(records),
        "oracle_strength_dist": oracle_strength_dist(rulers_dir=rulers_dir),
        "noise_floor": noise_floor(records),
        "mutation_kill_rate": None,
        "coverage": None,
        "status": (
            "P1 接通（add-diagnostics-aggregation）："
            "tokenomics_stage_attribution/harness_tax ← <run>.artifacts/runs/ "
            "转录 usage；gate_hit_rates ← admin_state_history + 运行记录 + "
            "hook_audit；flaky_rate/noise_floor ← 同格重复运行；"
            "oracle_strength_dist ← 冻结场景集。"
            "dora_four_keys/flow_five_metrics 由 outcome_layer 承载"
            "（lead_time 与 flow_* 已在结果层，不重复接，design D3）；"
            "mutation_kill_rate/coverage ← add-fault-injection-gym 的 L3 机制"
            "（保持 null）"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="诊断层聚合（阶段归因/组件成本/门命中率/flaky/oracle/噪声底线）")
    ap.add_argument("--runs", required=True, help="运行记录目录（含 <run>.artifacts/runs/ 转录）")
    ap.add_argument("--out", required=True, help="输出 diagnostics JSON 路径")
    ap.add_argument("--rulers", default=None,
                    help="冻结场景集目录（不传 → oracle null；真实批次由 "
                         "run_batch 报告链显式传入）")
    ap.add_argument("--state-history", default=None,
                    help="可选 .fenix/admin_state_history.json（晋升计数/lint 拒绝标记）")
    ap.add_argument("--hook-audit", default=None,
                    help="可选 .fenix/hook_audit.jsonl（hook 失败附记）")
    args = ap.parse_args(argv)

    runs_dir = Path(args.runs)
    try:
        from aggregate_metrics import load_runs
    except ImportError:
        from evaluation.aggregate_metrics import load_runs
    records = load_runs(runs_dir)

    state_history = None
    if args.state_history:
        try:
            state_history = json.loads(
                Path(args.state_history).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"警告: state history 不可读（对应门类通道按缺席处理）: {e}",
                  file=sys.stderr)
    hook_audit = []
    if args.hook_audit:
        for line in Path(args.hook_audit).read_text(
                encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                hook_audit.append(obj)

    rulers_dir = args.rulers
    section = diagnostics_section(records, runs_dir=runs_dir,
                                  rulers_dir=rulers_dir,
                                  state_history=state_history,
                                  hook_audit=hook_audit)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(section, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    summary = {
        "out": str(out),
        "n_runs": len(records),
        "n_transcript_sessions": (section["tokenomics_stage_attribution"] or {})
        .get("n_sessions", 0),
        "oracle": bool(section["oracle_strength_dist"]),
        "flaky_rate": section["flaky_rate"],
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
