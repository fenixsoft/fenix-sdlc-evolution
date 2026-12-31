#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""参考 SPEC 金标对照实验（SPEC add-reference-spec-gold-standard）。

研究稿 §2.6.1 D「下游结果金标」：裸 implementer 拿 fenix 交接物 vs 参考交接物
的表现差 = 交接物有效性赤字。只对 L2 的卡做（design D3：默认前 10 张）。

两臂（同一裸 implementer、同一预算，唯一差异是输入 SPEC 的来源）：
  - ``fenix`` 臂：输入 = 该卡经 fenix 完整循环产出的 SPEC 四件套
    （前置产物，``--fenix-specs-root`` 下按卡 id 存放，不另计本实验预算）；
  - ``reference`` 臂：输入 = 卡目录的 ``reference_spec.md``（金标对照规格，
    落位为 ``spec.md`` 保持两臂输入形态一致——实验变量只有内容来源）。

差值口径（赤字方向，报告与协议文档同口径）：
  - ``pass_diff  = reference 通过 − fenix 通过``（正值 = fenix 交接物比金标少过关）；
  - ``tokens_diff = fenix tokens − reference tokens``（正值 = fenix 交接物更贵）。
聚合用 ``bootstrap_ci.paired_bootstrap_ci``（a=reference, b=fenix，点估计即赤字）。

跳过口径（design D2 / spec「缺参考处理」）：缺 ``reference_spec.md`` 或缺
fenix 产出 SPEC 产物的卡跳过，``gap: null``、``skipped: true``，原因落
``skip_reason``。runner（裸 implementer 执行器）缺席同样逐卡降级为 skip，
原因 ``runner_unavailable``——两者在报告里分开列示。

选卡规则（design D3）：读 ``data/l2b/l2b_manifest.json``，按 manifest 顺序
取前 ``--limit``（默认 10）张有效卡（结构缺件的无效卡顺延补位并记录）。

用法::

  python3 evaluation/reference_spec_compare.py \
      [--manifest data/l2b/l2b_manifest.json] \
      [--fenix-specs-root data/l2b/fenix_specs] [--limit 10] \
      [--timeout 3600] [--runner-cmd "<模板>"] \
      [--work-root evaluation/runs/reference_spec_gold] \
      [--out-dir evaluation/reports/reference_spec_gold]

退出码：0 = 批次执行完成且报告产出（卡级 skip 是实验带内结果，不算基架错误）；
1 = 基架错误（manifest 不可读 / 输出目录不可写 / 参数非法）。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    from bootstrap_ci import paired_bootstrap_ci
    from l2b_validate import REQUIRED_FILES, load_card
except ImportError:  # 包式导入回退（脚本直跑 sys.path[0]=evaluation/ 之外）
    from evaluation.bootstrap_ci import paired_bootstrap_ci
    from evaluation.l2b_validate import REQUIRED_FILES, load_card

REPO_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_MANIFEST = REPO_ROOT / "data" / "l2b" / "l2b_manifest.json"
DEFAULT_FENIX_SPECS_ROOT = REPO_ROOT / "data" / "l2b" / "fenix_specs"
DEFAULT_WORK_ROOT = REPO_ROOT / "evaluation" / "runs" / "reference_spec_gold"
DEFAULT_OUT_DIR = REPO_ROOT / "evaluation" / "reports" / "reference_spec_gold"

METRICS_NAME = "reference_spec_gold_metrics.json"
REPORT_NAME = "reference_spec_gold_report.md"

# fenix 臂输入 = SPEC 四件套（proposal / design / tasks + specs/ 目录）
FENIX_SPEC_FILES = ("proposal.md", "design.md", "tasks.md")

# 裸 implementer 派发超时的宽限秒数（预算到点后留给收尾写出）
DISPATCH_GRACE_S = 60

# runner 派发默认模板（复用 add-bare-agent-control-arm 的裸 implementer 执行器
# ``evaluation/run_bare.py``）。其卡级派发面（``--l2b-arm``）随该 SPEC 合入后
# 即默认可用；派发契约若有漂移，以 ``--runner-cmd`` 覆盖（同
# l2b_validate ``--blind-cmd`` 先例）。runner 契约：在 ``{workspace}`` 内以
# ``{arm_input}`` 为唯一需求输入派裸 agent 预算 ``{timeout}`` 秒；结束后写
# ``{out_json}``（JSON：``{"agent_rc": int, "tokens": {"in": int|null,
# "out": int|null}}``，字段名与 run_bare 运行记录对齐）。
DEFAULT_RUNNER_CMD = (
    "python3 {repo_root}/evaluation/run_bare.py "
    "--l2b-arm --card-dir {card_dir} --input-spec {arm_input} "
    "--workspace {workspace} --timeout {timeout} --out {out_json}"
)

