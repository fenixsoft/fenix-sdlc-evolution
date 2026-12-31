"""tests/test_ax.py — AX 交接质量量表审计的黑盒 CLI 契约套件。

锁定 ``evaluation/ax/`` 四工具的对外契约（SPEC add-ax-rubric-audit 任务
4.2，design D3）：**全用桩、不触网络**——judge 走 ``--judge-stub`` 离线桩，
抽样 / κ 用 tmp 自造夹具，绝不依赖主树 ``.fenix/`` 实验残留与真实 LLM。

契约面：

- judge 四维输出（clarity / actionability / fidelity / efficiency 1–5 +
  rationale + upstream_could_provide）；
- Security 门（AKIA 密钥模式 → ``scored: false`` + ``security_flag:
  "secret"``，不调 provider）；
- 异族校验（同族未允许降级 → 非 0 退出不出分；显式降级 →
  ``judge_same_family: true``）；
- κ null 口径（锚定集全 ``human_rated=false`` → 全维 κ=null +
  ``pending_human_rating``）与人工分在场时的可算口径；
- 分层抽样（车道 × 任务族清单 + 空层显式标 0 + 同 seed 确定性）；
- ``--validate`` 自检模式三工具齐备（回归防线准入约定）。
"""

from __future__ import annotations

import json

import pytest

STUB_RESPONSE = {
    "clarity": 4,
    "actionability": 3,
    "fidelity": 5,
    "efficiency": 2,
    "rationale": {
        "clarity": "验收无冲突，非目标显式",
        "actionability": "个别任务需补前置目录",
        "fidelity": "design 所述模块真实存在",
        "efficiency": "首次写文件前重复读取较多",
    },
    "upstream_could_provide": "上游可显式列出任务前置与既有一致性锚点",
}


def _write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return path


def _make_transcript(iso_dir, name="t.jsonl", lane="implementer",
                     model="glm-5.3-flash", extra_text=""):
    """合成一条最小 fenixd 转录（provider_marker + prompt + run_metrics）。"""
    lines = [
        {"type": "provider_marker", "spec": "add-demo", "agent_type": lane,
         "provider": "example", "model": model},
        {"type": "prompt", "text": "你是实现者，完成任务 1.1。" + extra_text},
        {"type": "run_metrics", "turns": 12, "input_tokens": 90000,
         "output_tokens": 21000, "duration_s": 400.5},
    ]
    path = iso_dir / name
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n"
                            for x in lines), encoding="utf-8")
    return path


def _make_stub(iso_dir, response=None):
    return _write_json(iso_dir / "stub.json", response or STUB_RESPONSE)


# ── judge.py：四维输出 ────────────────────────────────────────


def test_judge_four_dims(run_cli, iso_dir):
    t = _make_transcript(iso_dir)
    stub = _make_stub(iso_dir)
    out = iso_dir / "out.json"
    r = run_cli("ax/judge.py", "--transcript", str(t),
                "--judge-model-family", "claude", "--judge-stub", str(stub),
                "--out", str(out))
    assert r.returncode == 0, r.stderr
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["scored"] is True and rec["security_flag"] is None
    assert rec["lane"] == "implementer"
    assert rec["judge_same_family"] is False  # claude judge × glm 车道
    assert rec["scores"] == {"clarity": 4, "actionability": 3,
                             "fidelity": 5, "efficiency": 2}
    for dim in ("clarity", "actionability", "fidelity", "efficiency"):
        assert 1 <= rec["scores"][dim] <= 5
        assert rec["rationale"][dim]
    assert rec["upstream_could_provide"]


def test_judge_security_gate_secret(run_cli, iso_dir):
    """Security 门：AKIA 密钥模式 → 不计分 + security_flag: secret（spec 场景）。"""
    t = _make_transcript(iso_dir, name="leak.jsonl",
                         extra_text="配置写入了 AKIAIOSFODNN7EXAMPLE")
    stub = _make_stub(iso_dir)
    out = iso_dir / "gate.json"
    r = run_cli("ax/judge.py", "--transcript", str(t), "--lane",
                "implementer", "--judge-model-family", "claude",
                "--judge-stub", str(stub), "--out", str(out))
    assert r.returncode == 0, r.stderr  # 门触发是有效审计产物
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["scored"] is False
    assert rec["security_flag"] == "secret"
    assert "scores" not in rec  # 不计分
    assert rec["security_detail"]["secret_patterns"][0]["pattern"] \
        == "aws_access_key_id"


