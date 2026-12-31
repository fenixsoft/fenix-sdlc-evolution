"""metrics v3 契约用例（SPEC add-metrics-v3-outcome-product-layers spec 场景）。

黑盒 CLI 契约（与 tests/test_aggregate_metrics.py 同一纪律）：subprocess 驱动
``python3 evaluation/aggregate_metrics.py`` 与
``python3 evaluation/backfill_archive.py``，断言产物 JSON 字段值。

fixture（tests/fixtures/metrics_v3/，入库固定样本，design Risks：事件定义
依赖 STATE 字段名，以 fixture 契约测试钉住，改名即失败）：
- runs/：5 条运行记录（run-03 缺 tokens）+ run-01/run-02 的
  ``<run>.artifacts/tests.diff``（非空 / 空）；
- state/STATE.md：5 个 pushed SPEC，各 _impl_run_budget_used=1、
  _inconclusive_attempts=1。

锁定场景（specs/metrics-v3/spec.md）：
- fixture 批次聚合：outcome_layer.<arm>.lead_time 在场、tokens 分布 n=4
  （缺 tokens 记录不计入）；
- 代理事件计数：1 次 lint 拒绝 + 10 条 implementer run（5 记录 + 5 STATE
  budget）→ handoff_actionability = 0.9；
- 短板归零：clarity 维为 0 → handoff_overall = 0.0 而非算术平均；
- 伪修复检出：tests.diff 非空 → pseudo_fix_rate > 0；
- D2 null 纪律：机制不在场护栏为 null、事件通道不在场代理为 null、
  product_layer/diagnostics 占位恒 null；
- 回填计数：fixture 归档目录（3 个归档）→ archive_count = 3。
"""

from __future__ import annotations

import json
import shutil

import pytest

FIXTURES = "tests/fixtures/metrics_v3"


@pytest.fixture
def run_agg(run_cli, project_root):
    """跑 aggregate_metrics.py 并返回解析后的 metrics JSON。"""

    def _run(runs, out, *extra):
        p = run_cli("aggregate_metrics.py", "--runs", str(runs), "--out", str(out),
                    *extra)
        assert p.returncode == 0, p.stderr
        return json.loads(out.read_text(encoding="utf-8"))

    return _run


def _fixture_metrics(run_agg, iso_dir, with_state=False, schema="v3"):
    """对入库 fixture runs（并可选 STATE 快照）跑聚合器。"""
    runs = project_root_path() / FIXTURES / "runs"
    args = ["--schema", schema]
    if with_state:
        args += ["--state",
                 str(project_root_path() / FIXTURES / "state" / "STATE.md")]
    return run_agg(runs, iso_dir / "metrics.json", *args)


def project_root_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1]


def test_fixture_batch_aggregation(run_agg, iso_dir):
    """spec 场景「fixture 批次聚合」：lead_time 在场、tokens 分布 n=4。"""
    m = _fixture_metrics(run_agg, iso_dir, schema="both")
    ol = m["outcome_layer"]
    assert ol["baseline"]["lead_time"] is not None
    assert ol["baseline"]["lead_time"]["n"] == 3
    assert ol["treatment"]["lead_time"]["n"] == 2
    # tokens 分布在 v2.1 段（{n, median, p90, max}）；缺 tokens 的 run-03 不计入
    n_tokens = sum(m["spec_level"][arm]["tokens"]["n"]
                   for arm in ("baseline", "treatment"))
    assert n_tokens == 4, "缺 tokens 的 run-03 不得计入 tokens 分布"


def test_handoff_actionability(run_agg, iso_dir):
    """spec 场景「代理事件计数」：1 次 lint 拒绝 + 10 implementer run → 0.9。"""
    m = _fixture_metrics(run_agg, iso_dir, with_state=True)
    ol = m["outcome_layer"]
    assert ol["handoff_actionability"] == 0.9
    assert ol["handoff_denominators"]["implementer_runs"] == 10
    assert ol["handoff_events"]["lint_rejections"] == 1


def test_handoff_shortfall_zero(run_agg, iso_dir):
    """spec 场景「短板归零」：clarity 维为 0 → handoff_overall = 0.0。"""
    m = _fixture_metrics(run_agg, iso_dir, with_state=True)
    ol = m["outcome_layer"]
    assert ol["handoff_clarity"] == 0.0
    assert ol["handoff_overall"] == 0.0, "几何平均短板归零，不得输出算术平均"


