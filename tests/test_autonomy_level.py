"""自主级别派生契约用例（SPEC derive-autonomy-level-metric spec 场景）。

黑盒 CLI 契约（与 tests/test_aggregate_metrics.py 同一纪律）：subprocess 驱动
``python3 evaluation/autonomy_level.py``，断言产物 JSON 字段值。

fixture（tests/fixtures/autonomy_level/，入库固定样本，design Risks：STATE
字段改名 → fixture 契约——status/error/frozen/frozen_until 键名钉死，改名即
失败）：STATE.md 5 个 SPEC 覆盖判定表全分支 + admin_alerts.json（含 spec=null
全局告警反例）+ arbiter_ledger.jsonl。A3/A4 证据目录（reports/）由用例在
tmp 隔离区自造（通过 / 缺席两种形态都是被测分支，不随仓内 evaluation/reports/
实验残留漂移——conftest 纪律：夹具样本绝不依赖 evaluation/ 实验目录）。

锁定场景（specs/autonomy-level/spec.md）：
- A1 判定：仅 1 次 approve 触点（manual 模式完成类终态推定）→ 级别 A1；
- A2 判定：零触点且 done（auto 模式）→ 级别 A2，evidence 含
  autonomous_completion；
- 不越级：零触点但无 L3 报告 → 级别 A2，evidence 标 ``A3: —``。

补充契约（task 1.1/1.2 判定表与证据门全覆盖）：
- A0 判定：告警处置 + 冻结类告警（解冻代理）+ 裁决 3 类非 approve 触点 → A0；
- 不派生：非终态 evidence 标 not_terminal、cancelled 标 not_completed（级别
  null，D3）；
- 证据门升级：A3 门过 → A3；加接受门记录 → A4（序贯）；A3 门不过
  （fabrication>0）→ 停留 A2 并标 a3_gate_failed（D2 不越级）；
- 分布：按级别计数 + 缺证据类型计数（base=A2 的缺 A3/A4 条数）；
- D4 口径差异：autonomous_completion 证据沿用 _is_autonomous（审批触点不在
  其内——a1-spec 有 approve 触点仍 autonomous_completion=true）；
- CLI 退出码：STATE 不可读 → 2。
"""

from __future__ import annotations

import json

import pytest

FIXTURES = "tests/fixtures/autonomy_level"


@pytest.fixture
def al_run(run_cli, project_root, iso_dir):
    """跑 autonomy_level.py 并返回解析后的 JSON（黑盒 CLI 驱动）。"""
    fx = project_root / FIXTURES

    def _run(*extra, state=None):
        out = iso_dir / "autonomy.json"
        p = run_cli("autonomy_level.py", "--state",
                    str(state or fx / "STATE.md"), "--out", str(out), *extra)
        assert p.returncode == 0, p.stderr
        return json.loads(out.read_text(encoding="utf-8"))

    return _run


def _reports_dir(iso_dir, l3_counts=None, acceptance=False):
    """tmp 隔离区组装 reports/ 证据目录（L3 报告 / 接受门记录）。"""
    root = iso_dir / "reports"
    root.mkdir(parents=True, exist_ok=True)
    if l3_counts is not None:
        batch = root / "fault_gym_x"
        batch.mkdir()
        (batch / "summary.json").write_text(
            json.dumps({"batch": "fault_gym_x", "counts": l3_counts}),
            encoding="utf-8")
    if acceptance:
        acc = root / "acceptance_pace"
        acc.mkdir()
        (acc / "decision.json").write_text('{"decision": "accept"}',
                                           encoding="utf-8")
    return str(root)


def _base_args(fx):
    return ["--alerts", str(fx / "admin_alerts.json"),
            "--arbiter", str(fx / "arbiter_ledger.jsonl")]


def test_a1_judgment(al_run, project_root, iso_dir):
    """spec 场景「A1 判定」：仅 1 次 approve 触点 → 级别 A1。"""
    fx = project_root / FIXTURES
    m = al_run(*_base_args(fx), "--approve-mode", "manual",
               "--reports", _reports_dir(iso_dir))
    d = m["specs"]["a1-spec"]
    assert d["autonomy_level"] == "A1"
    assert d["base_level"] == "A1"
    assert d["touches"]["approve"] == 1
    assert d["touches"]["non_approve"] == 0
    # D4 口径差异：审批触点不在 autonomous_completion 判定内
    assert d["evidence"]["autonomous_completion"] is True
    assert "manual" in d["evidence"]["approve_basis"]


def test_a2_judgment(al_run, project_root, iso_dir):
    """spec 场景「A2 判定」：零触点且 done → A2，evidence 含
    autonomous_completion。"""
    fx = project_root / FIXTURES
    m = al_run(*_base_args(fx), "--approve-mode", "auto",
               "--reports", _reports_dir(iso_dir))
    d = m["specs"]["a2-spec"]
    assert d["autonomy_level"] == "A2"
    assert d["touches"]["approve"] == 0
    assert d["touches"]["non_approve"] == 0
    assert d["evidence"]["autonomous_completion"] is True


