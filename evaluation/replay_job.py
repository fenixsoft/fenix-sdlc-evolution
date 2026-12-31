#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""月度回放作业（SEAGym replay 视图：「回放不伤老行为」，设计稿 §6.2 第 3 条）。

SPEC: add-monthly-replay-job。

按月种子从 Path 2 池（data/path2/snapshot_manifest.json）分层抽 10 格 L1，
以当前外科医生跑 baseline 臂，对照冻结期望 → 回归清单 → 报告 + 告警文件：

  抽样（D3/D5）→ build_sandboxes.py --only 增量沙箱就绪（完整且新鲜则 skip）
  → run_replay.py --arm baseline --spec <spec> 回放（复用其冻结尺判定，
  不重写判定器，D4）→ 逐格 verdict 汇总 → evaluation/reports/replay_<YYYY-MM>/
  下落 report.md（按 reports/replay_template.md 模板填充）+ report.html +
  metrics.json + alert.json（D1 最小 schema）。

「被看见」通道：批次目录含 metrics.json 与 report.html，report_index.py 的
目录发现自动把 replay_<YYYY-MM> 收录进跨批索引（观测面 v1 报告链）；
alert.json 的专门告警消费属观测面 v2 发布门面板，不在本工具范围。

回归判定口径：verdict=fail（冻结期望 pass 集未全保持）= 回归格；
framework-error / ruler-invalid / ruler-mismatch / infra 属非有效信号，
不计回归（重放判定不过 ≠ 基架失败，协议 §4）。infra（rc=2）按协议
替换重跑一次（--rerun 标记）。

用法:
  python3 evaluation/replay_job.py --month 2026-12             # 全流程
  python3 evaluation/replay_job.py --month 2026-12 --dry-run   # 只抽样，打印确定性 JSON
  python3 evaluation/replay_job.py --month 2026-12 --from-runs # 用既有运行记录补报告（不回放）

退出码: 0 = 作业完成（回归是有效信号，告警语义在 alert.json，不影响退出码）
        1 = 基架错误（month 非法 / manifest 或模板缺失损坏 / 占位符填充不全）
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

try:
    from run_replay import read_spec_state
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.run_replay import read_spec_state

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_MANIFEST = REPO_ROOT / "data" / "path2" / "snapshot_manifest.json"
DEFAULT_REPORTS_ROOT = EVAL_ROOT / "reports"
DEFAULT_RUNS_DIR = EVAL_ROOT / "runs"
DEFAULT_TEMPLATE = DEFAULT_REPORTS_ROOT / "replay_template.md"
SANDBOX_BASE = EVAL_ROOT / "sandboxes"
DEFAULT_FENIXD_ROOT = Path("/root/fenixd")

REPLAY_ARM = "baseline"
SAMPLE_N_DEFAULT = 10
DEFAULT_TIMEOUT_S = 7200  # 覆盖 P1 实测墙钟 p90（91 分钟）的格级超时缺省
DEFAULT_PARALLEL = 4  # 协议 §3.9：不同 spec 可并行（默认 4），同一沙箱永不并发
INFRA_RERUN_SLEEP_S = 30  # rc=2 替换重跑前的间隔（与 run_batch 同口径）

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

# run_replay 退出码（0/3 有效信号；1 基架；2 infra）内「非有效信号」的 verdict 面
NON_SIGNAL_VERDICTS = {"framework-error", "ruler-invalid", "ruler-mismatch"}


# ── 抽样（design D3 分层 + D5 确定性）────────────────────────────────


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pool(manifest_path: Path):
    """读取抽样池 manifest 并做最小结构校验。失败打印指向性指引并返回 None
    （调用方按基架错误 rc=1 收口；守卫口径对齐 run_replay.load_snapshot_manifest）。
    """
    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"snapshot_manifest 读取/解析失败: {e}", file=sys.stderr)
        return None
    if not isinstance(entries, list) or not entries:
        print(f"snapshot_manifest 为空或非列表: {manifest_path}", file=sys.stderr)
        return None
    for e in entries:
        if not isinstance(e, dict) or "name" not in e:
            print(f"snapshot_manifest 条目结构漂移（非对象或缺 name 键）: {manifest_path}",
                  file=sys.stderr)
            return None
    return entries


