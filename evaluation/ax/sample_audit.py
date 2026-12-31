#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AX 审计分层抽样器（SPEC add-ax-rubric-audit 任务 2.3；rubric §4.4）。

按 **车道 × 任务族** 对既有 runs 转录分层抽样，产出锚定集
``anchor_set.jsonl``（`human_rated: false`，judge 临时分由
``judge.py --anchor-fill`` 回填）。

车道 → 转录目录映射（fenixd 运行时目录；`LANE_SOURCES` 唯一源）：

- implementer / planner-plan / planner-judge / spec-review / evolution：
  ``<fenixd-root>/.fenix/runs/``（含 ``archive/``，同名归档优先）；
- code-fix：``<fenixd-root>/.fenix/code-review/`` 的 ``fix-*.jsonl`` 台账；
- evolution 现无既有转录 → **空层显式登记 0**（design D4），待该车道 run
  积累后补抽（空层记录进摘要与报告，不写入 jsonl 样本行）。

任务族（第二分层维度）：SPEC slug 关键词首条命中归类（`TASK_FAMILY_RULES`
唯一源，词表见 rubric §5；启发式，仅承载分层不承载判定语义）。

配额分配：比例配额（Hamilton 最大余数法，确定性 tie-break），非空层至少
1 条、上限为该层现量，余量顺延给未饱和层；层内用 `--seed`（默认 42）
确定性抽取。

