#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""canary.py — L4 私有金丝雀集管理（分层抽样 / 季度轮换 / 轮出标记）。

SPEC: add-canary-release-gate（评测集程序 §13.2 清单交付单元 15）。

设计稿 §4 L4：私有金丝雀 20–30 格，同分布抽出后只在发布门运行，季度轮换
1/3，是抗过拟合的最后一道闸。

子命令:
  sample   从 L1（data/path2/snapshot_manifest.json，组 R/A/S）与 L2
           （l2a 任务包 / l2b 绿地卡，族标签）池按 层(来源×族/组) 占比分层
           抽样（最大余数法 + 季度种子确定性排名），落 set.json；
  rotate   季度轮换 1/3：确定性选出 ceil(active_n/3) 名轮出者标记
           ``released``，同层从池内补位——集合规模不变、各族比例 ±1 格
           （capability spec「轮换」场景口径）；
  release  显式轮出标记：把指定成员标记 ``released``（泄漏/人工处置），
           可选 --refill 同层补位维持规模。

D1 防火墙纪律：set.json 入库但只含成员 ID 与内容哈希（content_sha256），
不含任务内容——ID/哈希即可支撑发布门对账与漂移检测，任务本体留在各池
manifest，不进金丝雀面。轮出者并入可见池（released 标记后可复用进开发
可见评测批次）。

抽样确定性口径与 replay_job 同款（sha256 种子排名，不依赖解释器随机数）：
  rank = sha256(f"{quarter}|{池 manifest sha256}|{id})") 十六进制排序。

用法:
  python3 evaluation/canary.py sample --quarter 2026-Q4
  python3 evaluation/canary.py rotate --quarter 2027-Q1
  python3 evaluation/canary.py release --ids api-01,l2a-03 --reason leak

退出码: 0 = 完成 · 1 = 基架错误（池/set.json 缺失损坏、参数非法、--ids
不在集合等）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

try:
    from replay_job import allocate, file_sha256
except ImportError:  # 以仓库根为 cwd 运行（README 用法姿态）
    from evaluation.replay_job import allocate, file_sha256

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_SET = EVAL_ROOT / "canary" / "set.json"
DEFAULT_L1_MANIFEST = REPO_ROOT / "data" / "path2" / "snapshot_manifest.json"
DEFAULT_L2A_MANIFEST = REPO_ROOT / "data" / "l2a" / "l2a_manifest.json"
DEFAULT_L2B_MANIFEST = REPO_ROOT / "data" / "l2b" / "l2b_manifest.json"
DEFAULT_L2A_TASKS = REPO_ROOT / "data" / "l2a" / "tasks"
DEFAULT_L2B_CARDS = REPO_ROOT / "data" / "l2b" / "cards"

DEFAULT_SIZE = 24          # 设计稿 §4 L4：20–30 格
ROTATE_FRACTION = 3        # 季度轮换 1/3
SET_SCHEMA = 1
QUARTER_RE = re.compile(r"^(\d{4})-Q([1-4])$")

RELEASED = "released"
ACTIVE = "active"


# ── 池装载（最小结构校验，形态漂移 → 基架错误） ────────────────────────────


def _hash_files(root: Path) -> str | None:
    """目录内容哈希（sorted relpath + 字节流）；目录缺失返回 None。"""
    if not root.is_dir():
        return None
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        h.update(p.relative_to(root).as_posix().encode("utf-8"))
        h.update(b"\x00")
        h.update(p.read_bytes())
    return h.hexdigest()


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"manifest 读取/解析失败: {path}: {e}", file=sys.stderr)
        return None


