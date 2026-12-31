"""tests/test_run_evaluation.py — run_evaluation.py 契约用例（SPEC add-evaluation-integration-runner 任务 3.1）。

锁定契约（capability spec evaluation-integration-runner 三需求 + design D1/D2/D4）：
- dry-run（黑盒）：打印「层 × 臂 × 格」计划、落 eval_config_resolved.json，
  不产生运行记录、不触各层执行器；
- 配置 fail-closed（黑盒）：缺 name / 空 layers / 非法 tool / 非法 l2 臂 /
  缺 fenixd_root → 退出码 1，不落任何产物；
- 预算护栏（spec 场景：cap=0.01 且首格 cost_usd=0.02 → 后续格 skipped 且
  报告含 budget_capped: true）：mock 记录驱动的层入口 + L2 逐格两级护栏；
- 报告区块（黑盒 subprocess 真跑报告链）：metrics.json 含 v3 四段、
  report.html 含自主卡区块、reports/index.html 含该批；
- L3 fault 记录隔离（ADR-006）：不进归档聚合 runs、不进 tracking，仅计入
  预算 cost_unknown；
- D2 层失败不阻断：分派异常标 layer_error，其余层照常收口，退出码 2。

夹具纪律：tmp 隔离（iso_dir），mock 记录用例自造、绝不依赖 evaluation/runs/
实验残留；预算护栏 mock 记录由白盒 importlib 直载模块 + monkeypatch 分派面
实现（库适配器形态先例见 test_tracking.py），CLI 面仍走黑盒 subprocess。
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = PROJECT_ROOT / "evaluation"


@pytest.fixture(scope="module")
def run_eval_mod():
    """白盒直载 run_evaluation 模块（evaluation/ 入 sys.path，使
    `from tracking import log_run` / `from eval_common import ...` 回退链成立）。"""
    ev = str(EVAL_DIR)
    if ev not in sys.path:
        sys.path.insert(0, ev)
    return importlib.import_module("run_evaluation")


def _write_config(path: Path, cfg: dict) -> str:
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return str(path)


def _base_layers(**overrides) -> list:
    """冒烟形态三层清单（dry-run / fail-closed 用例的合法底座）。"""
    l1 = {"id": "l1", "tool": "run_batch", "timeout": 7200,
          "cells": [{"spec": "evo-add-self-review-dsh-events-dedup", "arm": "baseline",
                     "repeats": 1, "timeout": 7200}]}
    l2 = {"id": "l2", "tool": "l2_card_exec", "cards": ["l2b_card_mini"],
          "arms": ["fenix", "bare_agent"], "timeout": 3600}
    l3 = {"id": "l3", "tool": "run_fault_batch", "cells": ["fixture-alpha"],
          "faults": ["tool.rate_limit"], "timeout": 120}
    for k, v in overrides.items():
        {"l1": l1, "l2": l2, "l3": l3}[k].update(v)
    return [l1, l2, l3]


def _base_config(layers: list, **extra) -> dict:
    cfg = {
        "name": "cfg_test",
        "description": "契约用例配置",
        "budget": {"cap_usd": None},
        "environment": {"fenixd_root": "/root/fenixd-eval-pinned",
                        "env_file": "/root/fenixd/.fenix/systemd.env", "parallel": 2},
        "layers": layers,
    }
    cfg.update(extra)
    return cfg


# ---------------------------------------------------------------------------
# 黑盒：dry-run 与配置 fail-closed
# ---------------------------------------------------------------------------

def test_dry_run_prints_plan_writes_resolved_no_records(run_cli, iso_dir):
    cfg_path = _write_config(iso_dir / "cfg.yaml", _base_config(_base_layers()))
    reports_root = iso_dir / "reports"
    runs_root = iso_dir / "runs"
    p = run_cli("run_evaluation.py", "--config", cfg_path, "--dry-run",
                "--reports-root", str(reports_root), "--runs-root", str(runs_root))
    assert p.returncode == 0, p.stderr
    # 计划打印：层 × 臂 × 格（格 id 与执行器账本口径一致）
    assert "评估 cfg_test" in p.stdout
    assert "层 l1 [run_batch]" in p.stdout and "evo-add-self-review-dsh-events-dedup.baseline" in p.stdout
    assert "l2b.l2b_card_mini.fenix" in p.stdout and "l2b.l2b_card_mini.bare_agent" in p.stdout
    assert "fixture-alpha×tool.rate_limit" in p.stdout
    assert "dry-run" in p.stdout and "未执行" in p.stdout
    # resolved 落盘（D1）
    resolved = json.loads((reports_root / "cfg_test" / "eval_config_resolved.json").read_text(encoding="utf-8"))
    assert resolved["name"] == "cfg_test"
    assert [l["id"] for l in resolved["layers"]] == ["l1", "l2", "l3"]
    # l2 卡 × 臂展开保序
    assert [(c["card"], c["arm"]) for c in resolved["layers"][1]["cells"]] == [
        ("l2b_card_mini", "fenix"), ("l2b_card_mini", "bare_agent")]
    # 不产生运行记录（spec dry-run 场景）：runs/batch 报告链产物零产出
    assert not (reports_root / "cfg_test" / "metrics.json").exists()
    assert not (reports_root / "cfg_test" / "report.html").exists()
    assert not (reports_root / "cfg_test" / "eval_run_state.json").exists()
    assert not list(reports_root.glob("*/runs/*.json"))


def test_config_errors_fail_closed(run_cli, iso_dir):
    cfg_path = _write_config(iso_dir / "bad.yaml", _base_config(_base_layers()))
    reports_root = iso_dir / "reports"
    ok = run_cli("run_evaluation.py", "--config", cfg_path, "--dry-run",
                 "--reports-root", str(reports_root))
    assert ok.returncode == 0  # 底座合法
    bad_cases = {
        "缺 name": _base_config(_base_layers(), name=""),
        "空 layers": _base_config([]),
        "非法 tool": _base_config([{"id": "x", "tool": "no_such_tool", "cells": []}]),
        "l1 格缺 arm": _base_config([{"id": "l1", "tool": "run_batch",
                                      "cells": [{"spec": "s"}]}]),
        "l2 非法臂": _base_config([{"id": "l2", "tool": "l2_card_exec",
                                    "cards": ["c1"], "arms": ["baseline"]}]),
        "l3 缺 faults": _base_config([{"id": "l3", "tool": "run_fault_batch",
                                       "cells": ["fixture-alpha"]}]),
        "缺 fenixd_root": _base_config(
            [{"id": "l1", "tool": "run_batch", "cells": [{"spec": "s", "arm": "baseline"}]}],
            environment={"fenixd_root": "", "parallel": 1}),
    }
    for label, cfg in bad_cases.items():
        p = iso_dir / f"bad_{abs(hash(label))}.yaml"
        path = _write_config(p, cfg)
        r = run_cli("run_evaluation.py", "--config", path, "--dry-run",
                    "--reports-root", str(iso_dir / f"rep_{abs(hash(label))}"))
        assert r.returncode == 1, f"{label} 应退出码 1"
        assert "配置不可用" in r.stderr, f"{label} 应给 fail-closed 报错"


# ---------------------------------------------------------------------------
# 白盒：预算护栏（accumulate_cost / budget_check 单元口径）
# ---------------------------------------------------------------------------

def test_accumulate_cost_unknown_and_numeric(run_eval_mod):
    re_mod = run_eval_mod
    recs = [{"cost_usd": 0.02}, {"cost_usd": None}, {}, {"cost_usd": 0.01},
            {"cost_usd": "0.5"}, {"cost_usd": True}, {"cost_usd": 2}]
    total, unknown = re_mod.accumulate_cost(recs)
    assert total == pytest.approx(2.03)
    assert unknown == 4  # 缺字段 ×2 + 字符串 + bool（L1 历史记录/L3 记录形态）


def test_budget_check_boundaries(run_eval_mod):
    re_mod = run_eval_mod
    assert re_mod.budget_check({"cap_usd": None, "cost_total_usd": 999.0}) is True
    assert re_mod.budget_check({"cap_usd": 0.01, "cost_total_usd": 0.0}) is True
    assert re_mod.budget_check({"cap_usd": 0.01, "cost_total_usd": 0.01}) is True  # 恰好等于不触发
    assert re_mod.budget_check({"cap_usd": 0.01, "cost_total_usd": 0.02}) is False


# ---------------------------------------------------------------------------
# spec 场景：cap=0.01 且首格 cost_usd=0.02 → 后续格 skipped 且报告含 budget_capped
# ---------------------------------------------------------------------------

class _FakeProc:
    """最小 Popen 形态（_wait_logged 只消费 wait/returncode/_log_fh）。"""

    def __init__(self, rc: int = 0):
        self.returncode = rc
        self._log_fh = None

    def wait(self, timeout=None):
        return self.returncode


def _fake_l2_tool_run(log_path: Path, runs_root: Path, card: str, arm: str,
                      cost_usd, verdict: str = "pass") -> None:
    """模拟 l2_card_exec 一次真实收口：日志尾行 JSON 摘要 + 运行记录落 runs 根。"""
    rec = {"run_id": f"l2b_{card}_{arm}_fake", "arm": arm, "spec": card,
           "verdict": verdict, "rounds": 1, "tokens": {"in": 1000, "out": 100},
           "cost_usd": cost_usd, "wallclock": 1.0, "recorded_at": "2026-12-31T00:00:00Z"}
    rec_path = runs_root / f"{card}.{arm}.fake.json"
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    rec_path.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("工具输出……\n" + json.dumps({"run_record": str(rec_path),
                                                    "verdict": verdict, "card": card,
                                                    "arm": arm}, ensure_ascii=False) + "\n",
                        encoding="utf-8")


def _patch_l2_tool(re_mod, monkeypatch, runs_root: Path, cost_usd, verdict="pass"):
    """monkeypatch _run_logged/_wait_logged：l2_card_exec 子进程替换为 mock 收口。"""
    def fake_run_logged(cmd, log_path, timeout_s=None):
        card = cmd[cmd.index("--card") + 1]
        arm = cmd[cmd.index("--arm") + 1]
        _fake_l2_tool_run(Path(log_path), runs_root, card, arm, cost_usd, verdict)
        return _FakeProc(0)

    def fake_wait(proc, log_path, timeout_s=None):
        return proc.returncode, False

    monkeypatch.setattr(re_mod, "_run_logged", fake_run_logged)
    monkeypatch.setattr(re_mod, "_wait_logged", fake_wait)


def test_budget_capped_skips_later_cells_and_flags_state(run_eval_mod, monkeypatch, iso_dir):
    """spec 超限停止场景（mock 记录）：L2 首格 cost 0.02 超 cap=0.01 →
    后续格 skipped、L3 整层 skipped、eval_run_state.json 含 budget_capped: true。"""
    re_mod = run_eval_mod
    runs_root = iso_dir / "runs"
    reports_root = iso_dir / "reports"
    layers = [
        {"id": "l2", "tool": "l2_card_exec", "cards": ["card_a", "card_b"],
         "arms": ["bare_agent"], "timeout": 600},
        {"id": "l3", "tool": "run_fault_batch", "cells": ["fixture-alpha"],
         "faults": ["tool.rate_limit"], "timeout": 60},
    ]
    cfg = _base_config(layers)
    cfg["budget"] = {"cap_usd": 0.01}
    cfg_path = _write_config(iso_dir / "cap.yaml", cfg)

    _patch_l2_tool(re_mod, monkeypatch, runs_root, cost_usd=0.02)

    # L3 分派面替换为哨兵：预算超限时应整层跳过、绝不触达
    l3_called = []
    def fake_l3(layer, ctx):
        l3_called.append(layer["id"])
        return {"layer": layer["id"], "tool": layer["tool"], "status": "ok",
                "record_paths": [], "detail": {}}
    monkeypatch.setitem(re_mod._DISPATCHERS, "run_fault_batch", fake_l3)

    rc = re_mod.main(["--config", cfg_path, "--reports-root", str(reports_root),
                      "--runs-root", str(runs_root)])
    assert rc == 0, "预算跳格属数据标注，非基架失败"
    assert l3_called == [], "超限后 L3 层不得被分派"

    state = json.loads((reports_root / "cfg_test" / "eval_run_state.json").read_text(encoding="utf-8"))
    assert state["budget_capped"] is True, "报告须含 budget_capped: true"
    assert state["budget"]["cost_total_usd"] == pytest.approx(0.02)
    l2 = next(r for r in state["layers"] if r["layer"] == "l2")
    assert l2["detail"]["budget_capped"] is True
    statuses = {c["cell"]: c["status"] for c in l2["cells"]}
    assert statuses["l2b.card_a.bare_agent"] == "ok"
    assert statuses["l2b.card_b.bare_agent"] == "skipped"
    assert l2["cells"][1]["reason"] == "budget_capped"
    l3r = next(r for r in state["layers"] if r["layer"] == "l3")
    assert l3r["status"] == "skipped" and l3r["reason"] == "budget_capped"
    assert {c["status"] for c in l3r["cells"]} == {"skipped"}


def test_layer_error_does_not_block_others(run_eval_mod, monkeypatch, iso_dir):
    """D2：一层分派异常标 layer_error，其余层照常收口，退出码 2 显式提示。"""
    re_mod = run_eval_mod
    runs_root = iso_dir / "runs"
    reports_root = iso_dir / "reports"
    layers = [
        {"id": "l2", "tool": "l2_card_exec", "cards": ["card_a"],
         "arms": ["bare_agent"], "timeout": 600},
        {"id": "l3", "tool": "run_fault_batch", "cells": ["fixture-alpha"],
         "faults": ["tool.rate_limit"], "timeout": 60},
    ]
    cfg = _base_config(layers)
    cfg["environment"] = {"fenixd_root": "/root/fenixd-eval-pinned", "parallel": 1}
    cfg_path = _write_config(iso_dir / "err.yaml", cfg)

    def boom(layer, ctx):
        raise RuntimeError("mock 层分派异常")

    monkeypatch.setitem(re_mod._DISPATCHERS, "l2_card_exec", boom)

    def fake_l3(layer, ctx):
        return {"layer": layer["id"], "tool": layer["tool"], "status": "ok",
                "record_paths": [], "detail": {}}

    monkeypatch.setitem(re_mod._DISPATCHERS, "run_fault_batch", fake_l3)

    rc = re_mod.main(["--config", cfg_path, "--reports-root", str(reports_root),
                      "--runs-root", str(runs_root)])
    assert rc == 2, "存在 layer_error 层 → 退出码 2"
    state = json.loads((reports_root / "cfg_test" / "eval_run_state.json").read_text(encoding="utf-8"))
    statuses = {r["layer"]: r["status"] for r in state["layers"]}
    assert statuses["l2"] == "layer_error"
    assert statuses["l3"] == "ok", "D2：层失败不阻断其他层"
    assert state["layers"][0]["detail"]["error"].startswith("RuntimeError")


# ---------------------------------------------------------------------------
# 报告区块 + L3 隔离（mock 记录 → 真跑报告链）
# ---------------------------------------------------------------------------

def test_report_chain_sections_and_l3_isolation(run_eval_mod, monkeypatch, iso_dir):
    """mock 两臂记录 → aggregate/report_html/report_index 真跑：
    metrics.json 含 v3 四段，report.html 含自主卡，index.html 含该批；
    L3 fault 记录不进归档 runs、不进 tracking（ADR-006）。"""
    re_mod = run_eval_mod
    runs_root = iso_dir / "runs"
    reports_root = iso_dir / "reports"
    fault_root = iso_dir / "faults_runs"
    layers = [
        {"id": "l1", "tool": "run_batch", "timeout": 600,
         "cells": [{"spec": "spec_demo", "arm": "baseline", "repeats": 1}]},
        {"id": "l3", "tool": "run_fault_batch", "cells": ["fixture-alpha"],
         "faults": ["tool.rate_limit"], "timeout": 60},
    ]
    cfg = _base_config(layers)
    cfg["environment"] = {"fenixd_root": "/root/fenixd-eval-pinned", "parallel": 1}
    cfg_path = _write_config(iso_dir / "rep.yaml", cfg)

    def fake_l1(layer, ctx):
        rec = {"run_id": "spec_demo.baseline.fake", "arm": "baseline", "spec": "spec_demo",
               "verdict": "pass", "rounds": 2, "tokens": {"in": 5000, "out": 500},
               "cost_usd": 0.05, "wallclock": 30.0, "recorded_at": "2026-12-31T00:00:00Z"}
        p = runs_root / "spec_demo.baseline.fake.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        return {"layer": "l1", "tool": "run_batch", "status": "ok",
                "record_paths": [str(p)], "detail": {}}

    def fake_l3(layer, ctx):
        rec = {"run_id": "fixture-alpha.tool_rate_limit.fake", "spec": "fixture-alpha",
               "fault": "tool.rate_limit", "judgment": {"denominator_eligible": True}}
        p = fault_root / "fixture-alpha.tool_rate_limit.fake.json"
        fault_root.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        return {"layer": "l3", "tool": "run_fault_batch", "status": "ok",
                "record_paths": [str(p)], "detail": {}}

    monkeypatch.setitem(re_mod._DISPATCHERS, "run_batch", fake_l1)
    monkeypatch.setitem(re_mod._DISPATCHERS, "run_fault_batch", fake_l3)

    tracking_uri = f"sqlite:///{iso_dir / 'tracking.db'}"
    rc = re_mod.main(["--config", cfg_path, "--reports-root", str(reports_root),
                      "--runs-root", str(runs_root), "--tracking-uri", tracking_uri])
    assert rc == 0
    eval_dir = reports_root / "cfg_test"
    # v3 四段区块（D3/spec 场景）
    metrics = json.loads((eval_dir / "metrics.json").read_text(encoding="utf-8"))
    for section in ("outcome_layer", "product_layer", "guardrails", "diagnostics"):
        assert section in metrics, f"metrics.json 缺 {section} 段"
    assert metrics.get("schema_version") == "3.0"
    # 报告与索引
    html = (eval_dir / "report.html").read_text(encoding="utf-8")
    assert "自主" in html, "report.html 应含 Core 4 + 自主五卡区块"
    index = (reports_root / "index.html").read_text(encoding="utf-8")
    assert "cfg_test" in index, "index.html 应含本批"
    # 运行记录归档：L1 记录入库，L3 fault 记录被隔离（ADR-006）
    archived = {p.name for p in (eval_dir / "runs").glob("*.json")}
    assert "spec_demo.baseline.fake.json" in archived
    assert not any("fixture-alpha" in n for n in archived)
    # tracking 只写 L1/L2 运行记录，fault 记录不进运行库
    state = json.loads((eval_dir / "eval_run_state.json").read_text(encoding="utf-8"))
    assert state["tracking"]["attempted"] == 1
    assert state["tracking"]["written"] == 1
    # fault 记录仍计入预算口径（cost_unknown 标注，按 0 计入）
    assert state["budget"]["cost_unknown"] == 1
