"""reference_spec_compare.py 黑盒 CLI 契约用例（SPEC add-reference-spec-gold-standard 任务 1.2）。

夹具纪律（同 test_l2b_validate 先例）：迷你卡在 tmp_path 内编程构造，六件
齐全（reference.tar 用 tarfile 现场打包），不依赖 data/l2b 实库内容；fenix
产出 SPEC 四件套与 manifest 同样在 tmp 内编程构造，全部以绝对路径注入。

runner 派发用注入的假 runner 脚本（``--runner-cmd`` 模板）：fenix 臂写出
buggy 实现 + 更多 tokens，reference 臂写出正确实现 + 更少 tokens——差值表
可断言且确定性。不派真 agent（单用例 ≤10s 量级契约）。

覆盖场景（specs/reference-spec-gold/spec.md）：
  1. 差值表——fixture 2 卡运行，每卡 pass 差与 tokens 差，CI 字段存在；
  2. null 口径——缺 reference_spec.md / 缺 fenix 产物的卡 gap:null 且 skipped:true；
  3. D3 选卡——结构缺件卡顺延补位并记录；
  4. runner 缺席降级（默认模板、run_bare.py 不在本树）与派发失败降级。
"""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_BARE_IN_TREE = (PROJECT_ROOT / "evaluation" / "run_bare.py").is_file()

CORRECT_IMPL = "def add(a, b):\n    return a + b\n"
BUGGY_IMPL = "def add(a, b):\n    return a + 1\n"

HIDDEN_SOURCE = '''"""fixture 迷你卡隐藏测试（SUMMARY 约定与真实卡一致）。"""
import sys
from mini_calc import add

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, True))
    except Exception:
        CASES.append((name, False))


def main():
    def t1():
        assert add(1, 2) == 3  # covers: REQ-1

    def t2():
        assert add(2, 3) == 5  # covers: REQ-1

    check("t1", "REQ-1", t1)
    check("t2", "REQ-1", t2)
    p = sum(1 for _, ok in CASES if ok)
    f = len(CASES) - p
    print(f"SUMMARY passed={p} failed={f}")
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
'''

NFR_SOURCE = '''"""fixture 迷你卡 NFR 测试（compare 工具不消费，仅满足六件齐全）。"""
import json, sys


def main():
    print(json.dumps({"nfr_pass": True, "reason": ""}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

CARD_YAML = (
    "id: {cid}\n"
    "family: api\n"
    "tier: low\n"
    "title: 迷你卡 {cid}\n"
    "req_ids: [REQ-1]\n"
    "nfr:\n"
    "  workload_ms_max: 100\n"
    "iso5055_baseline:\n"
    "  security: 0\n"
    "  reliability: 0\n"
)

REFERENCE_SPEC = (
    "# {cid} 参考规格（金标对照）\n\n"
    "## ADDED Requirements\n\n"
    "### Requirement: REQ-1\n"
    "add(a, b) 返回两数之和。\n\n"
    "#### Scenario: REQ-1 验收\n"
    "- **WHEN** 调用 add\n"
    "- **THEN** 返回 a+b。\n"
)

FENIX_PROPOSAL = "# 迷你卡 fenix 产出提案\n\n## Why\n\nfenix 循环产出的前置产物。\n"
FENIX_DESIGN = "## Decisions\n\n- D1 fenix 产出设计。\n"
FENIX_TASKS = "# Tasks\n\n- [ ] 1.1 迷你实现\n"
FENIX_SPEC_MD = (
    "## ADDED Requirements\n\n"
    "### Requirement: REQ-1\n"
    "add(a, b) 返回两数之和。\n\n"
    "#### Scenario: REQ-1 验收\n"
    "- **WHEN** 调用 add\n"
    "- **THEN** 返回 a+b。\n"
)

# 假 runner：fenix 臂 = buggy 实现 + 180 tokens；reference 臂 = 正确实现 + 120 tokens
FAKE_RUNNER_SOURCE = '''"""fixture 假 runner：按臂写实现并回写 usage JSON（不派真 agent）。"""
import json
import sys
from pathlib import Path