def load_pools(args) -> list | None:
    """三源池 → 统一格 [{id, source, stratum, content_sha256}]；结构漂移
    打印指向性错误并返回 None（调用方 rc=1 收口）。"""
    cells: list = []

    l1 = _load_json(Path(args.l1_manifest))
    if not isinstance(l1, list) or not l1:
        print(f"L1 池为空或非列表: {args.l1_manifest}", file=sys.stderr)
        return None
    for e in l1:
        if not isinstance(e, dict) or not str(e.get("name") or "").strip():
            print(f"L1 池条目结构漂移（缺 name）: {args.l1_manifest}", file=sys.stderr)
            return None
        anchor = json.dumps({"name": e["name"], "group": e.get("group"),
                             "patient": e.get("patient"),
                             "anchor_commit": e.get("anchor_commit")},
                            sort_keys=True, ensure_ascii=False)
        cells.append({"id": str(e["name"]), "source": "l1",
                      "stratum": f"l1:{e.get('group') or '?'}",
                      "content_sha256": hashlib.sha256(
                          anchor.encode("utf-8")).hexdigest()})

    l2a = _load_json(Path(args.l2a_manifest))
    tasks = (l2a or {}).get("tasks") if isinstance(l2a, dict) else None
    if not isinstance(tasks, list) or not tasks:
        print(f"L2A 池为空或缺 tasks 列表: {args.l2a_manifest}", file=sys.stderr)
        return None
    for t in tasks:
        tid = str((t or {}).get("task_id") or "").strip()
        if not tid:
            print(f"L2A 池条目结构漂移（缺 task_id）: {args.l2a_manifest}", file=sys.stderr)
            return None
        content = _hash_files(Path(args.l2a_tasks) / tid)
        if content is None:  # 任务包缺席 → 退化锚点（提交三元组）
            anchor = json.dumps({"base": t.get("base_commit"),
                                 "ref": t.get("reference_commit"),
                                 "repo": t.get("repo")},
                                sort_keys=True, ensure_ascii=False)
            content = hashlib.sha256(anchor.encode("utf-8")).hexdigest()
        cells.append({"id": tid, "source": "l2a",
                      "stratum": f"l2a:{t.get('family') or '?'}",
                      "content_sha256": content})

    l2b = _load_json(Path(args.l2b_manifest))
    cards = (l2b or {}).get("cards") if isinstance(l2b, dict) else None
    if not isinstance(cards, list) or not cards:
        print(f"L2B 池为空或缺 cards 列表: {args.l2b_manifest}", file=sys.stderr)
        return None
    for c in cards:
        cid = str((c or {}).get("id") or "").strip()
        if not cid:
            print(f"L2B 池条目结构漂移（缺 id）: {args.l2b_manifest}", file=sys.stderr)
            return None
        content = _hash_files(Path(args.l2b_cards) / cid)
        if content is None:
            anchor = json.dumps(c, sort_keys=True, ensure_ascii=False)
            content = hashlib.sha256(anchor.encode("utf-8")).hexdigest()
        cells.append({"id": cid, "source": "l2b",
                      "stratum": f"l2b:{c.get('family') or '?'}",
                      "content_sha256": content})

    seen = set()
    for c in cells:
        if c["id"] in seen:
            print(f"池内 ID 跨源冲突: {c['id']}", file=sys.stderr)
            return None
        seen.add(c["id"])
    return cells


# ── 确定性种子（replay_job 同款口径） ──────────────────────────────────────


def cell_rank(seed_text: str, cell_id: str) -> str:
    """季度种子 × 格 ID → sha256 十六进制排名键（抽样确定性不依赖解释器
    随机数实现；replay_job.rank_key 同款公式）。"""
    return hashlib.sha256(f"{seed_text}|{cell_id}".encode("utf-8")).hexdigest()


def current_quarter() -> str:
    t = time.gmtime()
    return f"{t.tm_year}-Q{(t.tm_mon - 1) // 3 + 1}"


def check_quarter(q: str) -> str | None:
    if not QUARTER_RE.match(q or ""):
        return f"--quarter 非法（须为 YYYY-Qn，实际 {q!r}）"
    return None


# ── set.json 读写（D1：只含 ID 与哈希，不含任务内容） ──────────────────────


def load_set(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"set.json 读取/解析失败: {path}: {e}", file=sys.stderr)
        return None
    if not isinstance(data, dict) or not isinstance(data.get("members"), list):
        print(f"set.json 结构漂移（非对象或缺 members 列表）: {path}", file=sys.stderr)
        return None
    return data