SUMMARY_RE = re.compile(r"SUMMARY\s+passed=(\d+)\s+failed=(\d+)")

ARMS = ("fenix", "reference")


class ScaffoldError(Exception):
    """基架错误（退出码 1）：manifest / 参数 / 输出目录不可用，非卡级失败。"""


def repo_rel(path: Path) -> str:
    """仓库相对路径（报告与 metrics 是入库持久物，不携带运行环境绝对路径）。"""
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------------------
# 选卡（design D3）
# ---------------------------------------------------------------------------


def load_manifest(path: Path) -> dict:
    if not path.is_file():
        raise ScaffoldError(f"manifest 不存在: {path}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ScaffoldError(f"manifest 解析失败: {path}: {e}") from e
    if not isinstance(manifest.get("cards"), list) or not manifest["cards"]:
        raise ScaffoldError(f"manifest 无 cards 列表: {path}")
    return manifest


def resolve_card_dir(entry: dict) -> Path:
    """manifest 条目的卡目录（相对仓库根；绝对路径原样生效，供测试注入）。"""
    d = Path(entry["dir"])
    return d if d.is_absolute() else REPO_ROOT / d


def card_validity(card_dir: Path) -> tuple:
    """D3 有效卡判定：五件结构齐全 + card.yaml 必备键（复用 l2b_validate）。

    ``reference_spec.md`` 缺失**不算**结构无效——它是实验输入之一，按 D2
    null 口径在逐卡清单单列（spec「缺参考处理」），不进顺延补位池。
    """
    card = load_card(card_dir)
    problems = [p for p in card["problems"] if not p.startswith("结构缺件")]
    missing = [f for f in REQUIRED_FILES if f != "reference_spec.md"
               and not (card_dir / f).is_file()]
    if missing:
        problems.append("结构缺件: " + ", ".join(missing))
    return (not problems), problems


def select_cards(manifest: dict, limit: int) -> tuple:
    """按 manifest 顺序取前 limit 张有效卡；无效卡顺延补位并记录（D3）。"""
    selected, invalid = [], []
    for entry in manifest["cards"]:
        card_dir = resolve_card_dir(entry)
        cid = entry.get("id") or card_dir.name
        if not card_dir.is_dir():
            invalid.append({"card": cid, "problems": [f"卡目录不存在: {card_dir}"]})
            continue
        ok, problems = card_validity(card_dir)
        if not ok:
            invalid.append({"card": cid, "problems": problems})
            continue
        selected.append(
            {
                "id": cid,
                "title": entry.get("title") or card["yaml"].get("title") or cid,
                "family": entry.get("family") or card["yaml"].get("family"),
                "tier": entry.get("tier") or card["yaml"].get("tier"),
                "dir": card_dir,
            }
        )
        if len(selected) >= limit:
            break
    return selected, invalid


def fenix_spec_status(fenix_specs_root: Path, card_id: str) -> tuple:
    """fenix 产出 SPEC 四件套是否齐备；返回 (bool, 缺件说明|None, 种类|None)。"""
    spec_dir = fenix_specs_root / card_id
    missing = [f for f in FENIX_SPEC_FILES if not (spec_dir / f).is_file()]
    if not (spec_dir / "specs").is_dir():
        missing.append("specs/")
    if missing:
        return False, f"缺 fenix 产出 SPEC 产物: {repo_rel(spec_dir)}（缺 {' , '.join(missing)}）", \
            "missing_fenix_artifacts"
    return True, None, None


def eligibility(card: dict, fenix_specs_root: Path) -> tuple:
    """D2：缺 reference_spec.md 或缺 fenix 产物的卡不可入实验。

    返回 (ok, 原因说明, 机器可读种类)。
    """
    if not (card["dir"] / "reference_spec.md").is_file():
        return False, "缺 reference_spec.md（金标对照规格）", "missing_reference_spec"
    ok, why, _kind = fenix_spec_status(fenix_specs_root, card["id"])
    if not ok:
        return False, why, "missing_fenix_artifacts"
    return True, None, None


# ---------------------------------------------------------------------------
# 两臂运行
# ---------------------------------------------------------------------------


def prepare_workspace(card: dict, arm: str, work_root: Path,
                      fenix_specs_root: Path) -> tuple:
    """空工作区起步：seed 资产解入（如有）+ 该臂输入 SPEC 落位。

    两臂输入统一为 ``<ws>/spec/changes/<card>-<arm>/``：fenix 臂放入产出
    四件套，reference 臂把 ``reference_spec.md`` 落为该目录 ``spec.md``——
    裸 implementer 看到的输入形态一致，实验变量只剩内容来源。
    返回 (workspace, arm_input, out_json)。
    """
    ws = work_root / f"{card['id']}.{arm}"
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True)
    seed = card["dir"] / "seed"
    if seed.is_dir():
        shutil.copytree(seed, ws / "seed")
    spec_dir = ws / "spec" / "changes" / f"{card['id']}-{arm}"
    spec_dir.mkdir(parents=True)
    if arm == "fenix":
        fenix_dir = fenix_specs_root / card["id"]
        for name in FENIX_SPEC_FILES:
            shutil.copy2(fenix_dir / name, spec_dir / name)
        shutil.copytree(fenix_dir / "specs", spec_dir / "specs")
    else:
        shutil.copy2(card["dir"] / "reference_spec.md", spec_dir / "spec.md")
    return ws, spec_dir, ws / "arm_result.json"