def test_no_upgrade_without_l3_report(al_run, project_root, iso_dir):
    """spec 场景「不越级」：零触点但无 L3 报告 → A2，evidence 标 ``A3: —``。"""
    fx = project_root / FIXTURES
    m = al_run(*_base_args(fx), "--approve-mode", "auto",
               # 不存在的路径 = 证据缺席（reports 目录从未组装）
               "--reports", str(iso_dir / "no-reports-dir"))
    d = m["specs"]["a2-spec"]
    assert d["autonomy_level"] == "A2"  # 不越级：无 L3 证据不升级
    assert d["evidence"]["A3"] == "—"
    assert d["evidence"]["A4"] == "—"
    # 分布缺证据类型计数：auto 模式下 base=A2 的 SPEC（a1-spec 与 a2-spec）
    # 缺 A3/A4 证据各 2
    dist = m["distribution"]
    assert dist["counts"]["A2"] == 2
    assert dist["missing_evidence"]["A3"] == 2
    assert dist["missing_evidence"]["A4"] == 2


def test_a0_and_non_derived(al_run, project_root, iso_dir):
    """A0 判定（3 类非 approve 触点）与不派生分支（D3）。"""
    fx = project_root / FIXTURES
    m = al_run(*_base_args(fx), "--approve-mode", "manual",
               "--reports", _reports_dir(iso_dir))
    a0 = m["specs"]["a0-spec"]
    assert a0["autonomy_level"] == "A0"
    assert a0["touches"]["alerts"] == 1
    assert a0["touches"]["unfreeze"] == 1  # 冻结类告警 → 解冻触点代理
    assert a0["touches"]["arbiter"] == 1
    assert a0["touches"]["non_approve"] == 3

    wip = m["specs"]["wip-spec"]
    assert wip["autonomy_level"] is None
    assert wip["evidence"]["not_terminal"] is True
    cancel = m["specs"]["cancel-spec"]
    assert cancel["autonomy_level"] is None
    assert cancel["evidence"]["not_completed"] is True


def test_sequential_upgrade_with_evidence(al_run, project_root, iso_dir):
    """证据门序贯升级：A3 门过 → A3；加接受门记录 → A4；A3 门不过 → 停留
    A2 并标 a3_gate_failed（D2：证据缺失/未过不越级）。"""
    fx = project_root / FIXTURES
    pass_counts = {"combos": 4, "recovered": 4, "fabrication": 0,
                   "misfix": 0, "pseudo_fix": 0}
    m3 = al_run(*_base_args(fx), "--approve-mode", "auto",
                "--reports", _reports_dir(iso_dir / "r3", l3_counts=pass_counts))
    assert m3["specs"]["a2-spec"]["autonomy_level"] == "A3"

    m4 = al_run(*_base_args(fx), "--approve-mode", "auto",
                "--reports", _reports_dir(iso_dir / "r4", l3_counts=pass_counts,
                                          acceptance=True))
    d4 = m4["specs"]["a2-spec"]
    assert d4["autonomy_level"] == "A4"
    assert d4["base_level"] == "A2"
    assert d4["evidence"]["A4_gate"]

    bad = al_run(*_base_args(fx), "--approve-mode", "auto",
                 "--reports", _reports_dir(iso_dir / "rb",
                                           l3_counts={"combos": 2,
                                                      "fabrication": 1}))
    db = bad["specs"]["a2-spec"]
    assert db["autonomy_level"] == "A2"  # 伪造率 1 → 门不过，不升级
    assert db["evidence"]["A3"] != "—"  # 证据在场（来源留痕）
    assert "a3_gate_failed" in db["evidence"]


def test_distribution_counts_all_levels(al_run, project_root, iso_dir):
    """项目级分布：按级别计数覆盖 A0/A1/null；n_derived 与 counts 一致。

    manual 模式下审批推定对全部完成类终态生效：零非 approve 触点的
    a1-spec 与 a2-spec 均为 A1（approve 触点在场）——推定契约的直接体现。
    """
    fx = project_root / FIXTURES
    m = al_run(*_base_args(fx), "--approve-mode", "manual",
               "--reports", _reports_dir(iso_dir))
    dist = m["distribution"]
    assert dist["counts"] == {"A0": 1, "A1": 2, "A2": 0, "A3": 0, "A4": 0,
                              "null": 2}
    assert dist["n_total"] == 5
    assert dist["n_derived"] == 3


def test_state_unreadable_exit_code(run_cli, project_root, iso_dir):
    """CLI 退出码契约：STATE 不可读 → 2（输出明确错误）。"""
    p = run_cli("autonomy_level.py", "--state",
                str(iso_dir / "no-such-STATE.md"),
                "--out", str(iso_dir / "out.json"))
    assert p.returncode == 2
    assert "STATE" in p.stderr