退出码：``0`` 正常；``1`` 契约 / 基架错误（根目录缺失、总样本不足）。
零第三方依赖，可独立导入。
"""

from __future__ import annotations

import argparse
import datetime
import json
import random
import re
import sys
from pathlib import Path

AX_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AX_DIR))
from judge import LANES, model_family  # noqa: E402（单源车道目录与模型族）

# 车道 → (相对 runs 根的目录角色, 文件 glob)；"runs" 含 runs/ 与 runs/archive/
LANE_SOURCES = {
    "implementer": ("runs", "impl-*.jsonl"),
    "planner-plan": ("runs", "planner-plan-*.jsonl"),
    "planner-judge": ("runs", "planner-judge-*.jsonl"),
    "spec-review": ("runs", "spec-review-*.jsonl"),
    "code-fix": ("code-review", "fix-*.jsonl"),
    "evolution": ("runs", "evolution-*.jsonl"),
}

# 任务族词表（rubric §5；顺序即优先级，slug 首条命中归类）
TASK_FAMILY_RULES = (
    ("metrics_diagnostics",
     ("metrics", "diagnostic", "autonomy", "tracking", "aggregate")),
    ("reporting", ("report", "observability", "html", "index")),
    ("disturbance_gym",
     ("fault", "context", "disturbance", "mutation", "inject")),
    ("task_source",
     ("l2", "card", "derive", "ingest", "benchmark", "swebench", "task")),
    ("gate_replay", ("canary", "release", "replay", "monthly", "audit")),
    ("docs_knowledge", ("docs", "help", "knowledge", "guide", "prototype")),
    ("experiment_arms",
     ("bare-agent", "reference-spec", "meta-eval", "sensitivity", "ablation")),
)

_LANE_PREFIX_RE = re.compile(
    r"^(?:impl|planner-plan|planner-judge|spec-review|fix-out|fix|evolution)-")
_TAIL_RE = re.compile(
    r"-(?:\d{9,}(?:-a\d+)?|[0-9a-f]{6}(?:-\d{9,})?)$")


class SampleError(Exception):
    """契约 / 基架错误（退出码 1 的语义）。"""


def spec_slug(filename: str) -> str:
    """转录文件名 → SPEC slug（剥车道前缀与时间戳 / 短哈希尾）。"""
    stem = re.sub(r"\.jsonl$", "", filename)
    stem = _LANE_PREFIX_RE.sub("", stem)
    prev = None
    while prev != stem and _TAIL_RE.search(stem):
        prev = stem
        stem = _TAIL_RE.sub("", stem)
    return stem


def task_family(slug: str) -> str:
    """SPEC slug → 任务族（首条命中；无命中归 other）。"""
    for family, keywords in TASK_FAMILY_RULES:
        for kw in keywords:
            if kw in slug:
                return family
    return "other"


def read_lane_model(path: Path) -> str | None:
    """读 provider_marker 的模型（逐行扫描，命中即停；坏行跳过）。"""
    try:
        with path.open("r", encoding="utf-8") as fh:
            for _ in range(64):  # provider_marker 在转录头部
                line = fh.readline()
                if not line:
                    break
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "provider_marker" and ev.get("model"):
                    return str(ev["model"])
    except OSError:
        return None
    return None


def scan_strata(fenixd_root: Path,
                runs_dir: Path | None = None,
                code_review_dir: Path | None = None) -> dict:
    """扫描 → {lane: {(family, name): relpath}}（同名归档优先于活动区）。"""
    root = fenixd_root
    runs = runs_dir or (root / ".fenix" / "runs")
    cfix = code_review_dir or (root / ".fenix" / "code-review")
    if not runs.is_dir():
        raise SampleError(f"runs 目录不存在: {runs}（--fenixd-root 指向 fenixd 检出根）")
    strata: dict = {lane: {} for lane in LANES}
    for lane, (role, pattern) in LANE_SOURCES.items():
        if role == "runs":
            scan_dirs = [runs / "archive", runs]  # 归档优先，同名不重复
        else:
            scan_dirs = [cfix]
        for d in scan_dirs:
            if not d.is_dir():
                continue
            for p in sorted(d.glob(pattern)):
                if p.is_file() and p.name not in strata[lane]:
                    strata[lane][p.name] = p.relative_to(root).as_posix()
    return strata


def build_inventory(strata: dict) -> list:
    """层清单：[{lane, task_family, count, paths}]，含零样本层。"""
    inventory = []
    for lane in LANES:
        by_family: dict = {}
        for name, rel in sorted(strata[lane].items()):
            by_family.setdefault(task_family(spec_slug(name)), []).append(
                {"name": name, "rel": rel})
        fams = sorted(by_family) or [None]
        for fam in fams:
            items = by_family.get(fam, [])
            inventory.append({"lane": lane,
                              "task_family": fam or "other",
                              "count": len(items), "items": items})
    return inventory


def allocate(inventory: list, total: int) -> dict:
    """Hamilton 最大余数配额：非空层 ≥1、≤层量；返回 {(lane, family): k}。"""
    nonempty = [s for s in inventory if s["count"] > 0]
    avail = sum(s["count"] for s in nonempty)
    if avail < total:
        raise SampleError(
            f"可抽样本总量 {avail} < 请求 {total}（降低 --total 或积累转录后重试）")
    quota = {}
    rem = []
    for s in nonempty:
        key = (s["lane"], s["task_family"])
        raw = total * s["count"] / avail
        quota[key] = int(raw)  # Σfloor ≤ total（比例和恒为 total）
        rem.append((raw - int(raw), key))
    # 最大余数法补齐剩余配额（确定性：余数降序，tie 按键名升序）
    rem.sort(key=lambda x: (-x[0], x[1]))
    i = 0
    while sum(quota.values()) < total:
        quota[rem[i % len(rem)][1]] += 1
        i += 1
    cnt_of = {(s["lane"], s["task_family"]): s["count"] for s in nonempty}
    # 上限截断：quota ≤ 层量；截掉的顺延给未饱和层（总量守恒）
    overflow = 0
    for key in quota:
        if quota[key] > cnt_of[key]:
            overflow += quota[key] - cnt_of[key]
            quota[key] = cnt_of[key]
    while overflow > 0:
        moved = False
        for _, key in rem:
            if quota[key] < cnt_of[key]:
                quota[key] += 1
                overflow -= 1
                moved = True
                if overflow == 0:
                    break
        if not moved:
            break
    # 下限 1：非空层至少 1 条（从最富余层回收，总量守恒）
    for key, v in list(quota.items()):
        if v == 0:
            donor = max((k for k in quota if quota[k] > 1),
                        key=lambda k: (quota[k], k), default=None)
            if donor is None:
                continue  # total < 非空层数时放弃下限（上游已确保不触此路）
            quota[donor] -= 1
            quota[key] = 1
    return quota


def sample(fenixd_root: Path, total: int = 30, seed: int = 42,
           runs_dir: Path | None = None,
           code_review_dir: Path | None = None) -> tuple[list, dict]:
    """分层抽样主入口 → (jsonl 条目列表, 摘要 dict)。"""
    strata = scan_strata(fenixd_root, runs_dir, code_review_dir)
    inventory = build_inventory(strata)
    quota = allocate(inventory, total)
    rng = random.Random(seed)
    entries = []
    for s in inventory:
        key = (s["lane"], s["task_family"])
        k = quota.get(key, 0)
        if k <= 0:
            continue
        picked = rng.sample(sorted(s["items"], key=lambda x: x["name"]),
                            min(k, s["count"]))
        for it in picked:
            model = read_lane_model(fenixd_root / it["rel"])
            entries.append({
                "id": re.sub(r"\.jsonl$", "", it["name"]),
                "lane": s["lane"],
                "task_family": s["task_family"],
                "source": it["rel"],
                "model": model,
                "lane_model_family": model_family(model),
                "human_rated": False,
                "human_scores": None,
                "judge_scores": None,
                "judge_rationale": None,
                "judge_upstream_could_provide": None,
                "judge_same_family": None,
                "sampled_at": datetime.datetime.now(
                    datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            })
    # 空层显式登记（design D4）：无任何转录的车道
    empty_layers = [{"lane": lane, "count": 0,
                     "note": "空层：该车道无既有转录，登记 0 条待积累后补抽"}
                    for lane in LANES if not strata[lane]]
    summary = {
        "schema": "ax-sample-v1",
        "fenixd_root": str(fenixd_root),
        "seed": seed, "requested": total, "sampled": len(entries),
        "availability_total": sum(s["count"] for s in inventory),
        "strata": [{k: v for k, v in s.items() if k != "items"}
                   for s in inventory],
        "quota": {f"{k[0]}×{k[1]}": v for k, v in sorted(quota.items())},
        "empty_layers": empty_layers,
        "generated_at": datetime.datetime.now(
            datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return entries, summary


def render_md(summary: dict) -> str:
    """分层抽样摘要 → Markdown（车道 × 任务族矩阵 + 空层标注）。"""
    lines = ["# AX 审计分层抽样摘要", "",
             f"- fenixd 根：`{summary['fenixd_root']}`｜seed："
             f"{summary['seed']}｜请求 / 实抽：{summary['requested']} / "
             f"{summary['sampled']}（层内现量 {summary['availability_total']}）",
             f"- 生成时间：{summary['generated_at']}", "",
             "| 车道 | 任务族 | 层内现量 | 抽取 |", "|---|---|---|---|"]
    for s in summary["strata"]:
        qkey = f"{s['lane']}×{s['task_family']}"
        lines.append(f"| {s['lane']} | {s['task_family']} | {s['count']} | "
                     f"{summary['quota'].get(qkey, 0)} |")
    if summary["empty_layers"]:
        lines += ["", "**空层（显式标 0，design D4）**："]
        for e in summary["empty_layers"]:
            lines.append(f"- `{e['lane']}`：0 条——{e['note']}")
    return "\n".join(lines) + "\n"


def self_validate() -> dict:
    """`--validate`：临时目录合成 runs 树 → 抽样 → 断言分层与空层口径。"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="ax_sample_validate_") as td:
        root = Path(td)
        runs = root / ".fenix" / "runs" / "archive"
        runs.mkdir(parents=True)
        cfix = root / ".fenix" / "code-review"
        cfix.mkdir(parents=True)
        names = ([f"impl-add-metrics-v3-outcome-product-layers-{i}.jsonl"
                  for i in range(4)]
                 + [f"impl-add-canary-release-gate-{i}.jsonl" for i in range(2)]
                 + [f"planner-plan-add-metrics-v3-outcome-product-layers-{i}.jsonl"
                    for i in range(3)]
                 + [f"spec-review-add-fault-injection-gym-{i}.jsonl"
                    for i in range(2)])
        for n in names:
            (runs / n).write_text(json.dumps(
                {"type": "provider_marker", "agent_type": n.split("-")[0],
                 "model": "glm-5.3-flash"}) + "\n", encoding="utf-8")
        (cfix / "fix-out-add-context-disturbance-layer.jsonl").write_text(
            json.dumps({"type": "provider_marker", "agent_type": "code-fix",
                        "model": "glm-5.3-flash"}) + "\n{}\n", encoding="utf-8")
        entries, summary = sample(root, total=5, seed=42)
        assert summary["sampled"] == 5, summary
        lanes_hit = {e["lane"] for e in entries}
        assert "code-fix" in lanes_hit and "spec-review" in lanes_hit
        assert all(e["human_rated"] is False for e in entries)
        assert all(e["model"] == "glm-5.3-flash" for e in entries)
        assert all(e["source"].startswith(".fenix/") for e in entries)
        empty = {e["lane"] for e in summary["empty_layers"]}
        assert {"planner-judge", "evolution"} <= empty
        for e in summary["empty_layers"]:
            assert e["count"] == 0
        # 抽样确定性：同 seed 重跑同结果
        entries2, _ = sample(root, total=5, seed=42)
        assert [e["id"] for e in entries2] == [e["id"] for e in entries]
        # slug / 族：fix-out 剥前缀 + 尾剥净
        assert spec_slug("fix-out-add-context-disturbance-layer.jsonl") \
            == "add-context-disturbance-layer"
        assert spec_slug("impl-add-l2-greenfield-requirement-cards-1798707193-a1"
                         ".jsonl") == "add-l2-greenfield-requirement-cards"
        assert task_family("add-metrics-v3-outcome-product-layers") \
            == "metrics_diagnostics"
        assert task_family("totally-unknown-spec") == "other"
    return {"validate": "ok",
            "cases": ["分层抽样+配额", "空层显式 0", "同 seed 确定性",
                      "slug 剥前缀/尾", "任务族归类"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="AX 审计分层抽样（车道 × 任务族；空车道显式标 0）")
    ap.add_argument("--fenixd-root", default=".",
                    help="fenixd 检出根（默认当前目录；转录目录取其 .fenix/）")
    ap.add_argument("--runs-dir", help="覆盖 runs 目录（默认 <root>/.fenix/runs）")
    ap.add_argument("--code-review-dir",
                    help="覆盖 code-review 目录（默认 <root>/.fenix/code-review）")
    ap.add_argument("--total", type=int, default=30,
                    help="抽样总数（默认 30，锚定集规模）")
    ap.add_argument("--seed", type=int, default=42, help="层内抽样种子（默认 42）")
    ap.add_argument("--out", default="evaluation/ax/anchor_set.jsonl",
                    help="锚定集 jsonl 落盘路径")
    ap.add_argument("--report", help="抽样摘要 Markdown 落盘路径")
    ap.add_argument("--validate", action="store_true", help="离线自检")
    args = ap.parse_args(argv)

    if args.validate:
        try:
            print(json.dumps(self_validate(), ensure_ascii=False))
            return 0
        except (SampleError, AssertionError) as e:
            print(f"sample_audit --validate 失败: {e}", file=sys.stderr)
            return 1
    try:
        entries, summary = sample(
            Path(args.fenixd_root), args.total, args.seed,
            Path(args.runs_dir) if args.runs_dir else None,
            Path(args.code_review_dir) if args.code_review_dir else None)
    except SampleError as e:
        print(f"sample_audit 错误: {e}", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n"
                           for e in entries), encoding="utf-8")
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(render_md(summary), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