def dispatch_runner(opts, card: dict, arm: str, workspace: Path,
                    arm_input: Path, out_json: Path) -> dict:
    """经模板派发裸 implementer；返回 {"status", "agent_rc", "tokens", "reason"}。"""
    cmd = opts.runner_cmd.format(
        repo_root=str(REPO_ROOT),
        card_dir=str(card["dir"]),
        arm=arm,
        arm_input=str(arm_input),
        workspace=str(workspace),
        out_json=str(out_json),
        timeout=str(opts.timeout),
    )
    entry = {
        "status": "error", "agent_rc": None,
        "tokens": None, "reason": "",
    }
    try:
        proc = subprocess.run(
            cmd, shell=True, capture_output=True, text=True,
            timeout=opts.timeout + DISPATCH_GRACE_S,
        )
    except subprocess.TimeoutExpired:
        entry["reason"] = f"runner 派发超预算中止（>{opts.timeout + DISPATCH_GRACE_S}s）"
        return entry
    except OSError as e:
        entry["reason"] = f"runner 派发失败: {e}"
        return entry
    entry["agent_rc"] = proc.returncode
    if proc.returncode != 0:
        entry["reason"] = (
            f"runner 退出码 {proc.returncode}: "
            f"{((proc.stderr or '') + (proc.stdout or '')).strip()[-300:]}"
        )
        return entry
    if not out_json.is_file():
        entry["reason"] = f"runner 未写出结果 JSON: {out_json}"
        return entry
    try:
        result = json.loads(out_json.read_text(encoding="utf-8"))
    except ValueError as e:
        entry["reason"] = f"runner 结果 JSON 解析失败: {e}"
        return entry
    tokens = result.get("tokens")
    entry["tokens"] = tokens if isinstance(tokens, dict) else None
    entry["status"] = "dispatched"
    return entry


def judge_hidden(workspace: Path, timeout: int) -> dict:
    """判定：在该臂工作区内跑卡的隐藏测试（口径 = 隐藏测试全绿）。"""
    try:
        proc = subprocess.run(
            [sys.executable, "hidden_tests.py"], cwd=str(workspace),
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"pass": False, "reason": f"隐藏测试超时（>{timeout}s）"}
    except OSError as e:
        return {"pass": False, "reason": f"隐藏测试派发失败: {e}"}
    m = SUMMARY_RE.search(proc.stdout or "")
    if proc.returncode == 0 and m and int(m.group(2)) == 0:
        return {"pass": True, "reason": "", "summary": m.group(0)}
    detail = (proc.stderr or proc.stdout or "").strip()[-300:]
    return {"pass": False, "reason": f"隐藏测试未全绿 rc={proc.returncode}: {detail}",
            "summary": m.group(0) if m else None}


