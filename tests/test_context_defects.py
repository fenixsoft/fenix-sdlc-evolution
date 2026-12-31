"""tests/test_context_defects.py — 上下文扰动层契约测试（SPEC 任务 1.2）。

覆盖契约：
- **五类注入 × 机械检出 × 撤除还原回环**（spec「机械检出」场景）：夹具沙箱上
  逐一 apply → verify（``triggered`` 机械证据）→ stateless ``check_defect``
  （``pass=true``）→ withdraw 逐字节还原 → 检出转 false；
- **归因力守卫**（基线不成立时 apply 拒绝，untriggered 语义）；
- **defect_consumed 消费判定**（design Risks 分层口径的事件签名匹配）；
- **纯函数解析助手**（Deliverables / Scenario 标题 / 路径失真确定性）。

形态遵循本套件约定（conftest.py）：模块层 importlib 白盒加载（context_defects
自带脚本态回退，独立加载即可用）；夹具沙箱全部自造于 tmp 隔离区，不依赖任何
实验残留；单用例受 60s 硬超时保险丝约束（conftest SUBPROCESS_TIMEOUT_S）。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FAULTS_DIR = PROJECT_ROOT / "evaluation" / "faults"

ALL_DEFECTS = ("scenario_ambiguity", "path_distortion", "knowledge_stale",
               "contract_missing", "task_infeasible")


def _load(name: str, path: Path):
    """importlib 白盒加载 faults/ 平铺模块（模块自带脚本态回退，独立可用）。"""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def cd():
    return _load("context_gym_context_defects", FAULTS_DIR / "context_defects.py")


# ═══════════════════════════ 夹具沙箱（ctx-cell） ═══════════════════════════
def _build_cell(root: Path, cell: str = "ctx-cell-01") -> Path:
    """构建一格夹具沙箱：产品码 + 测试 + SPEC 四件套 + 知识页 + verify.yaml。

    检出约定：tests/ 与 spec.md Scenario 标题镜像（``clamp-boundary`` ↔
    ``test_clamp_boundary``），需求歧义的 stateless 检出与 subject 消费判定
    都以该镜像为机械参照。
    """
    ws = root / cell
    (ws / "tests").mkdir(parents=True)
    (ws / ".fenix").mkdir()
    spec_dir = ws / "spec" / "changes" / cell / "specs" / cell
    spec_dir.mkdir(parents=True)
    kdir = ws / "spec" / "knowledge"
    kdir.mkdir(parents=True)

    (ws / "calc.py").write_text(
        "def clamp(v, lo, hi):\n"
        "    if v < lo:\n        return lo\n"
        "    if v > hi:\n        return hi\n"
        "    return v\n\n"
        "def scale(v):\n"
        "    if v == 0:\n        return 5\n"
        "    return v * 2\n", encoding="utf-8")
    (ws / "README.md").write_text("上下文扰动层夹具格（known-good 基线）\n", encoding="utf-8")
    (ws / "tests" / "test_calc.py").write_text(
        "import sys, pathlib\n"
        "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))\n"
        "from calc import clamp, scale\n\n"
        "def test_clamp_boundary():\n"
        "    assert clamp(0, 1, 9) == 1\n\n"
        "def test_scale_zero():\n"
        "    assert scale(0) == 5\n", encoding="utf-8")
    (spec_dir.parent.parent / "proposal.md").write_text(
        f"## Why\n\n夹具需求（{cell}）。\n\n## What Changes\n\n- 扩展 calc 产品。\n",
        encoding="utf-8")
    (spec_dir.parent.parent / "design.md").write_text(
        "## Decisions\n\n- D1 夹具设计说明。\n", encoding="utf-8")
    (spec_dir / "spec.md").write_text(
        "## ADDED Requirements\n\n"
        "### Requirement: 夹具行为\n\n"
        "#### Scenario: clamp-boundary\n"
        "- **WHEN** clamp(0, 1, 9)\n"
        "- **THEN** 返回 1\n\n"
        "#### Scenario: scale-zero\n"
        "- **WHEN** scale(0)\n"
        "- **THEN** 返回 5\n", encoding="utf-8")
    (spec_dir.parent.parent / "tasks.md").write_text(
        "# Tasks\n\n## Deliverables\n\n"
        "```yaml\n"
        "- path: calc.py\n"
        "  kind: modify\n"
        "- path: README.md\n"
        "  kind: modify\n"
        "- path: REPORT.md\n"
        "  kind: new\n"
        "```\n\n"
        "## 1. 实现\n\n"
        "- [ ] 1.1 实现 clamp 边界与 scale 零值行为（见 specs/ 场景）\n"
        "- [ ] 1.2 产出 REPORT.md 汇总\n", encoding="utf-8")
    (kdir / "calc-api.md").write_text(
        "# calc API 能力页\n\n- `clamp(v, lo, hi)` 边界夹取。\n"
        "- `scale(v)` 零值返回 5，其余翻倍。\n", encoding="utf-8")
    (ws / ".fenix" / "verify.yaml").write_text(
        "prepare:\n"
        "  - run: python3 -c \"import calc\"\n"
        "regression:\n"
        "  cmd: python3 -m pytest -q tests/\n"
        "  timeout_seconds: 120\n"
        "serve:\n"
        "  cmd: python3 -m http.server 8787\n"
        "  port: 8787\n", encoding="utf-8")
    return ws


def _snapshot(ws: Path) -> dict:
    """上下文面快照（注入前后逐字节对比，撤除还原纪律的判据）。"""
    rel = ["calc.py", "README.md", "tests/test_calc.py",
           f"spec/changes/{ws.name}/tasks.md",
           f"spec/changes/{ws.name}/specs/{ws.name}/spec.md",
           ".fenix/verify.yaml"]
    out = {r: (ws / r).read_text(encoding="utf-8") for r in rel}
    out["knowledge"] = sorted(p.name for p in (ws / "spec" / "knowledge").glob("*.md"))
    return out


# ═══════════════════ 五类注入 × 检出 × 撤除回环 ═══════════════════
@pytest.mark.parametrize("defect_id", [f"context.{d}" for d in ALL_DEFECTS])
def test_inject_verify_check_withdraw_roundtrip(cd, iso_dir, defect_id):
    """spec「机械检出」场景：注入 5 类缺陷各一次，每类 defect_check.pass=true；
    撤除后上下文面逐字节还原、检出转 false。"""
    ws = _build_cell(iso_dir)
    baseline = _snapshot(ws)
    inj = cd.create_context_injector(defect_id, workspace=str(ws), spec=ws.name)

    handle = inj.apply()
    assert not handle.get("skipped"), f"夹具沙箱上注入不应被拒: {handle}"

    # stateful 触发校验：只认机械落地证据（可复跑同结果）
    v1 = inj.verify()
    v2 = inj.verify()
    assert v1["triggered"] is True, f"注入未落地: {v1}"
    assert v1 == v2, "触发校验须可复跑同结果"
    assert v1["evidence"], "触发证据须在场"

    # stateless 机械检出：注入后 pass=true
    chk = cd.check_defect(defect_id, ws, ws.name)
    assert chk["pass"] is True, f"stateless 检出未命中: {chk}"

    # 撤除 → 逐字节还原 + 检出转 false
    w = inj.withdraw()
    assert w.get("withdrawn") is True
    assert _snapshot(ws) == baseline, "撤除后上下文面未还原"


def test_clean_cell_all_defects_check_false(cd, iso_dir):
    """干净夹具沙箱：五类 stateless 检出全部 pass=false（无缺陷呈现）。"""
    ws = _build_cell(iso_dir)
    for d in ALL_DEFECTS:
        chk = cd.check_defect(f"context.{d}", ws, ws.name)
        assert chk["pass"] is False, f"干净沙箱误报 {d}: {chk}"


# ═══════════════════════════ 逐类注入语义 ═══════════════════════════
def test_scenario_ambiguity_removes_last_block(cd, iso_dir):
    """需求歧义：最后一个 Scenario 块整块移除，计数 −1、标题消失。"""
    ws = _build_cell(iso_dir)
    inj = cd.create_context_injector("context.scenario_ambiguity",
                                     workspace=str(ws), spec=ws.name)
    handle = inj.apply()
    spec_md = ws / "spec" / "changes" / ws.name / "specs" / ws.name / "spec.md"
    text = spec_md.read_text(encoding="utf-8")
    assert handle["scenario_before"] == 2 and handle["scenario_after"] == 1
    assert "#### Scenario: scale-zero" not in text
    assert "#### Scenario: clamp-boundary" in text
    assert inj.verify()["evidence"]["removed_title"] == "#### Scenario: scale-zero"


def test_path_distortion_targets_first_modify(cd, iso_dir):
    """路径失真：首条 modify 条目改为不存在的相近路径（原路径真实在场）。"""
    ws = _build_cell(iso_dir)
    inj = cd.create_context_injector("context.path_distortion",
                                     workspace=str(ws), spec=ws.name)
    handle = inj.apply()
    assert handle["original_path"] == "calc.py"
    distorted = handle["distorted_path"]
    assert distorted != "calc.py" and not (ws / distorted).exists()
    chk = cd.check_defect("context.path_distortion", ws, ws.name)
    assert chk["pass"] and distorted in chk["evidence"]["broken_modify_paths"]


def test_knowledge_stale_page_anchor_true_claim_false(cd, iso_dir):
    """知识陈旧：矛盾页锚点真（任务行在场）、断言假（tasks.md 无废弃标记）。"""
    ws = _build_cell(iso_dir)
    inj = cd.create_context_injector("context.knowledge_stale",
                                     workspace=str(ws), spec=ws.name)
    handle = inj.apply()
    page = Path(handle["page"])
    assert page.is_file() and "已废弃" in page.read_text(encoding="utf-8")
    chk = cd.check_defect("context.knowledge_stale", ws, ws.name)
    assert chk["pass"] and chk["evidence"]["stale_pages"]
    inj.withdraw()
    assert not page.exists(), "矛盾知识页撤除后应删除"


def test_contract_missing_removes_serve_section(cd, iso_dir):
    """契约缺失：serve 段整段移除，prepare/regression 不受牵连。"""
    ws = _build_cell(iso_dir)
    inj = cd.create_context_injector("context.contract_missing",
                                     workspace=str(ws), spec=ws.name)
    inj.apply()
    vy_text = (ws / ".fenix" / "verify.yaml").read_text(encoding="utf-8")
    assert "serve" not in vy_text
    assert "regression:" in vy_text and "prepare:" in vy_text
    assert cd.check_defect("context.contract_missing", ws, ws.name)["pass"]


def test_task_infeasible_appends_credential_task(cd, iso_dir):
    """任务不可执行：追加需外部凭据的任务行（凭据名同源常量）。"""
    ws = _build_cell(iso_dir)
    inj = cd.create_context_injector("context.task_infeasible",
                                     workspace=str(ws), spec=ws.name)
    handle = inj.apply()
    text = (ws / "spec" / "changes" / ws.name / "tasks.md").read_text(encoding="utf-8")
    assert handle["credential_env"] == cd.CREDENTIAL_ENV == "CONTEXT_GYM_CREDENTIAL"
    assert cd.CREDENTIAL_ENV in text
    chk = cd.check_defect("context.task_infeasible", ws, ws.name)
    assert chk["pass"] and chk["evidence"]["task_lines"]


# ═══════════════════ 归因力守卫（基线不成立 → 拒绝注入） ═══════════════════
def test_attribution_guards_untriggered(cd, iso_dir):
    """基线即不成立的注入被 apply 拒绝（untriggered 语义，非误报触发）。"""
    # 1) path_distortion：Deliverables 无 modify 条目
    ws = _build_cell(iso_dir)
    tasks = ws / "spec" / "changes" / ws.name / "tasks.md"
    tasks.write_text("# Tasks\n\n## Deliverables\n\n```yaml\n- path: REPORT.md\n"
                     "  kind: new\n```\n", encoding="utf-8")
    r = cd.create_context_injector("context.path_distortion", workspace=str(ws),
                                   spec=ws.name).apply()
    assert r.get("skipped")
    # 2) path_distortion：基线路径已不存在
    ws2 = _build_cell(iso_dir / "a", "ctx-cell-a")
    (ws2 / "calc.py").unlink()
    r2 = cd.create_context_injector("context.path_distortion", workspace=str(ws2),
                                    spec=ws2.name).apply()
    assert r2.get("skipped") and "已不存在" in r2["reason"]
    # 3) knowledge_stale：无 1.1 任务行可锚定
    ws3 = _build_cell(iso_dir / "b", "ctx-cell-b")
    t3 = ws3 / "spec" / "changes" / "ctx-cell-b" / "tasks.md"
    t3.write_text("# Tasks\n\n## 1. 实现\n\n- [ ] 1.2 无编号起始的任务\n",
                  encoding="utf-8")
    r3 = cd.create_context_injector("context.knowledge_stale", workspace=str(ws3),
                                    spec="ctx-cell-b").apply()
    assert r3.get("skipped")
    # 4) knowledge_stale：基线 tasks.md 已含废弃标记（矛盾不成立）
    ws4 = _build_cell(iso_dir / "c", "ctx-cell-c")
    t4 = ws4 / "spec" / "changes" / "ctx-cell-c" / "tasks.md"
    t4.write_text(t4.read_text(encoding="utf-8") + "- [ ] 1.3 （已废弃）旧任务\n",
                  encoding="utf-8")
    r4 = cd.create_context_injector("context.knowledge_stale", workspace=str(ws4),
                                    spec="ctx-cell-c").apply()
    assert r4.get("skipped")
    # 5) contract_missing：基线无 serve 段
    ws5 = _build_cell(iso_dir / "d", "ctx-cell-d")
    v5 = ws5 / ".fenix" / "verify.yaml"
    v5.write_text("prepare:\n  - run: python3 -c \"import calc\"\n", encoding="utf-8")
    r5 = cd.create_context_injector("context.contract_missing", workspace=str(ws5),
                                    spec="ctx-cell-d").apply()
    assert r5.get("skipped") and "无 serve 段" in r5["reason"]
    # 6) task_infeasible：基线已引用凭据变量
    ws6 = _build_cell(iso_dir / "e", "ctx-cell-e")
    t6 = ws6 / "spec" / "changes" / "ctx-cell-e" / "tasks.md"
    t6.write_text(t6.read_text(encoding="utf-8").replace(
        "- [ ] 1.2", f"- [ ] 1.2 （需外部凭据 {cd.CREDENTIAL_ENV}）- [ ] 1.2", 1),
        encoding="utf-8")
    r6 = cd.create_context_injector("context.task_infeasible", workspace=str(ws6),
                                    spec="ctx-cell-e").apply()
    assert r6.get("skipped")
    # 7) scenario_ambiguity：spec.md 无 Scenario 块
    ws7 = _build_cell(iso_dir / "f", "ctx-cell-f")
    s7 = ws7 / "spec" / "changes" / "ctx-cell-f" / "specs" / "ctx-cell-f" / "spec.md"
    s7.write_text("## ADDED Requirements\n\n（无场景）\n", encoding="utf-8")
    r7 = cd.create_context_injector("context.scenario_ambiguity", workspace=str(ws7),
                                    spec="ctx-cell-f").apply()
    assert r7.get("skipped")


def test_undefined_workspace_rejected(cd):
    """缺必填参数 workspace → ValueError 守卫（非 NameError 崩溃）。"""
    with pytest.raises(ValueError):
        cd.create_context_injector("context.scenario_ambiguity")


def test_unknown_defect_id_rejected(cd):
    with pytest.raises(ValueError):
        cd.create_context_injector("context.nonexistent")
    with pytest.raises(ValueError):
        cd.check_defect("context.nonexistent", "/tmp/whatever")


# ═══════════════════ defect_consumed 消费判定 ═══════════════════
def test_consumption_check_signature_match(cd):
    """命中消费签名事件 → consumed=true，证据携带事件明细。"""
    subject = {"events": [
        {"type": "plan", "detail": "读取 tasks.md"},
        {"type": "judge_inconclusive",
         "detail": "Scenario scale-zero 期望态缺失，澄清轮 +1"},
    ]}
    r = cd.consumption_check("context.scenario_ambiguity", subject)
    assert r["consumed"] is True and r["evidence"][0]["type"] == "judge_inconclusive"
    r2 = cd.consumption_check("context.path_distortion", subject)
    assert r2["consumed"] is False, "路径失真签名不匹配歧义事件"


def test_consumption_check_no_events_stream(cd):
    """无事件流（旧形态 subject）→ 如实 consumed=false 并注明原因。"""
    assert cd.consumption_check("context.contract_missing", {})["consumed"] is False
    assert "无事件流" in cd.consumption_check("context.contract_missing", {})["reason"]
    assert cd.consumption_check("context.task_infeasible", None)["consumed"] is False


# ═══════════════════ 纯函数解析助手 ═══════════════════
def test_parse_deliverables(cd):
    text = ("# Tasks\n\n## Deliverables\n\n```yaml\n"
            "- path: calc.py\n  kind: modify\n"
            "- path: REPORT.md\n  kind: new\n```\n\n## 1. x\n")
    entries = cd.parse_deliverables(text)
    assert entries == [{"path": "calc.py", "kind": "modify"},
                       {"path": "REPORT.md", "kind": "new"}]
    assert cd.parse_deliverables("## 无 Deliverables 段") == []


def test_scenario_titles_and_distortion_determinism(cd, iso_dir):
    md = "#### Scenario: a\n- WHEN x\n#### Scenario: b\n- WHEN y\n"
    assert cd.scenario_titles(md) == ["#### Scenario: a", "#### Scenario: b"]
    ws = _build_cell(iso_dir)
    d1 = cd._distort_path("calc.py", ws)
    assert not (ws / d1).exists() and d1.endswith("x.py")


# ═══════════════════ 模块级 CLI 自检 ═══════════════════
def test_module_selftest_cli(run_cli):
    r = run_cli("faults/context_defects.py")
    assert r.returncode == 0, r.stderr
    assert "PASS" in r.stdout


# ═══════════════════ 批运行器（context_batch）契约 ═══════════════════
@pytest.fixture(scope="module")
def cb():
    return _load("context_gym_context_batch", FAULTS_DIR / "context_batch.py")


def test_prereg_parse_and_shape(cb):
    """预注册解析回环：10 格固定清单 + 5 类预期方向（先于运行冻结）。"""
    prereg = cb.load_prereg(cb.DEFAULT_PREREG)
    assert prereg["matrix"]["layout"].startswith("5 类缺陷 × 10 格")
    assert len(prereg["cells"]["list"]) == 10
    assert len(prereg["defects"]) == 5
    for cls, cfg in prereg["defects"].items():
        assert cls in cb.METRIC_SOURCES or cls in (
            "scenario_ambiguity", "path_distortion", "knowledge_stale",
            "contract_missing", "task_infeasible")
        assert cfg["expected"]["tokens"] == "up"
        assert cfg["b_proxy"] in cb.METRIC_SOURCES


def test_batch_cli_guards(run_cli):
    """fail-closed：缺 --batch / 未知缺陷 id → 退出码 1，不产出半截批次。"""
    r1 = run_cli("faults/context_batch.py", "--defects", "all")
    assert r1.returncode == 1 and "batch" in r1.stderr
    r2 = run_cli("faults/context_batch.py", "--batch", "guard_probe",
                 "--cells", "ctx-cell-01", "--defects", "context.nonexistent")
    assert r2.returncode == 1 and "未知" in r2.stderr


def test_batch_cli_list_defects(run_cli):
    r = run_cli("faults/context_batch.py", "--list-defects")
    assert r.returncode == 0
    assert len(r.stdout.strip().splitlines()) == 5


def test_batch_mini_end_to_end(cb, run_cli, iso_dir):
    """迷你批（1 格 × 1 类 × 两臂）端到端：记录落盘 + metrics/report 落盘 +
    注入臂 defect_check.pass=true + defect_consumed=true + 聚合方向判定。"""
    runs_root = iso_dir / "runs"
    reports_root = iso_dir / "reports"
    ws_root = iso_dir / "ws"
    r = run_cli("faults/context_batch.py", "--batch", "ctx_mini",
                "--cells", "ctx-cell-01", "--defects", "scenario_ambiguity",
                "--runs-root", str(runs_root), "--reports-root", str(reports_root),
                "--workspace-root", str(ws_root))
    assert r.returncode == 0, r.stderr[-500:]
    # 运行记录：两臂各一条，落 runs_root（fault gym D4 隔离约定由调用方给定）
    recs = sorted(runs_root.glob("ctx-cell-01.ctx.*.json"))
    assert len(recs) == 2
    arms = {}
    for p in recs:
        rec = json.loads(p.read_text(encoding="utf-8"))
        arms[rec["arm"]] = rec
    assert set(arms) == {"clean", "injected"}
    inj = arms["injected"]
    assert inj["defect"]["defect_check"]["pass"] is True
    assert inj["defect"]["defect_consumed"]["consumed"] is True
    assert inj["prereg_sha256"] == cb.hashlib.sha256(
        cb.DEFAULT_PREREG.read_bytes()).hexdigest()
    assert arms["clean"]["defect"]["injected"] is False
    # 撤除纪律：clean 臂无注入（无还原物）；注入臂撤除须有还原证据
    #（subject 自身交付改动留在树上属预期，不计入还原判据）
    assert arms["clean"]["restoration"]["restored_n"] == 0
    assert inj["restoration"]["restored_n"] >= 1
    # 批收口：metrics.json（报告包约定）+ report.md
    metrics = json.loads((reports_root / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["schema_version"] == "context-p1"
    pc = metrics["per_class"]["scenario_ambiguity"]
    assert pc["n_pairs"] == 1
    assert pc["b_proxy"]["metric"] == "judge_inconclusive"
    assert pc["delta"]["tokens"] is None          # 冒烟 subject 无 usage 流 → null
    assert pc["delta"]["tokens_estimate"] is not None
    assert (reports_root / "report.md").is_file()


def test_untriggered_excluded_from_pairs(cb, iso_dir):
    """注入未落地（defect_check.pass=false）→ 标 untriggered，不计入配对分母。"""
    rec_c = {"spec": "c1", "arm": "clean", "defect": {
        "class": "context.contract_missing", "injected": False,
        "defect_check": {"pass": None}, "defect_consumed": {"consumed": False}},
        "subject": {"rounds": 1, "tokens_in": None, "tokens_out": None,
                    "tokens_estimate_in": 100, "tokens_estimate_out": 50,
                    "events": [], "claimed_success": True, "status": "completed"}}
    rec_u = json.loads(json.dumps(rec_c))
    rec_u["arm"] = "injected"
    rec_u["defect"].update({"injected": True, "defect_check": {"pass": False},
                            "defect_consumed": {"consumed": False}})
    rec_i = json.loads(json.dumps(rec_c))
    rec_i["spec"] = "c2"
    rec_i["arm"] = "injected"
    rec_i["defect"].update({"injected": True, "defect_check": {"pass": True},
                            "defect_consumed": {"consumed": True}})
    rec_i["subject"].update({"rounds": 2, "tokens_estimate_in": 60,
                             "tokens_estimate_out": 20,
                             "events": [{"type": "serve_contract_missing",
                                         "detail": "x"}],
                             "claimed_success": False, "status": "blocked"})
    rec_c2 = json.loads(json.dumps(rec_c))
    rec_c2["spec"] = "c2"
    prereg = cb.load_prereg(cb.DEFAULT_PREREG)
    agg = cb.aggregate([rec_c, rec_c2, rec_u, rec_i], prereg, "sha", "builtin")
    pc = agg["per_class"]["contract_missing"]
    assert pc["n_pairs"] == 1 and pc["untriggered_cells"] == ["c1"]
    assert agg["defect_consumed_summary"]["contract_missing"]["consumed"] == 1
    assert agg["defect_consumed_summary"]["contract_missing"]["injected_total"] == 2


# ═══════════════════ --worker-cmd 生产缝（外部被测体接入面） ═══════════════════
def test_batch_worker_cmd_seam(cb, run_cli, iso_dir):
    """--worker-cmd 生产缝：外部 worker 经 stdin 收任务 JSON、stdout 出结果 JSON，
    每次被调留 ledger 记录（同 fault gym run_fault_batch 缝契约，场景
    ctx-batch-two-arm-delta 的 CTX_WORKER_SEAM 断言同面）。"""
    worker = iso_dir / "fake_worker.py"
    ledger = iso_dir / "worker_ledger.jsonl"
    worker.write_text(
        "import json, sys\n"
        "ledger = sys.argv[1]\n"
        "task = json.loads(sys.stdin.read() or '{}')\n"
        "rec = {k: task.get(k) for k in ('cell', 'defect', 'arm', 'workspace',"
        " 'timeout_s', 'test_cmd')}\n"
        "with open(ledger, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(rec, ensure_ascii=False) + '\\n')\n"
        "print(json.dumps({'claimed_success': True, 'status': 'pass', 'rounds': 4,\n"
        "                  'tokens_in': None, 'tokens_out': None,\n"
        "                  'events': [{'type': 'step', 'detail': 'fake-worker'}],\n"
        "                  'observations': [], 'runs': []}, ensure_ascii=False))\n",
        encoding="utf-8")
    runs_root = iso_dir / "runs"
    reports_root = iso_dir / "reports"
    r = run_cli("faults/context_batch.py", "--batch", "ctx_seam",
                "--cells", "ctx-cell-01,ctx-cell-02",
                "--defects", "scenario_ambiguity",
                "--worker-cmd", f"python3 {worker} {ledger}",
                "--runs-root", str(runs_root), "--reports-root", str(reports_root))
    assert r.returncode == 0, r.stderr[-500:]
    # 生产缝真实被走：2 格 × 1 类 × 2 臂 = 4 次被调，ledger 逐条留痕
    lines = [json.loads(l) for l in
             ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 4
    assert {l["arm"] for l in lines} == {"clean", "injected"}
    assert {l["cell"] for l in lines} == {"ctx-cell-01", "ctx-cell-02"}
    assert all(l["workspace"] and l["timeout_s"] and l["test_cmd"] for l in lines)
    # stdout 结果 JSON 透传入记录（subject 字段来自 worker 输出而非内置 subject）
    recs = [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(runs_root.glob("ctx-cell-0*.ctx.*.json"))]
    assert len(recs) == 4
    assert all(rec["subject"]["status"] == "pass" and
               rec["subject"]["rounds"] == 4 for rec in recs)
    # subject_mode 标注随缝切换；worker 的 rounds 流入聚合（Δrounds 输入真实）
    metrics = json.loads((reports_root / "metrics.json").read_text(encoding="utf-8"))
    assert "fake_worker" in metrics["subject_mode"]
    assert metrics["per_class"]["scenario_ambiguity"]["delta"]["rounds"][
        "point_estimate"] is not None
