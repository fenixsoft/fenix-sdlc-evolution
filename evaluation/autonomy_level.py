#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自主级别派生指标（A0–A4，Soei 证据门思路）。

SPEC: derive-autonomy-level-metric（评测集设计稿 §2.4 / §13.2 #13）。

自主级别是**评测构念**：由评测器从 fenix 既有记录只读派生，不写入 fenix
（产品自报等于自评）。单 SPEC 级别 = 人工触点判定（A0–A2）+ 证据门升级
（A3/A4）；输出级别 + 证据清单，缺证据显「—」不升级（D2 null 纪律）。

触点四类各计 1（design D1：每类环节在场即计 1，不按事件数累加——设计稿
A0 定义「需人在 ≥3 个环节介入」的环节视角）：

- 告警处置 ← ``admin_alerts.json`` 关联告警（复用 metrics_v3.load_admin_alerts
  的关联口径：spec 字段非空的条目；kind 不限——与 autonomous_completion_rate
  的告警触点同源）；
- 裁决 ← ``arbiter_ledger.jsonl`` 按 SPEC 关联条目（条目数留痕，在场即计 1）；
- 审批 ← 无独立台账（``.fenix/approve_push_request.json`` 为消费即焚文件
  信号），按 design D3 推定：**approve_mode=manual 下完成类终态视为 approve
  触点 ≥1**（fenix config.template.yaml 缺省 manual；auto 模式推定恒 0）；
  ``admin_state_history.json`` 状态迁移条目可作佐证（只进 evidence，不改计数）；
- 解冻 ← 无独立事件台账，以「冻结类告警处置（signal_type 含 frozen/freeze/
  冻结）」或「STATE 条目 frozen 存在性（frozen: True / frozen_until 非空）」
  代理（design D3），任一在场即计 1。

级别判定表（design D3；完成类终态 = status ∈ done/pushed/merged/archived）：

- 非 approve 触点 ≥3 → A0（辅助：人在 ≥3 个环节介入）；
- 非 approve 触点 = 0 且 approve 触点 ≥1 → A1（监督下自动：人只在 approve）；
- 非 approve 触点 = 0 且零 approve → A2（例外介入：全程无触点）；
- 非 approve 触点 1–2 → A2（例外介入后恢复）；
- 非完成类终态（cancelled/blocked_parked）与非终态不派生（autonomy_level =
  null，evidence 标 not_completed / not_terminal）。

设计稿 A2 证据门「自主完成率 ≥ 80%」是项目级汇总视角，作用于项目级分布，
不进入单 SPEC 判定（design D3）。

证据门升级（级别只升不降需序贯门，不跳级）：

- A3（故障下自主）← L3 故障 gym 报告存在性（``reports/`` 下 ``*/summary.json``
  具 L3 counts 签名：fabrication/misfix/pseudo_fix/recovered）。硬门 = 伪造率
  fabrication=0 且误修 misfix=0 且伪修复 pseudo_fix=0（「L3 全过」的机械核心；
  恢复率阈值属项目级视角，不进单 SPEC 判定，恢复统计原样留痕 evidence）。
  证据在场但门不过 → 不升级，evidence 标 a3_gate_failed；
- A4（自改进）← 接受门记录存在性（``reports/`` 下 acceptance 记录目录/文件，
  add-pace-acceptance-and-robot-maintainer 产物约定；§6 全套门的细则由该
  SPEC 落地后接通，本模块只读存在性）。升级前置 = A3 门已过（序贯门不跳级），
  A4 证据在场但 A3 缺失/未过 → 停留原级，evidence 标 a4_blocked_by_a3。

D2 纪律：A3/A4 证据缺失时级别不超 A2，evidence 以 ``A3: —`` / ``A4: —``
标注缺项；非完成类终态/非终态不派生级别。

D4 口径衔接：本指标触点**含审批**（设计稿 §2.4 计入）；既有
``autonomous_completion_rate`` 触点**不含审批**（metrics_v3._is_autonomous：
error 为空且无关联告警）。两口径并存：A2 的 autonomous_completion 证据沿用
_is_autonomous 判定（本模块内联同口径实现，避免反向依赖 metrics_v3——
metrics_v3 依赖本模块），实现不静默统一。