def run_arm(opts, card: dict, arm: str, work_root: Path,
            fenix_specs_root: Path) -> dict:
    """单臂全流程：工作区准备 → 派发 → 判定，返回臂记录。"""
    record = {"arm": arm, "status": "error", "pass": None,
              "tokens": None, "tokens_total": None, "reason": ""}
    if arm == "fenix":
        ok, why, _ = fenix_spec_status(fenix_specs_root, card["id"])
        if not ok:  # 选卡阶段已拦，防御性兜底
            record["status"], record["reason"] = "skipped", why
            record["kind"] = "missing_fenix_artifacts"
            return record
    if opts.runner_cmd == DEFAULT_RUNNER_CMD and not (
            REPO_ROOT / "evaluation" / "run_bare.py").is_file():
        record["status"] = "skipped"
        record["reason"] = (
            "runner_unavailable: evaluation/run_bare.py 不在本树"
            "（依赖 SPEC add-bare-agent-control-arm 未合入）"
        )
        record["kind"] = "runner_unavailable"
        return record
    ws, arm_input, out_json = prepare_workspace(card, arm, work_root, fenix_specs_root)
    record["workspace"] = str(ws)
    dispatched = dispatch_runner(opts, card, arm, ws, arm_input, out_json)
    record["agent_rc"] = dispatched["agent_rc"]
    record["tokens"] = dispatched["tokens"]
    if dispatched["status"] != "dispatched":
        record["status"], record["reason"] = "error", dispatched["reason"]
        record["kind"] = "dispatch_error"
        return record
    # 判定尺在派发之后注入（同 l2b_validate 盲解时序）：裸 agent 工作期间
    # 不可见隐藏测试，判定器注入后脱离 agent 直跑判定。
    shutil.copy2(card["dir"] / "hidden_tests.py", ws / "hidden_tests.py")
    verdict = judge_hidden(ws, opts.timeout)
    tin = (dispatched["tokens"] or {}).get("in")
    tout = (dispatched["tokens"] or {}).get("out")
    record["tokens_total"] = (tin + tout) if isinstance(tin, int) and isinstance(tout, int) else None
    record["pass"] = verdict["pass"]
    record["status"] = "pass" if verdict["pass"] else "fail"
    record["reason"] = verdict.get("reason", "")
    return record


# ---------------------------------------------------------------------------
# 聚合
# ---------------------------------------------------------------------------


def tokens_total_of(arm_record: dict):
    return arm_record.get("tokens_total")


def gap_of(card_record: dict):
    """卡级差值（赤字口径）；任一臂未成跑则 None（spec「null 口径」）。"""
    fenix, ref = card_record["arms"]["fenix"], card_record["arms"]["reference"]
    if fenix.get("pass") is None or ref.get("pass") is None:
        return None
    gap = {"pass_diff": int(ref["pass"]) - int(fenix["pass"])}
    ft, rt = tokens_total_of(fenix), tokens_total_of(ref)
    gap["tokens_diff"] = (ft - rt) if (ft is not None and rt is not None) else None
    return gap


def deficit_ci(pairs: list, label: str) -> dict:
    """配对赤字 CI（a=reference, b=fenix）；配对观测 <2 时如实标 unavailable。"""
    if len(pairs) < 2:
        return {
            "status": "unavailable",
            "reason": f"配对观测 n={len(pairs)} < 2，无法估 CI",
            "n_pairs": len(pairs),
        }
    ci = paired_bootstrap_ci([p[0] for p in pairs], [p[1] for p in pairs])
    ci.pop("n_pairs", None)
    return {"status": "ok", "metric": label, **ci}