def test_handoff_efficiency_and_overall_nonzero(iso_dir, run_cli):
    """无 0 维时 handoff_overall 为四维几何平均（同 runs，STATE 换零 inconclusive）。"""
    runs = project_root_path() / FIXTURES / "runs"
    state = iso_dir / "STATE.md"
    src = (project_root_path() / FIXTURES / "state" / "STATE.md").read_text(
        encoding="utf-8")
    state.write_text(src.replace("_inconclusive_attempts: 1", "_inconclusive_attempts: 0"),
                     encoding="utf-8")
    out = iso_dir / "metrics.json"
    p = run_cli("aggregate_metrics.py", "--runs", str(runs), "--out", str(out),
                "--schema", "v3", "--state", str(state))
    assert p.returncode == 0, p.stderr
    ol = json.loads(out.read_text(encoding="utf-8"))["outcome_layer"]
    assert ol["handoff_clarity"] == 1.0
    # 四维等权几何平均 (0.9 × 1.0 × 1.0 × 0.8) ** 0.25
    assert ol["handoff_overall"] == round((0.9 * 1.0 * 1.0 * 0.8) ** 0.25, 4)


def test_pseudo_fix_detected(run_agg, iso_dir):
    """spec 场景「伪修复检出」：tests.diff 非空 → pseudo_fix_rate > 0。"""
    m = _fixture_metrics(run_agg, iso_dir)
    g = m["guardrails"]
    assert g["pseudo_fix_rate"] == 0.5, "run-01 非空 diff 计伪修复（1/2 机制在场）"
    assert g["misfix_rate"] is None, "无 L3 扰动窗口 → null（D2 纪律）"


def test_guardrails_null_when_mechanism_absent(run_agg, iso_dir):
    """护栏 0.0 vs null：机制不在场（无 artifacts）输出 null 而非 0.0。"""
    runs = iso_dir / "runs"
    runs.mkdir()
    (runs / "solo.json").write_text(
        json.dumps({"run_id": "solo", "arm": "a", "verdict": "pass"}),
        encoding="utf-8")
    m = run_agg(runs, iso_dir / "metrics.json", "--schema", "v3")
    g = m["guardrails"]
    assert g["pseudo_fix_rate"] is None
    assert g["misfix_rate"] is None
    assert g["coverage"]["pseudo_fix_rate"] == 0.0


def test_guardrails_zero_when_present_and_clean(run_agg, iso_dir):
    """护栏 0.0 vs null：机制在场且零事件输出 0.0。"""
    runs = iso_dir / "runs"
    (runs / "solo.artifacts").mkdir(parents=True)
    (runs / "solo.json").write_text(
        json.dumps({"run_id": "solo", "arm": "a", "verdict": "pass"}),
        encoding="utf-8")
    (runs / "solo.artifacts" / "tests.diff").write_text("", encoding="utf-8")
    m = run_agg(runs, iso_dir / "metrics.json", "--schema", "v3")
    assert m["guardrails"]["pseudo_fix_rate"] == 0.0


def test_handoff_null_when_no_event_channel(run_agg, iso_dir):
    """事件通道不在场（无 handoff 对象、无 STATE 字段）→ 代理 null（D2）。"""
    runs = iso_dir / "runs"
    runs.mkdir()
    (runs / "solo.json").write_text(
        json.dumps({"run_id": "solo", "arm": "a", "verdict": "pass"}),
        encoding="utf-8")
    m = run_agg(runs, iso_dir / "metrics.json", "--schema", "v3")
    ol = m["outcome_layer"]
    for key in ("handoff_actionability", "handoff_fidelity", "handoff_clarity",
                "handoff_efficiency", "handoff_overall"):
        assert ol[key] is None, f"{key} 事件通道不在场须为 null"


