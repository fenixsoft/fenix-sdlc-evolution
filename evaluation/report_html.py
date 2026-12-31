#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_html.py — 评测批次静态观测报告渲染器（v0）。

SPEC: add-eval-observability-report（评测集程序 §13.2 清单交付单元）。

输入：
  --metrics <metrics.json>   aggregate_metrics.py 输出（v2.1 与 v3 schema 容错；
                             schema 版本从文件 ``schema_version`` 字段读取，缺省 v2.1）
  --runs <runs 目录>          运行记录 JSON（aggregate 口径；目录缺失/为空时表格
                             与抽屉为空、其余区块照常渲染，不判错）
输出：
  --out <report.html>        纯 HTML+CSS 单文件（零 JS、零动画；交互只用
                             ``<details>``，D1 纯静态）

区块集（设计稿 §12.3 v0 集；v3 发布门面板随 add-canary-release-gate 交付，
§13.4.6 观测面增量口径）：
  顶栏     项目 / 批次 / 臂徽标 / schema 分辨率徽标 / 数据新鲜度
  护栏条   伪修复率 / 误修率（v3 ``guardrails``；v2.1 缺段 → 「—」）+
           尺不匹配格数 / 停靠格数（v2.1 period_level 在场即显）
  Core 4   速度 / 有效性 / 质量 / 影响 四卡（多臂逐行并陈，缺口显「—」）
  自主五卡 A0–A4 自主级别五卡（v3 ``outcome_layer.*.autonomy_level`` 接通前
           全部显「—」占位）
  雷达占位 产品层雷达占位区块（v3 ``product_layer`` 恒 null，接通前纯占位）
  发布门   v3 发布门面板（读 ``--gate-report`` 或 reports 根下
           ``gate/*/gate_report.json`` 最新一份；无门报告/字段缺口显「—」）
  臂对照表 行 = 格（spec），列 = 臂 + 配对 CI；单元格 = 首跑 verdict /
           rounds / token
  抽屉     ``<details>`` 内嵌 runs JSON（按 arm 分片；超 ``--max-embed-bytes``
           降级为每格摘要，报告 > 2MB 再降级为无内嵌 JSON）
  诊断折叠 ``<details>`` 归因分布 / 终态分布 / 周期计数 + v3 ``diagnostics`` 段

口径纪律（design D2/D3）：
  null / 缺字段 → 「—」，禁止 0 伪装；数值 tabular-nums；表格为主视图。

配对 CI：臂对照表列头对每臂给 verdict 配对 bootstrap 95% CI（候选臂 −
baseline；无 baseline 或配对格 < 2 时给该臂自身均值 CI；两者皆不可得显
「—」）。复用 bootstrap_ci.paired_bootstrap_ci（种子 42，逐位可复现）。

退出码：0 渲染成功 · 2 输入不可用（metrics 缺失/非法，或降级后仍 > 2MB）。
"""
from __future__ import annotations

import argparse
import html
import json
import statistics
import sys
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
try:
    from aggregate_metrics import is_infra
    from bootstrap_ci import paired_bootstrap_ci
except ImportError:  # 以仓库根为 cwd 运行（README 用法姿态）
    from evaluation.aggregate_metrics import is_infra
    from evaluation.bootstrap_ci import paired_bootstrap_ci

EM_DASH = "—"          # 缺口统一口径：显「—」而非 0（design D3）
MAX_REPORT_BYTES = 2 * 1024 * 1024   # 单文件 < 2MB（design 目标）
EVALUABLE = ("pass", "fail")
AUTONOMY_LEVELS = ("A0", "A1", "A2", "A3", "A4")   # 自主五卡
CORE4 = ("speed", "effectiveness", "quality", "impact")  # Core 4
CORE4_TITLES = {"speed": "速度 Speed", "effectiveness": "有效性 Effectiveness",
                "quality": "质量 Quality", "impact": "影响 Impact"}

CSS = """\
:root { --fg:#1a1f2e; --mut:#6b7280; --line:#e5e7eb; --bg:#f8fafc; --card:#ffffff;
        --pass:#047857; --fail:#b91c1c; --infra:#92400e; --accent:#1d4ed8; }
* { box-sizing:border-box; }
body { margin:0; padding:24px; background:var(--bg); color:var(--fg);
       font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;
       font-variant-numeric:tabular-nums; }   /* D2：数值 tabular-nums */
