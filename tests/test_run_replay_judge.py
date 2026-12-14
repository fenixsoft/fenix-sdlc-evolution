"""run_replay.judge v2.1（冻结尺名级比对）与 freeze_rulers 归一化的白盒用例。

锁定契约（协议 v2.1 §0/§4）：
- 期望 pass 集来自 rulers/<spec>/expected.json（非归档 verification-report.md）；
- 重放状态优先读沙箱引擎 report.json，缺则回退 verification-report.md 场景表，都缺 = fail（未达验证段）；
- 重放执行 ID 与冻结集零交集 → ruler-mismatch（不计算 verdict）；尺子缺失 → framework-error；
  尺子无效 → ruler-invalid；
- 期望 pass 集全部保持 pass 才 pass；部分场景回归 → fail 且 regressed_scenarios 逐条点名；
- freeze_rulers：旧 schema 条目按步骤动作推断 kind（api / cli / web），run 步骤 value→command。
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    if "eval_common" not in sys.modules:
        # run_replay 以 `from eval_common import ...` 取共享工具：预置同源模块
        common_spec = importlib.util.spec_from_file_location(
            "eval_common", PROJECT_ROOT / "evaluation" / "eval_common.py")
        sys.modules["eval_common"] = importlib.util.module_from_spec(common_spec)
        common_spec.loader.exec_module(sys.modules["eval_common"])
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def rr(tmp_path, monkeypatch):
    mod = _load("run_replay_judge_under_test", PROJECT_ROOT / "evaluation" / "run_replay.py")
    monkeypatch.setattr(mod, "RULERS_DIR", tmp_path / "rulers")
    return mod


def _ruler(tmp_path, spec, expected_pass, valid_ids=None, inferred=False, valid=True):
    d = tmp_path / "rulers" / spec
    d.mkdir(parents=True, exist_ok=True)
    (d / "expected.json").write_text(json.dumps({
        "spec": spec, "expected_pass": expected_pass, "valid_ids": valid_ids or expected_pass,
        "inferred_all_pass": inferred, "ruler_valid": valid,
    }), encoding="utf-8")


def _sandbox(tmp_path, spec, engine_report=None, md_table=None):
    sb = tmp_path / "sandboxes" / spec
    if engine_report is not None:
        vp = sb / ".fenix" / "verify-progress" / spec
        vp.mkdir(parents=True)
        (vp / "report.json").write_text(json.dumps({"scenarios": [
            {"scenario_id": k, "status": v} for k, v in engine_report.items()]}), encoding="utf-8")
    if md_table is not None:
        ch = sb / "spec" / "changes" / spec
        ch.mkdir(parents=True)
        rows = "\n".join(f"| {k} | desc | {v} | - | - |" for k, v in md_table.items())
        (ch / "verification-report.md").write_text(
            f"# 验证报告\n\n## 场景结果\n\n| 场景 | 描述 | 状态 | 失败断言 | 分类 |\n| --- | --- | --- | --- | --- |\n{rows}\n",
            encoding="utf-8")
    return sb


class TestJudgeV21:
    def test_all_expected_pass_retained_is_pass_with_extra_scenarios_tolerated(self, rr, tmp_path):
        _ruler(tmp_path, "s1", ["a", "b"], valid_ids=["a", "b", "c"])
        sb = _sandbox(tmp_path, "s1", engine_report={"a": "pass", "b": "pass", "c": "warning", "extra": "pass"})
        j = rr.judge(sb, "s1", tmp_path)
        assert j["verdict"] == "pass"
        assert j["frozen_pass_n"] == 2 and j["regressed_scenarios"] == []
        assert j["ruler"]["status_source"] == "engine_report.json"
        assert j["ruler"]["consumed_n"] == 3 and j["ruler"]["executed_n"] == 4

    def test_one_expected_scenario_regressed_is_fail(self, rr, tmp_path):
        _ruler(tmp_path, "s1", ["a", "b"], inferred=True)
        sb = _sandbox(tmp_path, "s1", engine_report={"a": "pass", "b": "failed"})
        j = rr.judge(sb, "s1", tmp_path)
        assert j["verdict"] == "fail" and j["regressed_scenarios"] == ["b"]
        assert j["ruler"]["inferred_all_pass"] is True

    def test_missing_expected_scenario_counts_as_regressed(self, rr, tmp_path):
        _ruler(tmp_path, "s1", ["a", "b"])
        sb = _sandbox(tmp_path, "s1", engine_report={"a": "pass"})  # b 未执行
        assert rr.judge(sb, "s1", tmp_path)["regressed_scenarios"] == ["b"]

    def test_zero_overlap_is_ruler_mismatch_not_fail(self, rr, tmp_path):
        _ruler(tmp_path, "s1", ["a", "b"])
        sb = _sandbox(tmp_path, "s1", engine_report={"x": "pass", "y": "fail"})
        j = rr.judge(sb, "s1", tmp_path)
        assert j["verdict"] == "ruler-mismatch" and "零交集" in j["reason"]
        assert j["executed_ids_sample"] == ["x", "y"]

    def test_no_replay_report_is_fail_not_reached_verification(self, rr, tmp_path):
        _ruler(tmp_path, "s1", ["a", "b"])
        sb = _sandbox(tmp_path, "s1")
        j = rr.judge(sb, "s1", tmp_path)
        assert j["verdict"] == "fail" and j["regressed_scenarios"] == ["a", "b"]
        assert j["ruler"]["executed_n"] == 0

    def test_fallback_to_markdown_table(self, rr, tmp_path):
        _ruler(tmp_path, "s1", ["a"])
        sb = _sandbox(tmp_path, "s1", md_table={"a": "pass"})
        j = rr.judge(sb, "s1", tmp_path)
        assert j["verdict"] == "pass" and j["ruler"]["status_source"] == "verification-report.md"

    def test_missing_ruler_is_framework_error(self, rr, tmp_path):
        sb = _sandbox(tmp_path, "s1", engine_report={"a": "pass"})
        assert rr.judge(sb, "s1", tmp_path)["verdict"] == "framework-error"

    def test_invalid_ruler_is_ruler_invalid(self, rr, tmp_path):
        _ruler(tmp_path, "s1", [], valid=False)
        assert rr.judge(_sandbox(tmp_path, "s1"), "s1", tmp_path)["verdict"] == "ruler-invalid"


class TestFreezeRulersNormalization:
    @pytest.fixture
    def fr(self):
        return _load("freeze_rulers_under_test", PROJECT_ROOT / "data" / "path2" / "freeze_rulers.py")

    KIND_ACTIONS = {"web": {"click", "navigate", "wait", "mock_api"}, "cli": {"run"}, "api": {"http_request", "sse_connect"}}

    def test_infer_kind(self, fr):
        k = self.KIND_ACTIONS
        assert fr.infer_kind({"steps": [{"action": "http_request"}]}, k) == "api"
        assert fr.infer_kind({"steps": [{"action": "run"}, {"action": "run"}]}, k) == "cli"
        assert fr.infer_kind({"steps": [{"action": "navigate"}, {"action": "mock_api"}]}, k) == "web"
        assert fr.infer_kind({"steps": []}, k) is None

    def test_normalize_legacy_item_adds_kind_and_migrates_run_value(self, fr):
        it = {"id": "x", "steps": [{"action": "run", "value": "echo hi"}], "assertions": []}
        out, notes = fr.normalize_item(it, self.KIND_ACTIONS)
        assert out["kind"] == "cli" and out["steps"][0]["command"] == "echo hi" and "value" not in out["steps"][0]
        assert it["steps"][0]["value"] == "echo hi", "归一须无副作用（原 dict 不变）"
        it2 = {"id": "y", "kind": "web", "steps": [{"action": "navigate", "value": "/"}]}
        out2, notes2 = fr.normalize_item(it2, self.KIND_ACTIONS)
        assert out2["kind"] == "web" and notes2 == []

    def test_archived_conclusion_negative_form_is_fail(self, fr, tmp_path):
        d = tmp_path / "archive" / "2026-09-09-x"
        d.mkdir(parents=True)
        (d / "verification-report.md").write_text("## 结论：❌ 未通过（Bug Found）\n", encoding="utf-8")
        assert fr.archived_conclusion(tmp_path / "archive", "2026-09-09-x") == "fail"
        (d / "verification-report.md").write_text("## 结论：✅ 全部通过\n", encoding="utf-8")
        assert fr.archived_conclusion(tmp_path / "archive", "2026-09-09-x") == "pass"
        assert fr.archived_conclusion(tmp_path / "archive", "nope") == "missing"


class TestFastTrackSource:
    def test_fast_track_impl_result_used_when_no_engine_report(self, rr, tmp_path):
        """fast-track 重放无引擎 report.json：状态取 impl-result.json 的 verification.scenarios。"""
        _ruler(tmp_path, "ft1", ["a", "b"])
        sb = tmp_path / "sandboxes" / "ft1"
        vp = sb / ".fenix" / "verify-progress" / "ft1"
        vp.mkdir(parents=True)
        (vp / "impl-result.json").write_text(json.dumps({"status": "success", "verification": {
            "scenarios": [{"scenario_id": "a", "status": "pass"}, {"scenario_id": "b", "status": "fail"}],
            "verdict": "bug-found"}}), encoding="utf-8")
        j = rr.judge(sb, "ft1", tmp_path)
        assert j["verdict"] == "fail" and j["regressed_scenarios"] == ["b"]
        assert j["ruler"]["status_source"] == "fast-track impl-result.json (self-reported)"
        assert j["ruler"]["consumed_n"] == 2