def compare_batch(opts) -> dict:
    """整批：选卡 → 逐卡两臂 → 差值 → 聚合 CI。返回 metrics dict。"""
    manifest_path = Path(opts.manifest)
    if not manifest_path.is_absolute():
        manifest_path = (Path.cwd() / manifest_path).resolve()
    manifest = load_manifest(manifest_path)
    selected, invalid = select_cards(manifest, opts.limit)
    fenix_specs_root = Path(opts.fenix_specs_root)
    if not fenix_specs_root.is_absolute():
        fenix_specs_root = (Path.cwd() / fenix_specs_root).resolve()
    work_root = Path(opts.work_root)
    if not work_root.is_absolute():
        work_root = (Path.cwd() / work_root).resolve()
    work_root.mkdir(parents=True, exist_ok=True)

    per_card, pairs_pass, pairs_tokens = [], [], []
    for card in selected:
        ok, why, kind = eligibility(card, fenix_specs_root)
        record = {
            "card": card["id"], "title": card["title"],
            "family": card["family"], "tier": card["tier"],
            "skipped": True, "skip_reason": None, "skip_kinds": [],
            "arms": {"fenix": {"arm": "fenix", "status": "skipped", "pass": None,
                               "tokens": None, "tokens_total": None,
                               "reason": "", "kind": None},
                     "reference": {"arm": "reference", "status": "skipped", "pass": None,
                                   "tokens": None, "tokens_total": None,
                                   "reason": "", "kind": None}},
            "gap": None,
        }
        if not ok:
            record["skip_reason"] = why  # D2：缺参考 / 缺 fenix 产物
            record["skip_kinds"] = [kind]
            per_card.append(record)
            continue
        for arm in ARMS:
            record["arms"][arm] = run_arm(opts, card, arm, work_root, fenix_specs_root)
        record["gap"] = gap_of(record)
        ran = all(record["arms"][a].get("pass") is not None for a in ARMS)
        if ran:
            record["skipped"], record["skip_reason"] = False, None
            pairs_pass.append((int(record["arms"]["reference"]["pass"]),
                               int(record["arms"]["fenix"]["pass"])))
            ft, rt = tokens_total_of(record["arms"]["fenix"]), tokens_total_of(record["arms"]["reference"])
            if ft is not None and rt is not None:
                pairs_tokens.append((rt, ft))
        else:
            skip_arms = [a for a in ARMS if record["arms"][a].get("pass") is None]
            record["skip_reason"] = "; ".join(
                f"{a} 臂未成跑（{record['arms'][a]['status']}）: "
                f"{record['arms'][a]['reason']}" for a in skip_arms)
            record["skip_kinds"] = sorted(
                {record["arms"][a].get("kind") or record["arms"][a]["status"]
                 for a in skip_arms})
        per_card.append(record)

    n_run = sum(1 for r in per_card if not r["skipped"])
    metrics = {
        "schema": "reference-spec-gold/1",
        "generated_by": "evaluation/reference_spec_compare.py",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "manifest": repo_rel(manifest_path),
        "fenix_specs_root": repo_rel(fenix_specs_root),
        "out_dir": repo_rel(Path(opts.out_dir)
                            if Path(opts.out_dir).is_absolute()
                            else (Path.cwd() / opts.out_dir).resolve()),
        "limit": opts.limit,
        "timeout_per_arm_s": opts.timeout,
        "runner_cmd": opts.runner_cmd,
        "gap_semantics": {
            "pass_diff": "reference 通过 − fenix 通过（正值 = fenix 交接物比金标少过关）",
            "tokens_diff": "fenix tokens − reference tokens（正值 = fenix 交接物更贵）",
            "pass_judgment": "臂工作区内跑卡 hidden_tests.py，SUMMARY failed=0 且 rc=0",
        },
        "selection": {
            "rule": "D3：manifest 顺序取前 limit 张有效卡，无效卡顺延补位",
            "selected_cards": [r["card"] for r in per_card],
            "invalid_skipped": invalid,
        },
        "counts": {
            "selected": len(per_card),
            "run": n_run,
            "skipped": len(per_card) - n_run,
            "invalid_rolled": len(invalid),
        },
        "per_card": per_card,
        "aggregate": {
            "n_pairs_pass": len(pairs_pass),
            "n_pairs_tokens": len(pairs_tokens),
            "pass_deficit": deficit_ci(pairs_pass, "pass 赤字（reference − fenix）"),
            "tokens_deficit": deficit_ci(pairs_tokens, "tokens 赤字（fenix − reference）"),
        },
    }
    metrics["notes"] = _notes_of(metrics)
    return metrics


SKIP_KIND_LABELS = {
    "missing_reference_spec": "缺 reference_spec.md（金标对照规格）",
    "missing_fenix_artifacts": "缺 fenix 产出 SPEC 产物",
    "runner_unavailable": "runner 缺席（run_bare.py 不在本树）",
    "dispatch_error": "runner 派发失败",
}