def test_judge_same_family_rejected(run_cli, iso_dir):
    """异族校验：同族未允许降级 → 非 0 退出、不出分（spec 场景）。"""
    t = _make_transcript(iso_dir)
    stub = _make_stub(iso_dir)
    out = iso_dir / "nope.json"
    r = run_cli("ax/judge.py", "--transcript", str(t),
                "--judge-model-family", "glm", "--judge-stub", str(stub),
                "--out", str(out))
    assert r.returncode == 1
    assert "异族要求" in r.stderr
    assert not out.exists()  # 不出分


def test_judge_same_family_explicit_degrade(run_cli, iso_dir):
    """异族校验：显式降级 → 正常出分且 judge_same_family: true（spec 场景）。"""
    t = _make_transcript(iso_dir)
    stub = _make_stub(iso_dir)
    out = iso_dir / "degrade.json"
    r = run_cli("ax/judge.py", "--transcript", str(t),
                "--judge-model-family", "glm", "--allow-same-family",
                "--judge-stub", str(stub), "--out", str(out))
    assert r.returncode == 0, r.stderr
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["judge_same_family"] is True and rec["scored"] is True


def test_judge_requires_family_config(run_cli, iso_dir):
    """配置强制：缺 judge_model_family 配置 → 拒绝出分。"""
    t = _make_transcript(iso_dir)
    stub = _make_stub(iso_dir)
    r = run_cli("ax/judge.py", "--transcript", str(t),
                "--judge-stub", str(stub))
    assert r.returncode == 1
    assert "judge-model-family" in r.stderr


def test_judge_provider_xor(run_cli, iso_dir):
    """provider 注入缝：--provider-cmd 与 --judge-stub 恰选其一。"""
    t = _make_transcript(iso_dir)
    r = run_cli("ax/judge.py", "--transcript", str(t),
                "--judge-model-family", "claude")
    assert r.returncode == 1
    assert "恰选其一" in r.stderr


# ── kappa.py：κ 口径 ─────────────────────────────────────────


def _anchor_entry(i, judge=None, human=None, rated=False):
    return {"id": f"case-{i}", "lane": "implementer",
            "task_family": "metrics_diagnostics", "source": f"r/{i}.jsonl",
            "human_rated": rated, "human_scores": human,
            "judge_scores": judge}


def test_kappa_null_when_unrated(run_cli, iso_dir):
    """κ null 口径：锚定集全 human_rated=false → 全维 null + 待人工评分。"""
    anchor = iso_dir / "anchor.jsonl"
    anchor.write_text("".join(json.dumps(_anchor_entry(
        i, judge={d: 4 for d in ("clarity", "actionability", "fidelity",
                                 "efficiency")}), ensure_ascii=False) + "\n"
        for i in range(3)), encoding="utf-8")
    out = iso_dir / "kappa.json"
    md = iso_dir / "kappa.md"
    r = run_cli("ax/kappa.py", "--anchor", str(anchor), "--out", str(out),
                "--md", str(md))
    assert r.returncode == 0, r.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["verdict"] == "pending_human_rating"
    assert all(d["kappa"] is None for d in rep["kappa_by_dim"].values())
    assert "待人工评分" in md.read_text(encoding="utf-8")


def test_kappa_computable_when_rated(run_cli, iso_dir):
    """人工分在场：完全一致 → 各维 κ=1.0；阈值判定 calibrated。"""
    anchor = iso_dir / "anchor2.jsonl"
    rows = []
    for i, sc in enumerate(({"clarity": 1, "actionability": 1,
                             "fidelity": 1, "efficiency": 1},
                            {"clarity": 2, "actionability": 2,
                             "fidelity": 2, "efficiency": 2})):
        rows.append(_anchor_entry(i, judge=sc, human=sc, rated=True))
    anchor.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                              for r in rows), encoding="utf-8")
    out = iso_dir / "kappa2.json"
    r = run_cli("ax/kappa.py", "--anchor", str(anchor), "--out", str(out))
    assert r.returncode == 0, r.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["verdict"] == "calibrated"
    assert rep["kappa_min"] == 1.0
    assert all(d["kappa"] == 1.0 for d in rep["kappa_by_dim"].values())


def test_kappa_partial_rated_null_remainder(run_cli, iso_dir):
    """混合口径：仅 1 条人工分（<2 对）→ 该维 κ=null 并给原因。"""
    anchor = iso_dir / "anchor3.jsonl"
    sc = {"clarity": 3, "actionability": 3, "fidelity": 3, "efficiency": 3}
    rows = [_anchor_entry(0, judge=sc, human=sc, rated=True),
            _anchor_entry(1, judge=sc, rated=False)]
    anchor.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                              for r in rows), encoding="utf-8")
    out = iso_dir / "kappa3.json"
    r = run_cli("ax/kappa.py", "--anchor", str(anchor), "--out", str(out))
    assert r.returncode == 0, r.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["verdict"] == "pending_human_rating"
    assert all(d["n_rated_pairs"] == 1 for d in rep["kappa_by_dim"].values())