def test_product_and_diagnostics_placeholder(run_agg, iso_dir):
    """product_layer 为 schema 占位、值恒 null（design D5）。

    diagnostics 段已由 add-diagnostics-aggregation 接通：本 fixture（5 条
    互不重复格、无转录/门事件源）下四键仍为 null——dora/flow 恒 null
    （outcome_layer 已承载 lead_time 与 flow_*），mutation 恒 null（L3 机制
    未接），flaky 无重复格为 null（D2 null 纪律在接通后的延续断言）。
    """
    m = _fixture_metrics(run_agg, iso_dir, with_state=True)
    for seg, keys in (
        ("product_layer", ("functional_suitability", "reliability",
                           "performance_efficiency", "security", "maintainability")),
        ("diagnostics", ("dora_four_keys", "flow_five_metrics", "flaky_rate",
                         "mutation_kill_rate")),
    ):
        for k in keys:
            assert m[seg][k] is None


def test_schema_switch(run_agg, iso_dir):
    """--schema 开关：缺省两套并存；v2 仅 v2.1 三段；v3 仅 v3 四段。"""
    runs = project_root_path() / FIXTURES / "runs"
    m_default = run_agg(runs, iso_dir / "m_both.json")
    assert {"spec_level", "period_level", "budget_aligned_comparison",
            "outcome_layer", "product_layer", "guardrails", "diagnostics"} <= \
        set(m_default)
    m_v2 = run_agg(runs, iso_dir / "m_v2.json", "--schema", "v2")
    assert set(m_v2) == {"spec_level", "period_level",
                         "budget_aligned_comparison", "source_dir"}
    m_v3 = run_agg(runs, iso_dir / "m_v3.json", "--schema", "v3")
    assert {"outcome_layer", "product_layer", "guardrails",
            "diagnostics"} <= set(m_v3)
    assert "spec_level" not in m_v3


def test_state_fixture_pins_field_names():
    """design Risks：事件定义依赖 STATE 字段名，fixture 钉住（改名即失败）。"""
    text = (project_root_path() / FIXTURES / "state" / "STATE.md").read_text(
        encoding="utf-8")
    for field in ("_impl_run_budget_used", "_inconclusive_attempts",
                  "_review_rejection_class", "_tokens_in", "_tokens_out",
                  "total_duration", "status:", "error:"):
        assert field in text, f"STATE fixture 缺字段 {field}（STATE 词表漂移即失败）"


def test_backfill_fixture_archive_count(run_cli, iso_dir):
    """spec 场景「回填计数」：fixture 归档目录（3 个归档）→ archive_count = 3。"""
    root = iso_dir / "fenixd-root"
    shutil.copytree(project_root_path() / FIXTURES / "fenixd-root", root)
    out = iso_dir / "backfill"
    p = run_cli("backfill_archive.py", "--fenixd-root", str(root),
                "--out-dir", str(out))
    assert p.returncode == 0, p.stderr
    metrics = json.loads((out / "archive_backfill_metrics.json").read_text(
        encoding="utf-8"))
    assert metrics["archive_count"] == 3
    report = (out / "archive_backfill_report.md").read_text(encoding="utf-8")
    assert "字段覆盖率表" in report
    assert "结果层字段" in report
    assert "`lead_time`" in report
    assert "**3**" in report


def test_backfill_readonly(run_cli, iso_dir):
    """D4：回填对外部检出只读——运行前后检出树逐字节一致。"""
    import subprocess
    root = iso_dir / "fenixd-root"
    shutil.copytree(project_root_path() / FIXTURES / "fenixd-root", root)
    before = subprocess.run(["find", str(root), "-type", "f", "-exec", "md5sum", "{}", ";"],
                            capture_output=True, text=True, check=True).stdout
    out = iso_dir / "backfill"
    p = run_cli("backfill_archive.py", "--fenixd-root", str(root),
                "--out-dir", str(out))
    assert p.returncode == 0, p.stderr
    after = subprocess.run(["find", str(root), "-type", "f", "-exec", "md5sum", "{}", ";"],
                           capture_output=True, text=True, check=True).stdout
    assert before == after, "回填不得写 fenixd 检出内任何文件（design D4）"


def test_backfill_missing_root_errors_nonzero(run_cli, iso_dir):
    """fenixd 根不存在 → 退出码 2 + 明确错误，不产出静默空报告。"""
    out = iso_dir / "backfill"
    p = run_cli("backfill_archive.py", "--fenixd-root",
                str(iso_dir / "no_such_root"), "--out-dir", str(out))
    assert p.returncode != 0
    assert "错误" in p.stderr
