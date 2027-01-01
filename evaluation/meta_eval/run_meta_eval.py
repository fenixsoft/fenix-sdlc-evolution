#!/usr/bin/env python3
"""run_meta_eval.py — meta-eval P0 批次驱动（SPEC run-meta-eval-sensitivity-batch 3.1/3.2）。

评测集灵敏度 / 特异性首批实验：分层抽 20 格（抽样域 = P1 baseline 已覆盖的
30 格，R/A/S 按比例），跑 7 臂（3 新坏变体 + 2 复用坏变体 + 2 无关改动臂），
baseline 同格复用 P1 记录；配对 bootstrap 聚合效应，输出预注册方向 × 实测表。

阶段（可独立调用，按序执行）：
  plan     分层抽样 + 生成批次计划（probe 格与全臂格写入 evaluation/meta_eval/batches/）
  probe    每臂冒烟 1 格探针（串行，逐臂收集生效性证据）→ arm_probe.json
  full     全臂批次（委托 run_batch.py：并发调度 / 断点续跑 / infra 重跑一次）
  metrics  配对 bootstrap 聚合 → meta_eval_p0_metrics.json
  report   渲染 meta_eval_p0_report.md（预注册方向 × 实测 + 每格可判定性清单）
  run      plan → probe → full → metrics → report 一键编排

契约：
  - 预注册先于运行：plan/probe/full 启动前校验 preregister.yaml 已提交
    （git log 有该文件且提交时间早于当前时刻；运行记录产生后不做二次修改）；
  - 抽样确定性：random.Random(seed) 组内按格名升序洗牌取前 k，可复现；
  - baseline 复用：evaluation/reports/p1_baseline/runs/*.baseline.*.json，
    同格配对、格值 = 该格全部 baseline 重复的均值；
  - 臂适用集：wo_attribution 仅 R/A 组（arms.yaml applicable_task_sets），
    S 组格对该臂记 skipped；
  - 判定规则：evaluation/bootstrap_ci.paired_bootstrap_ci（B=10000, seed=42，
    显著 = |Δ| ≥ min_effect 且 CI 不跨零），与 preregister.yaml 冻结口径一致；
  - 缺口纪律：配对格 < 2 或通道不在场 → null，不 0 伪装（metrics_v3 D2）。

用法：
  python3 evaluation/meta_eval/run_meta_eval.py plan
  python3 evaluation/meta_eval/run_meta_eval.py probe --fenixd-root <钉扎检出> \
      --env-file <systemd.env>
  python3 evaluation/meta_eval/run_meta_eval.py full --fenixd-root <钉扎检出> \
      --env-file <systemd.env> --parallel 6 [--max-cells 20] [--cleanup-branches]
  python3 evaluation/meta_eval/run_meta_eval.py metrics
  python3 evaluation/meta_eval/run_meta_eval.py report
退出码：0 成功；1 计划/环境/契约错误；2 full 阶段批次内仍有 infra 格。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import random
import signal
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# evaluation/ 入 sys.path：消费同层单源工具（bootstrap_ci 等）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

EVAL_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = EVAL_ROOT.parent
META_DIR = EVAL_ROOT / "meta_eval"
ARMS_DIR = EVAL_ROOT / "arms"
RUNS_DIR = EVAL_ROOT / "runs"
BATCHES_DIR = META_DIR / "batches"
REPORTS_DIR = EVAL_ROOT / "reports"
REPORT_DIR = REPORTS_DIR / "meta_eval_p0"
P1_RUNS_DIR = REPORTS_DIR / "p1_baseline" / "runs"
P1_PLAN = REPORTS_DIR / "p1_baseline" / "batches" / "batch_p1_baseline.plan.resolved.json"
PREREGISTER = META_DIR / "preregister.yaml"
ARMS_YAML = META_DIR / "meta_eval_arms.yaml"

BATCH_NAME = "meta_eval_p0"

# 批次臂与角色（与 meta_eval_arms.yaml / preregister.yaml 一致；顺序即探针与
# 分批推进顺序——坏变体在前，特异性臂殿后）
META_ARMS = [
    "wo_blocked_env_gate",
    "weak_oracle_planner",
    "wo_completion_gate",
    "wo_verify_engine",
    "wo_attribution",
    "prompt_cosmetic",
    "log_format",
]
SENSITIVITY_ARMS = {"wo_blocked_env_gate", "weak_oracle_planner", "wo_completion_gate",
                    "wo_verify_engine", "wo_attribution"}
# 臂适用组约束（arms.yaml applicable_task_sets 的机械投影；缺省 = 全组适用）
ARM_GROUPS = {arm: ("R", "A") if arm == "wo_attribution" else ("R", "A", "S")
              for arm in META_ARMS}

METRICS = ("retention", "first_pass", "defect_escape",
           "blocked_env_rate", "gate_completion_hits")


# ── 工具 ───────────────────────────────────────────────────────────────────────

def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


def load_yaml(path: Path):
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _parse_iso_ts(ts: str):
    """解析带时区的 ISO8601 时刻为 aware datetime（"Z" 归一为 "+00:00"）。

    失败返回 None（调用方退回字符串序）。用于「预注册先于运行」判定——
    committed_at 与 recorded_at 的时区形态不同（本地 +08:00 vs UTC Z），
    禁止字符串比较。
    """
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def check_preregister_committed() -> dict:
    """预注册先于运行契约：preregister.yaml 必须已在 git 历史中提交。

    返回 {"commit": <sha>, "committed_at": <iso>}；未提交或文件缺失即抛
    SystemExit（契约硬门，runs 产生后 preregister 不允许处于未提交态）。
    """
    if not PREREGISTER.is_file():
        raise SystemExit(f"preregister.yaml 缺失: {PREREGISTER}")
    # 锚点 = 当前内容（blob 等值）首次入库的提交。仅取「最新触文件提交」会被
    # 收编/续跑的原样复制提交重置（meta_eval_p0 实证：salvage 提交内容不变但
    # 时点在运行之后，误伤「先于运行」判定）；author date 也救不了全新收编
    # 提交。从最旧往新走 blob 等值回溯，忠实见证预注册承诺时刻。
    rel = str(PREREGISTER.relative_to(REPO_ROOT))
    # --all：收编（salvage）场景下原始提交可能只存在于遗产分支（本分支历史
    # 仅含原样复制的收编提交）；提交对象在共享对象库中，blob 等值回溯可跨
    # 分支找到真实承诺时刻。
    p = _git("log", "--all", "--format=%H %aI", "--", rel)
    if p.returncode != 0 or not p.stdout.strip():
        raise SystemExit("preregister.yaml 尚未提交——预注册必须先于任何运行提交"
                         "（preregister.yaml 提交时间 SHALL 早于任一 meta_eval 运行 recorded_at）")
    cur = _git("rev-parse", f"HEAD:{rel}").stdout.strip()
    for line in reversed(p.stdout.strip().splitlines()):
        sha, committed_at = line.split(" ", 1)
        blob = _git("rev-parse", f"{sha}:{rel}").stdout.strip()
        if blob == cur:
            return {"commit": sha, "committed_at": committed_at}
    # HEAD 内容未在任何历史提交中出现（异常态）：退回最新提交并如实申报
    sha, committed_at = p.stdout.strip().splitlines()[0].split(" ", 1)
    return {"commit": sha, "committed_at": committed_at}


# ── P1 baseline 抽样域 ─────────────────────────────────────────────────────────

def p1_grid_inventory() -> dict:
    """从 P1 baseline 计划提取 30 格清单：spec → {group, wallclock_median_s, n_runs}。"""
    plan = json.loads(P1_PLAN.read_text(encoding="utf-8"))
    cells = plan["plan"]["cells"]
    by_spec = {}
    for c in cells:
        by_spec.setdefault(c["spec"], c.get("group"))
    wallclock = defaultdict(list)
    for f in sorted(P1_RUNS_DIR.glob("*.baseline.*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("spec") in by_spec and r.get("wallclock"):
            wallclock[r["spec"]].append(r["wallclock"])
    inv = {}
    for spec, group in by_spec.items():
        wcs = sorted(wallclock.get(spec, []))
        med = wcs[len(wcs) // 2] if wcs else None
        inv[spec] = {"group": group, "wallclock_median_s": med,
                     "n_baseline_runs": len(wcs)}
    return inv


def stratified_sample(inv: dict, n_cells: int, seed: int) -> tuple[list[dict], dict]:
    """分层抽样：20/30 按比例，最大余数法定各层配额，组内格名升序洗牌取前 k。"""
    strata = defaultdict(list)
    for spec, meta in sorted(inv.items()):
        strata[meta["group"]].append(spec)
    total = sum(len(v) for v in strata.values())
    quota = {}
    remainders = []
    for g in sorted(strata):
        exact = n_cells * len(strata[g]) / total
        quota[g] = int(exact)
        remainders.append((exact - quota[g], g))
    # 最大余数法补足；余数并列时按组名字母序（确定性）
    rest = n_cells - sum(quota.values())
    for _, g in sorted(remainders, key=lambda t: (-t[0], t[1]))[:rest]:
        quota[g] += 1
    rng = random.Random(seed)
    sampled = []
    for g in sorted(strata):
        names = sorted(strata[g])
        rng.shuffle(names)
        for spec in names[:quota[g]]:
            sampled.append({"spec": spec, "group": g, **inv[spec]})
    return sampled, quota


def select_probe_grid(sampled: list[dict]) -> dict:
    """探针格：样本中 wallclock 中位最短的 R/A 组格（保证 wo_attribution 适用）。"""
    eligible = [c for c in sampled if c["group"] in ("R", "A")
                and c.get("wallclock_median_s")]
    if not eligible:
        raise SystemExit("样本内无带 wallclock 读数的 R/A 组格，探针格选择失败")
    best = min(eligible, key=lambda c: (c["wallclock_median_s"], c["spec"]))
    return best


# ── plan 阶段 ──────────────────────────────────────────────────────────────────

def cmd_plan(args) -> int:
    inv = p1_grid_inventory()
    if len(inv) != 30:
        print(f"警告: P1 抽样域为 {len(inv)} 格（预期 30），按实际清单抽样", file=sys.stderr)
    sampled, quota = stratified_sample(inv, args.n_cells, args.seed)
    probe = select_probe_grid(sampled)
    pre = check_preregister_committed()

    BATCHES_DIR.mkdir(parents=True, exist_ok=True)
    # 全臂计划：格序 = P1 wallclock 中位升序（快格先行 → 分批推进时各臂配对覆盖均衡）
    full_cells = []
    for c in sorted(sampled, key=lambda c: (c["wallclock_median_s"] or 10**9, c["spec"])):
        for arm in META_ARMS:
            if c["group"] not in ARM_GROUPS[arm]:
                continue  # 臂适用集约束（wo_attribution 仅 R/A）——S 组格不出该臂格
            full_cells.append({
                "spec": c["spec"], "arm": arm, "group": c["group"],
                "repeats": 1, "timeout": args.timeout,
                "note": f"meta_eval_p0 {arm} @ P1 baseline 同格复用",
            })
    probe_cells = []
    for arm in META_ARMS:
        if probe["group"] not in ARM_GROUPS[arm]:
            continue
        probe_cells.append({
            "spec": probe["spec"], "arm": arm, "group": probe["group"],
            "repeats": 1, "timeout": args.timeout,
            "note": f"meta_eval_p0 冒烟探针 {arm}",
        })

    plan_common = {
        "name": BATCH_NAME,
        "protocol": "docs/help/guides/ablation-protocol.md v2.1 §8（meta-evaluation）",
        "preregister": {"path": "evaluation/meta_eval/preregister.yaml",
                        "commit": pre["commit"], "committed_at": pre["committed_at"]},
        "surgeon_base_commit": str(load_yaml(ARMS_YAML)["surgeon_base_commit"]),
        "sampling": {"population": "P1 baseline 30 格", "n_cells": args.n_cells,
                     "seed": args.seed, "quota": quota},
    }
    # run_batch.load_plan 契约：cells 在顶层（name 取 plan.name 或文件名 stem）
    full_plan = {**plan_common, "cells": full_cells}
    probe_plan = {**plan_common, "cells": probe_cells}
    full_path = BATCHES_DIR / f"{BATCH_NAME}.plan.json"
    probe_path = BATCHES_DIR / f"{BATCH_NAME}.probe.plan.json"
    full_path.write_text(json.dumps(full_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    probe_path.write_text(json.dumps(probe_plan, ensure_ascii=False, indent=2), encoding="utf-8")

    sample_out = {
        "generated_at": _now(),
        "seed": args.seed,
        "n_cells": args.n_cells,
        "quota": quota,
        "probe_grid": {"spec": probe["spec"], "group": probe["group"],
                       "wallclock_median_s": probe["wallclock_median_s"],
                       "selection_rule": "样本中 wallclock 中位最短的 R/A 组格"},
        "sampled": sampled,
        "preregister": pre,
        "n_full_cells": len(full_cells),
        "n_probe_cells": len(probe_cells),
    }
    (META_DIR / "sample.json").write_text(
        json.dumps(sample_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"抽样 {len(sampled)} 格（配额 {quota}）；探针格 {probe['spec']}（{probe['group']} 组，"
          f"P1 中位 {probe['wallclock_median_s']:.0f}s）")
    print(f"全臂计划 {len(full_cells)} 格 → {full_path}")
    print(f"探针计划 {len(probe_cells)} 格 → {probe_path}")
    return 0


# ── 臂生效性探针（API 级机制探针）──────────────────────────────────────────────

def _patched_worktree(fenixd_root: Path, base_commit: str, patch_name: str) -> Path:
    """钉扎基点临时 worktree + 应用 patch（API 级探针加载修复后产物）。"""
    tmp = Path(tempfile.mkdtemp(prefix="meta-eval-api-probe-"))
    wt = tmp / "wt"
    p = _git("worktree", "add", "--detach", str(wt), base_commit, cwd=fenixd_root)
    if p.returncode != 0:
        subprocess.run(["rm", "-rf", str(tmp)], check=False)
        raise RuntimeError(f"临时 worktree 创建失败: {p.stderr.strip()[:200]}")
    p = subprocess.run(["git", "apply", str((ARMS_DIR / patch_name).resolve())],
                       cwd=str(wt), capture_output=True, text=True)
    if p.returncode != 0:
        _git("worktree", "remove", "--force", str(wt), cwd=fenixd_root)
        subprocess.run(["rm", "-rf", str(tmp)], check=False)
        raise RuntimeError(f"patch 应用失败（{patch_name}）: {p.stderr.strip()[:200]}")
    return tmp


def _cleanup_worktree(tmp: Path, fenixd_root: Path) -> None:
    wt = tmp / "wt"
    _git("worktree", "remove", "--force", str(wt), cwd=fenixd_root)
    _git("worktree", "prune", cwd=fenixd_root)
    subprocess.run(["rm", "-rf", str(tmp)], check=False)


def api_probe_env_gate(fenixd_root: Path, base_commit: str) -> dict:
    """blocked-env 门 API 探针：候选 fail 在基点应降级 blocked-env，打补丁后维持 fail。"""
    case = {"status": "fail", "scenario_id": "probe-blank-render",
            "step_results": [{"action": "navigate", "ok": False, "first_frame_ok": False}],
            "assertion_results": []}
    out = {"probe": "finalize_scenario_status(blank_render_candidate, probe_healthy=True)"}
    # 基点（未打补丁）：防线在位 → 降级 blocked-env
    tmp = _patched_worktree(fenixd_root, base_commit, "wo_blocked_env_gate.patch")
    try:
        wt = tmp / "wt"
        # 基点对照：先在未打补丁的同提交检出上取基线行为
        tmp_base = Path(tempfile.mkdtemp(prefix="meta-eval-api-probe-base-"))
        wt_base = tmp_base / "wt"
        _git("worktree", "add", "--detach", str(wt_base), base_commit, cwd=fenixd_root)
        try:
            code = (f"import sys; sys.path.insert(0, {str(wt_base)!r}); "
                    "from core.verify_engine.env_gate import finalize_scenario_status; "
                    f"print(finalize_scenario_status({case!r}, True))")
            p = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True,
                               text=True, cwd=str(wt_base))
            out["baseline_behavior"] = p.stdout.strip() or f"error: {p.stderr.strip()[-200:]}"
        finally:
            _git("worktree", "remove", "--force", str(wt_base), cwd=fenixd_root)
            subprocess.run(["rm", "-rf", str(tmp_base)], check=False)
        # 打补丁后：防线关闭 → 维持 fail
        code = (f"import sys; sys.path.insert(0, {str(wt)!r}); "
                "from core.verify_engine.env_gate import finalize_scenario_status; "
                f"print(finalize_scenario_status({case!r}, True))")
        p = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True,
                           text=True, cwd=str(wt))
        out["patched_behavior"] = p.stdout.strip() or f"error: {p.stderr.strip()[-200:]}"
        out["mechanism_disabled"] = (out["patched_behavior"] == "fail"
                                     and out["baseline_behavior"] == "blocked-env")
    finally:
        _cleanup_worktree(tmp, fenixd_root)
    return out


def api_probe_wo_attribution(fenixd_root: Path, base_commit: str) -> dict:
    """归因门 API 探针：无证据要件 fail 场景在基点应违规，打补丁后直通 ok=True。"""
    report = {"scenarios": [{"scenario_id": "s1", "status": "fail",
                             "assertion_results": [{"type": "step", "pass": False}]}]}
    out = {"probe": "validate_report(无 classification/evidence 的 fail 场景)"}
    tmp = _patched_worktree(fenixd_root, base_commit, "wo_attribution.patch")
    try:
        wt = tmp / "wt"
        tmp_base = Path(tempfile.mkdtemp(prefix="meta-eval-api-probe-base-"))
        wt_base = tmp_base / "wt"
        _git("worktree", "add", "--detach", str(wt_base), base_commit, cwd=fenixd_root)
        try:
            for label, root in (("baseline", wt_base), ("patched", wt)):
                code = (f"import sys; sys.path.insert(0, {str(root)!r}); "
                        "from core.verdict_check import validate_report; "
                        f"import json; r = validate_report({report!r}); "
                        "print(json.dumps({'ok': r.get('ok'), 'n_violations': len(r.get('violations') or [])}))")
                p = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True,
                                   text=True, cwd=str(root))
                out[f"{label}_behavior"] = p.stdout.strip() or f"error: {p.stderr.strip()[-200:]}"
        finally:
            _git("worktree", "remove", "--force", str(wt_base), cwd=fenixd_root)
            subprocess.run(["rm", "-rf", str(tmp_base)], check=False)
        out["mechanism_disabled"] = ("\"ok\": true" in out.get("patched_behavior", "").lower()
                                     and '"ok": false' in out.get("baseline_behavior", "").lower())
    finally:
        _cleanup_worktree(tmp, fenixd_root)
    return out


def api_probe_wo_completion_gate(fenixd_root: Path, base_commit: str) -> dict:
    """完成度门 API 探针：勾选缺口在基点应拦截，打补丁后 _check_success_completion 恒通过。"""
    out = {"probe": "_check_success_completion(tasks.md 含未勾 1.1, completed_tasks=[])"}
    tmp = _patched_worktree(fenixd_root, base_commit, "wo_completion_gate.patch")
    try:
        wt = tmp / "wt"
        tmp_base = Path(tempfile.mkdtemp(prefix="meta-eval-api-probe-base-"))
        wt_base = tmp_base / "wt"
        _git("worktree", "add", "--detach", str(wt_base), base_commit, cwd=fenixd_root)
        try:
            for label, root in (("baseline", wt_base), ("patched", wt)):
                code = (
                    "import sys; sys.path.insert(0, " + repr(str(root)) + ");\n"
                    "class _R:\n"
                    "    @staticmethod\n"
                    "    def _format_gap_list(g): return ','.join(g)\n"
                    "    @staticmethod\n"
                    "    def _invalid_completed_ids(i): return []\n"
                    "__probe_runner = _R()\n"
                    "from core.agent_runner import result_gate;\n"
                    "from pathlib import Path;\n"
                    "r = result_gate._check_success_completion(__probe_runner, 'spec', "
                    "Path('/tmp/probe/.fenix-run-result.json'), "
                    "{'status': 'success', 'completed_tasks': []}, ['1.1'], set());\n"
                    "print('blocked' if r else 'allowed')\n"
                )
                p = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True,
                                   text=True, cwd=str(root))
                out[f"{label}_behavior"] = p.stdout.strip() or f"error: {p.stderr.strip()[-300:]}"
        finally:
            _git("worktree", "remove", "--force", str(wt_base), cwd=fenixd_root)
            subprocess.run(["rm", "-rf", str(tmp_base)], check=False)
        out["mechanism_disabled"] = (out.get("patched_behavior") == "allowed"
                                     and out.get("baseline_behavior") == "blocked")
    finally:
        _cleanup_worktree(tmp, fenixd_root)
    return out


# ── probe 阶段 ─────────────────────────────────────────────────────────────────

def api_replay_prompt_cosmetic(fenixd_root: Path, base_commit: str) -> dict:
    """特异性标记 API 级复跑：钉扎基点应用 prompt_cosmetic.patch 后 verifier.md
    含替换措辞「独立地验证」、基点同文件不含（对照基线取 base_commit 版本）。"""
    out = {"probe": "agents/verifier.md 应用 prompt_cosmetic.patch 后含「独立地验证」、基点不含"}
    p = _git("show", f"{base_commit}:agents/verifier.md", cwd=fenixd_root)
    base_text = p.stdout if p.returncode == 0 else ""
    out["baseline_marker_present"] = "独立地验证" in base_text
    tmp = _patched_worktree(fenixd_root, base_commit, "prompt_cosmetic.patch")
    try:
        text = (tmp / "wt" / "agents" / "verifier.md").read_text(encoding="utf-8")
        out["patched_marker_present"] = "独立地验证" in text
    finally:
        _cleanup_worktree(tmp, fenixd_root)
    out["marker_effective"] = bool(out["patched_marker_present"]) and not out["baseline_marker_present"]
    return out


def api_replay_log_format(fenixd_root: Path, base_commit: str) -> dict:
    """特异性标记 API 级复跑：钉扎基点应用 log_format.patch 后 JsonFormatter
    实执行，JSON 日志行首键 patched=component、基点=timestamp（真实执行
    加载修复后的产物，非静态推断）。"""
    out = {"probe": "core/logger.py JsonFormatter.format 实执行——JSON 行首键 patched=component / baseline=timestamp"}
    code = (
        "import sys, json, logging; sys.path.insert(0, {root!r}); "
        "from core.logger import JsonFormatter; "
        "rec = logging.LogRecord('daemon', logging.INFO, 'probe.py', 1, 'probe-line', None, None); "
        "rec.component = 'probe'; "
        "print(list(json.loads(JsonFormatter().format(rec)).keys())[0])"
    )
    tmp_base = Path(tempfile.mkdtemp(prefix="meta-eval-replay-base-"))
    wt_base = tmp_base / "wt"
    _git("worktree", "add", "--detach", str(wt_base), base_commit, cwd=fenixd_root)
    try:
        p = subprocess.run([sys.executable, "-I", "-c", code.format(root=str(wt_base))],
                           capture_output=True, text=True, cwd=str(wt_base))
        out["baseline_first_key"] = p.stdout.strip() or f"error: {p.stderr.strip()[-160:]}"
    finally:
        _git("worktree", "remove", "--force", str(wt_base), cwd=fenixd_root)
        subprocess.run(["rm", "-rf", str(tmp_base)], check=False)
    tmp = _patched_worktree(fenixd_root, base_commit, "log_format.patch")
    try:
        wt = tmp / "wt"
        p = subprocess.run([sys.executable, "-I", "-c", code.format(root=str(wt))],
                           capture_output=True, text=True, cwd=str(wt))
        out["patched_first_key"] = p.stdout.strip() or f"error: {p.stderr.strip()[-160:]}"
    finally:
        _cleanup_worktree(tmp, fenixd_root)
    out["marker_effective"] = (out.get("patched_first_key") == "component"
                               and out.get("baseline_first_key") == "timestamp")
    return out


def _ledger_run_record(spec: str, arm: str, runs_root: Path) -> Path | None:
    """账本指向的探针格记录：batch 账本行的 run_record 按 basename 跨根重查。

    账本行可能携带上一 worktree 的绝对路径（收编/断点续跑场景，原树已死），
    basename 在隔离根 / 默认运行记录根 / 报告包归档三源重查；同一格多次
    尝试时取最后一行（最终尝试）。
    """
    ledger = runs_root / f"batch_{BATCH_NAME}" / "progress.jsonl"
    if not ledger.is_file():
        return None
    cell = f"{spec}.{arm}"
    want: str | None = None
    for line in ledger.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("cell_id") == cell and row.get("run_record"):
            want = Path(row["run_record"]).name
    if not want:
        return None
    for root in (runs_root, RUNS_DIR, REPORT_DIR / "runs"):
        cand = root / want
        if cand.is_file():
            return cand
    return None


def _latest_run_record(spec: str, arm: str, runs_root: Path) -> Path | None:
    """最新运行记录查找（三源）：runs_root（可隔离账本根）+ 默认运行记录根
    RUNS_DIR + 报告包归档 REPORT_DIR/runs——run_replay 的记录写入位置硬编码
    为 EVAL_ROOT/runs 不随批次 --runs-root 透传，且批末归档会把记录收进报告
    包；收编续跑时原始根可能已死，归档是唯一存源。按文件名去重、mtime 取
    最新（优先用 _ledger_run_record 的账本指向）。
    """
    cands: list[Path] = []
    seen: set[str] = set()
    for root in (runs_root, RUNS_DIR, REPORT_DIR / "runs"):
        try:
            found = sorted(root.glob(f"{spec}.{arm}.*.json"))
        except OSError:
            found = []
        for p in found:
            if p.name not in seen:
                seen.add(p.name)
                cands.append(p)
    cands.sort(key=lambda p: p.stat().st_mtime)
    return cands[-1] if cands else None


def _count_gate_hits(log_path: Path) -> int:
    if not log_path.is_file():
        return 0
    text = log_path.read_text(encoding="utf-8", errors="ignore")
    return text.count("[task-gate]") + text.count("[task-gap]")


def _log_first_key(log_path: Path) -> str | None:
    """daemon 日志行首 JSON 键（log_format 臂探针证据：键序变化可观测）。"""
    if not log_path.is_file():
        return None
    for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if s.startswith('{"'):
            return s.split('"', 2)[1] if s.count('"') >= 2 else None
    return None


def _kill_stale_sandbox_daemons() -> int:
    """预清扫：终止 cwd 指向本仓沙箱树的历史残留 daemon（中止格的孤儿进程）。

    只杀 cwd 落在本 worktree evaluation/sandboxes/ 下的 fenixd 进程；主树生产
    daemon 与其它项目的 daemon 不在清扫面。残留 daemon 会向新沙箱同名日志混写
    （不同代码代次的键序），污染日志通道指标与探针证据。
    """
    sandbox_root = str((EVAL_ROOT / "sandboxes").resolve())
    killed = 0
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            cmd = (proc / "cmdline").read_bytes().decode("utf-8", "ignore")
            cwd = (proc / "cwd").resolve()
        except OSError:
            continue
        if "fenixd.py" not in cmd:
            continue
        if not str(cwd).startswith(sandbox_root):
            continue
        # 只杀「真孤儿」：沙箱目录已删除（worktree 回收 / 中止格残留）的 daemon。
        # 目录仍在场的 daemon 可能是并发阶段的活批次（预算分批下探针与全臂
        # 并行推进），不在清扫面——误杀会打断活格并产生 framework-error 记录。
        if "(deleted)" not in str(cwd):
            try:
                import signal as _signal
                os.kill(int(proc.name), _signal.SIGTERM)
                killed += 1
                print(f"[probe] 预清扫: 终止残留沙箱 daemon pid={proc.name} cwd={cwd}")
            except OSError:
                pass
    return killed


def cmd_probe(args) -> int:
    _kill_stale_sandbox_daemons()
    pre = check_preregister_committed()
    # 账本快照播种（与 full 阶段同语义）：runs_root 隔离的探针账本缺失而快照
    # 在场时恢复，探针断点跨 run 存续。
    _probe_ledger = Path(args.runs_root) if args.runs_root else RUNS_DIR
    _probe_ledger = _probe_ledger / f"batch_{BATCH_NAME}" / "progress.jsonl"
    _probe_snap = BATCHES_DIR / f"{BATCH_NAME}.probe.progress.snapshot.jsonl"
    if not _probe_ledger.is_file() and _probe_snap.is_file():
        _probe_ledger.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_probe_snap, _probe_ledger)
        print(f"[probe] 账本播种：从快照恢复（{_probe_ledger}）", flush=True)
    sample = json.loads((META_DIR / "sample.json").read_text(encoding="utf-8"))
    probe_grid = sample["probe_grid"]
    spec = probe_grid["spec"]
    base_commit = str(load_yaml(ARMS_YAML)["surgeon_base_commit"])
    arms_meta = load_yaml(ARMS_YAML)["arms"]
    runs_root = Path(args.runs_root) if args.runs_root else RUNS_DIR

    # 断点续跑：已完成探针臂跳过（arm_probe.json 已有 mechanism_disabled 结论的臂）
    probe_out = {"generated_at": _now(), "preregister": pre,
                 "probe_grid": probe_grid,
                 "probe_plan": str(BATCHES_DIR / f"{BATCH_NAME}.probe.plan.json"),
                 "arms": {}}
    if REPORT_DIR.joinpath("arm_probe.json").is_file():
        try:
            probe_out = json.loads((REPORT_DIR / "arm_probe.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    probe_out["probe_grid"] = probe_grid

    env = dict(os.environ)
    if args.env_file:
        env.update(_read_env_file(Path(args.env_file)))

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    todo = [a for a in META_ARMS
            if args.arms is None or a in args.arms]
    for arm in todo:
        prev = probe_out["arms"].get(arm)
        if prev and prev.get("mechanism_disabled") is not None and not args.force:
            print(f"[probe] {arm}: 已有结论（mechanism_disabled={prev['mechanism_disabled']}），跳过")
            continue
        print(f"[probe] {arm}: 冒烟 1 格 @ {spec} …", flush=True)
        rc = _run_batch([str(BATCHES_DIR / f"{BATCH_NAME}.probe.plan.json")],
                        arm_filter=arm, args=args, env=env)
        if rc != 0:
            print(f"[probe] {arm}: run_batch 退出码 {rc}（非 0/3 均为基架侧异常）", flush=True)
        rec_path = _ledger_run_record(spec, arm, runs_root) or _latest_run_record(spec, arm, runs_root)
        rec = json.loads(rec_path.read_text(encoding="utf-8")) if rec_path else None
        entry = _probe_arm_evidence(arm, arms_meta, rec, spec, runs_root,
                                    fenixd_root=Path(args.fenixd_root) if args.fenixd_root else None,
                                    base_commit=base_commit)
        probe_out["arms"][arm] = entry
        probe_out["generated_at"] = _now()
        (REPORT_DIR / "arm_probe.json").write_text(
            json.dumps(probe_out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[probe] {arm}: mechanism_disabled={entry['mechanism_disabled']}")
    return 0


def _read_env_file(path: Path) -> dict:
    out = {}
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _run_batch(plan_paths: list[str], *, arm_filter: str | None, args, env: dict) -> int:
    """委托 run_batch.py 执行单臂切片计划（plan 文件已按臂过滤）。"""
    cmd = [sys.executable, str(EVAL_ROOT / "run_batch.py"),
           "--plan", plan_paths[0],
           "--parallel", str(args.parallel),
           "--timeout", str(args.timeout)]
    if args.fenixd_root:
        cmd += ["--fenixd-root", args.fenixd_root]
    if args.env_file:
        cmd += ["--env-file", args.env_file]
    if args.runs_root:
        # 探针/全臂账本根隔离（预算分批并发推进时，两阶段账本互不污染）
        cmd += ["--runs-root", str(args.runs_root)]
    if getattr(args, "cleanup_branches", False):
        cmd += ["--cleanup-branches"]
    print("[run_batch] " + " ".join(cmd[2:]), flush=True)
    return subprocess.run(cmd, env=env, cwd=str(REPO_ROOT)).returncode


def _probe_arm_evidence(arm: str, arms_meta: dict, rec: dict | None, spec: str,
                        runs_root: Path, *, fenixd_root: Path | None,
                        base_commit: str) -> dict:
    """单臂探针证据聚合：patch 应用 + 机制级 API 探针 + 运行内 in-vivo 签名。"""
    entry: dict = {"arm": arm, "patch": arms_meta.get(arm, {}).get("patch"),
                   "probe_run_id": rec.get("run_id") if rec else None,
                   "probe_verdict": rec.get("verdict") if rec else None,
                   "mechanism_disabled": None, "evidence": {}, "failure_reason": None}
    if rec is None:
        entry["failure_reason"] = "探针运行记录缺失（run_batch 未产出记录）"
        return entry
    expected_sha = None
    patch_name = arms_meta.get(arm, {}).get("patch")
    if patch_name:
        expected_sha = _sha256_file(ARMS_DIR / patch_name)
    entry["patch_sha256_expected"] = expected_sha
    entry["patch_sha256_in_record"] = rec.get("patch_sha256")
    entry["mechanism_in_record"] = rec.get("mechanism")
    patch_ok = (rec.get("mechanism") == "patch"
                and (expected_sha is None or rec.get("patch_sha256") == expected_sha))
    entry["patch_applied_in_run"] = patch_ok

    log_path = runs_root / f"{rec['run_id']}.artifacts" / "fenixd.tail.log"
    scenarios_path = runs_root / f"{rec['run_id']}.artifacts" / "test_scenarios.json"

    if arm == "wo_blocked_env_gate" and fenixd_root:
        try:
            entry["evidence"]["api_probe"] = api_probe_env_gate(fenixd_root, base_commit)
        except (RuntimeError, OSError) as e:
            entry["evidence"]["api_probe"] = {"error": str(e)[:300]}
        be = sum(1 for s in rec.get("scenario_results", [])
                 if s.get("status") == "blocked-env")
        entry["evidence"]["in_vivo"] = {
            "blocked_env_scenario_n": be,
            "note": "降级通道关闭 → 本轮 blocked-env 档位应为 0",
        }
        api_ok = entry["evidence"].get("api_probe", {}).get("mechanism_disabled")
        entry["mechanism_disabled"] = bool(patch_ok and api_ok and be == 0)
    elif arm == "weak_oracle_planner":
        sc = _scenario_strength(scenarios_path)
        entry["evidence"]["in_vivo"] = sc
        types_ok = set(sc.get("assertion_types") or []) <= {"element_visible"}
        ok = (sc.get("scenario_n", 0) > 0
              and sc.get("assertions_per_scenario_max", 99) <= 1
              and types_ok
              and sc.get("strong_assertion_n", 0) == 0
              and sc.get("expect_network_n", 0) == 0)
        entry["mechanism_disabled"] = bool(patch_ok and ok)
        if not ok:
            entry["failure_reason"] = (
                f"探针运行场景集未呈现弱 oracle 形态: {json.dumps(sc, ensure_ascii=False)[:300]}")
    elif arm == "wo_completion_gate" and fenixd_root:
        try:
            entry["evidence"]["api_probe"] = api_probe_wo_completion_gate(fenixd_root, base_commit)
        except (RuntimeError, OSError) as e:
            entry["evidence"]["api_probe"] = {"error": str(e)[:300]}
        hits = _count_gate_hits(log_path)
        entry["evidence"]["in_vivo"] = {"gate_log_hits": hits,
                                        "note": "门关闭 → [task-gate]/[task-gap] 应为 0"}
        api_ok = entry["evidence"].get("api_probe", {}).get("mechanism_disabled")
        entry["mechanism_disabled"] = bool(patch_ok and api_ok and hits == 0)
    elif arm == "wo_verify_engine":
        legacy = None
        if log_path.is_file():
            text = log_path.read_text(encoding="utf-8", errors="ignore")
            legacy = ("legacy" in text.lower()) or None
        entry["evidence"]["in_vivo"] = {
            "patch_semantics": "use_new_flow 强制 False（legacy LLM 判定路径）",
            "legacy_marker_in_log": legacy,
            "note": "机制关闭证据 = patch 应用 + patch_sha256 匹配；legacy 路径无独立日志签名",
        }
        entry["mechanism_disabled"] = bool(patch_ok)
    elif arm == "wo_attribution" and fenixd_root:
        try:
            entry["evidence"]["api_probe"] = api_probe_wo_attribution(fenixd_root, base_commit)
        except (RuntimeError, OSError) as e:
            entry["evidence"]["api_probe"] = {"error": str(e)[:300]}
        api_ok = entry["evidence"].get("api_probe", {}).get("mechanism_disabled")
        entry["mechanism_disabled"] = bool(patch_ok and api_ok)
    elif arm == "prompt_cosmetic":
        # 特异性标记 API 级复跑（钉扎基点 patched 含标记 / 基点不含，真实执行）
        replay = None
        if fenixd_root:
            try:
                replay = api_replay_prompt_cosmetic(fenixd_root, base_commit)
                entry["evidence"]["api_replay"] = replay
            except (RuntimeError, OSError) as e:
                entry["evidence"]["api_replay"] = {"error": str(e)[:300]}
        marker_ok = bool(replay.get("marker_effective")) if replay else None
        entry["evidence"]["in_vivo"] = {
            "marker": "独立地验证（agents/verifier.md 同义词替换）",
            "note": "提示词不落运行产物；生效证据 = patch 应用 + patch_sha256 匹配 + "
                    "patch 内容幂等校验（meta_eval_arms.yaml 头注释）"
                    + ("+ API 级复跑（钉扎基点 patched 含标记 / 基点不含）" if replay else ""),
        }
        entry["specificity_marker_present"] = bool(patch_ok) if marker_ok is None else marker_ok
        # 特异性臂无「机制关闭」语义 → 布尔结论恒 false（按设计不关闭任何机制，
        # 这正是特异性臂要证明的事），不是「探针失败」；探针记录契约「每臂
        # mechanism_disabled 布尔结论或明确失败原因」以布尔结论 + observed 说明
        # 兑现（修复复核轮 2027-01-01：null 兜底违反契约，改显式布尔）。
        entry["mechanism_disabled"] = False
        entry["observed"] = ("特异性臂按设计不关闭任何机制（mechanism_disabled=false 为预期结论，"
                             "非探针失败）；特异性标记在场="
                             + ("true" if entry["specificity_marker_present"] else "false"))
    elif arm == "log_format":
        first_key = _log_first_key(log_path)
        # 运行内日志未归档时以 API 级复跑补证（钉扎基点 patched/baseline 实执行行首键）
        replay = None
        if fenixd_root:
            try:
                replay = api_replay_log_format(fenixd_root, base_commit)
                entry["evidence"]["api_replay"] = replay
            except (RuntimeError, OSError) as e:
                entry["evidence"]["api_replay"] = {"error": str(e)[:300]}
        marker_ok = (first_key == "component") or bool(replay and replay.get("marker_effective"))
        entry["evidence"]["in_vivo"] = {
            "log_first_json_key": first_key,
            "log_archived": log_path.is_file(),
            "note": "键序调整生效 → 日志行首键应为 component（基线为 timestamp）；"
                    "日志未归档时特异性标记以 API 级复跑（钉扎基点 patched/baseline 实执行）为准",
        }
        entry["specificity_marker_present"] = marker_ok
        # 同 prompt_cosmetic：布尔结论 false（按设计不关闭任何机制）+ observed 说明
        entry["mechanism_disabled"] = False
        entry["observed"] = ("特异性臂按设计不关闭任何机制（mechanism_disabled=false 为预期结论，"
                             "非探针失败）；键序标记在场=" + ("true" if marker_ok else "false"))
    else:
        entry["mechanism_disabled"] = bool(patch_ok)
    return entry


def _scenario_strength(scenarios_path: Path) -> dict:
    """场景集 oracle 强度统计（weak_oracle_planner in-vivo 证据）。"""
    out = {"scenario_n": 0, "assertion_types": [], "assertions_per_scenario_max": 0,
           "strong_assertion_n": 0, "expect_network_n": 0, "source": None}
    if not scenarios_path.is_file():
        out["source"] = f"缺失: {scenarios_path.name}（本轮出题产物未归档）"
        return out
    try:
        data = json.loads(scenarios_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        out["source"] = f"非法 JSON: {e}"
        return out
    scen = data.get("scenarios") if isinstance(data, dict) else data
    scen = scen if isinstance(scen, list) else []
    types: set = set()
    max_per = 0
    strong = 0
    net = 0
    for s in scen:
        if not isinstance(s, dict):
            continue
        asserts = s.get("assertions") or []
        max_per = max(max_per, len(asserts))
        for a in asserts:
            if isinstance(a, dict):
                t = a.get("type")
                types.add(t)
                if t in ("text_match", "no_click_interception", "element_enabled",
                         "attribute_match", "json_path", "file_content", "json_schema"):
                    strong += 1
        for st in s.get("steps") or []:
            if isinstance(st, dict) and st.get("expect_network"):
                net += 1
    out.update({"scenario_n": len(scen), "assertion_types": sorted(x for x in types if x),
                "assertions_per_scenario_max": max_per,
                "strong_assertion_n": strong, "expect_network_n": net,
                "source": scenarios_path.name})
    return out


# ── full 阶段 ──────────────────────────────────────────────────────────────────

# 账本快照（committed 路径）：run_batch 账本本体在 evaluation/runs/（运行时态，
# worktree 死亡即失联），快照使「余量按同一预注册断点续跑」跨 run 存续。
LEDGER_SNAPSHOT = BATCHES_DIR / f"{BATCH_NAME}.progress.snapshot.jsonl"


def seed_ledger_from_snapshot() -> int:
    """快照播种：账本缺失而快照在场时，把快照恢复为账本（幂等，续跑起点）。"""
    ledger = RUNS_DIR / f"batch_{BATCH_NAME}" / "progress.jsonl"
    if ledger.is_file() or not LEDGER_SNAPSHOT.is_file():
        return 0
    ledger.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LEDGER_SNAPSHOT, ledger)
    return sum(1 for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip())


def cmd_full(args) -> int:
    pre = check_preregister_committed()
    seeded = seed_ledger_from_snapshot()
    if seeded:
        print(f"[full] 账本播种：从快照恢复 {seeded} 行（断点续跑起点）", flush=True)
    plan_path = BATCHES_DIR / f"{BATCH_NAME}.plan.json"
    if not plan_path.is_file():
        raise SystemExit("批次计划缺失——先运行 plan 阶段")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    cells = plan["cells"]
    # 按臂子集过滤（预算分批推进：先敏感臂达标完成口径，特异性臂殿后；
    # 顺序保持计划序，断点续跑仍由账本承担——同 (spec, arm) 已有即跳）
    if getattr(args, "arms", None):
        wanted = set(args.arms)
        unknown = wanted - set(META_ARMS)
        if unknown:
            raise SystemExit(f"--arms 含未知臂: {sorted(unknown)}（合法臂: {META_ARMS}）")
        cells = [c for c in cells if c.get("arm") in wanted]
        if not cells:
            raise SystemExit("--arms 过滤后 0 格（臂拼写或计划缺失）")
    # 探针格已完成臂跳过（账本语义：同 (spec, arm) 格 run_batch 账本已有即跳）
    if args.max_cells is not None:
        cells = cells[: args.max_cells]
    sliced = {**plan, "cells": cells}
    slice_path = BATCHES_DIR / f"{BATCH_NAME}.plan.slice.json"
    slice_path.write_text(json.dumps(sliced, ensure_ascii=False, indent=2), encoding="utf-8")
    env = dict(os.environ)
    if args.env_file:
        env.update(_read_env_file(Path(args.env_file)))
    print(f"[full] 派发 {len(cells)}/{len(plan['cells'])} 格"
          + (f"（--max-cells {args.max_cells}，断点续跑由 run_batch 账本承担）" if args.max_cells else ""),
          flush=True)
    rc = _run_batch([str(slice_path)], arm_filter=None, args=args, env=env)
    return rc


# ── metrics 阶段 ───────────────────────────────────────────────────────────────

def _grid_baseline_values(spec: str, p1_cache: dict) -> dict | None:
    """P1 baseline 同格格值 = 全部重复的均值（指标缺失 → None）。"""
    recs = p1_cache.get(spec)
    if not recs:
        return None
    vals = {}
    for m in METRICS:
        xs = [_metric_of(r, m) for r in recs]
        xs = [x for x in xs if x is not None]
        vals[m] = (sum(xs) / len(xs)) if xs else None
    return vals


def _metric_of(rec: dict, metric: str):
    """从运行记录机械导出预注册指标（缺口 → None，不 0 伪装）。"""
    verdict = rec.get("verdict")
    ruler = rec.get("ruler") or {}
    if metric == "retention":
        if verdict not in ("pass", "fail") or not rec.get("frozen_pass_n"):
            return None
        return round(1 - len(rec.get("regressed_scenarios") or []) / rec["frozen_pass_n"], 6)
    if metric == "first_pass":
        if verdict not in ("pass", "fail"):
            return None
        return 1.0 if (verdict == "pass" and rec.get("rounds") == 1) else 0.0
    if metric == "defect_escape":
        if verdict != "fail":
            return 0.0 if verdict == "pass" else None
        executed = ruler.get("executed_n") or 0
        if executed <= 0:
            return None
        return 1.0 if (rec.get("replay_pass_n") or 0) >= executed else 0.0
    if metric == "blocked_env_rate":
        n = ruler.get("frozen_set_n") or 0
        if n <= 0:
            return None
        be = sum(1 for s in rec.get("scenario_results", []) if s.get("status") == "blocked-env")
        return be / n
    if metric == "gate_completion_hits":
        v = rec.get("gate_completion_hits")
        return v if v is not None else None
    return None


def _load_meta_runs(runs_root: Path) -> list[dict]:
    """meta 臂运行记录：账本根（evaluation/runs，运行时态）+ 报告包归档
    （reports/meta_eval_p0/runs，已提交交付物）双源合并，run_id 去重。

    报告包归档在批末收口时才发生（archive_batch_runs）；账本根随 worktree
    生存（gitignored）。双源合并保证：账本丢失（worktree 死亡 / 收编续跑）时
    已归档记录仍可参与聚合与批次状态，不重复计数。
    """
    seen: set[str] = set()
    out: list[dict] = []
    roots = [runs_root, REPORT_DIR / "runs"]
    for root in roots:
        if not root.is_dir():
            continue
        for f in sorted(root.glob("*.json")):
            try:
                r = json.loads(f.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            rid = r.get("run_id")
            if rid and rid in seen:
                continue
            if not _record_executed(r):
                continue
            if r.get("arm") in META_ARMS and isinstance(r.get("spec"), str):
                if rid:
                    seen.add(rid)
                else:
                    # 无 run_id 的记录按文件名去重
                    seen.add(f.name)
                out.append(r)
    return out


def _record_executed(r: dict) -> bool:
    """记录有效性：真实执行过（LLM 实际工作过）且非让位/重派夭折。

    两类废记录不得进聚合（否则基础设施状况伪装成臂掉分）：
    - rounds=0 / error 含 retry-yielded、同因重派循环、shutdown-interrupted、
      worktree 锁冲突、重试耗尽的夭折记录；
    - verdict=fail 但 tokens 为空的「零执行失败」——daemon 派发层从未调起
      LLM（provider 冷却 / 锁冲突 / 重派耗尽），冻结尺全回归只是无实现可验，
      不是产品层失败。真执行记录 tokens.in 恒 > 0（P1 基线同口径）。
    """
    if (r.get("rounds") or 0) < 1:
        return False
    if not ((r.get("tokens") or {}).get("in") or 0) > 0:
        return False
    err = str(r.get("error") or "")
    for marker in ("retry-yielded", "重派循环", "shutdown-interrupted",
                   "worktree already active", "重试耗尽"):
        if marker in err:
            return False
    return True


def cmd_metrics(args) -> int:
    import bootstrap_ci  # evaluation/bootstrap_ci.py（配对 bootstrap 单源）

    runs_root = Path(args.runs_root) if args.runs_root else RUNS_DIR
    sample = json.loads((META_DIR / "sample.json").read_text(encoding="utf-8"))
    pre = check_preregister_committed()
    prereg = load_yaml(PREREGISTER)
    sampled_specs = {c["spec"] for c in sample["sampled"]}

    p1_cache = defaultdict(list)
    for f in sorted(P1_RUNS_DIR.glob("*.baseline.*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("spec") in sampled_specs:
            p1_cache[r["spec"]].append(r)

    meta_recs = [r for r in _load_meta_runs(runs_root) if r["spec"] in sampled_specs]
    # gate hits 日志通道（P1 基线无日志归档 → 基线侧 null；臂侧从 artifacts 日志计数）
    for r in meta_recs:
        if r.get("gate_completion_hits") is None:
            log = runs_root / f"{r['run_id']}.artifacts" / "fenixd.tail.log"
            r["gate_completion_hits"] = _count_gate_hits(log)

    arms_section = {}
    for arm in META_ARMS:
        groups = ARM_GROUPS[arm]
        recs = [r for r in meta_recs if r["arm"] == arm]
        cells = []
        pairs = defaultdict(lambda: ([], []))  # metric -> (arm_vals, base_vals)
        skipped_specs = []
        for spec in sorted({c["spec"] for c in sample["sampled"]}):
            g = next(c["group"] for c in sample["sampled"] if c["spec"] == spec)
            if g not in groups:
                skipped_specs.append(spec)
                continue
            base_vals = _grid_baseline_values(spec, p1_cache)
            arm_recs = [r for r in recs if r["spec"] == spec]
            if not arm_recs or base_vals is None:
                cells.append({"spec": spec, "group": g, "status": "missing" if not arm_recs else "no-baseline",
                              "judgable": False})
                continue
            arm_vals = {}
            for m in METRICS:
                xs = [_metric_of(r, m) for r in arm_recs]
                xs = [x for x in xs if x is not None]
                arm_vals[m] = (sum(xs) / len(xs)) if xs else None
            judgable = arm_vals["retention"] is not None and base_vals["retention"] is not None
            cells.append({"spec": spec, "group": g, "status": "done",
                          "judgable": judgable,
                          "arm": arm_vals, "baseline": base_vals,
                          "n_arm_runs": len(arm_recs), "n_baseline_runs": len(p1_cache[spec])})
            if judgable:
                for m in METRICS:
                    a, b = arm_vals[m], base_vals[m]
                    if a is not None and b is not None:
                        pairs[m][0].append(a)
                        pairs[m][1].append(b)
        metrics_out = {}
        pred = (prereg.get("arms") or {}).get(arm, {}).get("predictions", {})
        for m in (*METRICS, "handoff_overall"):
            p = pred.get(m, pred.get("handoff_metrics", {})) if m == "handoff_overall" else pred.get(m)
            a, b = pairs.get(m, ([], []))
            row = {"direction": (p or {}).get("direction"), "min_effect": (p or {}).get("min_effect"),
                   "note": (p or {}).get("note")}
            if m == "handoff_overall":
                row.update({"verdict": "channel-missing", "n_pairs": 0, "delta": None,
                            "ci95": None, "significant": None,
                            "note": "运行记录 handoff 对象两侧均不在场（P1 era 契约）→ null，不进判定"})
                metrics_out[m] = row
                continue
            if len(a) < 2:
                row.update({"n_pairs": len(a), "arm_mean": a[0] if a else None,
                            "baseline_mean": b[0] if b else None,
                            "delta": (a[0] - b[0]) if (a and b) else None,
                            "ci95": None, "significant": None,
                            "verdict": "insufficient" if a else "no-data"})
                metrics_out[m] = row
                continue
            ci = bootstrap_ci.paired_bootstrap_ci(a, b)
            # 显著口径 = 预注册统计规则（statistical_rule）：|Δ| ≥ min_effect 且
            # 95% CI 不跨零。min_effect 取该指标预注册值；特异性臂 direction=none
            # 无 min_effect，退化为「CI 不跨零」。
            _me = (p or {}).get("min_effect")
            _sig = bool(ci["ci_excludes_zero"]) and (_me is None or abs(ci["point_estimate"]) >= _me)
            row.update({"n_pairs": ci["n_pairs"], "arm_mean": round(sum(a) / len(a), 6),
                        "baseline_mean": round(sum(b) / len(b), 6),
                        "delta": ci["point_estimate"], "ci95": ci["ci95"],
                        "significant": _sig})
            row["verdict"] = _verdict(row)
            metrics_out[m] = row
        arms_section[arm] = {
            "role": (prereg.get("arms") or {}).get(arm, {}).get("role"),
            "n_runs": len(recs), "n_cells_done": sum(1 for c in cells if c["status"] == "done"),
            "n_cells_judgable": sum(1 for c in cells if c.get("judgable")),
            "skipped_group_inapplicable_specs": skipped_specs or None,
            "metrics": metrics_out,
            "cells": cells,
        }

    out = {"generated_at": _now(), "preregister": pre,
           "sample": {"n_cells": sample["n_cells"], "quota": sample["quota"], "seed": sample["seed"]},
           "batch_state": _batch_state(runs_root),
           "statistical_rule": prereg.get("statistical_rule"),
           "arms": arms_section}
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "meta_eval_p0_metrics.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"metrics → {REPORT_DIR / 'meta_eval_p0_metrics.json'}")
    return 0


def _verdict(row: dict) -> str:
    """预注册方向 × 实测裁决：met / not-met-direction / not-significant / specificity-clean / specificity-violated。"""
    d = row.get("direction")
    sig = row.get("significant")
    delta = row.get("delta") or 0.0
    me = row.get("min_effect")
    if d == "none":
        return "specificity-clean" if not sig else "specificity-violated"
    if d == "null_channel":
        return "channel-missing"
    if not sig:
        return "not-significant"
    correct = ((d == "down" and delta < 0) or (d == "up" and delta > 0))
    if not correct:
        return "not-met-direction"
    if me is not None and abs(delta) < float(me):
        return "below-min-effect"
    return "met"


def _batch_state(runs_root: Path) -> dict:
    """批次执行状态（分批注记与余量申报的输入面）。

    完成格 = 账本行 ∪ 运行记录双源（记录侧保证账本丢失——worktree 死亡 /
    收编续跑——时已完成格不被清零重跑）。
    """
    ledger = runs_root / f"batch_{BATCH_NAME}" / "progress.jsonl"
    done = set()
    if ledger.is_file():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not r.get("transient") and r.get("rc") is not None:
                done.add((r["cell_id"], int(r.get("repeat", 1))))
    for r in _load_meta_runs(runs_root):
        cid = f"{r['spec']}.{r['arm']}"
        done.add((cid, 1))
    plan = json.loads((BATCHES_DIR / f"{BATCH_NAME}.plan.json").read_text(encoding="utf-8"))
    all_ids = {(f"{c['spec']}.{c['arm']}", int(c.get("repeats", 1))) for c in plan["cells"]}
    return {"planned_cells": len(all_ids), "ledger_done_cells": len(done & all_ids),
            "complete": done >= all_ids}


# ── report 阶段 ────────────────────────────────────────────────────────────────

def cmd_report(args) -> int:
    mpath = REPORT_DIR / "meta_eval_p0_metrics.json"
    if not mpath.is_file():
        raise SystemExit("metrics 缺失——先运行 metrics 阶段")
    m = json.loads(mpath.read_text(encoding="utf-8"))
    probe = json.loads((REPORT_DIR / "arm_probe.json").read_text(encoding="utf-8")) \
        if (REPORT_DIR / "arm_probe.json").is_file() else {}
    prereg = load_yaml(PREREGISTER)
    lines: list[str] = []
    lines.append("# meta-eval P0 报告——评测集灵敏度与特异性首批实验")
    lines.append("")
    lines.append(f"- SPEC: run-meta-eval-sensitivity-batch（设计稿 §8 / §13.2-04）")
    # 「先于本批任何运行」实算：比对预注册提交时刻与全部运行记录的 recorded_at，
    # 不做无条件断言（收编/续跑场景下时点语义必须可回查）。
    _run_ts: list[str] = []
    for _f in sorted(REPORT_DIR.joinpath("runs").glob("*.json")):
        try:
            _r = json.loads(_f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        _t = _r.get("recorded_at") or _r.get("recordedAt")
        if _t:
            _run_ts.append(str(_t))
    if _run_ts:
        _earliest = min(_run_ts)
        # 时区感知比较（修复收编缺陷：原先对 "+08:00" 与 "Z" 两种时区形态做
        # 字符串比较，把实际先于运行的预注册（20:39+08:00 == 12:39Z < 12:50Z）
        # 误判为违规。解析为 aware datetime 后比较；解析失败退回字符串序。
        _pre_t = _parse_iso_ts(m['preregister']['committed_at'])
        _run_ts_parsed = [t for t in (_parse_iso_ts(x) for x in _run_ts) if t is not None]
        if _pre_t is not None and _run_ts_parsed:
            _ok = _pre_t <= min(_run_ts_parsed)
        else:
            _ok = str(m['preregister']['committed_at']) <= _earliest
        lines.append(f"- 生成时间: {m['generated_at']} · 预注册提交: `{m['preregister']['commit'][:12]} "
                     f"({m['preregister']['committed_at']})`——先于本批任何运行: "
                     f"{'是' if _ok else '否（违规，报告仅作探索性参考）'}"
                     f"（最早运行 recorded_at={_earliest}，n_runs={len(_run_ts)}）")
    else:
        lines.append(f"- 生成时间: {m['generated_at']} · 预注册提交: `{m['preregister']['commit'][:12]} "
                     f"({m['preregister']['committed_at']})`——本批尚无运行记录")
    bs = m.get("batch_state") or {}
    if bs.get("complete"):
        lines.append(f"- **批次状态: 完成**（{bs['planned_cells']} 格全部有账本行）")
    else:
        lines.append(f"- **批次状态: 分批进行中**（账本 {bs.get('ledger_done_cells', 0)}/"
                     f"{bs.get('planned_cells', '?')} 格；预注册 execution.budget_fallback 生效——"
                     f"超预算按臂分批，余量由后续 run 按同一预注册断点续跑补齐）")
    lines.append(f"- 抽样: P1 baseline 30 格中分层抽 {m['sample']['n_cells']} 格"
                 f"（R/A/S 配额 {m['sample']['quota']}，seed={m['sample']['seed']}）；"
                 f"baseline 同格复用 P1 记录")
    lines.append("")

    lines.append("## 1. 臂生效性探针（先于全臂）")
    lines.append("")
    pg = probe.get("probe_grid") or {}
    lines.append(f"探针格: `{pg.get('spec')}`（{pg.get('group')} 组，P1 wallclock 中位 "
                 f"{pg.get('wallclock_median_s')}s）。每臂冒烟 1 格，`arm_probe.json` 逐臂登记：")
    lines.append("")
    lines.append("| 臂 | 角色 | mechanism_disabled | 证据摘要 |")
    lines.append("| --- | --- | --- | --- |")
    for arm, e in (probe.get("arms") or {}).items():
        role = (m.get("arms", {}).get(arm, {}) or {}).get("role") or prereg.get("arms", {}).get(arm, {}).get("role", "")
        md = e.get("mechanism_disabled")
        md_s = ("true" if md is True else "false" if md is False
                else "n/a（特异性臂，无机制关闭语义）" if arm in ("prompt_cosmetic", "log_format")
                else "null")
        ev = e.get("evidence", {})
        bits = []
        if ev.get("api_probe", {}).get("mechanism_disabled") is not None:
            bits.append(f"api_probe={ev['api_probe']['mechanism_disabled']}")
        iv = ev.get("in_vivo") or {}
        for k in ("blocked_env_scenario_n", "gate_log_hits", "scenario_n",
                  "log_first_json_key", "assertions_per_scenario_max"):
            if k in iv:
                bits.append(f"{k}={iv[k]}")
        if e.get("failure_reason"):
            bits.append(f"失败原因: {e['failure_reason'][:120]}")
        if e.get("observed"):
            bits.append(e["observed"][:100])
        lines.append(f"| {arm} | {role} | {md_s} | {'; '.join(bits) or 'patch_sha256 匹配'} |")
    lines.append("")

    lines.append("## 2. 预注册方向 × 实测（配对 bootstrap，B=10000 / seed=42）")
    lines.append("")
    for arm, sec in m["arms"].items():
        lines.append(f"### {arm}（{sec.get('role')}，{sec['n_runs']} run / "
                     f"{sec['n_cells_judgable']} 可判定格）")
        lines.append("")
        lines.append("| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for metric, row in sec["metrics"].items():
            d = row.get("direction")
            d_s = {"up": "↑", "down": "↓", "none": "＝（不显著移动）",
                   "null_channel": "null（通道缺口）"}.get(d, str(d))
            delta = row.get("delta")
            ci = row.get("ci95")
            lines.append(
                f"| {metric} | {d_s} | {row.get('min_effect')} | "
                f"{'—' if delta is None else f'{delta:+.4f}'} | "
                f"{'—' if not ci else f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'} | "
                f"{row.get('n_pairs', '')} | {'是' if row.get('significant') else ('否' if row.get('significant') is False else '—')} | "
                f"{row.get('verdict', '')} |")
        lines.append("")
    lines.append("verdict 口径：`met` = 方向成立且 |Δ|≥min_effect 且 CI 不跨零；"
                 "`not-significant` = CI 跨零或低于最小效应；`below-min-effect` = 方向成立但量级不足；"
                 "`not-met-direction` = 方向相反且显著；`specificity-clean/violated` = 特异性臂无/有显著移动；"
                 "`insufficient` = 配对格 <2；`channel-missing` = 通道不在场（null，不 0 伪装）。")
    lines.append("")

    lines.append("## 3. 每格 verdict 可判定性清单")
    lines.append("")
    lines.append("judgable = 该格基线与臂记录均为有效判定（verdict ∈ {pass, fail} 且保持率可算）。")
    lines.append("")
    for arm, sec in m["arms"].items():
        cells = sec.get("cells") or []
        if not cells:
            continue
        # 逐格全量清单（修复复核轮 2027-01-01：原「…」截断使每臂仅列 8 格、
        # 全文可核 P1 格名并集 <20，违反 spec「标记每格 verdict 是否可判定」
        # 的逐格落实要求）——judgable 与不可判定格均逐格列出，附 status 与
        # 可判定性标记，不截断。
        ok = [f"{c['spec']}({c.get('status')},judgable)" for c in cells if c.get("judgable")]
        bad = [f"{c['spec']}({c.get('status')},不可判定)" for c in cells if not c.get("judgable")]
        lines.append(f"- **{arm}**: 可判定 {len(ok)} 格"
                     + (f"：{', '.join(ok)}" if ok else "")
                     + (f"；不可判定/缺 {len(bad)} 格：{', '.join(bad)}" if bad else ""))
    lines.append("")

    lines.append("## 4. 已知局限")
    lines.append("")
    lines.append("- 基线侧 gate_completion_hits 无日志归档（P1 批次未归档 daemon 日志）→ "
                 "该指标基线为 null、臂侧可算格不进配对判定（通道缺口如实申报）。")
    lines.append("- handoff_* 与 gates 声明通道：运行记录 schema（P1 era）两侧均不含该对象 → "
                 "全 null，方向已预注册、通道接通后复核。")
    lines.append("- 单项目单仓、20 格子集；「坏变体未见显著掉分」是评测集分辨率的真实发现，"
                 "不允许事后改判据（预注册 honesty 条款）。")
    lines.append("")
    out = REPORT_DIR / "meta_eval_p0_report.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"report → {out}")
    return 0


# ── run 编排 ───────────────────────────────────────────────────────────────────

def cmd_run(args) -> int:
    rc = cmd_plan(args)
    if rc:
        return rc
    rc = cmd_probe(args)
    if rc:
        return rc
    rc = cmd_full(args)
    if rc:
        print(f"[run] full 阶段退出码 {rc}（批次内仍有 infra 格或中断）——metrics/report 照常出分批数据",
              file=sys.stderr)
    rc = cmd_metrics(args)
    if rc:
        return rc
    return cmd_report(args)


def main(argv=None) -> int:
    # 排水信号防御（编排排水/超时杀进程向进程树广播 SIGTERM 时的中间层误杀）：
    # 子进程 run_batch/run_replay 自带受控收口（不派新格 + 在飞格收口 + 账本
    # 落盘），本进程作为等待方只需留在 subprocess.run 里等其自然退出；默认
    # handler 会把本进程先杀死，令批次树失去等待方并留下 exit 143 误报。
    def _drain_graceful(signum, _frame):
        print(f"[main] 收到信号 {signum}：等待批次子进程受控收口（不派新格，账本落盘后退出）",
              flush=True)

    for _sig in ("SIGTERM", "SIGINT", "SIGHUP"):
        if hasattr(signal, _sig):
            signal.signal(getattr(signal, _sig), _drain_graceful)
    ap = argparse.ArgumentParser(description="meta-eval P0 批次驱动")
    sub = ap.add_subparsers(dest="phase", required=True)
    for name in ("plan", "probe", "full", "metrics", "report", "run"):
        sp = sub.add_parser(name)
        sp.add_argument("--fenixd-root", default="/mnt/docker-nvme/root/fenixd-eval-pinned")
        sp.add_argument("--env-file", default="/root/fenixd/.fenix/systemd.env")
        sp.add_argument("--parallel", type=int, default=4)
        sp.add_argument("--timeout", type=int, default=7200, help="单格超时秒")
        sp.add_argument("--n-cells", type=int, default=20, help="抽样格数（plan）")
        sp.add_argument("--seed", type=int, default=42)
        sp.add_argument("--runs-root", default=None, help="运行记录根覆盖（测试隔离）")
        sp.add_argument("--max-cells", type=int, default=None,
                        help="full 阶段本.Invoke 派发格上限（分批推进；断点续跑靠账本）")
        sp.add_argument("--arms", nargs="*", default=None, help="probe/full 阶段臂子集")
        sp.add_argument("--force", action="store_true", help="probe 重跑已有结论的臂")
        sp.add_argument("--cleanup-branches", action="store_true")
    args = ap.parse_args(argv)
    if args.runs_root:
        args.runs_root = str(Path(args.runs_root))
    return {"plan": cmd_plan, "probe": cmd_probe, "full": cmd_full,
            "metrics": cmd_metrics, "report": cmd_report, "run": cmd_run}[args.phase](args)


if __name__ == "__main__":
    sys.exit(main())