def allocate(counts: dict, total: int) -> dict:
    """最大余数法（Hamilton）按占比分配：floor 后按小数余量降序补齐，
    余量同值按组名字典序优先（确定性平局裁决）。"""
    n = sum(counts.values())
    if n <= 0:
        return {g: 0 for g in counts}
    base = {g: total * c // n for g, c in counts.items()}
    remain = total - sum(base.values())
    order = sorted(counts, key=lambda g: (-(total * counts[g] % n), g))
    for g in order[:remain]:
        base[g] += 1
    return base


def rank_key(month: str, manifest_sha: str, name: str) -> str:
    """组内确定性排名键：月度种子（月 + 池快照 sha256）× 格名。

    用 sha256 十六进制排序而非 random.sample——抽样确定性不依赖 Python
    版本的随机数实现细节，同月同池快照在任何解释器上抽到同一组格子（D5）。
    """
    return hashlib.sha256(f"{month}|{manifest_sha}|{name}".encode("utf-8")).hexdigest()


def pick_sample(entries: list, month: str, manifest_sha: str, sample_n: int):
    """分层抽样。返回 (sampled_entries 按格名排序, allocation dict)。"""
    groups = sorted({str(e.get("group") or "?") for e in entries})
    counts = {g: sum(1 for e in entries if str(e.get("group") or "?") == g)
              for g in groups}
    alloc = allocate(counts, sample_n)
    sampled = []
    for g in groups:
        cells = sorted((e for e in entries if str(e.get("group") or "?") == g),
                       key=lambda e: e["name"])
        k = min(alloc[g], len(cells))
        ranked = sorted(cells, key=lambda e: (rank_key(month, manifest_sha, e["name"]),
                                              e["name"]))
        sampled.extend(ranked[:k])
    sampled.sort(key=lambda e: e["name"])
    return sampled, alloc


def _parse_anchor(entry: dict):
    raw = entry.get("anchor_date")
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return datetime.fromisoformat(raw.strip())
    except ValueError:
        return None


def era_interval(entries: list):
    """anchor_date 区间 → (min, max) datetime；全部缺失/不可解析返回 None。"""
    dates = [d for d in (_parse_anchor(e) for e in entries) if d is not None]
    return (min(dates), max(dates)) if dates else None


def era_label(interval) -> str:
    return f"{interval[0].isoformat()} ~ {interval[1].isoformat()}" if interval else "—"


# ── 沙箱就绪（增量）与回放执行 ───────────────────────────────────────


def load_env_file(path: Path) -> dict:
    """KEY=value 环境文件（生产 daemon systemd.env 形态）→ dict（与 run_batch 同口径）。"""
    out = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def sandbox_fresh(spec: str) -> bool:
    """沙箱新鲜 = STATE.md 尚无该 SPEC 注册（上月回放残留 → 陈旧）。"""
    sandbox = SANDBOX_BASE / spec
    if not sandbox.is_dir():
        return True
    return not read_spec_state(sandbox, spec)


def ensure_sandbox(spec: str, fenixd_root: Path, env: dict, log_f) -> dict:
    """build_sandboxes.py --only 增量沙箱就绪。

    完整且新鲜的沙箱 → skipped（任务 1.1 的「已构建自动 skip」）；陈旧
    （上月回放残留 STATE 注册，run_replay 会拒绝重放）→ --force 重建。
    返回 {"ok": bool, "stage": "sandbox", "stderr": ...}。
    """
    force = not sandbox_fresh(spec)
    cmd = [sys.executable, str(EVAL_ROOT / "build_sandboxes.py"), "--only", spec,
           "--fenixd-root", str(fenixd_root)] + (["--force"] if force else [])
    log_f.write(f"# cmd: {' '.join(cmd)}\n")
    log_f.flush()
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), stdout=log_f,
                          stderr=subprocess.STDOUT, env=env)
    if proc.returncode != 0:
        return {"ok": False,
                "reason": f"沙箱就绪失败（rc={proc.returncode}{'，已 --force 重建陈旧沙箱' if force else ''}），"
                          f"详见 {log_f.name}"}
    return {"ok": True, "forced": force}


