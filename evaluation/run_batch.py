#!/usr/bin/env python3
"""run_batch.py — 消融评测批量驱动（无人值守：并发调度 / 断点续跑 / infra 替换重跑一次）。

协议落点（docs/help/guides/ablation-protocol.md v2.1 §3/§6）：
- 调度单元 = 「一个 spec 的全部重复」串成一条链，由同一 worker 顺序执行——
  同一沙箱永不并发（沙箱一次性：run_replay 要求新鲜沙箱），不同 spec 并行；
- 每格运行前 ``build_sandboxes.py --only <spec> --force`` 重建沙箱（删除重建 =
  从患者提交出发），运行后把沙箱内的 verification-report / STATE.md / daemon 日志
  尾部归档到 ``runs/<run_id>.artifacts/``（重放产物在重建前留痕，排障不必重跑）；
- infra 失败（run_replay rc=2）按协议**替换重跑一次**（``--rerun`` 标记），再失败
  即定格；
- 进度账本 ``runs/batch_<name>/progress.jsonl`` 追加写：断点续跑时已有账本行的
  (cell, repeat) 跳过（含 rc=2 已重试过的格：不二次重试，防「重跑到过为止」的选择偏差）；
- 运行环境：``--env-file``（生产 daemon 的 systemd.env 形态 KEY=value）合并进子进程
  环境（重放必须与生产同网关/同模型路由，否则 arbiter/repair 车道探针不可判定 →
  冻结闸拦截）；值不打印、不写账本；
- 每格记录起跑时宿主负载（load1）——judge 的 env 归因关心负载，跨臂比较时用于
  剔除/分层高负载窗口；
- 分支卫生：患者沙箱是钉扎检出（fenixd-eval-pinned）的 worktree，沙箱 daemon 创建的
  ``fenix/<spec>-<ts>`` 分支落在钉扎检出的 refs 上；``--cleanup-branches`` 在批次收口
  删除本次批次新增的 fenix/* refs（生产树 refs 零接触）。

用法：
  python3 evaluation/run_batch.py --plan evaluation/batches/p1_baseline.json \
      --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned \
      --env-file /root/fenixd/.fenix/systemd.env --parallel 4
  python3 evaluation/run_batch.py --plan ... --dry-run      # 只打印调度表
  python3 evaluation/run_batch.py --plan ... --finalize-only  # 只跑批末收口（报告链）
  python3 evaluation/run_batch.py --layer l2b \             # L2 卡层（与 --plan 互斥）：
      --l2b-limit 2 --fenixd-root /root/fenixd \            # 按卡清单生成 卡×两臂 cells，
      --env-file /root/fenixd/.fenix/systemd.env            # 分派 evaluation/l2_card_exec.py
退出码：0 全部格子有账本行 · 1 计划/环境错误 · 2 批次内仍有 infra 格（已重试一次）。

批末收口（SPEC add-eval-observability-report，fail-open）：批次执行完写 summary.json
后调用报告链——本批 runs 归档 → aggregate_metrics.py → repeatability.py →
report_html.py → report_index.py；任一步异常只记日志不阻断批次（summary.reports
登记各步成败）。``--finalize-only`` 跳过格子派发只跑该链（断点续跑后补报告；
``--runs-root`` / ``--reports-root`` 可覆盖默认落点，供契约测试隔离）。

单元格退出码沿用 run_replay / run_swebench 契约：0 判定过 · 3 判定不过（有效信号）·
1 基架错误 · 2 infra 失败。基架错误（rc=1）不自动重试（须人看日志），账本如实记录。
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
RUNS_DIR = EVAL_ROOT / "runs"
REPORTS_DIR = EVAL_ROOT / "reports"
LOG_TAIL_LINES = 4000  # daemon 日志归档尾部行数（全量日志留在沙箱重建前即丢弃）
RUN_JSONL_TAIL_LINES = 4000  # per-run 转录归档尾部行数（诊断层 usage 事件输入面）


def load_env_file(path: Path) -> dict:
    """解析 systemd.env 形态（KEY=value，值可带引号）。只返回非空 KEY。"""
    out = {}
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        if k:
            out[k] = v
    return out


def load_plan(path: Path) -> dict:
    plan = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict) or not isinstance(plan.get("cells"), list) or not plan["cells"]:
        raise ValueError(f"批次计划须为含非空 cells 列表的对象: {path}")
    for c in plan["cells"]:
        kind = c.get("tool", "replay")
        if kind == "replay" and not (c.get("spec") and c.get("arm")):
            raise ValueError(f"replay 格缺 spec/arm: {c}")
        if kind == "swebench" and not c.get("instance"):
            raise ValueError(f"swebench 格缺 instance: {c}")
        if kind == "l2b" and not (c.get("card") and c.get("arm")):
            raise ValueError(f"l2b 格缺 card/arm: {c}")
        if int(c.get("repeats", 1)) < 1:
            raise ValueError(f"repeats 须 ≥1: {c}")
    return plan


def build_l2b_plan(args) -> dict:
    """--layer l2b：按卡清单生成 L2 卡 × 两臂分派 cells（不要求 --plan）。

    选卡优先级：``--l2b-cards``（逗号分隔显式 id，供 fixture 冒烟）→
    ``--l2b-manifest``（data/l2b/l2b_manifest.json 全量，可 --l2b-family
    过滤 / --l2b-limit 截断）。每卡 × ``--l2b-arms`` 各生成一格
    {tool: l2b, card, arm}。
    """
    if args.l2b_cards:
        card_ids = [c.strip() for c in args.l2b_cards.split(",") if c.strip()]
    else:
        manifest_path = (Path(args.l2b_manifest) if not Path(args.l2b_manifest).is_absolute()
                         else Path(args.l2b_manifest))
        if not manifest_path.is_file():
            raise ValueError(f"l2b 清单不存在: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest.get("cards") if isinstance(manifest, dict) else None
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"l2b 清单无 cards 列表: {manifest_path}")
        card_ids = [e["id"] for e in entries if isinstance(e, dict) and e.get("id")]
        if args.l2b_family:
            families = set(args.l2b_family)
            card_ids = [e["id"] for e in entries
                        if isinstance(e, dict) and e.get("family") in families
                        and e.get("id")]
    if args.l2b_limit is not None and args.l2b_limit > 0:
        card_ids = card_ids[: args.l2b_limit]
    if not card_ids:
        raise ValueError("l2b 层选卡为空（检查 --l2b-cards / --l2b-family / 清单）")
    arms = [a.strip() for a in args.l2b_arms.split(",") if a.strip()]
    bad = [a for a in arms if a not in ("fenix", "bare_agent")]
    if bad:
        raise ValueError(f"l2b 臂非法（仅 fenix / bare_agent）: {bad}")
    cells = [{"tool": "l2b", "card": cid, "arm": arm, "repeats": args.l2b_repeats,
              "timeout": args.timeout, "group": f"l2b:{cid}"}
             for cid in card_ids for arm in arms]
    name = args.l2b_name or f"l2b_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    return {"name": name, "layer": "l2b", "cells": cells}


def list_fenix_branches(fenixd_root: Path) -> set:
    out = subprocess.run(
        ["git", "for-each-ref", "--format=%(refname)", "refs/heads/fenix/"],
        cwd=str(fenixd_root), capture_output=True, text=True, check=True).stdout
    return {l.strip() for l in out.splitlines() if l.strip()}


def delete_branches(fenixd_root: Path, refs: list) -> int:
    n = 0
    for r in refs:
        p = subprocess.run(["git", "update-ref", "-d", r], cwd=str(fenixd_root),
                           capture_output=True, text=True)
        n += (p.returncode == 0)
    return n


class Ledger:
    """progress.jsonl 追加账本（线程安全）。"""

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self.done: set = set()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                # 瞬态失败行（沙箱重建失败等基架瞬时错误）不计「已完成」，续跑时重试
                if r.get("transient"):
                    continue
                self.done.add((r["cell_id"], int(r["repeat"])))

    def has(self, cell_id: str, repeat: int) -> bool:
        return (cell_id, repeat) in self.done

    def append(self, row: dict) -> None:
        with self._lock:
            if not row.get("transient"):
                self.done.add((row["cell_id"], int(row["repeat"])))
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")


def cell_id(cell: dict) -> str:
    if cell.get("tool") == "l2b":
        # L2 卡格：l2b.<card>.<arm>（卡 id 含非路径安全字符时按原样保留——
        # 只作账本键与日志名，不作文件路径）
        return f"l2b.{cell['card']}.{cell['arm']}"
    return f"{cell.get('spec') or cell.get('instance')}.{cell.get('arm') or 'swebench'}"


_EXTERNAL_ARM_KINDS = ("external",)
_arm_kind_cache: dict | None = None


def arm_kind(arm_name: str) -> str | None:
    """查 arms.yaml 中臂的 kind（缺省 None = 常规重放臂）。

    臂清单唯一事实源是 arms.yaml；模块级缓存一次装载（批次内臂表不变），
    读取/解析失败返回 None（回落常规重放路径——未知臂由 run_replay/run_swebench
    按既有契约显式失败，不在此静默吞掉）。
    """
    global _arm_kind_cache
    if _arm_kind_cache is None:
        try:
            import yaml

            data = yaml.safe_load(
                (EVAL_ROOT / "arms" / "arms.yaml").read_text(encoding="utf-8"))
            arms = (data or {}).get("arms") if isinstance(data, dict) else None
            _arm_kind_cache = {
                name: (a.get("kind") if isinstance(a, dict) else None)
                for name, a in (arms or {}).items()
            } if isinstance(arms, dict) else {}
        except (OSError, ValueError, ImportError):
            _arm_kind_cache = {}
    return _arm_kind_cache.get(arm_name)


def _archive_artifacts(sandbox: Path, spec: str, dest: Path) -> list:
    """重放产物留痕（沙箱重建前）。只复制存在的文件，返回相对名列表。

    转录归档（SPEC add-diagnostics-aggregation 1.3）：沙箱 ``.fenix/runs/*.jsonl``
    尾部逐文件落 ``<dest>/runs/<原名>``——诊断层的 per-run usage 事件输入面
    （车道→阶段 token 归因与 harness_tax 组件成本从转录 usage 事件差分）。
    纯增量：只新增 ``runs/`` 子目录，既有候选文件与日志尾归档不动，既有消费
    方（aggregate_metrics 的 tests.diff / l3_window 标志注入等）零影响。
    """
    saved = []
    candidates = {
        "verification-report.md": sandbox / "spec" / "changes" / spec / "verification-report.md",
        "STATE.md": sandbox / ".fenix" / "STATE.md",
        "sandbox-config.yaml": sandbox / ".fenix" / "config.yaml",
        # 判定器落盘的引擎报告（bare_agent 臂的 verdict 证据 / 重放的末轮引擎读数）
        "verify-report.json": sandbox / ".fenix" / "verify-progress" / spec / "report.json",
        # 臂产出场景集（meta-eval P0：weak_oracle_planner 探针的 oracle 强度
        # in-vivo 证据面——断言密度/类型分布按格留痕；纯增量，既有消费方零影响）
        "test_scenarios.json": sandbox / ".fenix" / "verify-progress" / spec / "test_scenarios.json",
    }
    dest.mkdir(parents=True, exist_ok=True)
    for name, src in candidates.items():
        try:
            if src.is_file():
                (dest / name).write_bytes(src.read_bytes())
                saved.append(name)
        except OSError:
            pass
    log = sandbox / ".fenix" / "logs" / "fenixd.log"
    try:
        if log.is_file():
            lines = log.read_text(encoding="utf-8", errors="ignore").splitlines()
            (dest / "fenixd.tail.log").write_text("\n".join(lines[-LOG_TAIL_LINES:]), encoding="utf-8")
            saved.append("fenixd.tail.log")
    except OSError:
        pass
    runs_dir = sandbox / ".fenix" / "runs"
    try:
        if runs_dir.is_dir():
            transcripts_dir = dest / "runs"
            transcripts_dir.mkdir(parents=True, exist_ok=True)
            for src in sorted(runs_dir.glob("*.jsonl")):
                if not src.is_file():
                    continue
                try:
                    lines = src.read_text(encoding="utf-8", errors="ignore").splitlines()
                    (transcripts_dir / src.name).write_text(
                        "\n".join(lines[-RUN_JSONL_TAIL_LINES:]), encoding="utf-8")
                    saved.append(f"runs/{src.name}")
                except OSError:
                    continue
    except OSError:
        pass
    return saved


def _tail(path: Path, n: int = 15) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="ignore").splitlines()[-n:])
    except OSError:
        return ""


def _log_tracking(row: dict, tracking_uri: str | None) -> None:
    """运行记录写入 MLflow 实验运行库（SPEC add-eval-tracking-store，fail-open）。

    run_record 为空的格子（rebuild 失败行，无运行记录可写）直接跳过；
    mlflow 缺失 / tracking 模块不可用 / 写入异常 / 存储不可写一律只记
    WARNING，不影响批次（design D2——log_run 自身已 fail-open，本函数再兜
    一层防加载面异常）。幂等与并发串行化由 tracking.log_run 负责（D3）。
    """
    rec_path = row.get("run_record")
    if not rec_path:
        return
    try:
        record = json.loads(Path(rec_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"警告: tracking 跳过（运行记录不可读 {rec_path}）: {e}", file=sys.stderr)
        return
    try:
        try:
            from tracking import log_run
        except ImportError:  # 以 evaluation.run_batch 模块形态被导入时
            from evaluation.tracking import log_run
    except Exception as e:  # noqa: BLE001 — fail-open：加载面异常不阻断批次
        print(f"警告: tracking 模块不可用（{e}）；跳过写入（不阻断批次）", file=sys.stderr)
        return
    try:
        result = log_run(record, tracking_uri=tracking_uri)
    except Exception as e:  # noqa: BLE001 — fail-open（D2）
        print(f"警告: tracking.log_run 异常（{e}）；不阻断批次", file=sys.stderr)
        return
    if result is False:
        print(f"警告: tracking 写入失败（run_id={record.get('run_id')}）；不阻断批次",
              file=sys.stderr)
    elif result.get("duplicate"):
        print(f"tracking: {record.get('run_id')} 已存在（幂等跳过）", flush=True)
    else:
        print(f"tracking: {record.get('run_id')} 已写入"
              f"（params={result.get('params', 0)} metrics={result.get('metrics', 0)}"
              f" skipped={len(result.get('skipped', []))}）", flush=True)


def run_cell(cell: dict, repeat: int, args, env: dict, ledger: Ledger, log_dir: Path,
             tracking_uri: str | None = None) -> dict:
    """执行一格：重建沙箱（replay）→ 运行工具 → 归档产物 → 记账。infra 替换重跑一次。

    tracking_uri：MLflow 实验运行库地址（缺省 None = tracking.py 默认 URI）；
    修复 BUG（add-evaluation-integration-runner 冒烟实证）：tracking 接入时
    ``run_cell`` 内引用了未定义的 ``tracking_uri``（NameError 崩掉整个批次
    线程池），现由 main 显式穿参。
    """
    kind = cell.get("tool", "replay")
    cid = cell_id(cell)
    attempts = []
    for attempt in range(2):  # 0 首跑 · 1 infra 替换重跑
        rerun = attempt == 1
        ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        load1 = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
        started = time.monotonic()
        prefix = f"{cid}.r{repeat}{'.rerun' if rerun else ''}.{ts}"
        step_log = log_dir / f"{prefix}.log"
        if kind == "replay":
            spec = cell["spec"]
            rebuild = subprocess.run(
                [sys.executable, str(EVAL_ROOT / "build_sandboxes.py"), "--only", spec,
                 "--force", "--fenixd-root", args.fenixd_root],
                capture_output=True, text=True, env=env)
            if rebuild.returncode != 0:
                row = {"cell_id": cid, "repeat": repeat, "attempt": attempt, "rerun": rerun,
                       "rc": 1, "stage": "rebuild", "transient": True, "run_record": None, "verdict": None,
                       "load1_start": load1, "wallclock": round(time.monotonic() - started, 1),
                       "stderr_tail": _tail(step_log) or rebuild.stderr[-800:],
                       "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "log": str(step_log)}
                step_log.write_text(rebuild.stdout + "\n--- stderr ---\n" + rebuild.stderr, encoding="utf-8")
                ledger.append(row)
                return row
            if arm_kind(cell["arm"]) in _EXTERNAL_ARM_KINDS:
                # external 臂（如 bare_agent）分派到其专属执行器 run_bare：
                # 患者沙箱照常 --force 重建（新鲜性），其余臂路径不变
                cmd = [sys.executable, str(EVAL_ROOT / "run_bare.py"), "--spec", spec,
                       "--timeout", str(cell.get("timeout", args.timeout)),
                       "--agent", cell.get("agent", "claude"),
                       "--fenixd-root", args.fenixd_root] + (["--rerun"] if rerun else [])
            else:
                cmd = [sys.executable, str(EVAL_ROOT / "run_replay.py"), "--arm", cell["arm"],
                       "--spec", spec, "--timeout", str(cell.get("timeout", args.timeout)),
                       "--fenixd-root", args.fenixd_root] + (["--rerun"] if rerun else [])
        elif kind == "l2b":
            # L2 卡格（SPEC add-l2-card-executor）：分派 l2_card_exec（临时卡项目
            # 自建自管，无患者沙箱重建步）；--fenixd-root 兼作 --surgeon-root
            # （钉扎检出），env-file 透传（daemon/裸 agent 网关环境同源）
            cmd = [sys.executable, str(EVAL_ROOT / "l2_card_exec.py"),
                   "--card", cell["card"], "--arm", cell["arm"],
                   "--timeout", str(cell.get("timeout", args.timeout)),
                   "--surgeon-root", str(args.fenixd_root),
                   "--runs-root", str(Path(args.runs_root) if args.runs_root else RUNS_DIR)]
            if args.env_file:
                cmd += ["--env-file", args.env_file]
            if rerun:
                cmd += ["--rerun"]
        else:
            cmd = [sys.executable, str(EVAL_ROOT / "run_swebench.py"), "--instance", cell["instance"],
                   "--timeout", str(cell.get("timeout", args.timeout)),
                   "--fenixd-root", args.fenixd_root]
        with step_log.open("w", encoding="utf-8") as lf:
            lf.write(f"# cmd: {shlex.join(cmd)}\n# load1_start: {load1}\n# started: {ts}\n")
            lf.flush()
            proc = subprocess.run(cmd, cwd=str(EVAL_ROOT.parent), stdout=lf, stderr=subprocess.STDOUT,
                                  env=env)
        run_record, verdict, final_status, timed_out = None, None, None, None
        text = ""
        try:
            text = step_log.read_text(encoding="utf-8")
            # 工具最后一行 stdout 为 JSON 摘要（run_replay/run_swebench 契约）
            for line in reversed(text.splitlines()):
                line = line.strip()
                if line.startswith("{") and '"run_record"' in line:
                    d = json.loads(line)
                    run_record, verdict = d.get("run_record"), d.get("verdict")
                    final_status, timed_out = d.get("daemon_final_status"), d.get("timed_out")
                    break
        except (OSError, json.JSONDecodeError):
            pass
        artifacts = []
        if kind == "replay" and run_record:
            sandbox = EVAL_ROOT / "sandboxes" / cell["spec"]
            artifacts = _archive_artifacts(sandbox, cell["spec"],
                                           Path(run_record).with_suffix(".artifacts"))
        # rc=1 中「外科医生准备失败 / SPEC 注册失败 / 沙箱不完整」属基架瞬时错误
        # （并行 worktree 锁竞争等），标 transient：账本留痕但续跑时重试该格
        transient = proc.returncode == 1 and any(
            k in text for k in ("外科医生准备失败", "SPEC 注册失败", "沙箱不完整",
                                "沙箱非新鲜"))
        row = {"cell_id": cid, "repeat": repeat, "attempt": attempt, "rerun": rerun,
               "transient": transient,
               "rc": proc.returncode, "stage": "run", "run_record": run_record, "verdict": verdict,
               "daemon_final_status": final_status, "timed_out": timed_out,
               "load1_start": load1, "wallclock": round(time.monotonic() - started, 1),
               "artifacts": artifacts, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "log": str(step_log)}
        # 运行记录落盘后同步写入 MLflow 实验运行库（fail-open，不改变格子退出码）
        _log_tracking(row, tracking_uri)
        attempts.append(row)
        if proc.returncode != 2 or rerun:
            ledger.append(row)
            return row
        # rc=2 infra：协议允许替换重跑一次
        time.sleep(30)
    return attempts[-1]


def run_chain(cells: list, args, env: dict, ledger: Ledger, log_dir: Path, progress: dict,
              tracking_uri: str | None = None) -> list:
    """同 spec 链：一组格（同 spec 的多臂 × 多重复）由同一 worker 顺序执行。

    调度单元契约（模块头注释「同一沙箱永不并发」）：同一 spec 的全部格——
    不论臂与重复——共享同一沙箱路径且 run_replay 要求新鲜沙箱，必须串行；
    meta-eval 批次（20 格 × 7 臂，同格多臂）实测出旧实现「一格一 future」
    让同 spec 多臂并发重建沙箱相撞（HEAD != 患者），故按 spec 分组串链。
    """
    rows = []
    for cell in cells:
        for repeat in range(1, int(cell.get("repeats", 1)) + 1):
            if ledger.has(cell_id(cell), repeat):
                rows.append({"cell_id": cell_id(cell), "repeat": repeat, "skipped": True})
                continue
            if progress.get("stop"):
                rows.append({"cell_id": cell_id(cell), "repeat": repeat, "skipped": True, "reason": "stop flag"})
                continue
            row = run_cell(cell, repeat, args, env, ledger, log_dir, tracking_uri=tracking_uri)
            rows.append(row)
            print(f"[{time.strftime('%H:%M:%S')}] {row['cell_id']} r{row['repeat']}"
                  f"{' rerun' if row.get('rerun') else ''} → rc={row['rc']} verdict={row.get('verdict')}"
                  f" status={row.get('daemon_final_status')} wall={row.get('wallclock')}s"
                  f" (done {progress['done'] + 1}/{progress['total']})", flush=True)
            progress["done"] += 1
    return rows


def _run_step(name: str, cmd: list, timeout_s: int = 900) -> bool:
    """批末报告链单步执行（fail-open）：失败只记日志，返回是否成功。"""
    try:
        p = subprocess.run(cmd, cwd=str(EVAL_ROOT.parent), capture_output=True, text=True,
                           timeout=timeout_s)
        if p.returncode != 0:
            print(f"警告: 批末报告步骤 {name} 退出码 {p.returncode}（不阻断批次）"
                  f"\n  {p.stderr.strip()[-500:]}", file=sys.stderr)
            return False
        return True
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"警告: 批末报告步骤 {name} 失败（{e}）；不阻断批次", file=sys.stderr)
        return False


def archive_batch_runs(batch_dir: Path, dest: Path) -> int:
    """从账本收集本批运行记录归档进报告包（重放原始记录是聚合唯一消费源）。"""
    ledger = batch_dir / "progress.jsonl"
    if not ledger.is_file():
        return 0
    saved = 0
    for line in ledger.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        rec = r.get("run_record")
        if not rec:
            continue
        src = Path(rec)
        if not src.is_file():
            continue
        dest.mkdir(parents=True, exist_ok=True)
        target = dest / src.name
        if not target.exists():
            shutil.copy2(src, target)
        saved += 1
    return saved


def finalize_reports(plan: dict, plan_path: Path, batch_dir: Path,
                     reports_root: Path | None = None) -> dict:
    """批末报告链（SPEC add-eval-observability-report，fail-open）：

    本批 runs 归档 → aggregate_metrics.py（→ reports/<batch>/metrics.json）
    → repeatability.py（→ reports/<batch>/repeatability.json）
    → report_html.py（→ reports/<batch>/report.html）
    → report_index.py（→ reports/index.html）。
    任一步异常只记日志，不阻断批次。
    """
    reports_root = reports_root or REPORTS_DIR
    name = plan.get("name") or (plan_path.stem if plan_path else "l2b")
    dest = reports_root / name
    runs_dest = dest / "runs"
    steps: dict = {}
    try:
        steps["archive_runs"] = archive_batch_runs(batch_dir, runs_dest)
    except Exception as e:  # noqa: BLE001 — fail-open：报告链任何失败都不阻断批次
        print(f"警告: 批末报告步骤 archive_runs 失败（{e}）；不阻断批次", file=sys.stderr)
        steps["archive_runs"] = f"failed: {e}"
    py = sys.executable
    rulers_dir = EVAL_ROOT.parent / "data" / "path2" / "rulers"
    agg_cmd = [py, str(EVAL_ROOT / "aggregate_metrics.py"), "--runs", str(runs_dest),
               "--out", str(dest / "metrics.json")]
    if rulers_dir.is_dir():
        # 诊断层 oracle 分布输入面（add-diagnostics-aggregation）：仓内冻结
        # 场景集在场即显式传入（CLI 缺省封闭，不自动探测）
        agg_cmd += ["--rulers", str(rulers_dir)]
    steps["aggregate_metrics"] = _run_step(
        "aggregate_metrics", agg_cmd)
    steps["repeatability"] = _run_step(
        "repeatability",
        [py, str(EVAL_ROOT / "repeatability.py"), "--runs", str(runs_dest),
         "--out", str(dest / "repeatability.json")])
    if (dest / "metrics.json").is_file():
        steps["report_html"] = _run_step(
            "report_html",
            [py, str(EVAL_ROOT / "report_html.py"), "--metrics", str(dest / "metrics.json"),
             "--runs", str(runs_dest), "--out", str(dest / "report.html"), "--batch", name])
    else:
        print("警告: metrics.json 未产出，跳过 report_html 渲染", file=sys.stderr)
        steps["report_html"] = False
    steps["report_index"] = _run_step(
        "report_index",
        [py, str(EVAL_ROOT / "report_index.py"), "--reports-dir", str(reports_root),
         "--out", str(reports_root / "index.html")])
    print(f"批末报告链: {json.dumps(steps, ensure_ascii=False)}")
    return steps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="消融评测批量驱动（并发调度 / 断点续跑 / infra 重跑一次）")
    layer = ap.add_mutually_exclusive_group(required=True)
    layer.add_argument("--plan", help="批次计划 JSON（含 cells 列表）")
    layer.add_argument("--layer", choices=("l2b",),
                       help="内置分派层：l2b = 按 L2 卡清单生成 卡×两臂 cells（SPEC add-l2-card-executor）")
    ap.add_argument("--l2b-manifest", default="data/l2b/l2b_manifest.json",
                    help="l2b 层卡清单（--l2b-cards 未给时消费）")
    ap.add_argument("--l2b-cards", help="逗号分隔显式卡 id（覆盖清单选卡；fixture 冒烟用）")
    ap.add_argument("--l2b-arms", default="fenix,bare_agent",
                    help="l2b 层臂列表（逗号分隔，fenix / bare_agent）")
    ap.add_argument("--l2b-family", action="append", help="按族过滤清单卡（可重复）")
    ap.add_argument("--l2b-limit", type=int, help="截取前 N 张卡")
    ap.add_argument("--l2b-repeats", type=int, default=1, help="l2b 层每格重复次数（默认 1）")
    ap.add_argument("--l2b-name", help="l2b 批次名（缺省 l2b_<UTC时间戳>）")
    ap.add_argument("--fenixd-root", help="钉扎检出路径（worktree/归档尺/config 模板来源）；--finalize-only 时可省")
    ap.add_argument("--env-file", help="KEY=value 环境文件（生产 daemon systemd.env），合并进子进程环境")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=3600, help="单格超时秒（cells 可逐格覆盖）")
    ap.add_argument("--dry-run", action="store_true", help="只打印调度表，不执行")
    ap.add_argument("--finalize-only", action="store_true",
                    help="只跑批末收口（账本已有格的 runs 归档 + 报告链），不派发任何格子"
                         "（断点续跑后单独补报告 / 黑盒契约测试入口）")
    ap.add_argument("--runs-root", help="运行账本根目录覆盖（缺省 evaluation/runs；测试隔离用）")
    ap.add_argument("--reports-root", help="报告包根目录覆盖（缺省 evaluation/reports；测试隔离用）")
    ap.add_argument("--tracking-uri", default=None,
                    help="MLflow tracking 存储地址（缺省 sqlite:///<仓库根>/evaluation/tracking.db；"
                         "SPEC add-eval-tracking-store）")
    ap.add_argument("--allow-remote", action="store_true", help="放行带 remote 的 --fenixd-root（默认拒绝，见隔离联锁）")
    ap.add_argument("--cleanup-branches", action="store_true",
                    help="收口时删除本次批次运行期间新增的 fenix/* 分支（钉扎检出 refs）")
    args = ap.parse_args(argv)

    plan_path = None
    try:
        if args.layer:
            plan = build_l2b_plan(args)
        else:
            plan_path = Path(args.plan)
            plan = load_plan(plan_path)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"批次计划不可用: {e}", file=sys.stderr)
        return 1
    batch_name = plan.get("name") or (plan_path.stem if plan_path else "l2b")
    runs_root = Path(args.runs_root) if args.runs_root else RUNS_DIR
    reports_root = Path(args.reports_root) if args.reports_root else REPORTS_DIR
    batch_dir = runs_root / f"batch_{batch_name}"
    if args.finalize_only:
        # 收口专用：不碰沙箱/daemon/分支，跳过 fenixd-root 与 remote 联锁校验；
        # 退出码恒 0——fail-open 报告链的失败已在 stderr 留痕，不改变批次结论
        finalize_reports(plan, plan_path, batch_dir, reports_root=reports_root)
        return 0
    if not args.fenixd_root:
        print("--fenixd-root 必填（--finalize-only 除外）", file=sys.stderr)
        return 1
    fenixd_root = Path(args.fenixd_root).resolve()
    if not fenixd_root.is_dir():
        print(f"--fenixd-root 不存在: {fenixd_root}", file=sys.stderr)
        return 1
    # 隔离联锁：沙箱 daemon 的 evolution 车道会尝试 git push（重冒烟实证「todo.md git push
    # 失败」），--fenixd-root 若配了 remote（如 clone 自生产树的 origin），push 会写进
    # 生产仓 refs。要求零 remote（钉扎检出已 `git remote remove origin`）。
    remotes = subprocess.run(["git", "remote"], cwd=str(fenixd_root), capture_output=True, text=True).stdout.split()
    if remotes and not args.allow_remote:
        print(f"--fenixd-root 配置了 remote {remotes}：沙箱内 push 可能写进外部仓 refs。"
              f"请 `git -C {fenixd_root} remote remove <name>`（钉扎检出应零 remote），或显式 --allow-remote。",
              file=sys.stderr)
        return 1
    env = dict(os.environ)
    if args.env_file:
        try:
            env.update(load_env_file(Path(args.env_file)))
        except OSError as e:
            print(f"--env-file 读取失败: {e}", file=sys.stderr)
            return 1
        if "ANTHROPIC_BASE_URL" not in env or "ANTHROPIC_AUTH_TOKEN" not in env:
            print("警告: --env-file 未提供 ANTHROPIC_BASE_URL/ANTHROPIC_AUTH_TOKEN，"
                  "arbiter/repair 车道探针可能不可判定 → 冻结闸拦截首派发", file=sys.stderr)
    env.pop("PYTHONPATH", None)  # 与 run_replay.drive_daemon 同口径

    cells = plan["cells"]
    total_runs = sum(int(c.get("repeats", 1)) for c in cells)
    batch_dir = runs_root / f"batch_{plan.get('name') or (plan_path.stem if plan_path else 'l2b')}"
    log_dir = batch_dir / "logs"
    print(f"批次 {plan.get('name', '?')}: {len(cells)} 格 / {total_runs} 次 · 并行 {args.parallel} · "
          f"超时 {args.timeout}s · fenixd_root {fenixd_root} · 账本 {batch_dir / 'progress.jsonl'}")
    for c in cells:
        print(f"  - {cell_id(c)}  repeats={c.get('repeats', 1)}  group={c.get('group', '?')}"
              f"{'  [' + c['note'] + ']' if c.get('note') else ''}")
    if args.dry_run:
        print("dry-run：未执行。")
        return 0
    batch_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(batch_dir / "progress.jsonl")
    already = sum(1 for c in cells for r in range(1, int(c.get("repeats", 1)) + 1) if ledger.has(cell_id(c), r))
    if already:
        print(f"断点续跑：账本已有 {already}/{total_runs} 格，跳过。")
    (batch_dir / "plan.resolved.json").write_text(json.dumps({
        "plan": plan, "fenixd_root": str(fenixd_root), "parallel": args.parallel,
        "timeout": args.timeout, "env_file": bool(args.env_file),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "surgeon_base_commit": json.loads(json.dumps(
            [l.split(":", 1)[1].strip() for l in (EVAL_ROOT / "arms" / "arms.yaml").read_text().splitlines()
             if l.startswith("surgeon_base_commit:")])),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    branches_before = list_fenix_branches(fenixd_root)
    progress = {"done": 0, "total": total_runs, "stop": False}

    import signal

    def _stop(signum, _frame):
        progress["stop"] = True
        print(f"\n收到信号 {signum}：不再派发新格，等待在飞格收口…", flush=True)
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as ex:
        # 同 spec 格串成一条链（同一沙箱永不并发），不同 spec 链并行——
        # 链内保持计划格序（分批推进时快格先行的次序可复现）
        chains: dict = {}
        for c in cells:
            chains.setdefault(c.get("spec") or c.get("instance"), []).append(c)

        futs = [ex.submit(run_chain, chain_cells, args, env, ledger, log_dir, progress, args.tracking_uri)
                for chain_cells in chains.values()]
        for f in as_completed(futs):
            f.result()

    rows = [json.loads(l) for l in (batch_dir / "progress.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    transient = [r for r in rows if r.get("transient")]
    rows = [r for r in rows if not r.get("transient")]
    rc_count = {}
    for r in rows:
        rc_count[r.get("rc")] = rc_count.get(r.get("rc"), 0) + 1
    infra = [r for r in rows if r.get("rc") == 2]
    base_err = [r for r in rows if r.get("rc") == 1]
    summary = {"batch": plan.get("name"), "rows": len(rows), "rc_counts": rc_count,
               "transient_rebuild_failures": len(transient),
               "infra_after_retry": len(infra), "harness_errors": len(base_err),
               "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if args.cleanup_branches:
        new_refs = sorted(list_fenix_branches(fenixd_root) - branches_before)
        summary["branches_deleted"] = delete_branches(fenixd_root, new_refs)
    (batch_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    # 批末报告链（fail-open）：任何失败只记 stderr，不改变批次退出码。
    # （fix：finalize_reports 返回值本就是步骤结果 dict，此前误下标 ["steps"]
    # 令每个含格批次在收尾 KeyError 崩溃——add-eval-observability-report 引入
    # 的回归，bare_agent_smoke 批次实测暴露后按返回值原样消费修复。）
    summary["reports"] = finalize_reports(plan, plan_path, batch_dir,
                                          reports_root=reports_root)
    (batch_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    if base_err:
        print("基架错误格（rc=1，须人看日志）: " + ", ".join(r["cell_id"] + f" r{r['repeat']}" for r in base_err))
    return 2 if infra else 0


if __name__ == "__main__":
    sys.exit(main())
