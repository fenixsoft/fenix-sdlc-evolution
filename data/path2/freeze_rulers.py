#!/usr/bin/env python3
"""freeze_rulers.py — 冻结 Path 2 尺子（协议 v2.1）：场景集 + 终局期望状态。

背景（P1 前置核查发现，2026-12-14）：
  12-04 版尺子 = 「归档 verification-report.md 场景表 × 重放产出的场景名级比对」。
  两个致命缺口：
  1. 场景 ID 由 planner-plan（LLM）逐次发明（SpecOS 文件无显式 id，报告 ID 形如
     ``skipalign-whitelist-prefix-hit``），重放时 planner-plan 重新出题必然产生不同
     ID → 名级比对对任何臂都是「冻结 pass 集全缺失」，尺子零灵敏度。
  2. 归档报告可能是中途 bug-found 轮的报告（Sep 期框架 verified 轮不重写报告）：
     R 组 10 条里 6 条的归档表全 fail / 大半 fail，但其 SPEC 均已 pushed 归档。

v2.1 尺子（本脚本产出，build_sandboxes 注入沙箱、run_replay.judge 消费）：
  - 场景集 = 生产 daemon ``.fenix/verify-progress/<spec>/test_scenarios.json``
    （原始运行实际冻结的集，30/30 在场）。沙箱预置该文件后，引擎走「场景冻结复用」
    路径（pm_engine/verification/pipeline.py:4833 起）跳过重新出题——重放执行的就是
    冻结 ID，名级比对成立。旧 schema（无 kind 的 Sep 期条目）本脚本做确定性归一：
    按步骤动作推断 kind（api/cli/web）、run 步骤 value→command（与引擎读侧迁移同款），
    其余（contract_version 缺失=1 → 引擎 v1→v2 端口/URL 迁移）留给引擎。
    归一结果经钉扎检出引擎的 ``validate_scenario_dicts`` 离线校验，错误逐条留痕。
  - 期望状态 = 生产 daemon ``.fenix/verify-progress/<spec>/report.json``（引擎末轮
    逐场景状态，机器可读）。报告全 pass（或 pass+warning）→ expected_pass = pass 集；
    报告含失败但 SPEC 已归档（pushed ⇒ 框架门禁要求全部 pass）→ ``inferred_all_pass``：
    expected_pass = 全部合法场景 ID（分析时可分层剔除）。场景集为空或零合法条目
    → ``ruler_valid=false``（verdict 不计算，格仍计入成本/轮数指标）。

产出：data/path2/rulers/<spec>/{test_scenarios.json, expected.json} + rulers_index.json。
用法：python3 data/path2/freeze_rulers.py [--progress-root /root/fenixd/.fenix/verify-progress]
            [--fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned] [--only a,b]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "snapshot_manifest.json"
ARCHIVE_ROOT_DEFAULT = Path("/root/fenixd/spec/archive")
PROGRESS_ROOT_DEFAULT = Path("/root/fenixd/.fenix/verify-progress")
FENIXD_ROOT_DEFAULT = Path("/mnt/docker-nvme/root/fenixd-eval-pinned")
OUT_DIR = HERE / "rulers"

REPORT_CONCLUSION = re.compile(r"##+ 结论：(.+)")
NEGATIVE_FORMS = ("未通过", "未全部通过", "未能通过", "❌")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def infer_kind(item: dict, kind_actions: dict) -> str | None:
    """旧 schema 条目（无 kind）按步骤动作推断 kind；无法判定返回 None。"""
    actions = {s.get("action") for s in item.get("steps", []) if isinstance(s, dict)}
    if not actions:
        return None
    if actions & set(kind_actions.get("api", ())):
        return "api"
    if actions <= set(kind_actions.get("cli", ())):
        return "cli"
    if actions & set(kind_actions.get("web", ())):
        return "web"
    return None


def normalize_item(item: dict, kind_actions: dict) -> tuple[dict, list[str]]:
    """确定性归一：补 kind（仅缺失时）、run 步骤 value→command（与引擎读侧迁移同款）。"""
    notes = []
    out = dict(item)
    if not out.get("kind"):
        k = infer_kind(item, kind_actions)
        if k:
            out["kind"] = k
            notes.append(f"kind inferred: {k}")
        else:
            notes.append("kind missing and not inferable")
    steps = out.get("steps")
    if isinstance(steps, list):
        new_steps = []
        for s in steps:
            if isinstance(s, dict) and s.get("action") == "run" and "value" in s and "command" not in s:
                s = {**{k: v for k, v in s.items() if k != "value"}, "command": s["value"]}
                if "kind inferred" not in " ".join(notes):
                    notes.append("run step value→command")
            new_steps.append(s)
        out["steps"] = new_steps
    return out, notes


def archived_conclusion(archive_root: Path, dir_name: str) -> str:
    p = archive_root / dir_name / "verification-report.md"
    if not p.is_file():
        return "missing"
    text = p.read_text(encoding="utf-8", errors="ignore")
    cs = REPORT_CONCLUSION.findall(text)
    last = cs[-1] if cs else ""
    if not cs:
        return "unknown"
    if any(w in last for w in NEGATIVE_FORMS):
        return "env" if "环境" in last else "fail"
    if "✅" in last or "通过" in last:
        return "pass"
    return "fail"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="冻结 Path 2 尺子（场景集 + 终局期望状态）")
    ap.add_argument("--progress-root", default=str(PROGRESS_ROOT_DEFAULT))
    ap.add_argument("--archive-root", default=str(ARCHIVE_ROOT_DEFAULT))
    ap.add_argument("--fenixd-root", default=str(FENIXD_ROOT_DEFAULT),
                    help="钉扎检出（提供引擎校验器 core.verify_engine.scenarios）")
    ap.add_argument("--manifest", default=str(MANIFEST))
    ap.add_argument("--only", help="逗号分隔 spec 名单")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(Path(args.fenixd_root).resolve()))
    try:
        from core.verify_engine.scenarios import KIND_ACTIONS, validate_scenario_dicts
    except Exception as e:  # noqa: BLE001
        print(f"引擎校验器不可用（--fenixd-root 指向钉扎检出）: {e}", file=sys.stderr)
        return 1

    entries = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    only = {s.strip() for s in args.only.split(",")} if args.only else None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index = []
    bad = 0
    for e in entries:
        name = e["name"]
        if only and name not in only:
            continue
        src_dir = Path(args.progress_root) / name
        src_set = src_dir / "test_scenarios.json"
        rec = {"name": name, "group": e.get("group"), "patient": e["patient"], "dir": e.get("dir")}
        if not src_set.is_file():
            rec.update(ruler_valid=False, reason="生产 verify-progress 无 test_scenarios.json")
            index.append(rec)
            bad += 1
            continue
        try:
            raw = json.loads(src_set.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            rec.update(ruler_valid=False, reason=f"test_scenarios.json 不可解析: {exc}")
            index.append(rec)
            bad += 1
            continue
        items = raw if isinstance(raw, list) else raw.get("scenarios", [])
        normalized, per_item_notes = [], []
        for it in items:
            if not isinstance(it, dict):
                per_item_notes.append({"id": None, "notes": ["non-dict entry dropped"]})
                continue
            nit, notes = normalize_item(it, KIND_ACTIONS)
            normalized.append(nit)
            if notes:
                per_item_notes.append({"id": it.get("id"), "notes": notes})
        errors = validate_scenario_dicts(normalized)
        invalid_ids = set()
        for err in errors:
            m = re.search(r"(?:scenario|场景)\s*[`'\"]?([A-Za-z0-9_.-]+)", err)
            if m:
                invalid_ids.add(m.group(1))
        valid_ids = [it["id"] for it in normalized if isinstance(it.get("id"), str) and it["id"] not in invalid_ids]

        # 期望状态：引擎末轮 report.json
        rep_path = src_dir / "report.json"
        status_by_id, rep_mtime, rep_ts = {}, None, None
        if rep_path.is_file():
            try:
                rep = json.loads(rep_path.read_text(encoding="utf-8"))
                rep_ts = rep.get("timestamp")
                for s in rep.get("scenarios", []):
                    sid = s.get("scenario_id") or s.get("id")
                    if sid:
                        status_by_id[sid] = s.get("status")
                rep_mtime = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(rep_path.stat().st_mtime))
            except (json.JSONDecodeError, OSError) as exc:
                per_item_notes.append({"id": None, "notes": [f"report.json 不可读: {exc}"]})
        dist = collections.Counter(status_by_id.values())
        has_failure = any(k in ("failed", "fail", "error") for k in dist)
        expected_pass = [sid for sid, st in status_by_id.items() if st == "pass"]
        inferred = False
        if has_failure:
            # 报告含失败但 SPEC 已归档：pushed ⇒ 框架门禁要求终局全 pass（报告为中途轮次/被
            # 后续回归运行覆写）→ 推断全 pass，分层标记供敏感性分析剔除
            inferred = True
            expected_pass = [sid for sid in valid_ids if sid not in status_by_id or status_by_id[sid] != "warning"]
        expected_pass = [sid for sid in expected_pass if sid in valid_ids]
        md_concl = archived_conclusion(Path(args.archive_root), e.get("dir", ""))
        ruler_valid = bool(expected_pass)
        rec.update({
            "ruler_valid": ruler_valid,
            "scenarios_n": len(normalized),
            "kinds": dict(collections.Counter(it.get("kind") or "LEGACY" for it in normalized)),
            "valid_n": len(valid_ids),
            "invalid_ids": sorted(invalid_ids),
            "expected_pass_n": len(expected_pass),
            "inferred_all_pass": inferred,
            "final_report_status_dist": dict(dist),
            "final_report_mtime": rep_mtime,
            "final_report_timestamp": rep_ts,
            "archived_md_conclusion": md_concl,
            "legacy_normalized_n": len(per_item_notes),
            "source_sha256": sha256_of(src_set),
            "reason": None if ruler_valid else "期望 pass 集为空（场景集为空/全部非法/报告无 pass）",
        })
        if not ruler_valid:
            bad += 1
        out = OUT_DIR / name
        out.mkdir(parents=True, exist_ok=True)
        # 冻结集只落合法条目：非法条目（如 Sep 期无 expected 的 json_path「键存在」断言）
        # 引擎读端本就会剔除，且「无理由缺场景回补」会拿备份反复尝试——直接以合法集
        # 为冻结集与备份，被剔除 ID 留痕在 expected.json
        frozen_set = [it for it in normalized if it.get("id") in set(valid_ids)]
        (out / "test_scenarios.json").write_text(json.dumps(frozen_set, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "_scenarios_full.json").write_text(json.dumps(frozen_set, ensure_ascii=False, indent=2), encoding="utf-8")
        rec["frozen_set_n"] = len(frozen_set)
        expected = {
            "spec": name, "group": e.get("group"), "patient": e["patient"],
            "expected_pass": expected_pass, "valid_ids": valid_ids,
            "inferred_all_pass": inferred, "ruler_valid": ruler_valid,
            "final_report_status_by_id": status_by_id,
            "final_report_mtime": rep_mtime, "archived_md_conclusion": md_concl,
            "validation_errors": errors[:50], "normalization_notes": per_item_notes,
            "source": {"progress_dir": str(src_dir), "test_scenarios_sha256": rec["source_sha256"]},
            "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        (out / "expected.json").write_text(json.dumps(expected, ensure_ascii=False, indent=2), encoding="utf-8")
        index.append(rec)
        print(f"[{'OK ' if ruler_valid else 'BAD'}] {e.get('group')} {name}: scenarios={len(normalized)} "
              f"kinds={rec['kinds']} valid={len(valid_ids)} expected_pass={len(expected_pass)}"
              f"{' (inferred all-pass: report had failures)' if inferred else ''} md={md_concl}"
              + (f" invalid={sorted(invalid_ids)[:3]}" if invalid_ids else ""))
    (OUT_DIR / "rulers_index.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "progress_root": str(args.progress_root), "fenixd_root": str(args.fenixd_root),
        "entries": index,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    valid_n = sum(1 for r in index if r.get("ruler_valid"))
    inferred_n = sum(1 for r in index if r.get("inferred_all_pass"))
    print(f"\n尺子冻结完成: {valid_n}/{len(index)} valid, inferred_all_pass={inferred_n}, invalid={bad} → {OUT_DIR}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