def run_replay_cell(spec: str, attempt: int, rerun: bool, args, env: dict,
                    log_dir: Path) -> dict:
    """单格回放：run_replay.py --arm baseline --spec <spec>（复用冻结尺判定）。

    返回 {"rc", "run_record", "record", "verdict", "log"}；record 为运行记录
    JSON 内容（无记录时 None）。"""
    log_path = log_dir / f"{spec}.r{attempt}{'-rerun' if rerun else ''}.log"
    fenixd_root = Path(args.fenixd_root).resolve()
    cmd = [sys.executable, str(EVAL_ROOT / "run_replay.py"), "--arm", REPLAY_ARM,
           "--spec", spec, "--timeout", str(args.timeout),
           "--fenixd-root", str(fenixd_root)]
    if rerun:
        cmd.append("--rerun")
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log_f:
        log_f.write(f"# cmd: {' '.join(cmd)}\n# started: "
                    f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
        log_f.flush()
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), stdout=log_f,
                              stderr=subprocess.STDOUT, env=env)
    wallclock = round(time.monotonic() - started, 1)
    run_record_path, record = None, None
    try:
        text = log_path.read_text(encoding="utf-8")
        # 工具最后一行 stdout 为 JSON 摘要（run_replay 契约，run_batch 同款解析）
        for line in reversed(text.splitlines()):
            line = line.strip()
            if line.startswith("{") and '"run_record"' in line:
                d = json.loads(line)
                run_record_path = d.get("run_record")
                break
    except (OSError, json.JSONDecodeError):
        pass
    if run_record_path:
        try:
            record = json.loads(Path(run_record_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            record = None
    return {"rc": proc.returncode, "run_record": run_record_path, "record": record,
            "wallclock": wallclock, "log": str(log_path)}


def run_cell(spec: str, args, env: dict, log_dir: Path) -> dict:
    """一格全流程：沙箱就绪 → 回放（infra 替换重跑一次）→ 归纳。

    rc=1/2 与无记录都不重试（仅 rc=2 按协议替换重跑一次）；基架失败是
    有效观测面（非有效信号单列），不静默重试掩盖。
    """
    attempts, rerun = [], False
    for attempt in range(2):
        sb_log = log_dir / f"{spec}.sandbox.r{attempt}.log"
        with sb_log.open("w", encoding="utf-8") as log_f:
            sb = ensure_sandbox(spec, Path(args.fenixd_root).resolve(), env, log_f)
        if not sb.get("ok"):
            return {"spec": spec, "rc": 1, "stage": "sandbox", "record": None,
                    "run_record": None, "verdict": None, "rerun": rerun,
                    "reason": sb.get("reason"), "wallclock": None, "log": str(sb_log)}
        res = run_replay_cell(spec, attempt, rerun, args, env, log_dir)
        attempts.append(res)
        if res["rc"] != 2 or rerun:
            break
        # rc=2 infra：协议允许替换重跑一次
        rerun = True
        time.sleep(INFRA_RERUN_SLEEP_S)
    final = attempts[-1]
    record = final.get("record")
    verdict = str(record.get("verdict")) if isinstance(record, dict) else None
    reason = None
    if not isinstance(record, dict):
        reason = f"无运行记录（rc={final['rc']}）"
    elif verdict == "fail":
        reason = "冻结期望 pass 集未全保持"
    elif verdict in NON_SIGNAL_VERDICTS or str(verdict).startswith("infra"):
        reason = (record.get("reason") or "")[:120] or f"非有效信号 verdict={verdict}"
    return {"spec": spec, "rc": final["rc"], "stage": "replay", "record": record,
            "run_record": final.get("run_record"), "verdict": verdict,
            "rerun": rerun, "reason": reason, "wallclock": final.get("wallclock"),
            "log": final.get("log")}


def load_record_from_runs(runs_dir: Path, spec: str, arm: str):
    """--from-runs 补报路径：取该格该臂最新运行记录（排除 .rejudge.json）。"""
    cands = []
    for p in runs_dir.glob(f"{spec}.{arm}.*.json"):
        if ".rejudge." in p.name:
            continue
        try:
            cands.append((p.stat().st_mtime, p))
        except OSError:
            continue
    if not cands:
        return None, None
    _, path = max(cands)
    try:
        return json.loads(path.read_text(encoding="utf-8")), str(path)
    except (OSError, json.JSONDecodeError):
        return None, str(path)


# ── 报告渲染（replay_template.md 填充 + 最小 md→HTML 转换）──────────


def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


_TABLE_SEP_RE = re.compile(r"^\|[\s:\-|]+\|$")


def md_to_html(md: str, title: str) -> str:
    """模板子集的最小确定性 md→HTML 转换（标题/引用/表格/列表/段落/行内码）。"""
    lines = md.splitlines()
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if line.startswith("### "):
            out.append(f"<h3>{_inline(line[4:].strip())}</h3>")
            i += 1
        elif line.startswith("## "):
            out.append(f"<h2>{_inline(line[3:].strip())}</h2>")
            i += 1
        elif line.startswith("# "):
            out.append(f"<h1>{_inline(line[2:].strip())}</h1>")
            i += 1
        elif line.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(f"<p>{_inline(lines[i][2:].strip())}</p>")
                i += 1
            out.append(f"<blockquote>{''.join(buf)}</blockquote>")
        elif stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            # 分隔行（|---|---|）按行内容判定并剔除，不参与表体
            sep_idx = None
            for j, r in enumerate(rows):
                if j > 0 and set("".join(r)) <= set("-: "):
                    sep_idx = j
                    break
            body_rows = rows
            if sep_idx is not None:
                body_rows = rows[:sep_idx] + rows[sep_idx + 1:]
            head, body = body_rows[0], body_rows[1:]
            tr_head = "".join(f"<th>{_inline(c)}</th>" for c in head)
            tr_body = "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>"
                              for r in body)
            out.append(f"<table><thead><tr>{tr_head}</tr></thead><tbody>{tr_body}</tbody></table>")
        elif stripped.startswith("- "):
            buf = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                buf.append(f"<li>{_inline(lines[i].strip()[2:])}</li>")
                i += 1
            out.append(f"<ul>{''.join(buf)}</ul>")
        else:
            out.append(f"<p>{_inline(stripped)}</p>")
            i += 1
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body {{ margin:0; padding:24px; background:#f8fafc; color:#1a1f2e;
       font:14px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;
       font-variant-numeric:tabular-nums; }}
h1 {{ font-size:18px; margin:0 0 12px; }}
h2 {{ font-size:15px; margin:20px 0 8px; border-bottom:1px solid #e5e7eb; padding-bottom:4px; }}
h3 {{ font-size:14px; margin:14px 0 6px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; background:#fff; margin:8px 0; }}
th, td {{ border:1px solid #e5e7eb; padding:6px 10px; text-align:left; }}
thead th {{ background:#eef2f7; }}
tbody tr:nth-child(even) {{ background:#f8fafc; }}
blockquote {{ margin:12px 0; padding:8px 14px; border-left:3px solid #cbd5e1;
             color:#374151; background:#fff; }}
blockquote p {{ margin:2px 0; }}
code {{ background:#eef2f7; padding:1px 4px; border-radius:3px;
       font:12px/1.4 Consolas,monospace; }}
p {{ margin:6px 0; }}
</style>
</head>
<body>
{''.join(out)}
</body>
</html>"""


def fill_template(template_text: str, ctx: dict) -> str:
    """占位符填充；残留 {{...}} 视为模板漂移，显式失败（不落半填充报告）。"""
    out = template_text
    for k, v in ctx.items():
        out = out.replace("{{" + k + "}}", v)
    leftovers = sorted(set(re.findall(r"\{\{([a-z_]+)\}\}", out)))
    if leftovers:
        raise RuntimeError(f"模板占位符未填充（模板与实现漂移）: {leftovers}")
    return out


# ── 报告内容组装 ─────────────────────────────────────────────────────


def _dash(v) -> str:
    return "—" if v is None or v == "" else str(v)


def _rel(path: Path) -> str:
    try:
        rel = os.path.relpath(path, REPO_ROOT)
        return rel if not rel.startswith("..") else str(path)
    except ValueError:
        return str(path)


def build_context(month: str, generated_at: str, manifest_sha: str, pool: list,
                  sampled: list, allocation: dict, results: list,
                  alert_rel: str) -> dict:
    """模板占位符 → 值（全部字符串）。"""
    sampled_rows = "\n".join(
        f"| {_dash(e.get('group'))} | `{e['name']}` | `{e.get('patient', '—')}` | "
        f"{_dash(e.get('anchor_date'))} |"
        for e in sampled) or "| — | — | — | — |"

    res_rows = []
    for r in results:
        rec = r.get("record") if isinstance(r.get("record"), dict) else {}
        note = []
        if r.get("rerun"):
            note.append("infra 重跑一次")
        if r.get("reason"):
            note.append(str(r["reason"])[:80])
        res_rows.append(
            f"| `{r['spec']}` | {_dash(r.get('verdict'))} | {_dash(rec.get('frozen_pass_n'))} | "
            f"{_dash(rec.get('replay_pass_n'))} | {len(rec.get('regressed_scenarios') or [])} | "
            f"{_dash(r.get('wallclock'))} | {_dash('；'.join(note))} |")
    result_rows = "\n".join(res_rows) or "| — | — | — | — | — | — | — |"

    regressed = [r["spec"] for r in results if r.get("verdict") == "fail"]
    if regressed:
        lines = [f"回归 {len(regressed)} 格（冻结期望 pass 集未在重放全保持）：", "",
                 "| 格 | 回归场景 |", "|---|---|"]
        for r in results:
            if r.get("verdict") == "fail":
                rec = r.get("record") or {}
                scs = rec.get("regressed_scenarios") or []
                shown = "、".join(f"`{s}`" for s in scs[:8]) + ("…" if len(scs) > 8 else "")
                lines.append(f"| `{r['spec']}` | {shown or '—'} |")
        lines += ["", f"已写告警文件：`{alert_rel}`（D1 schema）。"]
        regressed_section = "\n".join(lines)
    else:
        regressed_section = f"无（regressed_n = 0）。告警文件仍按 D1 schema 落盘：`{alert_rel}`。"

    nonsignal = [r for r in results
                 if r.get("verdict") != "fail" and r.get("verdict") != "pass"]
    if nonsignal:
        lines = ["以下格的结局不是有效判定信号（基架/infra/尺子不可判定），不进回归清单、不计通过率分母：",
                 "", "| 格 | verdict | rc | 原因 |", "|---|---|---|---|"]
        for r in nonsignal:
            rec = r.get("record") or {}
            lines.append(f"| `{r['spec']}` | {_dash(r.get('verdict') or rec.get('verdict'))} | "
                         f"{_dash(r.get('rc'))} | {_dash(str(r.get('reason'))[:100])} |")
        nonsignal_section = "\n".join(lines)
    else:
        nonsignal_section = "无（全部样本均产出有效判定信号）。"

    era_pool = era_interval(pool)
    era_sampled = era_interval(sampled)
    era_note = (f"样本患者提交锚定于上列区间（逐格患者提交见 §1）；结论解读须考虑"
                f"患者树时代漂移风险（协议 §7 已知局限：OS/依赖漂移可能影响部分"
                f"历史任务，R 组 Sep 期患者另有三重时代风险，按组分层解读）。")

    if regressed:
        alert_section = (f"**已触发告警**：回归 {len(regressed)} 格（"
                         f"{ '、'.join(f'`{s}`' for s in regressed) }）。"
                         f"告警文件：`{alert_rel}`（schema 见 design.md D1）。")
    else:
        alert_section = f"未触发（regressed_n = 0）。告警文件：`{alert_rel}`。"

    return {
        "month": month,
        "generated_at": generated_at,
        "pool_n": str(len(pool)),
        "sampled_n": str(len(sampled)),
        "sample_n": str(len(sampled)),
        "manifest_sha256": manifest_sha,
        "sampled_table_rows": sampled_rows,
        "result_table_rows": result_rows,
        "regressed_section": regressed_section,
        "nonsignal_section": nonsignal_section,
        "era_pool": era_label(era_pool),
        "era_sampled": era_label(era_sampled),
        "era_note": era_note,
        "alert_section": alert_section,
    }


def build_metrics(month: str, generated_at: str, manifest_sha: str, pool: list,
                  sampled: list, allocation: dict, results: list) -> dict:
    regressed = [r["spec"] for r in results if r.get("verdict") == "fail"]
    passed = [r["spec"] for r in results if r.get("verdict") == "pass"]
    nonsignal = [r["spec"] for r in results
                 if r.get("verdict") not in ("fail", "pass")]
    return {
        "kind": "monthly_replay",
        "month": month,
        "generated_at": generated_at,
        "manifest_sha256": manifest_sha,
        "pool_n": len(pool),
        "allocation": allocation,
        "era_pool": era_label(era_interval(pool)),
        "era_sampled": era_label(era_interval(sampled)),
        "sampled": [{"spec": e["name"], "group": e.get("group"),
                     "patient": e.get("patient"), "anchor_date": e.get("anchor_date")}
                    for e in sampled],
        "results": [{"spec": r["spec"], "verdict": r.get("verdict"), "rc": r.get("rc"),
                     "regressed_scenarios": ((r.get("record") or {}).get("regressed_scenarios")
                                             if isinstance(r.get("record"), dict) else None),
                     "frozen_pass_n": ((r.get("record") or {}).get("frozen_pass_n")
                                       if isinstance(r.get("record"), dict) else None),
                     "replay_pass_n": ((r.get("record") or {}).get("replay_pass_n")
                                       if isinstance(r.get("record"), dict) else None),
                     "rerun": r.get("rerun"), "reason": r.get("reason"),
                     "wallclock": r.get("wallclock"), "run_record": r.get("run_record")}
                    for r in results],
        "regressed": regressed,
        "regressed_n": len(regressed),
        "counts": {"total": len(results), "pass": len(passed),
                   "regressed": len(regressed), "non_signal": len(nonsignal)},
    }


def build_alert(month: str, generated_at: str, era: str, sampled_names: list,
                regressed: list) -> dict:
    """D1 最小 schema（观测面与告警消费方的稳定契约，不增删字段）。"""
    return {
        "month": month,
        "era": era,
        "sampled": sampled_names,
        "regressed": regressed,
        "regressed_n": len(regressed),
        "generated_at": generated_at,
    }


# ── main ─────────────────────────────────────────────────────────────


def write_batch(batch_dir: Path, metrics: dict, alert: dict, report_md: str,
                report_html: str) -> None:
    batch_dir.mkdir(parents=True, exist_ok=True)
    (batch_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (batch_dir / "alert.json").write_text(
        json.dumps(alert, ensure_ascii=False, indent=2), encoding="utf-8")
    (batch_dir / "report.md").write_text(report_md, encoding="utf-8")
    (batch_dir / "report.html").write_text(report_html, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="月度回放作业（SEAGym replay：月抽 10 格 L1 baseline 重跑 → 回归清单 → 报告+告警）")
    ap.add_argument("--month", required=True, help="报告月份 YYYY-MM（抽样种子的一部分）")
    ap.add_argument("--sample", type=int, default=SAMPLE_N_DEFAULT,
                    help=f"抽样格数（缺省 {SAMPLE_N_DEFAULT}）")
    ap.add_argument("--dry-run", action="store_true",
                    help="只抽样并打印确定性 JSON，不建沙箱不回放不落盘")
    ap.add_argument("--from-runs", action="store_true",
                    help="跳过沙箱与回放，用 --runs-dir 既有运行记录补报告（断点补报）")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--reports-root", default=str(DEFAULT_REPORTS_ROOT))
    ap.add_argument("--runs-dir", default=str(DEFAULT_RUNS_DIR))
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--fenixd-root", default=str(DEFAULT_FENIXD_ROOT),
                    help="外科医生检出（钉扎检出，协议 §1.1）")
    ap.add_argument("--env-file", help="KEY=value 环境文件（生产 daemon systemd.env），合并进子进程环境")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S,
                    help=f"单格回放超时秒（缺省 {DEFAULT_TIMEOUT_S}）")
    ap.add_argument("--parallel", type=int, default=DEFAULT_PARALLEL,
                    help=f"并行格数（缺省 {DEFAULT_PARALLEL}；不同 spec 才可并行）")
    args = ap.parse_args(argv)

    if not MONTH_RE.match(args.month):
        print(f"--month 非法（须为 YYYY-MM，实际 {args.month!r}）", file=sys.stderr)
        return 1
    if args.sample <= 0:
        print(f"--sample 须为正整数（实际 {args.sample}）", file=sys.stderr)
        return 1

    manifest_path = Path(args.manifest).resolve()
    pool = load_pool(manifest_path)
    if pool is None:
        return 1
    manifest_sha = file_sha256(manifest_path)
    sampled, allocation = pick_sample(pool, args.month, manifest_sha, args.sample)
    if not sampled:
        print("抽样结果为空（池结构漂移？），拒绝产出名义报告", file=sys.stderr)
        return 1

    if args.dry_run:
        # 确定性可检验面：不含任何时间戳字段，同月同池快照两次运行逐字节一致（D5）
        print(json.dumps({
            "month": args.month,
            "manifest_sha256": manifest_sha,
            "pool_n": len(pool),
            "allocation": allocation,
            "era_pool": era_label(era_interval(pool)),
            "era_sampled": era_label(era_interval(sampled)),
            "sampled": [{"spec": e["name"], "group": e.get("group"),
                         "patient": e.get("patient"), "anchor_date": e.get("anchor_date")}
                        for e in sampled],
        }, ensure_ascii=False))
        return 0

    template_path = Path(args.template).resolve()
    try:
        template_text = template_path.read_text(encoding="utf-8")
    except OSError as e:
        print(f"报告模板读取失败: {e}", file=sys.stderr)
        return 1

    generated_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    runs_dir = Path(args.runs_dir).resolve()
    results: list = []

    if args.from_runs:
        # 断点补报：不建沙箱不回放，逐格取最新 baseline 运行记录
        for e in sampled:
            spec = e["name"]
            record, rec_path = load_record_from_runs(runs_dir, spec, REPLAY_ARM)
            verdict = str(record.get("verdict")) if isinstance(record, dict) else None
            reason = None
            if record is None:
                reason = f"运行记录缺失（{spec}.{REPLAY_ARM}.*.json）"
            elif verdict == "fail":
                reason = "冻结期望 pass 集未全保持"
            elif verdict in NON_SIGNAL_VERDICTS or str(verdict).startswith("infra"):
                reason = ((record.get("reason") or "")[:120]
                          or f"非有效信号 verdict={verdict}")
            results.append({"spec": spec, "rc": None, "stage": "from-runs",
                            "record": record, "run_record": rec_path,
                            "verdict": verdict, "rerun": False, "reason": reason,
                            "wallclock": (record.get("wallclock")
                                          if isinstance(record, dict) else None),
                            "log": None})
    else:
        env = dict(os.environ)
        if args.env_file:
            env_file = Path(args.env_file).resolve()
            try:
                env.update(load_env_file(env_file))
            except OSError as e:
                print(f"--env-file 读取失败: {e}", file=sys.stderr)
                return 1
            if not env.get("ANTHROPIC_BASE_URL") and not env.get("ANTHROPIC_AUTH_TOKEN"):
                print("警告: --env-file 未提供 ANTHROPIC_BASE_URL/ANTHROPIC_AUTH_TOKEN，"
                      "重放可能因网关不可达而 blocked（协议 §3.8）", file=sys.stderr)
        fenixd_root = Path(args.fenixd_root).resolve()
        if not fenixd_root.is_dir():
            print(f"--fenixd-root 不存在: {fenixd_root}", file=sys.stderr)
            return 1
        log_dir = runs_dir / f"replay_{args.month}"
        log_dir.mkdir(parents=True, exist_ok=True)
        # 同一沙箱永不并发（协议 §3.9）：抽样清单内 spec 互异，按格并行安全
        workers = max(1, min(args.parallel, len(sampled)))
        if workers == 1:
            for e in sampled:
                results.append(run_cell(e["name"], args, env, log_dir))
                r = results[-1]
                print(f"[{time.strftime('%H:%M:%S')}] {r['spec']} → rc={r['rc']} "
                      f"verdict={r.get('verdict')}", flush=True)
        else:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(run_cell, e["name"], args, env, log_dir)
                        for e in sampled]
                for fut in futs:
                    results.append(fut.result())
        results.sort(key=lambda r: r["spec"])

    regressed = [r["spec"] for r in results if r.get("verdict") == "fail"]
    batch_dir = Path(args.reports_root).resolve() / f"replay_{args.month}"
    alert = build_alert(args.month, generated_at,
                        era_label(era_interval(pool)),
                        [e["name"] for e in sampled], regressed)
    alert_rel = _rel(batch_dir / "alert.json")
    ctx = build_context(args.month, generated_at, manifest_sha, pool, sampled,
                        allocation, results, alert_rel)
    try:
        report_md = fill_template(template_text, ctx)
    except RuntimeError as e:
        print(f"{e}", file=sys.stderr)
        return 1
    report_html = md_to_html(report_md, f"月度回放报告 {args.month}")
    metrics = build_metrics(args.month, generated_at, manifest_sha, pool, sampled,
                            allocation, results)
    write_batch(batch_dir, metrics, alert, report_md, report_html)

    print(json.dumps({
        "batch_dir": str(batch_dir),
        "alert": str(batch_dir / "alert.json"),
        "regressed": alert["regressed_n"],
        "sampled": len(sampled),
        "non_signal": metrics["counts"]["non_signal"],
        "manifest_sha256": manifest_sha,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