h1 { font-size:20px; margin:0; }
h2 { font-size:15px; margin:0 0 8px; color:var(--mut); font-weight:600; }
a { color:var(--accent); text-decoration:none; }
.topbar { display:flex; flex-wrap:wrap; align-items:baseline; gap:12px;
          background:var(--card); border:1px solid var(--line); border-radius:8px;
          padding:14px 18px; margin-bottom:16px; }
.topbar .meta { color:var(--mut); font-size:13px; }
.badge { display:inline-block; border:1px solid var(--line); border-radius:999px;
         padding:1px 10px; font-size:12px; background:var(--bg); }
.badge.schema { border-color:var(--accent); color:var(--accent); }
section.panel { background:var(--card); border:1px solid var(--line);
                border-radius:8px; padding:14px 18px; margin-bottom:16px; }
.guardrail { display:flex; flex-wrap:wrap; gap:24px; }
.guardrail .item .v { font-size:18px; font-weight:600; }
.guardrail .item .k { color:var(--mut); font-size:12px; }
.cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; }
.card { background:var(--bg); border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
.card h3 { margin:0 0 6px; font-size:13px; color:var(--mut); font-weight:600; }
.card table { width:100%; border-collapse:collapse; font-size:13px; }
.card td { padding:2px 0; border-top:1px dashed var(--line); }
.card td:first-child { color:var(--mut); }
.card td:last-child { text-align:right; font-weight:600; }
.card.autonomy .lv { font-size:22px; font-weight:700; text-align:center; padding:8px 0 2px; }
.card.autonomy .ev { color:var(--mut); font-size:12px; text-align:center; }
.placeholder { border:1.5px dashed var(--line); border-radius:8px; padding:28px;
               text-align:center; color:var(--mut); }
table.grid { width:100%; border-collapse:collapse; font-size:13px; }
table.grid th, table.grid td { border:1px solid var(--line); padding:6px 8px; text-align:left; }
table.grid thead th { background:var(--bg); }
table.grid tbody tr:nth-child(even) { background:var(--bg); }
td.num, th.num { text-align:right; }
.v-pass { color:var(--pass); font-weight:600; }
.v-fail { color:var(--fail); font-weight:600; }
.v-infra { color:var(--infra); font-weight:600; }
details { border:1px solid var(--line); border-radius:8px; background:var(--card);
          margin-bottom:12px; }
details > summary { cursor:pointer; padding:10px 14px; color:var(--accent);
                    font-size:13px; user-select:none; }
details > .body { padding:0 14px 14px; overflow:auto; }
pre { margin:0; font:12px/1.45 Consolas,monospace; white-space:pre-wrap;
      word-break:break-all; }
.mut { color:var(--mut); }
.note { color:var(--mut); font-size:12px; margin-top:6px; }
"""

_STATUS_DIST = "daemon_final_status_dist"


# ── 口径工具（design D3：null/缺字段 → 「—」） ──────────────────────────────

def fmt(v, nd: int | None = None) -> str:
    """缺口口径渲染：None/缺键/空串 → 「—」；数字千分位（tabular-nums 由 CSS 承担）。"""
    if v is None or v == "":
        return EM_DASH
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, (int, float)):
        if isinstance(v, float) and nd is None:
            v = round(v, 4)
        return f"{v:,}" if nd is None else f"{v:,.{nd}f}"
    return str(v)


def fmt_pct(v, nd: int = 1) -> str:
    """0-1 比例 → 百分数；缺口 → 「—」。"""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return EM_DASH
    return f"{v * 100:.{nd}f}%"


def dig(obj, *path):
    """按路径安全取嵌套字段；任一层缺失/null → None（上游统一显「—」）。"""
    cur = obj
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def esc(v) -> str:
    return html.escape(str(v))


# ── 运行记录装载与格聚合 ────────────────────────────────────────────────────

def load_records(runs_dir: Path | None) -> list:
    """装载运行记录（坏记录跳过 + stderr 警告，与聚合器同一容错纪律）。

    与 aggregate_metrics.load_runs 的差异：目录缺失/无有效记录不判死——
    runs 只是报告的部分数据源，metrics.json 在场即可渲染顶栏/卡/护栏。
    """
    if runs_dir is None or not runs_dir.is_dir():
        return []
    records = []
    for p in sorted(runs_dir.glob("*.json")):
        if ".rejudge." in p.name:
            continue  # 判定器复跑产物，非运行记录形态（与聚合器同口径排除）
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(rec, dict):
                raise ValueError("记录非对象")
            if not isinstance(rec.get("verdict"), str) or not rec["verdict"].strip():
                raise ValueError("缺必填字段: verdict")
            records.append(rec)
        except (OSError, json.JSONDecodeError, ValueError) as e:
            print(f"警告: 跳过 {p.name}（{e}）", file=sys.stderr)
    return records


def cell_key(r: dict) -> str:
    return str(r.get("spec") or r.get("instance_id") or "??")


def arm_of(r: dict) -> str:
    return r.get("arm") or "swe-baseline"


def latest_first_run(records: list) -> dict:
    """格 × 臂 → 首选记录（非 rerun 优先，同格多次取 recorded_at 最新）。"""
    best: dict = {}
    for r in records:
        k = (cell_key(r), arm_of(r))
        cur = best.get(k)
        if cur is None:
            best[k] = r
            continue
        cur_rerun, new_rerun = bool(cur.get("rerun")), bool(r.get("rerun"))
        if cur_rerun and not new_rerun:
            best[k] = r
        elif str(cur.get("recorded_at") or "") <= str(r.get("recorded_at") or ""):
            best[k] = r
    return best


def verdict_class(verdict) -> str:
    if verdict == "pass":
        return "v-pass"
    if verdict == "fail":
        return "v-fail"
    if verdict:
        return "v-infra"
    return ""


def verdict_vector(records: list, arm: str) -> dict:
    """臂 → {格: verdict 0/1 均值}（非 rerun、非 infra、verdict 可判定；与
    bootstrap_ci.paired_vectors 同口径，供配对 CI 列头）。"""
    per: dict = {}
    for r in records:
        if r.get("rerun") or is_infra(r) or r.get("verdict") not in EVALUABLE:
            continue
        if arm_of(r) != arm:
            continue
        per.setdefault(cell_key(r), []).append(1.0 if r["verdict"] == "pass" else 0.0)
    return {sp: statistics.mean(v) for sp, v in per.items()}


def mean_ci(vec: list, b_iters: int, seed: int = 42) -> list | None:
    """单臂均值 bootstrap 95% CI（自身口径；种子固定逐位可复现）。"""
    n = len(vec)
    if n < 2:
        return [round(statistics.mean(vec), 4)] if n == 1 else None
    import random
    rng = random.Random(seed)
    means = []
    for _ in range(b_iters):
        s = 0.0
        for _ in range(n):
            s += vec[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return [round(means[int(0.025 * b_iters)], 4),
            round(means[min(int(0.975 * b_iters), b_iters - 1)], 4)]


def arm_ci_text(records: list, arm: str, arms: list, b_iters: int) -> str:
    """臂对照表列头的配对 CI 文案；不可得 → 「—」。"""
    try:
        base = "baseline" if "baseline" in arms and arm != "baseline" else None
        if base is not None:
            a_vec, b_vec = verdict_vector(records, arm), verdict_vector(records, base)
            specs = sorted(set(a_vec) & set(b_vec))
            if len(specs) >= 2:
                res = paired_bootstrap_ci([a_vec[s] for s in specs],
                                          [b_vec[s] for s in specs], b_iters=b_iters)
                lo, hi = res["ci95"]
                sign = "+" if res["point_estimate"] >= 0 else ""
                return f"配对CI {sign}{fmt_pct(res['point_estimate'])} [{fmt_pct(lo)} {fmt_pct(hi)}]"
        vec = list(verdict_vector(records, arm).values())
        ci = mean_ci(vec, b_iters)
        if ci is None:
            return EM_DASH
        return f"CI95 [{fmt_pct(ci[0])} {fmt_pct(ci[1])}]"
    except Exception as e:  # CI 只增信息不阻断报告
        print(f"警告: 臂 {arm} 配对 CI 计算失败（{e}）", file=sys.stderr)
        return EM_DASH


# ── 区块渲染 ────────────────────────────────────────────────────────────────

def render_topbar(project: str, batch: str, arms: list, schema: str, freshness: str,
                  n_records: int, n_cells: int) -> str:
    arm_badges = " ".join(f'<span class="badge" data-arm-badge="{esc(a)}">{esc(a)}</span>'
                          for a in arms) or f'<span class="mut">{EM_DASH}</span>'
    return f"""<header class="topbar" id="topbar">
  <h1>{esc(project)}</h1>
  <span class="meta">批次 <span data-field="batch">{esc(batch)}</span></span>
  <span class="meta">臂 {arm_badges}</span>
  <span class="badge schema" data-field="schema-badge">{esc(schema)}</span>
  <span class="meta" data-field="cells">{esc(fmt(n_cells))} 格</span>
  <span class="meta" data-field="records">{esc(fmt(n_records))} 条运行记录</span>
  <span class="meta">数据新鲜度 <span data-field="freshness">{esc(freshness)}</span></span>
</header>"""


def render_guardrails(metrics: dict) -> str:
    """护栏条：v3 guardrails 段字段 + v2.1 在场的尺匹配/停靠护栏信号。"""
    items = [
        ("pseudo_fix_rate", "伪修复率 pseudo_fix_rate", fmt_pct(dig(metrics, "guardrails", "pseudo_fix_rate"))),
        ("misfix_rate", "误修率 misfix_rate", fmt_pct(dig(metrics, "guardrails", "misfix_rate"))),
        ("ruler_mismatch", "尺不匹配格数", fmt(dig(metrics, "period_level", "verdict_ruler_mismatch"))),
        ("blocked_parked", "停靠格数 blocked_parked", fmt(dig(metrics, "period_level", "blocked_parked"))),
    ]
    rows = "".join(
        f'<div class="item"><div class="v" data-field="guardrails.{esc(k)}">{esc(v)}</div>'
        f'<div class="k">{esc(t)}</div></div>' for k, t, v in items)
    return f'<section class="panel" id="guardrails"><h2>护栏</h2><div class="guardrail">{rows}</div></section>'


def _card_rows(card_key: str, metrics: dict, records: list, arms: list, fields: list) -> str:
    """卡内行：每臂一行 × 卡内字段列。fields = [(显示名, 字段锚, 提取函数), ...]"""
    out = []
    for arm in arms:
        cells = "".join(f'<td class="num" data-metric="{esc(card_key)}.{esc(fk)}" '
                        f'data-arm="{esc(arm)}">{esc(fn(metrics, arm, records))}</td>'
                        for _, fk, fn in fields)
        out.append(f"<tr><td>{esc(arm)}</td>{cells}</tr>")
    head = "".join(f"<th class='num'>{esc(n)}</th>" for n, _, _ in fields)
    return (f"<table><thead><tr><th>臂</th>{head}</tr></thead>"
            f"<tbody>{''.join(out)}</tbody></table>")


def _speed_cell(metrics, arm, records):
    v = dig(metrics, "spec_level", arm, "wallclock", "median")
    if v is None:
        v = dig(metrics, "outcome_layer", arm, "lead_time", "median")
    return fmt(v) if v is None else f"{fmt(v)} s"


def _rework_cell(metrics, arm, records):
    return fmt(dig(metrics, "spec_level", arm, "rework_loop_tokens", "sum"))


def _fpr_cell(metrics, arm, records):
    return fmt_pct(dig(metrics, "spec_level", arm, "first_pass_rate"))


def _handoff_cell(metrics, arm, records):
    return fmt(dig(metrics, "outcome_layer", arm, "handoff_overall"))


def _retention_cell(metrics, arm, records):
    return fmt_pct(dig(metrics, "spec_level", arm, "scenario_retention_mean"))


def _breaker_cell(metrics, arm, records):
    return fmt_pct(dig(metrics, "spec_level", arm, "breaker_rate"))


def _cost_cell(metrics, arm, records):
    return fmt(dig(metrics, "spec_level", arm, "budget_aligned", "cost_per_pass"))


def _tokens_cell(metrics, arm, records):
    return fmt(dig(metrics, "spec_level", arm, "tokens", "median"))


def render_core4(metrics: dict, records: list, arms: list) -> str:
    spec = [
        ("speed", "中位墙钟 (s)", "wallclock_median", _speed_cell,
         "返工 token 合计", "rework_loop_tokens.sum", _rework_cell),
        ("effectiveness", "首轮通过率", "first_pass_rate", _fpr_cell,
         "交接质量 handoff", "handoff_overall", _handoff_cell),
        ("quality", "场景保持率", "scenario_retention_mean", _retention_cell,
         "熔断率", "breaker_rate", _breaker_cell),
        ("impact", "等通过率成本/token", "cost_per_pass", _cost_cell,
         "token 中位", "tokens_median", _tokens_cell),
    ]
    cards = []
    for key, l1, k1, f1, l2, k2, f2 in spec:
        rows = _card_rows(key, metrics, records, arms,
                          [(l1, k1, f1), (l2, k2, f2)])
        cards.append(f'<div class="card" data-card="{key}"><h3>{CORE4_TITLES[key]}</h3>{rows}</div>')
    return ('<section class="panel" id="core4"><h2>Core 4</h2>'
            f'<div class="cards">{"".join(cards)}</div></section>')


def render_autonomy(metrics: dict, arms: list) -> str:
    """自主五卡 A0–A4：v3 outcome_layer.<arm>.autonomy_level 接通前显「—」。"""
    cards = []
    for lv in AUTONOMY_LEVELS:
        vals = []
        for arm in arms:
            v = dig(metrics, "outcome_layer", arm, "autonomy_level_dist", lv)
            vals.append(f"{esc(arm)} {esc(fmt(v))}")
        inner = "<br>".join(vals) if vals else EM_DASH
        cards.append(
            f'<div class="card autonomy" data-autonomy="{lv}"><h3>{lv}</h3>'
            f'<div class="lv" data-autonomy-level="{lv}">{esc(fmt(dig(metrics, "outcome_layer", "autonomy_level_dist", lv)))}</div>'
            f'<div class="ev">{inner}</div></div>')
    return ('<section class="panel" id="autonomy"><h2>自主级别 A0–A4</h2>'
            f'<div class="cards">{"".join(cards)}</div>'
            '<div class="note">自主级别派生（autonomy_level）接通前显「—」占位。</div></section>')


def render_radar_placeholder() -> str:
    return ('<section class="panel" id="product-radar"><h2>产品层雷达</h2>'
            '<div class="placeholder" data-field="product-layer">产品层指标为 v3 schema 占位'
            '（product_layer 接通前恒 null）——雷达视图待数据接通后呈现。</div></section>')


# ── v3 发布门面板（SPEC add-canary-release-gate 任务 2.3） ──────────────────

GATE_ANCHORS = ("gate.judgment", "gate.candidate", "gate.batch", "gate.generated_at",
                "gate.canary.active_n", "gate.canary.regressed", "gate.canary.retention",
                "gate.replay", "gate.l0", "gate.reasons", "gate.mde")


def load_gate_report(explicit: str | None, metrics_path: Path) -> dict | None:
    """门报告装载：--gate-report 显式路径优先；缺省自动发现
    ``<reports 根>/gate/*/gate_report.json`` 最新一份（generated_at 排序，
    目录名兜底平局）。缺失/损坏 → None（面板缺口显「—」，不判错）。"""
    paths = [Path(explicit)] if explicit else \
        sorted((metrics_path.parent.parent / "gate").glob("*/gate_report.json"))
    best = None
    for p in paths:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            print(f"警告: 门报告读取失败 {p}: {e}", file=sys.stderr)
            continue
        if isinstance(d, dict) and d.get("kind") == "release_gate":
            key = (str(d.get("generated_at") or ""), p.parent.name)
            if best is None or key > best[0]:
                best = (key, d)
    return best[1] if best else None


def render_release_gate(gate: dict | None) -> str:
    """发布门面板（v3 区块）：读最新门报告渲染；无报告或字段缺口一律
    「—」（§5.4 口径纪律，禁 0 伪装）。"""
    if gate is None:
        cells = "".join(f'<td data-field="{a}">{EM_DASH}</td>' for a in GATE_ANCHORS)
        note = ('<div class="note" data-field="gate.absent">尚无门报告'
                '（release_gate.py 产出后自动呈现）。</div>')
        body = (f'<table class="grid" id="gate-table"><tbody><tr>{cells}</tr></tbody></table>'
                f'{note}')
        return (f'<section class="panel" id="release-gate"><h2>发布门 Release Gate</h2>'
                f'{body}</section>')

    def g(*path):
        return dig(gate, *path)

    judgment = str(gate.get("gate") or "").strip()
    cls = "v-pass" if judgment == "pass" else ("v-fail" if judgment == "fail" else "")
    judgment_html = (f'<span class="{cls}" data-field="gate.judgment">'
                     f'{esc(judgment or EM_DASH)}</span>')

    def part(*frag):
        return " · ".join(x for x in frag if x) or EM_DASH

    active_n, covered_n = g("canary", "active_n"), g("canary", "covered_n")
    active_txt = (f"{active_n} / {covered_n}"
                  if isinstance(active_n, int) and isinstance(covered_n, int) else EM_DASH)
    reg_n, reg_allowed = g("canary", "regressed_n"), g("canary", "allowed_regressions")
    regressed_txt = (f"{reg_n}（容许 {reg_allowed}）"
                     if isinstance(reg_n, int) and reg_allowed is not None else EM_DASH)
    mean = g("canary", "retention", "mean")
    mean_txt = (f"{fmt(mean)}（限 {fmt(g('canary', 'retention', 'drop_limit'))}）"
                if isinstance(mean, (int, float)) else EM_DASH)
    rep_month = g("replay", "month")
    rep_n, rep_allowed = g("replay", "regressed_n"), g("replay", "allowed_regressions")
    replay_txt = (part(str(rep_month), f"回归 {rep_n} / 容许 {rep_allowed}")
                  if rep_month or isinstance(rep_n, int) else EM_DASH)
    l0_n, l0_reg = g("l0", "valid_n"), g("l0", "regressed_n")
    l0_allowed = g("l0", "allowed_regressions")
    l0_txt = (part(f"n={l0_n}", f"回归 {l0_reg} / 容许 {l0_allowed}")
              if isinstance(l0_n, int) else EM_DASH)
    reasons = gate.get("reasons")
    reasons_txt = "、".join(str(x) for x in reasons) if reasons else EM_DASH
    mde_verdict, mde_ret = g("mde", "verdict"), g("mde", "retention")
    mde_txt = part(f"保持率 {fmt(mde_ret)}", str(mde_verdict)) if \
        (mde_ret is not None or mde_verdict) else EM_DASH

    cells = "".join([
        f'<td data-field="gate.judgment-cell">{judgment_html}</td>',
        f'<td data-field="gate.candidate">{esc(fmt(gate.get("candidate")))}</td>',
        f'<td data-field="gate.batch">{esc(fmt(gate.get("batch")))}</td>',
        f'<td data-field="gate.generated_at">{esc(fmt(gate.get("generated_at")))}</td>',
        f'<td class="num" data-field="gate.canary.active_n">{esc(active_txt)}</td>',
        f'<td class="num" data-field="gate.canary.regressed">{esc(regressed_txt)}</td>',
        f'<td class="num" data-field="gate.canary.retention">{esc(mean_txt)}</td>',
        f'<td data-field="gate.replay">{esc(replay_txt)}</td>',
        f'<td data-field="gate.l0">{esc(l0_txt)}</td>',
        f'<td data-field="gate.reasons">{esc(reasons_txt)}</td>',
        f'<td data-field="gate.mde">{esc(mde_txt)}</td>',
    ])
    regressed_list = g("canary", "regressed")
    note = ""
    if isinstance(regressed_list, list) and regressed_list:
        shown = "、".join(f"`{c}`" for c in regressed_list[:12])
        note = (f'<div class="note" data-field="gate.canary.regressed-list">'
                f'回归格（{len(regressed_list)}）：{esc(shown)}</div>')
    head = "".join(f"<th>{t}</th>" for t in ("判定", "候选", "门批次", "门报告生成",
                                             "金丝雀 活跃/覆盖", "金丝雀回归（容许）",
                                             "保持率均值（2σ 限）", "replay（月/回归）",
                                             "L0（n/回归）", "fail 原因",
                                             "MDE 可检出效应"))
    body = (f'<table class="grid" id="gate-table"><thead><tr>{head}</tr></thead>'
            f'<tbody><tr>{cells}</tr></tbody></table>{note}')
    return (f'<section class="panel" id="release-gate"><h2>发布门 Release Gate</h2>'
            f'{body}</section>')


def render_arm_table(metrics: dict, records: list, arms: list, b_iters: int) -> str:
    """臂对照表：表体行 = 格（spec）；列头 = 臂 + 配对 CI。"""
    best = latest_first_run(records)
    cells = sorted({k[0] for k in best})
    head = []
    for a in arms:
        ci = arm_ci_text(records, a, arms, b_iters)
        head.append(f'<th data-arm-col="{esc(a)}">{esc(a)}'
                    f'<div class="mut" data-ci="{esc(a)}">{esc(ci)}</div></th>')
    rows = []
    group_of = {}
    for r in records:
        group_of.setdefault(cell_key(r), r.get("group") or EM_DASH)
    for spec in cells:
        tds = []
        for a in arms:
            r = best.get((spec, a))
            if r is None:
                tds.append(f'<td data-cell="{esc(spec)}|{esc(a)}">{EM_DASH}</td>')
                continue
            v = r.get("verdict")
            tok = dig(r, "tokens", "in")
            tok_out = dig(r, "tokens", "out")
            tok_txt = EM_DASH
            if isinstance(tok, (int, float)) and isinstance(tok_out, (int, float)):
                tok_txt = f"{fmt(tok + tok_out)}"
            tds.append(
                f'<td data-cell="{esc(spec)}|{esc(a)}">'
                f'<span class="{verdict_class(v)}" data-verdict="{esc(v or EM_DASH)}">{esc(v or EM_DASH)}</span>'
                f' · r{esc(fmt(r.get("rounds")))} · tok {esc(tok_txt)}</td>')
        rows.append(f'<tr data-cell-row="{esc(spec)}"><td>{esc(spec)}</td>'
                    f'<td>{esc(group_of.get(spec, EM_DASH))}</td>{"".join(tds)}</tr>')
    grid = (f'<table class="grid" id="arm-table"><thead><tr><th>格 (spec)</th><th>组</th>'
            f'{"".join(head)}</tr></thead><tbody id="arm-table-body">'
            f'{"".join(rows) or f"<tr><td colspan={len(arms) + 2}>{EM_DASH}</td></tr>"}'
            f'</tbody></table>')
    return f'<section class="panel" id="arm-compare"><h2>臂对照表</h2>{grid}</section>'


def _arm_summaries(records: list) -> dict:
    """臂 → 每格摘要（降级形态：verdict/rounds/token/墙钟/终态）。"""
    out: dict = {}
    for r in records:
        a = arm_of(r)
        tin = dig(r, "tokens", "in")
        tout = dig(r, "tokens", "out")
        total = (tin + tout) if isinstance(tin, (int, float)) and isinstance(tout, (int, float)) else None
        out.setdefault(a, []).append({
            "spec": cell_key(r), "verdict": r.get("verdict"), "rerun": bool(r.get("rerun")),
            "rounds": r.get("rounds"), "tokens_total": total,
            "wallclock_s": r.get("wallclock"), "daemon_final_status": r.get("daemon_final_status"),
        })
    return out


def render_drawers(records: list, max_embed_bytes: int) -> tuple[str, str]:
    """<details> 抽屉：内嵌 runs JSON 按 arm 分片；超限降级为每格摘要。"""
    by_arm: dict = {}
    for r in records:
        by_arm.setdefault(arm_of(r), []).append(r)
    mode = "full"
    parts = []
    for a in sorted(by_arm):
        payload = json.dumps(by_arm[a], ensure_ascii=False)
        if len(payload.encode("utf-8")) > max_embed_bytes:
            payload = json.dumps(_arm_summaries_by_arm(records).get(a, []), ensure_ascii=False)
            mode = "summary"
        parts.append(f'<details class="drawer" data-drawer="{esc(a)}">'
                     f'<summary>runs JSON · 臂 {esc(a)}（{esc(fmt(len(by_arm[a])))} 条）</summary>'
                     f'<div class="body"><pre data-embed="runs-json:{esc(a)}">{esc(payload)}</pre></div></details>')
    if not parts:
        parts.append(f'<details class="drawer" data-drawer="none"><summary>runs JSON</summary>'
                     f'<div class="body"><pre data-embed="runs-json:none">{EM_DASH}</pre></div></details>')
    return "".join(parts), mode


def _arm_summaries_by_arm(records: list) -> dict:
    return _arm_summaries(records)


def render_diagnostics(metrics: dict, records: list, schema: str) -> str:
    """诊断折叠区：归因分布 / 终态分布 / 周期计数 + v3 diagnostics 段。"""
    lines = []
    spec_level = dig(metrics, "spec_level") or {}
    for arm, m in sorted(spec_level.items()) if isinstance(spec_level, dict) else []:
        attr = m.get("attribution_dist") or {}
        if isinstance(attr, dict) and attr:
            cells = "".join(f"<td>{esc(k)}</td><td class='num'>{esc(fmt(v))}</td>"
                            for k, v in sorted(attr.items()))
            lines.append(f"<h3>归因分布 · {esc(arm)}</h3><table class='grid'>{cells}</table>")
    period = dig(metrics, "period_level")
    if isinstance(period, dict) and period:
        status = period.get(_STATUS_DIST) or {}
        cells = "".join(f"<td>{esc(k)}</td><td class='num'>{esc(fmt(v))}</td>"
                        for k, v in sorted(status.items())) or f"<td>{EM_DASH}</td>"
        counters = "".join(
            f"<tr><td>{esc(k)}</td><td class='num'>{esc(fmt(v))}</td></tr>"
            for k, v in sorted(period.items())
            if k != _STATUS_DIST and not isinstance(v, (dict, list)))
        lines.append(f"<h3>周期计数</h3><table class='grid'>{counters}</table>"
                     f"<h3>daemon 终态分布</h3><table class='grid'>{cells}</table>")
    diag = dig(metrics, "diagnostics")
    if diag is not None:
        lines.append(f"<h3>v3 diagnostics 段</h3><pre>{esc(json.dumps(diag, ensure_ascii=False, indent=2))}</pre>")
    body = "".join(lines) or f"<p class='mut'>{EM_DASH}</p>"
    return (f'<details id="diagnostics"><summary>诊断（归因 / 终态 / 周期计数）</summary>'
            f'<div class="body">{body}</div></details>')


# ── 主流程 ─────────────────────────────────────────────────────────────────

def freshness_text(metrics_path: Path, records: list) -> str:
    """数据新鲜度：运行记录最新 recorded_at（缺失回退 metrics.json mtime）。"""
    ts = [str(r.get("recorded_at")) for r in records if r.get("recorded_at")]
    if ts:
        return f"最新记录 {max(ts)}"
    try:
        m = metrics_path.stat().st_mtime
        return f"metrics 生成于 {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(m))}"
    except OSError:
        return EM_DASH


def render_page(metrics: dict, records: list, args, drawer_mode_note: str = "",
                gate: dict | None = None) -> str:
    schema = str(metrics.get("schema_version") or "v2.1")   # D3：缺省 v2.1
    spec_level = dig(metrics, "spec_level")
    arms = sorted(spec_level.keys()) if isinstance(spec_level, dict) and spec_level else \
        sorted({arm_of(r) for r in records})
    batch = args.batch or (args.metrics_path.parent.name or EM_DASH)
    cells = sorted({cell_key(r) for r in records})
    drawers, mode = render_drawers(records, args.max_embed_bytes)
    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(args.project)} · {esc(batch)} · 评测观测报告</title>