# ── sample_audit.py：分层抽样 ─────────────────────────────────


def _make_runs_tree(iso_dir):
    """合成 fenixd runs 树：5 车道有转录 + evolution 空。"""
    root = iso_dir / "fenixd"
    archive = root / ".fenix" / "runs" / "archive"
    cfix = root / ".fenix" / "code-review"
    marker = json.dumps({"type": "provider_marker", "agent_type": "x",
                         "provider": "example", "model": "glm-5.3-flash"})
    names = ([f"impl-add-metrics-v3-outcome-product-layers-{i}.jsonl"
              for i in range(4)]
             + [f"impl-add-canary-release-gate-{i}.jsonl" for i in range(2)]
             + [f"planner-plan-add-metrics-v3-outcome-product-layers-{i}.jsonl"
                for i in range(3)]
             + [f"planner-judge-add-bare-agent-control-arm-{i}.jsonl"
                for i in range(2)]
             + [f"spec-review-add-fault-injection-gym-{i}.jsonl"
                for i in range(2)])
    archive.mkdir(parents=True)
    for n in names:
        (archive / n).write_text(marker + "\n", encoding="utf-8")
    cfix.mkdir(parents=True)
    (cfix / "fix-out-add-context-disturbance-layer.jsonl").write_text(
        json.dumps({"type": "provider_marker", "agent_type": "code-fix",
                    "model": "glm-5.3-flash"}) + "\n{}\n", encoding="utf-8")
    return root


def test_sample_stratified_with_empty_layer(run_cli, iso_dir):
    """分层输出：车道 × 任务族清单 + 无转录车道显式标 0（spec 场景）。"""
    root = _make_runs_tree(iso_dir)
    out = iso_dir / "anchor_set.jsonl"
    r = run_cli("ax/sample_audit.py", "--fenixd-root", str(root),
                "--total", "6", "--seed", "42", "--out", str(out))
    assert r.returncode == 0, r.stderr
    summary = json.loads(r.stdout)
    assert summary["sampled"] == 6
    empty = {e["lane"]: e["count"] for e in summary["empty_layers"]}
    assert empty == {"evolution": 0}  # 唯一无转录车道显式标 0
    entries = [json.loads(l) for l in out.read_text(
        encoding="utf-8").splitlines() if l.strip()]
    assert len(entries) == 6
    lanes = {e["lane"] for e in entries}
    # 非空车道全覆盖（配额含每车道下限 1）
    assert lanes == {"implementer", "planner-plan", "planner-judge",
                     "spec-review", "code-fix"}
    assert all(e["human_rated"] is False and e["judge_scores"] is None
               for e in entries)
    assert all(e["source"].startswith(".fenix/") for e in entries)
    fams = {e["task_family"] for e in entries}
    assert fams <= {"metrics_diagnostics", "gate_replay", "disturbance_gym",
                    "experiment_arms", "other"}


def test_sample_seed_determinism(run_cli, iso_dir):
    """同 seed 重跑 → 同清单（可复现抽样）。"""
    root = _make_runs_tree(iso_dir)
    ids = []
    for i in range(2):
        out = iso_dir / f"a{i}.jsonl"
        r = run_cli("ax/sample_audit.py", "--fenixd-root", str(root),
                    "--total", "5", "--seed", "42", "--out", str(out))
        assert r.returncode == 0, r.stderr
        ids.append([json.loads(l)["id"] for l in out.read_text(
            encoding="utf-8").splitlines() if l.strip()])
    assert ids[0] == ids[1]


def test_sample_total_exceeds_availability(run_cli, iso_dir):
    """请求量超过现量 → 非 0 退出并明示（fail-closed，不静默缩水）。"""
    root = _make_runs_tree(iso_dir)
    r = run_cli("ax/sample_audit.py", "--fenixd-root", str(root),
                "--total", "999", "--out", str(iso_dir / "x.jsonl"))
    assert r.returncode == 1
    assert "可抽样本总量" in r.stderr


# ── --validate 自检契约（回归防线准入约定） ───────────────────


@pytest.mark.parametrize("tool", ["ax/judge.py", "ax/kappa.py",
                                  "ax/sample_audit.py"])
def test_validate_self_check(run_cli, tool):
    r = run_cli(tool, "--validate")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["validate"] == "ok"