def _notes_of(metrics: dict) -> list:
    """诚实声明：n=0 / 功效缺口时写明原因与重跑指引（design Risks 条款）。"""
    notes = []
    c = metrics["counts"]
    if c["run"] == 0 or c["run"] < c["selected"]:
        # 按机器可读 skip_kinds 归类计数（同类原因逐卡重复，不逐卡罗列）
        kinds: dict = {}
        for r in metrics["per_card"]:
            for k in r.get("skip_kinds") or []:
                kinds[k] = kinds.get(k, 0) + 1
        summary = "；".join(
            f"{SKIP_KIND_LABELS.get(k, k)}（{v} 卡）" for k, v in sorted(kinds.items()))
        notes.append(
            f"实际成跑 {c['run']} 卡（selected={c['selected']}, skipped={c['skipped']}），"
            "未成跑卡的差值为 null；原因归类：" + summary
        )
        if kinds.get("runner_unavailable"):
            notes.append(
                "runner 缺席：依赖 SPEC add-bare-agent-control-arm 的"
                " evaluation/run_bare.py 未合入本树；待其合入后重跑本脚本即可补齐"
                "（模板契约见 --runner-cmd）。"
            )
        if kinds.get("missing_fenix_artifacts"):
            notes.append(
                "fenix 臂前置产物缺席：各卡经 fenix 完整循环产出的 SPEC 四件套"
                "尚未产出（--fenix-specs-root）；属评测集波次前置产物，不另计本实验预算。"
            )
        if c["run"] == 0:
            notes.append(
                "功效声明：目标 n=10，实际 n=0——本批结果不能支撑任何赤字结论，"
                "仅验证实验基架与 null 口径。"
            )
    return notes


# ---------------------------------------------------------------------------
# 报告渲染
# ---------------------------------------------------------------------------


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "pass" if v else "fail"
    return str(v)