def main():
    args = sys.argv[1:]

    def val(flag):
        return args[args.index(flag) + 1] if flag in args else None

    ws = Path(val("--workspace"))
    arm = val("--arm")
    out = Path(val("--out-json"))
    if arm == "fenix":
        (ws / "mini_calc.py").write_text(BUGGY)
        tokens = {"in": 150, "out": 30}
    else:
        (ws / "mini_calc.py").write_text(CORRECT)
        tokens = {"in": 100, "out": 20}
    out.write_text(json.dumps({"agent_rc": 0, "tokens": tokens}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


# ---------------------------------------------------------------------------
# 夹具组装
# ---------------------------------------------------------------------------


def _make_card(root, cid: str, *, drop: str | None = None) -> str:
    """组装迷你卡（六件齐全）；drop 指定去掉的文件名（结构缺件用例）。"""
    d = root / "cards" / cid
    d.mkdir(parents=True)
    files = {
        "spec.md": f"# {cid} 规格\n\n实现 add。\n",
        "reference_spec.md": REFERENCE_SPEC.format(cid=cid),
        "hidden_tests.py": HIDDEN_SOURCE,
        "nfr_tests.py": NFR_SOURCE,
        "card.yaml": CARD_YAML.format(cid=cid),
    }
    for name, text in files.items():
        if name != drop:
            (d / name).write_text(text, encoding="utf-8")
    with tarfile.open(d / "reference.tar", "w") as tf:
        data = CORRECT_IMPL.encode()
        info = tarfile.TarInfo("mini_calc.py")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
    return str(d)


def _make_fenix_spec(root, cid: str) -> str:
    d = root / "fenix_specs" / cid
    (d / "specs").mkdir(parents=True)
    (d / "proposal.md").write_text(FENIX_PROPOSAL, encoding="utf-8")
    (d / "design.md").write_text(FENIX_DESIGN, encoding="utf-8")
    (d / "tasks.md").write_text(FENIX_TASKS, encoding="utf-8")
    (d / "specs" / "reference-spec-gold.md").write_text(FENIX_SPEC_MD, encoding="utf-8")
    return str(d)


def _make_manifest(root, cards: list) -> str:
    entries = [
        {
            "id": cid, "family": "api", "tier": "low",
            "title": f"迷你卡 {cid}", "req_count": 1, "hidden_test_count": 2,
            "seed": False, "dir": card_dir,
        }
        for cid, card_dir in cards
    ]
    manifest = {
        "schema": "l2b-manifest/1",
        "generated_by": "fixture",
        "card_root": "cards",
        "tier_definitions": {"low": "≤3"},
        "card_count": len(entries),
        "cards": entries,
    }
    path = root / "l2b_manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def _make_fake_runner(root) -> str:
    path = root / "fake_runner.py"
    path.write_text(
        FAKE_RUNNER_SOURCE.replace("BUGGY", repr(BUGGY_IMPL)).replace("CORRECT", repr(CORRECT_IMPL)),
        encoding="utf-8",
    )
    return str(path)


RUNNER_TEMPLATE = (
    "python3 {runner} --arm {arm} --workspace {workspace} "
    "--out-json {out_json} --card-dir {card_dir} --input-spec {arm_input}"
)


def _run_compare(run_cli, iso_dir, manifest, *, limit=10, runner=None,
                 out_name="out", extra=()):
    args = [
        "--manifest", manifest,
        "--fenix-specs-root", str(iso_dir / "fenix_specs"),
        "--work-root", str(iso_dir / "work" / out_name),
        "--out-dir", str(iso_dir / "reports" / out_name),
        "--timeout", "30",
        "--limit", str(limit),
        *extra,
    ]
    if runner is not None:
        # 模板含多个占位符（arm/workspace 等），只替换 runner 位，其余留给被测工具
        args += ["--runner-cmd", RUNNER_TEMPLATE.replace("{runner}", runner)]
    return run_cli("reference_spec_compare.py", *args)


def _load_metrics(iso_dir, out_name="out") -> dict:
    return json.loads(
        (iso_dir / "reports" / out_name / "reference_spec_gold_metrics.json")
        .read_text(encoding="utf-8")
    )


# ---------------------------------------------------------------------------
# 场景 1：差值表（fixture 2 卡 → 每卡 pass 差 / tokens 差，CI 字段存在）
# ---------------------------------------------------------------------------


def test_two_card_gap_table_and_ci(run_cli, iso_dir):
    cards = [(f"api-0{i}", _make_card(iso_dir, f"api-0{i}")) for i in (1, 2)]
    for cid, _ in cards:
        _make_fenix_spec(iso_dir, cid)
    manifest = _make_manifest(iso_dir, cards)
    runner = _make_fake_runner(iso_dir)

    proc = _run_compare(run_cli, iso_dir, manifest, runner=runner)
    assert proc.returncode == 0, proc.stderr[-500:]

    metrics = _load_metrics(iso_dir)
    assert metrics["counts"]["selected"] == 2
    assert metrics["counts"]["run"] == 2
    for r in metrics["per_card"]:
        assert r["skipped"] is False
        # fenix 臂 buggy（fail, 180 tok），reference 臂正确（pass, 120 tok）
        assert r["gap"]["pass_diff"] == 1          # reference − fenix
        assert r["gap"]["tokens_diff"] == 60       # fenix − reference
        assert r["arms"]["fenix"]["tokens_total"] == 180
        assert r["arms"]["reference"]["tokens_total"] == 120
    agg = metrics["aggregate"]
    assert agg["n_pairs_pass"] == 2
    assert agg["pass_deficit"]["status"] == "ok"
    # CI 字段存在（spec 场景：CI 字段存在）
    assert "ci95" in agg["pass_deficit"]
    assert "point_estimate" in agg["pass_deficit"]
    assert "ci95" in agg["tokens_deficit"]

    report = (iso_dir / "reports" / "out" / "reference_spec_gold_report.md").read_text(encoding="utf-8")
    assert "api-01" in report and "api-02" in report
    assert "聚合差值与 CI" in report


# ---------------------------------------------------------------------------
# 场景 2：null 口径（缺 reference_spec.md / 缺 fenix 产物 → gap:null + skipped）
# ---------------------------------------------------------------------------


def test_missing_reference_or_fenix_marks_null(run_cli, iso_dir):
    ok_dir = _make_card(iso_dir, "api-10")
    no_ref_dir = _make_card(iso_dir, "api-11", drop="reference_spec.md")
    no_fenix_dir = _make_card(iso_dir, "api-12")  # 卡六件齐全，只是无 fenix 产物
    cards = [("api-10", ok_dir), ("api-11", no_ref_dir), ("api-12", no_fenix_dir)]
    _make_fenix_spec(iso_dir, "api-10")  # 仅 api-10 有 fenix 产物
    manifest = _make_manifest(iso_dir, cards)
    runner = _make_fake_runner(iso_dir)

    proc = _run_compare(run_cli, iso_dir, manifest, runner=runner)
    assert proc.returncode == 0, proc.stderr[-500:]

    metrics = _load_metrics(iso_dir)
    by_id = {r["card"]: r for r in metrics["per_card"]}
    # 缺 reference_spec.md → 逐卡清单内 null 跳过（D2 口径，不进顺延池）
    assert by_id["api-11"]["skipped"] is True
    assert by_id["api-11"]["gap"] is None
    assert "reference_spec.md" in by_id["api-11"]["skip_reason"]
    # 缺 fenix 产物 → 同样 null 跳过
    assert by_id["api-12"]["skipped"] is True
    assert by_id["api-12"]["gap"] is None
    assert "fenix 产出 SPEC 产物" in by_id["api-12"]["skip_reason"]
    assert by_id["api-10"]["skipped"] is False
    assert by_id["api-10"]["gap"]["pass_diff"] == 1
    assert metrics["counts"]["run"] == 1
    assert metrics["counts"]["skipped"] == 2
    # n=1 < 2 → CI 如实 unavailable
    assert metrics["aggregate"]["pass_deficit"]["status"] == "unavailable"


# ---------------------------------------------------------------------------
# 场景 3：D3 选卡——结构缺件卡顺延补位
# ---------------------------------------------------------------------------


def test_d3_invalid_card_rolls_forward(run_cli, iso_dir):
    bad_dir = _make_card(iso_dir, "api-20", drop="card.yaml")
    good1 = _make_card(iso_dir, "api-21")
    good2 = _make_card(iso_dir, "api-22")
    cards = [("api-20", bad_dir), ("api-21", good1), ("api-22", good2)]
    _make_fenix_spec(iso_dir, "api-21")
    _make_fenix_spec(iso_dir, "api-22")
    manifest = _make_manifest(iso_dir, cards)
    runner = _make_fake_runner(iso_dir)

    proc = _run_compare(run_cli, iso_dir, manifest, limit=2, runner=runner)
    assert proc.returncode == 0, proc.stderr[-500:]

    metrics = _load_metrics(iso_dir)
    assert metrics["selection"]["selected_cards"] == ["api-21", "api-22"]
    assert metrics["counts"]["invalid_rolled"] == 1
    assert metrics["selection"]["invalid_skipped"][0]["card"] == "api-20"


# ---------------------------------------------------------------------------
# 场景 4：runner 缺席降级（默认模板）与派发失败降级（自定义模板）
# ---------------------------------------------------------------------------


def test_default_runner_unavailable_skips_cards(run_cli, iso_dir):
    if RUN_BARE_IN_TREE:
        pytest.skip("run_bare.py 已合入本树，runner 缺席路径不再可达")
    card_dir = _make_card(iso_dir, "api-30")
    _make_fenix_spec(iso_dir, "api-30")
    manifest = _make_manifest(iso_dir, [("api-30", card_dir)])

    proc = _run_compare(run_cli, iso_dir, manifest)  # 默认 runner 模板
    assert proc.returncode == 0, proc.stderr[-500:]

    metrics = _load_metrics(iso_dir)
    r = metrics["per_card"][0]
    assert r["skipped"] is True and r["gap"] is None
    assert "runner_unavailable" in r["skip_reason"]
    assert any("runner" in n for n in metrics["notes"])


def test_runner_dispatch_error_marks_card_skipped(run_cli, iso_dir):
    card_dir = _make_card(iso_dir, "api-31")
    _make_fenix_spec(iso_dir, "api-31")
    manifest = _make_manifest(iso_dir, [("api-31", card_dir)])

    broken = RUNNER_TEMPLATE.replace("{runner}", str(iso_dir / "__no_such_runner__.py"))
    proc = _run_compare(run_cli, iso_dir, manifest, runner=broken,
                        out_name="broken")
    assert proc.returncode == 0, proc.stderr[-500:]

    metrics = _load_metrics(iso_dir, out_name="broken")
    r = metrics["per_card"][0]
    assert r["skipped"] is True and r["gap"] is None
    assert "未成跑" in r["skip_reason"]


# ---------------------------------------------------------------------------
# 基架错误：manifest 缺失 → 退出码 1
# ---------------------------------------------------------------------------


def test_missing_manifest_is_scaffold_error(run_cli, iso_dir):
    proc = _run_compare(run_cli, iso_dir, str(iso_dir / "nope.json"),
                        out_name="scaffold")
    assert proc.returncode == 1
    assert "manifest 不存在" in proc.stderr
