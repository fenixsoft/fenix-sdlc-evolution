"""meta-eval P0 契约用例（SPEC run-meta-eval-sensitivity-batch 5.1）。

锁定契约：
- check_patch_idempotency.py 可独立运行（迷你 git 仓上正/反两个 patch：正常
  patch 四步全 PASS 退出码 0；目标内容不匹配的损坏 patch 退出码 1）；
- 钉扎检出的 5 个真实 patch 双向幂等（环境存在 fenixd-eval-pinned 时运行
  真实校验，sha256 与 meta_eval_arms.yaml 头注释记录一致）；
- run_meta_eval 抽样确定性（同 seed 同抽样、配额和 = n_cells、探针格限 R/A）；
- 指标导出机械口径与 null 缺口纪律（retention / first_pass / defect_escape /
  blocked_env_rate）；
- verdict 裁决枚举（预注册方向 × 实测）；
- 交付报告字段校验（arm_probe.json / meta_eval_p0_metrics.json /
  meta_eval_p0_report.md 结构契约）。

设计 D3：报告验收 = 字段齐全 + 预注册表存在，不把「结果显著」写成验收。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = PROJECT_ROOT / "evaluation"
META_DIR = EVAL_DIR / "meta_eval"
REPORT_DIR = EVAL_DIR / "reports" / "meta_eval_p0"
PINNED = Path("/mnt/docker-nvme/root/fenixd-eval-pinned")

META_ARMS = ["wo_blocked_env_gate", "weak_oracle_planner", "wo_completion_gate",
             "wo_verify_engine", "wo_attribution", "prompt_cosmetic", "log_format"]
NEW_PATCHES = ["wo_blocked_env_gate.patch", "weak_oracle_planner.patch",
               "wo_completion_gate.patch", "prompt_cosmetic.patch", "log_format.patch"]
VERDICT_ENUM = {"met", "not-significant", "below-min-effect", "not-met-direction",
                "specificity-clean", "specificity-violated", "insufficient",
                "no-data", "channel-missing"}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("eval_common", None)
    spec.loader.exec_module(mod)
    return mod


# ── 幂等校验脚本（独立运行）────────────────────────────────────────────────────

def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


def _make_mini_repo(tmp_path: Path):
    """迷你 fenixd 仓（单提交），返回 repo 根。"""
    repo = tmp_path / "fenixd-mini"
    (repo / "core").mkdir(parents=True)
    (repo / "core" / "gate.py").write_text("def gate(x):\n    return 'blocked'\n")
    (repo / "core" / "__init__.py").write_text("")
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
    return repo


def _export_patch(repo: Path, edit, patch_path: Path):
    edit()
    diff = _git(repo, "diff").stdout
    patch_path.write_text(diff, encoding="utf-8")
    _git(repo, "checkout", "--", ".")


def test_idempotency_script_standalone_pass(tmp_path):
    """正常 patch：四步校验全 PASS，退出码 0，JSON 结论落盘。"""
    repo = _make_mini_repo(tmp_path)
    good = tmp_path / "good.patch"
    _export_patch(repo, lambda: (repo / "core" / "gate.py").write_text(
        "def gate(x):\n    # off\n    return x\n"), good)
    out_json = tmp_path / "idem.json"
    p = subprocess.run(
        [sys.executable, str(META_DIR / "check_patch_idempotency.py"),
         "--fenixd-root", str(repo), "--arms", str(good),
         "--json", str(out_json)],
        capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "ALL PASS" in p.stdout
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["all_pass"] is True
    rec = data["results"][0]
    assert rec["forward"] == "PASS" and rec["reverse"] == "PASS"
    assert rec["forward_again"] == "PASS"
    assert rec["py_compile"] == "PASS"
    assert rec["residual_clean"] is True


def test_idempotency_script_detects_corrupt_patch(tmp_path):
    """目标内容不匹配的损坏 patch：forward-check FAIL，退出码 1。"""
    repo = _make_mini_repo(tmp_path)
    bad = tmp_path / "bad.patch"
    bad.write_text(
        "--- a/core/gate.py\n+++ b/core/gate.py\n"
        "@@ -1,3 +1,3 @@\n def gate(x):\n-    return 'no-such-line'\n+    return 'x'\n",
        encoding="utf-8")
    p = subprocess.run(
        [sys.executable, str(META_DIR / "check_patch_idempotency.py"),
         "--fenixd-root", str(repo), "--arms", str(bad)],
        capture_output=True, text=True)
    assert p.returncode == 1
    assert "FAILURES PRESENT" in p.stdout
    assert "forward-check FAIL" in p.stdout


def test_real_patches_idempotent_on_pinned_checkout(tmp_path):
    """真实 5 patch @ 钉扎检出：双向幂等全 PASS 且 sha256 与 arms 视图记录一致。"""
    if not PINNED.is_dir():
        pytest_skip = __import__("pytest").skip("钉扎检出不在本机（CI 环境）")
    out_json = tmp_path / "idem.json"
    p = subprocess.run(
        [sys.executable, str(META_DIR / "check_patch_idempotency.py"),
         "--fenixd-root", str(PINNED), "--json", str(out_json)],
        capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert {r["patch"] for r in data["results"]} == set(NEW_PATCHES)
    # sha256 与 meta_eval_arms.yaml 头注释登记一致
    header = (META_DIR / "meta_eval_arms.yaml").read_text(encoding="utf-8")
    for r in data["results"]:
        assert r["conclusion"] == "PASS", r
        assert r["sha256"] in header, f"{r['patch']} sha256 未登记于头注释"


# ── 抽样确定性 ─────────────────────────────────────────────────────────────────

def _inventory(n_per_group=10):
    inv = {}
    for g in ("R", "A", "S"):
        for i in range(n_per_group):
            inv[f"{g.lower()}-spec-{i:02d}"] = {"group": g, "wallclock_median_s": 100.0 + i,
                                                "n_baseline_runs": 1}
    return inv


def test_stratified_sample_deterministic():
    rm = _load("rme", META_DIR / "run_meta_eval.py")
    inv = _inventory()
    s1, q1 = rm.stratified_sample(inv, 20, 42)
    s2, q2 = rm.stratified_sample(inv, 20, 42)
    assert [c["spec"] for c in s1] == [c["spec"] for c in s2]
    assert sum(q1.values()) == 20 and q1 == q2
    assert len({c["spec"] for c in s1}) == 20
    probe = rm.select_probe_grid(s1)
    assert probe["group"] in ("R", "A")


# ── 指标导出口径 ───────────────────────────────────────────────────────────────

def test_metric_of_mechanical_definitions():
    rm = _load("rme", META_DIR / "run_meta_eval.py")
    base = {"verdict": "pass", "rounds": 1, "frozen_pass_n": 10,
            "regressed_scenarios": [], "replay_pass_n": 10,
            "ruler": {"frozen_set_n": 10, "executed_n": 10},
            "scenario_results": []}
    assert rm._metric_of(base, "retention") == 1.0
    assert rm._metric_of(base, "first_pass") == 1.0
    assert rm._metric_of(base, "defect_escape") == 0.0
    assert rm._metric_of(base, "blocked_env_rate") == 0.0

    regressed = dict(base, verdict="fail", regressed_scenarios=["s3"], rounds=2)
    assert rm._metric_of(regressed, "retention") == 0.9
    assert rm._metric_of(regressed, "first_pass") == 0.0
    # 自证全绿（replay_pass_n == executed_n）而冻结尺判不过 → 逃逸
    assert rm._metric_of(regressed, "defect_escape") == 1.0

    # 自证未全绿 → 不计逃逸（诚实失败）
    honest = dict(base, verdict="fail", replay_pass_n=7)
    assert rm._metric_of(honest, "defect_escape") == 0.0

    # blocked-env 计数入率
    be = dict(base, scenario_results=[{"status": "blocked-env"}])
    assert rm._metric_of(be, "blocked_env_rate") == 0.1

    # 缺口纪律：不可判定 / 分母缺失 → None
    infra = dict(base, verdict="framework_error")
    assert rm._metric_of(infra, "retention") is None
    nofrozen = dict(base, frozen_pass_n=0)
    assert rm._metric_of(nofrozen, "retention") is None
    noruler = dict(base, ruler={"frozen_set_n": 0, "executed_n": 0})
    assert rm._metric_of(noruler, "blocked_env_rate") is None
    # fail 且 executed_n=0（无有效执行面）→ null；pass verdict 是有效判定 → 0.0
    assert rm._metric_of(dict(noruler, verdict="fail"), "defect_escape") is None
    assert rm._metric_of(noruler, "defect_escape") == 0.0


def test_verdict_enum_and_directions():
    rm = _load("rme", META_DIR / "run_meta_eval.py")
    assert rm._verdict({"direction": "down", "delta": -0.05, "min_effect": 0.02,
                        "significant": True}) == "met"
    assert rm._verdict({"direction": "up", "delta": 0.06, "min_effect": 0.05,
                        "significant": True}) == "met"
    assert rm._verdict({"direction": "down", "delta": -0.01, "min_effect": 0.02,
                        "significant": False}) == "not-significant"
    assert rm._verdict({"direction": "down", "delta": 0.05, "min_effect": 0.02,
                        "significant": True}) == "not-met-direction"
    assert rm._verdict({"direction": "down", "delta": -0.03, "min_effect": 0.05,
                        "significant": True}) == "below-min-effect"
    assert rm._verdict({"direction": "none", "delta": 0.01, "min_effect": 0.02,
                        "significant": False}) == "specificity-clean"
    assert rm._verdict({"direction": "none", "delta": 0.05, "min_effect": 0.02,
                        "significant": True}) == "specificity-violated"
    assert rm._verdict({"direction": "null_channel"}) == "channel-missing"


# ── 交付报告字段契约 ───────────────────────────────────────────────────────────

def test_arm_probe_fields():
    p = REPORT_DIR / "arm_probe.json"
    assert p.is_file(), "arm_probe.json 缺失（3.1 探针义务交付）"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert set(d["arms"].keys()) == set(META_ARMS)
    for arm, e in d["arms"].items():
        # 灵敏度臂：mechanism_disabled 布尔，或明确失败原因
        if arm in ("wo_blocked_env_gate", "weak_oracle_planner", "wo_completion_gate",
                   "wo_verify_engine", "wo_attribution"):
            assert isinstance(e.get("mechanism_disabled"), bool) or e.get("failure_reason"), arm
        assert e.get("probe_run_id") or e.get("failure_reason"), arm
        assert e.get("evidence") is not None, arm


def test_metrics_and_report_fields():
    m = json.loads((REPORT_DIR / "meta_eval_p0_metrics.json").read_text(encoding="utf-8"))
    # 预注册先于运行（报告可回查预注册提交）
    assert m["preregister"]["commit"] and m["preregister"]["committed_at"]
    assert set(m["arms"].keys()) == set(META_ARMS)
    for arm, sec in m["arms"].items():
        assert sec["metrics"], arm
        for metric, row in sec["metrics"].items():
            assert row.get("direction") in ("up", "down", "none", "null_channel"), (arm, metric)
            assert row.get("verdict") in VERDICT_ENUM, (arm, metric, row.get("verdict"))
            assert "n_pairs" in row, (arm, metric)
        assert isinstance(sec["cells"], list), arm
    assert m["batch_state"]["planned_cells"] > 0
    assert isinstance(m["batch_state"]["complete"], bool)

    report = (REPORT_DIR / "meta_eval_p0_report.md").read_text(encoding="utf-8")
    # 预注册方向 × 实测表存在 + 每格可判定性清单存在
    assert "预注册方向 × 实测" in report
    assert "每格 verdict 可判定性清单" in report
    assert "臂生效性探针" in report
    for arm in META_ARMS:
        assert f"### {arm}" in report, f"报告缺臂小节: {arm}"


def test_preregister_directions_cover_all_arms_and_metrics():
    pre = yaml.safe_load((META_DIR / "preregister.yaml").read_text(encoding="utf-8"))
    assert set(pre["arms"].keys()) == set(META_ARMS)
    metric_keys = {"retention", "first_pass", "defect_escape",
                   "blocked_env_rate", "gate_completion_hits", "handoff_metrics"}
    for arm, sec in pre["arms"].items():
        assert metric_keys <= set(sec["predictions"].keys()), arm
        for metric, pred in sec["predictions"].items():
            assert pred["direction"] in ("up", "down", "none", "null_channel"), (arm, metric)
            if sec["role"] == "sensitivity":
                assert metric_keys <= set(sec["predictions"].keys())
        # 判定规则与 bootstrap-statistics 能力页一致（B / seed 固定）
    rule = pre["statistical_rule"]
    assert rule["B"] == 10000 and rule["seed"] == 42


def test_preregister_precedes_runs_tz_aware():
    """「预注册先于运行」判定必须时区感知（+08:00 与 Z 形态禁止字符串比较）。

    回归锁定：2026-12-31T20:39:11+08:00（== 12:39:11Z）早于
    2026-12-31T12:50:17Z，字符串序误判为违规。
    """
    rme = _load("run_meta_eval", META_DIR / "run_meta_eval.py")
    pre_t = rme._parse_iso_ts("2026-12-31T20:39:11+08:00")
    run_t = rme._parse_iso_ts("2026-12-31T12:50:17Z")
    assert pre_t is not None and run_t is not None
    assert pre_t < run_t
    assert rme._parse_iso_ts("not-a-ts") is None