<style>{CSS}</style>
</head>
<body>
{render_topbar(args.project, batch, arms, schema, freshness_text(args.metrics_path, records), len(records), len(cells))}
{render_guardrails(metrics)}
{render_core4(metrics, records, arms)}
{render_autonomy(metrics, arms)}
{render_radar_placeholder()}
{render_release_gate(gate)}
{render_arm_table(metrics, records, arms, args.b_iters)}
{drawers}
{render_diagnostics(metrics, records, schema)}
<p class="note" data-field="drawer-mode">抽屉形态：{esc(mode)} · 纯静态 HTML（零 JS 动画）{esc(drawer_mode_note)}</p>
</body>
</html>"""
    return page


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="评测批次静态观测报告渲染器（纯 HTML+CSS，零 JS）")
    ap.add_argument("--metrics", required=True, help="metrics.json（aggregate_metrics 输出，v2.1/v3 容错）")
    ap.add_argument("--runs", help="运行记录目录（缺省无表格数据，其余区块照常）")
    ap.add_argument("--out", required=True, help="report.html 输出路径")
    ap.add_argument("--project", default="fenixd-eval", help="顶栏项目名")
    ap.add_argument("--batch", help="批次名（缺省取 metrics.json 父目录名）")
    ap.add_argument("--max-embed-bytes", type=int, default=800_000,
                    help="单臂抽屉 JSON 内嵌上限字节（超限降级为每格摘要）")
    ap.add_argument("--b-iters", type=int, default=10_000, help="配对 bootstrap 重采样次数")
    ap.add_argument("--gate-report",
                    help="发布门报告 JSON（缺省自动发现 reports 根下 gate/*/ 最新一份；"
                         "无门报告 → 面板缺口显「—」）")
    args = ap.parse_args(argv)
    args.metrics_path = Path(args.metrics)

    try:
        metrics = json.loads(args.metrics_path.read_text(encoding="utf-8"))
        if not isinstance(metrics, dict):
            raise ValueError("metrics 非对象")
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(f"错误: metrics.json 不可用: {e}", file=sys.stderr)
        return 2
    records = load_records(Path(args.runs) if args.runs else None)
    gate = load_gate_report(args.gate_report, args.metrics_path)

    note = ""
    page = render_page(metrics, records, args, gate=gate)
    # 文件大小护栏：> 2MB 先降抽屉为摘要，再超限去内嵌 JSON，仍超限判错退出
    if len(page.encode("utf-8")) > MAX_REPORT_BYTES:
        args.max_embed_bytes = 0
        page = render_page(metrics, records, args, note="（超 2MB：抽屉已降级为摘要）",
                           gate=gate)
        if len(page.encode("utf-8")) > MAX_REPORT_BYTES:
            print("错误: 降级摘要后报告仍 > 2MB，拒绝产出（放宽 --max-embed-bytes 或分批）",
                  file=sys.stderr)
            return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(json.dumps({"out": str(out), "bytes": out.stat().st_size, "records": len(records),
                      "cells": len({cell_key(r) for r in records}),
                      "schema": str(metrics.get("schema_version") or "v2.1")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