def render_report(metrics: dict) -> str:
    """把 metrics 渲染为中文 Markdown 报告（入库交付物）。"""
    c, agg = metrics["counts"], metrics["aggregate"]
    lines = [
        "# 参考 SPEC 金标对照实验报告（reference-spec-gold）",
        "",
        f"> 生成：{metrics['generated_at']} · 脚本：`evaluation/reference_spec_compare.py`"
        f" · manifest：`{metrics['manifest']}`",
        f"> 两臂：fenix 产出 SPEC（`{metrics['fenix_specs_root']}`）× 金标 `reference_spec.md`；"
        f"同一裸 implementer、同一预算（{metrics['timeout_per_arm_s']}s/臂），唯一差异是输入 SPEC 内容来源。",
        "",
        "## 口径",
        "",
        "- **差值（赤字）方向**：`pass_diff = reference − fenix`（正值 = fenix 交接物比金标少过关）；"
        "`tokens_diff = fenix − reference`（正值 = fenix 交接物更贵）。",
        "- **pass 判定**：在该臂工作区内跑卡的 `hidden_tests.py`，`SUMMARY failed=0` 且退出码 0。",
        "- **tokens 口径**：runner 结果 JSON 的 `tokens.in + tokens.out`（输入侧全部用量，"
        "与 run_bare 运行记录同源）；统计不可得记 null。",
        "- **null 口径（D2）**：缺 `reference_spec.md` 或缺 fenix 产出 SPEC 产物的卡跳过，"
        "`gap: null`、`skipped: true`；runner 缺席同样逐卡降级，原因单列。",
        "- **选卡规则（D3）**：" + metrics["selection"]["rule"] + "。",
        "",
        "## 概览",
        "",
        f"- 入选 {c['selected']} 卡（无效顺延补位 {c['invalid_rolled']} 张）；"
        f"实际成跑 **{c['run']}** 卡；跳过 {c['skipped']} 卡。",
        f"- 配对观测：pass n={agg['n_pairs_pass']}，tokens n={agg['n_pairs_tokens']}。",
        "",
    ]
    lines += ["## 入选卡清单", "", "| 卡 | 族 | 档 | 标题 | 状态 | 说明 |",
              "|---|---|---|---|---|---|"]
    for r in metrics["per_card"]:
        note = r["skip_reason"] or (
            f"pass_diff={_fmt(r['gap']['pass_diff'])}, tokens_diff={_fmt(r['gap']['tokens_diff'])}"
            if r["gap"] else "")
        lines.append(f"| {r['card']} | {r['family']} | {r['tier']} | {r['title']} | "
                     f"{'跳过' if r['skipped'] else '成跑'} | {note} |")
    lines += ["", "## 逐卡两臂结果", "",
              "| 卡 | fenix 臂 | reference 臂 | pass_diff | tokens_diff |",
              "|---|---|---|---|---|"]
    for r in metrics["per_card"]:
        f, rf = r["arms"]["fenix"], r["arms"]["reference"]
        if r["gap"] is None:
            lines.append(f"| {r['card']} | {_fmt(f['status'])} | {_fmt(rf['status'])} | "
                         f"null（skipped） | null |")
        else:
            lines.append(
                f"| {r['card']} | {_fmt(f['pass'])} ({_fmt(f['tokens_total'])} tok) "
                f"| {_fmt(rf['pass'])} ({_fmt(rf['tokens_total'])} tok) "
                f"| {_fmt(r['gap']['pass_diff'])} | {_fmt(r['gap']['tokens_diff'])} |")
    lines += ["", "## 聚合差值与 CI", ""]
    for key, name in (("pass_deficit", "pass 赤字"), ("tokens_deficit", "tokens 赤字")):
        ci = agg[key]
        if ci.get("status") == "ok":
            lines.append(
                f"- **{name}**（{ci['metric']}）：点估计 {ci['point_estimate']}，"
                f"95% CI {ci['ci95']}（B={ci['b']}, seed={ci['seed']}，n={agg['n_pairs_pass'] if key == 'pass_deficit' else agg['n_pairs_tokens']}）；"
                f"判定：{ci['verdict']}。")
        else:
            lines.append(f"- **{name}**：{ci['reason']}。")
    if metrics["notes"]:
        lines += ["", "## 诚实声明与功效", ""]
        lines += [f"- {n}" for n in metrics["notes"]]
    lines += [
        "",
        "## 重跑指引",
        "",
        "```bash",
        "python3 evaluation/reference_spec_compare.py \\",
        f"    --manifest {metrics['manifest']} \\",
        f"    --fenix-specs-root {metrics['fenix_specs_root']} \\",
        f"    --out-dir {metrics['out_dir']}",
        "```",
        "",
        "依赖就位条件：`evaluation/run_bare.py`（add-bare-agent-control-arm）合入、"
        "各卡 fenix 产出 SPEC 四件套落 `--fenix-specs-root`；两者就位后重跑即得真实差值。",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: list) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="参考 SPEC 金标对照实验（fenix 交接物 × 金标 reference_spec.md 两臂裸 implementer）")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST),
                    help="L2 卡 manifest（默认 data/l2b/l2b_manifest.json）")
    ap.add_argument("--fenix-specs-root", default=str(DEFAULT_FENIX_SPECS_ROOT),
                    help="fenix 产出 SPEC 四件套根目录（默认 data/l2b/fenix_specs，按卡 id 存放）")
    ap.add_argument("--limit", type=int, default=10, help="入选卡数（D3 默认 10）")
    ap.add_argument("--timeout", type=int, default=3600, help="单臂裸 agent 预算秒")
    ap.add_argument("--runner-cmd", default=DEFAULT_RUNNER_CMD,
                    help="裸 implementer 派发命令模板（占位符 repo_root/card_dir/arm/"
                         "arm_input/workspace/out_json/timeout；默认复用 run_bare.py）")
    ap.add_argument("--work-root", default=str(DEFAULT_WORK_ROOT),
                    help="臂工作区根（运行时生成，默认 evaluation/runs/reference_spec_gold，不入 git）")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                    help="报告产出目录（默认 evaluation/reports/reference_spec_gold）")
    return ap.parse_args(argv)


def main(argv: list = None) -> int:
    try:
        opts = parse_args(argv)
    except SystemExit as e:  # argparse 参数错
        return e.code if isinstance(e.code, int) else 1
    try:
        metrics = compare_batch(opts)
        out_dir = Path(opts.out_dir)
        if not out_dir.is_absolute():
            out_dir = (Path.cwd() / out_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / METRICS_NAME).write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
        (out_dir / REPORT_NAME).write_text(render_report(metrics), encoding="utf-8")
    except ScaffoldError as e:
        print(f"基架错误: {e}", file=sys.stderr)
        return 1
    c = metrics["counts"]
    print(json.dumps({
        "metrics": str(Path(opts.out_dir) / METRICS_NAME),
        "report": str(Path(opts.out_dir) / REPORT_NAME),
        "selected": c["selected"], "run": c["run"], "skipped": c["skipped"],
        "pass_deficit_ci": metrics["aggregate"]["pass_deficit"].get("ci95"),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