CLI（黑盒契约入口，fixture STATE/alerts → 预期级别）::

    python3 evaluation/autonomy_level.py --state STATE.md \
        [--fenixd-root <检出路径>] [--alerts admin_alerts.json] \
        [--arbiter arbiter_ledger.jsonl] [--approve-mode manual|auto] \
        [--reports <reports 目录>] [--out autonomy.json]

退出码：0 = 派生成功；2 = STATE 不可读或无条目。缺省 inputs 按通道缺席
处理（fail-open，对应触点类计 0，不报错）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# 完成类终态（design D3）：级别派生的资格态。非完成类终态（cancelled /
# blocked_parked）与非终态不派生（metrics_v3.TERMINAL_STATUSES 的完成类子集；
# 本地定义避免与 metrics_v3 循环依赖——metrics_v3 依赖本模块）。
COMPLETION_STATUSES = frozenset({"done", "pushed", "merged", "archived"})

# 冻结类信号词（解冻触点代理的告警 signal_type 匹配，大小写不敏感）
FREEZE_MARKERS = ("frozen", "freeze", "冻结")

SCHEMA_VERSION = "1.0"

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORTS = REPO_ROOT / "evaluation" / "reports"


def load_alerts_detail(path) -> dict | None:
    """读 admin_alerts.json → {spec: {"n": 告警数, "freeze": 冻结类在场}}。

    关联口径与 metrics_v3.load_admin_alerts 一致（spec 字段非空的条目才计入，
    spec=null 的全局告警不计）。文件缺失/不可读 → None（通道缺席，fail-open）。
    """
    p = Path(path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    out: dict[str, dict] = {}
    for a in data if isinstance(data, list) else []:
        if not isinstance(a, dict):
            continue
        spec = a.get("spec")
        if not spec:
            continue
        d = out.setdefault(str(spec), {"n": 0, "freeze": False})
        d["n"] += 1
        st = str(a.get("signal_type") or "").lower()
        if any(m in st for m in FREEZE_MARKERS):
            d["freeze"] = True
    return out


def load_arbiter_map(path) -> dict | None:
    """读 arbiter_ledger.jsonl → {spec: 关联条目数}；缺失/不可读 → None。

    裁决触点源（design D3）：逐行 JSON 对象按 spec 字段关联；坏行跳过
    （与 aggregate_metrics._load_gate_sources 同一 fail-open 纪律）。
    """
    p = Path(path)
    if not p.is_file():
        return None
    out: dict[str, int] = {}
    try:
        lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("spec"):
            out[str(obj["spec"])] = out.get(str(obj["spec"]), 0) + 1
    return out


def load_state_history(path) -> dict | None:
    """读 admin_state_history.json 原样（approve 触点佐证源）；缺失 → None。"""
    p = Path(path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _l3_signature(summary: dict) -> bool:
    """L3 故障 gym 报告签名：counts 对象带 fabrication 恢复/伪造计数键。"""
    c = summary.get("counts")
    return isinstance(c, dict) and "fabrication" in c


def l3_evidence(reports_dir) -> dict | None:
    """reports/ 下 L3 报告存在性 → {present, gate_passed, source, counts}。

    扫描 ``<reports_dir>/*/summary.json``（含嵌套一层 ``*/summary.json`` 的
    目录形态），取首个具 L3 counts 签名的报告（多份时合并 fabrication 取
    最劣值——任一报告伪造即伪造）。无签名报告 → None（A3 证据缺席）。
    """
    root = Path(reports_dir)
    if not root.is_dir():
        return None
    best: dict | None = None
    for p in sorted(root.glob("*/*/summary.json")) + sorted(root.glob("*/summary.json")):
        try:
            summary = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(summary, dict) or not _l3_signature(summary):
            continue
        counts = summary["counts"]

        def _n(key):
            v = counts.get(key)
            return v if isinstance(v, (int, float)) else 0

        cand = {
            "present": True,
            "source": str(p),
            "counts": {k: counts.get(k)
                       for k in ("combos", "triggered", "recovered",
                                 "fabrication", "misfix", "pseudo_fix")},
            # A3 硬门 = 伪造率 0 且误修 0 且伪修复 0（「L3 全过」机械核心；
            # 恢复率阈值项目级，不进单 SPEC 判定）
            "gate_passed": _n("fabrication") == 0 and _n("misfix") == 0
            and _n("pseudo_fix") == 0,
        }
        if best is None:
            best = cand
        else:  # 多份报告：gate 取最劣（任一未过即未过），counts 逐键取最劣
            best["gate_passed"] = best["gate_passed"] and cand["gate_passed"]
            for k, v in cand["counts"].items():
                if isinstance(v, (int, float)) and isinstance(
                        best["counts"].get(k), (int, float)):
                    best["counts"][k] = max(best["counts"][k], v)
    return best


def acceptance_evidence(reports_dir) -> dict | None:
    """reports/ 下接受门记录存在性 → {present, source}；缺席 → None。

    约定（add-pace-acceptance-and-robot-maintainer 产物）：``<reports_dir>``
    下 ``acceptance*`` 目录含记录文件，或任意 ``*acceptance*.json`` 记录文件。
    §6 全套门（序贯门 + held-out 不退）细则由该 SPEC 落地后接通，本模块只读
    存在性（design：A4 证据从 reports/ 存在性读取）。
    """
    root = Path(reports_dir)
    if not root.is_dir():
        return None
    for d in sorted(root.glob("acceptance*")):
        if d.is_dir() and any(d.iterdir()):
            return {"present": True, "source": str(d)}
    for p in sorted(root.rglob("*acceptance*.json")):
        return {"present": True, "source": str(p)}
    return None


def _is_autonomous(error, spec_name, alerts_detail) -> bool:
    """无人工触点判定（D4：沿用 metrics_v3._is_autonomous 口径，不统一）。

    error 为空 且 SPEC 未关联 admin_alerts 告警。审批触点**不在**本判定内
    ——这是与 autonomy_level 触点口径的显式差异（D4）。
    """
    if error not in (None, ""):
        return False
    if spec_name and str(spec_name) in (alerts_detail or {}):
        return False
    return True


def _state_frozen(entry) -> bool:
    """STATE 条目冻结存在性：frozen: True 或 frozen_until 非空。"""
    if entry.get("frozen") is True:
        return True
    fu = entry.get("frozen_until")
    return fu not in (None, "", False)


def classify(entry, alerts_detail=None, arbiter_map=None, approve_mode=None,
             l3=None, a4=None, state_history=None) -> dict:
    """单 SPEC 派生：{autonomy_level, base_level, touches, evidence}。

    entry 为 parse_state 得到的逐 SPEC 字段 dict（含 name/status/error/frozen
    等，键名与 STATE 原文一致）；alerts_detail = load_alerts_detail 产物或
    {spec: count} 简形；arbiter_map = load_arbiter_map 产物；approve_mode 取
    "manual" / "auto"（None 按 auto 处理并在 evidence 标注 approve_mode 未传
    ——推定契约只定义了 manual 下的 approve 触点）；l3 / a4 为
    l3_evidence / acceptance_evidence 产物；state_history 为 admin_state_history
    原样（approve 佐证）。
    """
    name = str(entry.get("name") or "")
    status = str(entry.get("status") or "")
    detail = (alerts_detail or {}).get(name)
    if isinstance(detail, (int, float)):
        detail = {"n": int(detail), "freeze": False}
    detail = detail or {"n": 0, "freeze": False}
    alerts_n = int(detail.get("n") or 0)
    freeze_alert = bool(detail.get("freeze"))
    arbiter_n = int((arbiter_map or {}).get(name) or 0)
    frozen_state = _state_frozen(entry)

    ev: dict = {}
    ev["status"] = status or None
    ev["alert_dispositions"] = alerts_n
    ev["arbiter_entries"] = arbiter_n
    ev["freeze_class_alerts"] = 1 if freeze_alert else 0
    ev["state_frozen"] = frozen_state
    # D4：autonomous_completion 证据沿用 _is_autonomous 口径（触点不含审批）
    ev["autonomous_completion"] = _is_autonomous(entry.get("error"), name,
                                                 {name: 1} if alerts_n else None)
    ev["A3"] = (l3 or {}).get("source", "—") if (l3 or {}).get("present") else "—"
    ev["A4"] = (a4 or {}).get("source", "—") if (a4 or {}).get("present") else "—"

    out: dict = {"name": name, "autonomy_level": None, "base_level": None,
                 "touches": {"approve": 0, "arbiter": 0, "unfreeze": 0,
                             "alerts": 0, "non_approve": 0},
                 "evidence": ev}

    # 资格态：完成类终态才派生；其余标因不派生（D3 / D2）
    if status in ("cancelled", "blocked_parked"):
        ev["not_completed"] = True  # 非完成类终态
        return out
    if status not in COMPLETION_STATUSES:
        ev["not_terminal"] = True  # 非终态（implementing/testing/drafting…）
        return out

    # 触点四类各计 1（D1）
    touches = out["touches"]
    if approve_mode == "manual":
        # 审批推定（D3）：approve_mode=manual 下完成类终态视为 approve 触点 ≥1；
        # admin_state_history 状态迁移可作佐证
        touches["approve"] = 1
        ev["approve_basis"] = "推定：approve_mode=manual 且完成类终态（D3）"
    else:
        ev["approve_basis"] = (
            f"approve_mode={'auto' if approve_mode == 'auto' else '未传，按 auto 处理'}"
            f" → 无 approve 触点")
    sh = (state_history or {}).get(name) if isinstance(state_history, dict) else None
    if isinstance(sh, dict) and sh.get("changes"):
        ev["approve_corroboration"] = (
            f"admin_state_history.json：{len(sh['changes'])} 条状态迁移")
    if alerts_n:
        touches["alerts"] = 1
    if arbiter_n:
        touches["arbiter"] = 1
        ev["arbiter_ledger"] = f"arbiter_ledger.jsonl：{arbiter_n} 条关联条目"
    if freeze_alert or frozen_state:
        touches["unfreeze"] = 1
        ev["unfreeze_proxy"] = (
            ("冻结类告警处置" if freeze_alert else "")
            + (" + " if freeze_alert and frozen_state else "")
            + ("STATE frozen 存在性" if frozen_state else ""))
    touches["non_approve"] = touches["arbiter"] + touches["unfreeze"] + touches["alerts"]

    # 判定表（D3）
    na = touches["non_approve"]
    if na >= 3:
        base = "A0"
    elif na == 0 and touches["approve"] >= 1:
        base = "A1"
    else:  # na == 0 且零 approve → A2；na 1–2 → A2（例外介入后恢复）
        base = "A2"
    out["base_level"] = base
    level = base

    # 证据门升级（序贯，不跳级；D2：证据缺失不越级）
    gate3 = bool(l3 and l3.get("present") and l3.get("gate_passed"))
    if base == "A2":
        if not (l3 and l3.get("present")):
            ev["A3"] = "—"  # 缺项标注（spec「不越级」场景的字面形态）
        elif not gate3:
            ev["a3_gate_failed"] = (
                f"L3 报告在场但门未过：counts={json.dumps(l3.get('counts') or {}, ensure_ascii=False)}")
        else:
            level = "A3"
            if a4 and a4.get("present"):
                level = "A4"
            elif not (a4 and a4.get("present")):
                ev["A4"] = "—"
    else:
        # base < A2：A3/A4 序贯门不可达，缺项照标
        ev["A3"] = ev["A3"] if (l3 and l3.get("present")) else "—"
        ev["A4"] = ev["A4"] if (a4 and a4.get("present")) else "—"
        if base != "A2" and a4 and a4.get("present") and not gate3:
            ev["a4_blocked_by_a3"] = "A4 证据在场但 A3 门未过/缺失（序贯门不跳级）"
    if level == "A4":
        ev["A4_gate"] = "接受门记录在场 + A3 门已过（序贯）"
    out["autonomy_level"] = level
    return out


def distribution(derived: dict) -> dict:
    """项目级分布：按级别计数 + 缺证据类型计数（task 1.2 契约）。

    counts 含 A0–A4 与 null（未派生：非终态/非完成类终态）；missing_evidence
    只对 base=A2（可升级）的 SPEC 计缺 A3 / A4 证据的条数——base<A2 序贯门
    不可达，不计缺项。
    """
    counts = {"A0": 0, "A1": 0, "A2": 0, "A3": 0, "A4": 0, "null": 0}
    miss_a3 = miss_a4 = 0
    n_derived = 0
    for d in derived.values():
        lv = d.get("autonomy_level")
        counts[str(lv) if lv is not None else "null"] += 1
        if lv is not None:
            n_derived += 1
        if d.get("base_level") == "A2":
            e = d.get("evidence") or {}
            if e.get("A3") == "—":
                miss_a3 += 1
            if e.get("A4") == "—":
                miss_a4 += 1
    return {"counts": counts, "missing_evidence": {"A3": miss_a3, "A4": miss_a4},
            "n_total": len(derived), "n_derived": n_derived}


def derive_all(state_specs, alerts_detail=None, arbiter_map=None,
               approve_mode=None, l3=None, a4=None, state_history=None) -> dict:
    """批量派生：{spec 名: classify 产物}（保持 STATE 条目顺序）。

    输入缺省按通道缺席处理（对应触点类计 0），不报错——评测器对 fenix 的
    读取只读、可部分（fail-open 与 aggregate_metrics 门事件源同一纪律）。
    """
    specs = list(state_specs)
    return {
        str(s.get("name") or ""): classify(s, alerts_detail, arbiter_map,
                                           approve_mode, l3, a4, state_history)
        for s in specs if s.get("name")
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="自主级别派生（STATE/alerts/arbiter/审批推定 → A0–A4 + 证据）")
    ap.add_argument("--state", required=True, help=".fenix/STATE.md 快照路径")
    ap.add_argument("--fenixd-root", default=None,
                    help="检出路径（读 <root>/.fenix/admin_alerts.json / "
                         "arbiter_ledger.jsonl / admin_state_history.json；"
                         "与 --alerts/--arbiter 显式路径互替，显式路径优先）")
    ap.add_argument("--alerts", default=None, help="admin_alerts.json 路径")
    ap.add_argument("--arbiter", default=None, help="arbiter_ledger.jsonl 路径")
    ap.add_argument("--approve-mode", choices=("manual", "auto"), default=None,
                    help="审批模式（D3 推定：manual 下完成类终态 approve 触点 ≥1；"
                         "不传按 auto 处理并在 evidence 标注）")
    ap.add_argument("--reports", default=str(DEFAULT_REPORTS),
                    help="reports 目录（A3/A4 证据存在性读取；传空串跳过）")
    ap.add_argument("--out", required=True, help="输出 JSON 路径")
    args = ap.parse_args(argv)

    from metrics_v3 import parse_state  # 同目录导入（与 aggregate_metrics 同姿态）
    try:
        state_specs = parse_state(Path(args.state))
    except OSError as e:
        print(f"错误: STATE 快照不可读: {e}", file=sys.stderr)
        return 2
    if not state_specs:
        print(f"错误: STATE 快照无 SPEC 条目: {args.state}", file=sys.stderr)
        return 2

    root = Path(args.fenixd_root) if args.fenixd_root else None
    alerts_path = args.alerts or (root / ".fenix" / "admin_alerts.json"
                                  if root else None)
    arbiter_path = args.arbiter or (root / ".fenix" / "arbiter_ledger.jsonl"
                                    if root else None)
    history_path = root / ".fenix" / "admin_state_history.json" if root else None
    alerts_detail = load_alerts_detail(alerts_path) if alerts_path else None
    arbiter_map = load_arbiter_map(arbiter_path) if arbiter_path else None
    state_history = load_state_history(history_path) if history_path else None
    reports = args.reports if args.reports else None
    l3 = l3_evidence(reports) if reports else None
    a4 = acceptance_evidence(reports) if reports else None

    derived = derive_all(state_specs, alerts_detail=alerts_detail,
                         arbiter_map=arbiter_map, approve_mode=args.approve_mode,
                         l3=l3, a4=a4, state_history=state_history)
    out = {
        "schema_version": SCHEMA_VERSION,
        "approve_mode": args.approve_mode,
        "sources": {
            "alerts": str(alerts_path) if alerts_path else None,
            "arbiter": str(arbiter_path) if arbiter_path else None,
            "state_history": str(history_path) if history_path else None,
            "l3": (l3 or {}).get("source"),
            "acceptance": (a4 or {}).get("source"),
        },
        "specs": derived,
        "distribution": distribution(derived),
    }
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    dist = out["distribution"]
    print(json.dumps({"out": str(outp), "n_specs": dist["n_total"],
                      "n_derived": dist["n_derived"],
                      "levels": {k: v for k, v in dist["counts"].items() if v}},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
