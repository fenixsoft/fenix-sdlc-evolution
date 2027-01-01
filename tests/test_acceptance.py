"""tests/test_acceptance.py — PACE 序贯接受门契约用例（SPEC add-pace-acceptance-and-robot-maintainer T1.1）。

锁定契约（capability spec「序贯门」四场景 + 工具文件头预注册规则）：
- ``--demo`` → 退出码 0，四结局自校验通过（真改进预算内 commit / 无效应
  预算耗尽 no-commit 且假提交率 ≤ α / 非劣不达 no-commit 且轨迹记明维度 /
  护栏越线一票否决且轨迹记违规项）；重复运行输出逐字节一致（固定序列幂等）；
- ``--run`` 离线复算：adjudication / ni_dims / guardrails JSON → 决策 JSON
  （审计通道；决策本身是数据，退出码表达工具成败而非判定结局）；
- e-process 性质（白盒导入级）：H0 零均值序列不越界（Ville）、提前停在首次
  越界处、clip 与 scale 量纲折算、非劣平移赌局、护栏 null（机制不在场）不
  计越线、护栏否决短路其余阶段、参数域校验。
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ACCEPTANCE = PROJECT_ROOT / "evaluation" / "acceptance.py"


def _load():
    spec = importlib.util.spec_from_file_location("acceptance_under_test", ACCEPTANCE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── CLI 契约（黑盒）───────────────────────────────────────────────────────────

def test_demo_exit0_four_outcomes(run_cli):
    p = run_cli("acceptance.py", "--demo")
    assert p.returncode == 0, p.stderr
    assert p.stderr == ""
    payload = json.loads(p.stdout)
    assert payload["selfcheck"] == "pass"
    scenarios = payload["scenarios"]
    assert set(scenarios) == {
        "true_improvement_commits", "no_effect_never_commits",
        "ni_failure_blocks", "guardrail_veto"}, "四结局自校验须齐全"
    assert scenarios["true_improvement_commits"]["decision"] == "accept"
    assert scenarios["true_improvement_commits"]["commit_at"] <= 50
    mc = scenarios["no_effect_never_commits"]["monte_carlo"]
    assert mc["rate"] <= mc["alpha"], "假提交率不得超设定水平"
    assert scenarios["no_effect_never_commits"]["decision"] == "hold"
    assert "retention" in scenarios["ni_failure_blocks"]["ni_failed_dims"]
    assert scenarios["guardrail_veto"]["decision"] == "reject"


def test_demo_idempotent_byte_identical(run_cli):
    """固定合成序列下 --demo 重复运行输出逐字节一致（可复现性契约）。"""
    p1 = run_cli("acceptance.py", "--demo")
    p2 = run_cli("acceptance.py", "--demo")
    assert p1.returncode == p2.returncode == 0
    assert p1.stdout == p2.stdout


def test_run_offline_recompute_audit_channel(run_cli, iso_dir):
    """--run 离线复算：三份输入 JSON → 决策 JSON；--out 落盘与 stdout 同源。"""
    adj = iso_dir / "adj.json"
    ni = iso_dir / "dims.json"
    guard = iso_dir / "guard.json"
    adj.write_text(json.dumps({
        "metric": "first_pass_rate",
        "diffs": [0.5 if i % 5 < 3 else -0.3 for i in range(50)],
    }), encoding="utf-8")
    ni.write_text(json.dumps({"rounds": {"diffs": [0.0] * 50}}), encoding="utf-8")
    guard.write_text(json.dumps({"pseudo_fix_rate": 0.0, "misfix_rate": None}),
                     encoding="utf-8")
    out = iso_dir / "decision.json"
    p = run_cli("acceptance.py", "--run", "--adjudication", str(adj),
                "--ni-dims", str(ni), "--guardrails", str(guard),
                "--out", str(out))
    assert p.returncode == 0, p.stderr
    decision = json.loads(p.stdout)
    assert decision["decision"] == "accept"
    assert decision["evidence_trace"], "决策须携带证据轨迹"
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["decision"] == decision["decision"]
    # 护栏越线 → reject（--run 是审计通道，工具本身退出码仍为 0）
    guard.write_text(json.dumps({"pseudo_fix_rate": 0.2}), encoding="utf-8")
    p = run_cli("acceptance.py", "--run", "--adjudication", str(adj),
                "--guardrails", str(guard))
    assert p.returncode == 0
    assert json.loads(p.stdout)["decision"] == "reject"


def test_run_requires_adjudication(run_cli):
    p = run_cli("acceptance.py", "--run")
    assert p.returncode != 0
    assert "--adjudication" in p.stderr


# ── e-process 性质（导入级）───────────────────────────────────────────────────

def test_no_effect_sequence_never_crosses_ville_bound():
    """H0 零效应：正步总质量不足界限时任何顺序都不越界（确定性不提交）。"""
    mod = _load()
    seq = [0.2] * 20 + [-0.2] * 20
    random.Random(7).shuffle(seq)
    for budget in (10, 40):
        g = mod.sequential_gate(seq, budget=budget)
        assert not g["committed"]
        assert g["final_e"] < g["threshold"]


def test_monte_carlo_false_commit_within_alpha():
    """H0 对称噪声下假提交率 ≤ α（种子固定，蒙特卡洛复核 Ville 上界）。"""
    mod = _load()
    rng = random.Random(2027)
    trials, commits = 300, 0
    for _ in range(trials):
        seq = [0.3 if rng.random() < 0.5 else -0.3 for _ in range(30)]
        if mod.sequential_gate(seq, budget=30)["committed"]:
            commits += 1
    assert commits / trials <= mod.DEFAULT_ALPHA


def test_improvement_commits_with_early_stop_first_crossing():
    """60% 配对格更好 → 预算内 commit；commit_at 为首次越界（提前停正确）。"""
    mod = _load()
    seq = [0.5 if i % 5 < 3 else -0.3 for i in range(50)]
    g = mod.sequential_gate(seq, budget=50)
    assert g["committed"] and g["commit_at"] <= 50
    traj = g["trajectory"]
    assert len(traj) == len(seq) + 1 and traj[0] == 1.0
    threshold = 1.0 / mod.DEFAULT_ALPHA
    first_cross = next(t for t, e in enumerate(traj) if t > 0 and e >= threshold)
    assert g["commit_at"] == first_cross, "commit_at 须为首次越界观测序号"
    assert all(e < threshold for e in traj[1:first_cross])


def test_evaluate_full_flow_and_trace_ordering():
    """evaluate 决策映射：accept / hold(序贯) / hold(非劣) 全链路与轨迹阶段序。"""
    mod = _load()
    good = [0.5 if i % 5 < 3 else -0.3 for i in range(50)]
    r = mod.evaluate({"metric": "first_pass_rate", "diffs": good},
                     ni_dims={"rounds": {"diffs": [0.0] * 50}},
                     guardrails={"pseudo_fix_rate": 0.0, "misfix_rate": None})
    assert r["decision"] == "accept" and r["stage"] == "committed"
    stages = [t["stage"] for t in r["evidence_trace"]]
    assert stages == ["guardrails", "sequential", "non_inferiority"], "轨迹阶段序须护栏在前"
    # 无效应 → hold（序贯未提交）
    r = mod.evaluate({"metric": "first_pass_rate", "diffs": [0.0] * 40},
                     guardrails={}, budget=40)
    assert r["decision"] == "hold" and r["stage"] == "sequential_no_commit"
    assert r["adjudication"]["budget_exhausted"]
    # 非劣不达 → hold 且轨迹记明维度
    r = mod.evaluate({"metric": "first_pass_rate", "diffs": good},
                     ni_dims={"retention": {"diffs": [-0.1] * 50}},
                     guardrails={})
    assert r["decision"] == "hold" and r["stage"] == "non_inferiority_failed"
    assert r["ni_failed_dims"] == ["retention"]
    # 配对不足 → hold（insufficient_pairs，非异常）
    r = mod.evaluate({"metric": "first_pass_rate", "diffs": []}, guardrails={})
    assert r["decision"] == "hold" and r["stage"] == "insufficient_pairs"
    assert r["adjudication"]["verdict"] == "insufficient_pairs"


def test_guardrail_veto_short_circuits_and_null_not_counted():
    """护栏越线一票否决短路其余阶段；null（机制不在场）不计越线（禁 0 伪装）。"""
    mod = _load()
    good = [0.5] * 50
    r = mod.evaluate({"metric": "m", "diffs": good},
                     guardrails={"pseudo_fix_rate": 0.2, "misfix_rate": None,
                                 "fabrication_rate": None})
    assert r["decision"] == "reject" and r["stage"] == "guardrail_veto"
    assert r["adjudication"] is None, "否决后不得继续序贯/非劣检验"
    viol = r["guardrails"]["violations"]
    assert len(viol) == 1 and viol[0]["guardrail"] == "pseudo_fix_rate"
    assert r["guardrails"]["values"]["misfix_rate"] is None
    # 线外护栏值只记录不判定
    r = mod.evaluate({"metric": "m", "diffs": [0.0] * 30},
                     guardrails={"rounds_p90": 99.0}, budget=30)
    assert r["decision"] == "hold" and "rounds_p90" in r["guardrails"]["extra_values"]


def test_clamp_and_scale_units():
    """量纲纪律：scale 归一 + clip 计数入证据；scale ≤ 0 非法。"""
    mod = _load()
    d_norm, clipped = mod.clamp_normalized([2.0, 0.5, -0.4], scale=2.0)
    assert d_norm == [1.0, 0.25, -0.2] and clipped == 0, "恰在 ±1 边界不算 clip"
    d2, clipped2 = mod.clamp_normalized([3.0, -4.0], scale=2.0)
    assert d2 == [1.0, -1.0] and clipped2 == 2
    with pytest.raises(ValueError):
        mod.clamp_normalized([1.0], scale=0.0)
    g = mod.sequential_gate([3.0, 0.5, -0.4], scale=2.0, budget=10)
    assert g["clipped"] == 1 and g["scale"] == 2.0


def test_non_inferiority_shifted_betting():
    """非劣平移赌局：平维（d̃=0 ≥ −m）满注 50 观测判非劣；更差维不达。"""
    mod = _load()
    ok = mod.non_inferiority_gate([0.0] * 50, dim="rounds")
    assert ok["ni_passed"] and ok["final_e"] >= ok["threshold"]
    bad = mod.non_inferiority_gate([-0.1] * 50, dim="retention")
    assert not bad["ni_passed"] and bad["verdict"] == "ni_not_certified"
    empty = mod.non_inferiority_gate([], dim="x")
    assert empty["verdict"] == "insufficient_pairs" and not empty["ni_passed"]


def test_parameter_domain_validation():
    """参数域：λ/α/scale 越界一律 ValueError（预注册参数域不可静默放宽）。"""
    mod = _load()
    with pytest.raises(ValueError):
        mod.betting_trajectory([0.5], lam=1.5)
    with pytest.raises(ValueError):
        mod.sequential_gate([0.5], alpha=0.0)
    with pytest.raises(ValueError):
        mod.sequential_gate([0.5], lam=0.0)