def active_members(s: dict) -> list:
    return [m for m in s["members"] if m.get("status") != RELEASED]


def released_members(s: dict) -> list:
    return [m for m in s["members"] if m.get("status") == RELEASED]


def dump_set(path: Path, s: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    members = s["members"]
    s["active_n"] = sum(1 for m in members if m.get("status") != RELEASED)
    s["released_n"] = sum(1 for m in members if m.get("status") == RELEASED)
    path.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


# ── 分层抽样 / 补位（层内比例保持） ────────────────────────────────────────


def pick_stratified(pool: list, size: int, seed_text: str,
                    exclude: set) -> list:
    """层(source×stratum)占比分配（最大余数法）→ 层内种子排名取前 k。
    exclude 中的 ID 不参与；某层候选不足时按该层剩余全取（真实池短缺由
    调用方按规模缺口处置）。"""
    usable = [c for c in pool if c["id"] not in exclude]
    strata = sorted({c["stratum"] for c in usable})
    counts = {st: sum(1 for c in usable if c["stratum"] == st) for st in strata}
    alloc = allocate(counts, min(size, len(usable)))
    picked = []
    for st in strata:
        ranked = sorted((c for c in usable if c["stratum"] == st),
                        key=lambda c: (cell_rank(seed_text, c["id"]), c["id"]))
        picked.extend(ranked[:alloc[st]])
    picked.sort(key=lambda c: (c["stratum"], c["id"]))
    return picked


def member_of(cell: dict, quarter: str) -> dict:
    return {"id": cell["id"], "source": cell["source"], "stratum": cell["stratum"],
            "content_sha256": cell["content_sha256"], "status": ACTIVE,
            "added_quarter": quarter}


def rank_in_stratum(pool: list, stratum: str, seed_text: str,
                    exclude: set) -> list:
    """指定层的池内候选按种子排名（ID 兜底平局）。"""
    cands = [c for c in pool if c["stratum"] == stratum and c["id"] not in exclude]
    return sorted(cands, key=lambda c: (cell_rank(seed_text, c["id"]), c["id"]))


def refill_strata(pool: list, wanted: dict, seed_text: str,
                  exclude: set) -> list:
    """按 {stratum: k} 同层补位；层内候选不足时余量从其余有候选层补齐
    （比例优先在同层保持，池短缺时如实降级，调用方留痕）。"""
    out: list = []
    deficit = 0
    for st, k in sorted(wanted.items()):
        take = rank_in_stratum(pool, st, seed_text, exclude)[:k]
        deficit += k - len(take)
        out.extend(take)
    if deficit > 0:  # 层内不足 → 其余层剩余候选补齐
        have = {c["id"] for c in out} | exclude
        rest = sorted((c for c in pool if c["id"] not in have),
                      key=lambda c: (cell_rank(seed_text, c["id"]), c["id"]))
        out.extend(rest[:deficit])
    return out


# ── 子命令 ─────────────────────────────────────────────────────────────────


def cmd_sample(args) -> int:
    err = check_quarter(args.quarter)
    if err:
        print(err, file=sys.stderr)
        return 1
    if args.size <= 0:
        print(f"--size 须为正整数（实际 {args.size}）", file=sys.stderr)
        return 1
    set_path = Path(args.set)
    if set_path.is_file() and not args.force:
        print(f"set.json 已存在（{set_path}）；重建须显式 --force"
              "（金丝雀集不得静默重抽）", file=sys.stderr)
        return 1
    pool = load_pools(args)
    if pool is None:
        return 1
    if len(pool) < args.size:
        print(f"池不足（pool={len(pool)} < size={args.size}）：金丝雀集须从"
              "更大的 L1/L2 池抽取，拒绝以不足的池建集", file=sys.stderr)
        return 1
    manifest_shas = {
        "l1": file_sha256(Path(args.l1_manifest)),
        "l2a": file_sha256(Path(args.l2a_manifest)),
        "l2b": file_sha256(Path(args.l2b_manifest)),
    }
    seed_text = f"{args.quarter}|canary-sample|{manifest_shas['l1']}|{manifest_shas['l2a']}|{manifest_shas['l2b']}"
    picked = pick_stratified(pool, args.size, seed_text, exclude=set())
    if len(picked) < args.size:
        print(f"分层抽样后不足（{len(picked)} < {args.size}）", file=sys.stderr)
        return 1
    s = {
        "schema": SET_SCHEMA,
        "kind": "canary_set",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "quarter": args.quarter,
        "size": args.size,
        "seed_text": seed_text,
        "pool_manifest_sha256": manifest_shas,
        "members": [member_of(c, args.quarter) for c in picked],
    }
    dump_set(set_path, s)
    print(json.dumps({"action": "sample", "set": str(set_path),
                      "quarter": args.quarter, "size": args.size,
                      "active_n": s["active_n"], "released_n": s["released_n"],
                      "strata": sorted({m["stratum"] for m in picked})},
                     ensure_ascii=False))
    return 0


def cmd_rotate(args) -> int:
    err = check_quarter(args.quarter)
    if err:
        print(err, file=sys.stderr)
        return 1
    set_path = Path(args.set)
    s = load_set(set_path)
    if s is None:
        return 1
    if s.get("quarter") == args.quarter and not args.force:
        print(f"set.json 已处于 {args.quarter}（同季度重跑须显式 --force；"
              "轮换只指向新季度）", file=sys.stderr)
        return 1
    pool = load_pools(args)
    if pool is None:
        return 1
    active = active_members(s)
    if not active:
        print("集合无 active 成员，无可轮换", file=sys.stderr)
        return 1
    out_n = max(1, -(-len(active) // ROTATE_FRACTION))  # ceil(active/3) ≥ 1
    seed_text = f"{args.quarter}|canary-rotate"
    # 轮出者按层分配（与入场同一最大余数法）+ 层内种子排名——全局排名会
    # 偏斜到单层，破坏「各族比例 ±1 格」的轮换不变量。
    strata = sorted({m["stratum"] for m in active})
    counts = {st: sum(1 for m in active if m["stratum"] == st) for st in strata}
    out_alloc = allocate(counts, min(out_n, len(active)))
    outgoing = []
    for st in strata:
        cand = sorted((m for m in active if m["stratum"] == st),
                      key=lambda m: (cell_rank(seed_text, m["id"]), m["id"]))
        outgoing.extend(cand[:out_alloc[st]])
    out_ids = {m["id"] for m in outgoing}

    # 轮出者标记 released（capability spec「轮换」：轮出者标记 released）
    released_q = args.quarter
    for m in s["members"]:
        if m["id"] in out_ids:
            m["status"] = RELEASED
            m["released_quarter"] = released_q
            m["release_reason"] = "rotate"

    # 同层补位保持规模与各族比例（±1 格）
    wanted: dict = {}
    for m in outgoing:
        wanted[m["stratum"]] = wanted.get(m["stratum"], 0) + 1
    exclude = {m["id"] for m in s["members"]}  # 现役与已轮出者都不再入集
    replacements = refill_strata(pool, wanted, seed_text, exclude)
    replaced = len(replacements)
    if replaced < len(outgoing):
        print(f"警告: 补位不足（{replaced}/{len(outgoing)}）——池同层候选短缺，"
              "集合规模将低于既定值", file=sys.stderr)
    s["members"].extend(member_of(c, args.quarter) for c in replacements)
    s["quarter"] = args.quarter
    s["rotated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    s["last_rotate"] = {"quarter": args.quarter, "outgoing_n": len(outgoing),
                        "refilled_n": replaced,
                        "outgoing_ids": sorted(out_ids)}
    dump_set(set_path, s)
    print(json.dumps({"action": "rotate", "set": str(set_path),
                      "quarter": args.quarter,
                      "outgoing": sorted(out_ids), "refilled": replaced,
                      "active_n": s["active_n"], "released_n": s["released_n"]},
                     ensure_ascii=False))
    return 0


def cmd_release(args) -> int:
    ids = [x.strip() for x in (args.ids or "").split(",") if x.strip()]
    if not ids:
        print("--ids 须为逗号分隔的非空成员 ID 清单", file=sys.stderr)
        return 1
    set_path = Path(args.set)
    s = load_set(set_path)
    if s is None:
        return 1
    by_id = {m["id"]: m for m in s["members"]}
    missing = [i for i in ids if i not in by_id]
    if missing:
        print(f"--ids 不在集合内: {', '.join(missing)}", file=sys.stderr)
        return 1
    quarter = args.quarter or current_quarter()
    err = check_quarter(quarter)
    if err:
        print(err, file=sys.stderr)
        return 1
    reason = args.reason or "manual"
    marked = []
    for i in ids:
        m = by_id[i]
        if m.get("status") == RELEASED:
            continue  # 幂等：已 released 的成员重复标记不改写历史
        m["status"] = RELEASED
        m["released_quarter"] = quarter
        m["release_reason"] = reason
        marked.append(i)

    refilled = []
    if args.refill and marked:
        pool = load_pools(args)
        if pool is None:
            return 1
        wanted: dict = {}
        for i in marked:
            st = by_id[i]["stratum"]
            wanted[st] = wanted.get(st, 0) + 1
        exclude = {m["id"] for m in s["members"]}
        replacements = refill_strata(pool, wanted,
                                     f"{quarter}|canary-release", exclude)
        s["members"].extend(member_of(c, quarter) for c in replacements)
        refilled = [c["id"] for c in replacements]
    dump_set(set_path, s)
    print(json.dumps({"action": "release", "set": str(set_path),
                      "marked": sorted(marked), "reason": reason,
                      "quarter": quarter, "refilled": sorted(refilled),
                      "active_n": s["active_n"], "released_n": s["released_n"]},
                     ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="L4 私有金丝雀集管理（分层抽样 / 季度轮换 / 轮出标记；set.json 只含 ID 与哈希）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--set", default=str(DEFAULT_SET), help="金丝雀集路径")
        p.add_argument("--l1-manifest", default=str(DEFAULT_L1_MANIFEST))
        p.add_argument("--l2a-manifest", default=str(DEFAULT_L2A_MANIFEST))
        p.add_argument("--l2b-manifest", default=str(DEFAULT_L2B_MANIFEST))
        p.add_argument("--l2a-tasks", default=str(DEFAULT_L2A_TASKS),
                       help="L2A 任务包根（内容哈希锚点）")
        p.add_argument("--l2b-cards", default=str(DEFAULT_L2B_CARDS),
                       help="L2B 卡根（内容哈希锚点）")

    p = sub.add_parser("sample", help="从 L1/L2 池分层抽样建集")
    common(p)
    p.add_argument("--quarter", help="抽样季度种子（YYYY-Qn；缺省取当前季度）")
    p.add_argument("--size", type=int, default=DEFAULT_SIZE,
                   help=f"集合规模（缺省 {DEFAULT_SIZE}，设计稿 L4：20–30）")
    p.add_argument("--force", action="store_true", help="覆盖既有 set.json 重建")
    p.set_defaults(fn=cmd_sample)

    p = sub.add_parser("rotate", help="季度轮换 1/3（轮出者标记 released + 同层补位）")
    common(p)
    p.add_argument("--quarter", help="轮换目标季度（YYYY-Qn；缺省取当前季度）")
    p.add_argument("--force", action="store_true", help="允许同季度重跑（幂等重选）")
    p.set_defaults(fn=cmd_rotate)

    p = sub.add_parser("release", help="显式轮出标记（--ids；--refill 同层补位）")
    common(p)
    p.add_argument("--ids", help="逗号分隔的成员 ID 清单")
    p.add_argument("--reason", help="轮出原因（缺省 manual；如 leak）")
    p.add_argument("--quarter", help="标记季度（缺省取当前季度）")
    p.add_argument("--refill", action="store_true", help="同层补位维持集合规模")
    p.set_defaults(fn=cmd_release)

    args = ap.parse_args(argv)
    if args.quarter is None and hasattr(args, "cmd"):
        if args.cmd in ("sample", "rotate"):
            args.quarter = current_quarter()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
