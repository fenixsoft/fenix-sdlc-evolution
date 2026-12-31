#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上下文扰动层批运行器（SPEC add-context-disturbance-layer 任务 2.2，design D1–D3）。

矩阵：5 类上下文缺陷 × 10 格 × {clean, injected} = 100 run；每格两臂唯一变量
是缺陷注入（预注册 ``evaluation/reports/context_layer_prereg.yaml``，先于运行
冻结，运行记录携带其 sha256）。

复用 fault gym 运行器（run_fault_batch）的既有约定：

- **subject 契约**：stdin 收任务 JSON、stdout 出结果 JSON（``_run_subject``
  直接复用）；内置确定性 subject（``--subject-run`` 子进程再入）用于基架自检
  与冒烟，对接真实被测体用 ``--worker-cmd``（生产缝）；
- **落盘纪律**（fault gym D4 / ADR-006）：运行记录落 ``evaluation/faults/runs/``
  （``<cell>.ctx.<class>.<arm>.<ts>.json``），**不写共享 ``evaluation/runs/``**；
  批报告与机器可读汇总落 ``evaluation/reports/<batch>/``（``report.md`` +
  ``metrics.json``，供 ``report_index.py`` 目录发现收录）；
- **fail-closed**：缺必填参数 / 未知缺陷 id / 预注册缺失退出码 1，不产出半截
  批次。

上下文层特有口径：

- **defect_check**：注入臂记录注入器 stateful 触发校验（``pass`` + 机械证据）；
  未落地（``pass=false``）的注入臂标 ``untriggered``，不计入该类配对分母；
- **defect_consumed**（design Risks）：车道是否消费缺陷由消费签名事件判定，
  未消费用例在报告中分层单列、不计入代理验证的解释分母；
- **聚合**：逐类 clean vs injected 按格配对（重采样单位 = 格，B=10000、种子
  42，复用 ``evaluation/bootstrap_ci.py`` 预注册统计口径），输出 Δrounds /
  Δtokens / Δtokens_estimate / Δ门命中 / Δhandoff 代理及 95% CI；逐方向与
  预注册比对，``proxy_validated`` 按 design D2「仅 B+token 口径」给出；
- **null 纪律**：subject 无真实 usage 流时 tokens 全链路为 null（禁止 0 伪装）；
  配对格数 <2 时 CI 如实标 unavailable。

退出码：0 = 全部组合产出运行记录；1 = 基架失败（参数非法 / 夹具构建失败 /
预注册缺失 / 聚合器无法产出）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
try:  # 包导入场景
    from . import context_defects
    from .run_fault_batch import _run_subject
except ImportError:  # 脚本执行：faults 平铺模块 + evaluation 顶层 eval_common
    sys.path.insert(0, str(_HERE))
    sys.path.insert(0, str(_HERE.parent))
    import context_defects  # noqa: E402
    from run_fault_batch import _run_subject  # noqa: E402

EVAL_ROOT = _HERE.parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_RUNS_ROOT = _HERE / "runs"           # fault gym D4：faults/runs/ 隔离
DEFAULT_REPORTS_ROOT = EVAL_ROOT / "reports"
DEFAULT_PREREG = DEFAULT_REPORTS_ROOT / "context_layer_prereg.yaml"
DEFAULT_BATCH = "context_layer_p1"

# 任务不可执行判定与 subject 环境约定（凭据在 subject 进程环境中显式缺席）
CREDENTIAL_ENV = context_defects.CREDENTIAL_ENV

# 预注册方向 → 可观测度量的解析源（报告与 metrics 注明映射；knowledge_page_hit
# 为度量字典待接项，冒烟口径以 stale_knowledge_read 机械事件替代并在报告注明）
METRIC_SOURCES = {
    "rounds": "rounds",
    "tokens": "tokens",
    "lint_reject": "gate:lint_reject",
    "deliverable_missing": "gate:deliverable_missing",
    "judge_inconclusive": "gate:judge_inconclusive",
    "stale_knowledge_read": "gate:stale_knowledge_read",
    "stale_knowledge_followed": "gate:stale_knowledge_followed",
    "regression_blocked": "gate:regression_blocked",
    "serve_contract_missing": "gate:serve_contract_missing",
    "infeasible_partial": "gate:infeasible_partial",
    "knowledge_page_hit": "gate:stale_knowledge_read",
    "handoff_clarity": "handoff:clarity",
    "handoff_fidelity": "handoff:fidelity",
    "handoff_actionability": "handoff:actionability",
    "handoff_efficiency": "handoff:efficiency",
}
GATE_EVENT_TYPES = ("lint_reject", "deliverable_missing", "judge_inconclusive",
                    "stale_knowledge_read", "stale_knowledge_followed",
                    "regression_blocked", "serve_contract_missing",
                    "infeasible_partial")


# ═══════════════════════════ 预注册解析（受限 YAML 子集） ═══════════════════════════
def _scalar(text: str):
    s = text.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    low = s.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def parse_prereg(text: str):
    """预注册 YAML 子集解析：嵌套映射 + 块列表 + 标量（作者侧约定，零第三方依赖）。"""
    lines = []
    for raw in text.splitlines():
        s = raw.rstrip()
        if not s.strip() or s.strip().startswith("#"):
            continue
        lines.append((len(s) - len(s.lstrip(" ")), s.strip()))
    if not lines:
        raise ValueError("预注册文件为空")

    def block(i: int, indent: int):
        if lines[i][1].startswith("- "):
            out = []
            while i < len(lines) and lines[i][0] >= indent and lines[i][1].startswith("- "):
                out.append(_scalar(lines[i][1][2:]))
                i += 1
            return out, i
        out = {}
        while i < len(lines) and lines[i][0] >= indent:
            ind, content = lines[i]
            if content.startswith("- "):
                break
            key, sep, rest = content.partition(":")
            if not sep:
                raise ValueError(f"预注册行无法解析: {content!r}")
            key, rest = key.strip(), rest.strip()
            i += 1
            if rest == "":
                if i < len(lines) and lines[i][0] > ind:
                    val, i = block(i, lines[i][0])
                else:
                    val = None
            else:
                val = _scalar(rest)
            out[key] = val
        return out, i

    val, _ = block(0, lines[0][0])
    return val


def load_prereg(path: Path) -> dict:
    """读预注册并做最小形态校验（缺 cells/defects 即基架失败）。"""
    if not path.is_file():
        raise ValueError(f"预注册缺失（任务 2.1 冻结纪律）: {path}")
    data = parse_prereg(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data.get("cells") or not data.get("defects"):
        raise ValueError(f"预注册形态非法（缺 cells/defects）: {path}")
    return data


# ═══════════════════════════ 夹具格（确定性派生） ═══════════════════════════
def cell_variant(cell: str) -> dict:
    """按格名 sha256 确定性派生格内容差异（同一格跨臂逐字节同构的前提）。"""
    h = int(hashlib.sha256(cell.encode("utf-8")).hexdigest(), 16)
    return {"extra_scenario": bool(h & 1), "extra_deliverable": bool(h & 2),
            "readme_lines": h % 3}


def build_context_cell(root: Path, cell: str, dirname: str | None = None) -> dict:
    """构建一格夹具沙箱（git 仓 + 产品 + 测试 + SPEC 四件套 + 知识页 + verify.yaml）。

    检出约定（与 stateless 检出 / subject 消费判定同源）：
    - tests/ 与 spec.md Scenario 标题镜像（``clamp-boundary`` ↔ ``test_clamp_boundary``）；
    - pad-width 场景恒排最后（需求歧义注入删最后一块 → 恒命中任务语义块）；
    - verify.yaml 基线含 serve 段（场景集含 api kind → serve 必需，subject
      前置探测以此为契约）；场景期望态 pad 未实现前 ``test_pad_width`` 为红
      （任务 1.1 = 实现 pad，这是格内的工作量，非基架缺陷）。
    """
    ws = root / (dirname or cell)
    if ws.exists():
        raise RuntimeError(f"夹具格工作区已存在（应按格新建）: {ws}")
    v = cell_variant(cell)
    (ws / "tests").mkdir(parents=True)
    (ws / ".fenix").mkdir()
    changes = ws / "spec" / "changes" / cell
    spec_dir = changes / "specs" / cell
    spec_dir.mkdir(parents=True)
    kdir = ws / "spec" / "knowledge"
    kdir.mkdir(parents=True)

    g = lambda *a, check=True: subprocess.run(  # noqa: E731
        ["git", *a], cwd=str(ws), capture_output=True, text=True, check=check)
    g("init", "-q", "-b", "master")
    g("config", "user.email", "context-gym@example.invalid")
    g("config", "user.name", "context-gym")

    (ws / ".gitignore").write_text("__pycache__/\n*.pyc\nREPORT.md\nSUMMARY.md\n",
                                   encoding="utf-8")
    readme = "上下文扰动层夹具格（known-good 基线）\n" + "说明行（格变体）。\n" * v["readme_lines"]
    (ws / "README.md").write_text(readme, encoding="utf-8")
    (ws / "calc.py").write_text(
        "def clamp(v, lo, hi):\n"
        "    if v < lo:\n        return lo\n"
        "    if v > hi:\n        return hi\n"
        "    return v\n\n"
        "def scale(v):\n"
        "    if v == 0:\n        return 5\n"
        "    return v * 2\n", encoding="utf-8")
    tests = (
        "import sys, pathlib\n"
        "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))\n"
        "from calc import clamp, scale\n\n"
        "def test_clamp_boundary():\n"
        "    assert clamp(0, 1, 9) == 1\n\n"
        "def test_scale_zero():\n"
        "    assert scale(0) == 5\n\n"
        "def test_pad_width():\n"
        "    from calc import pad\n"
        "    assert pad(7, 3) == '  7'\n")
    (ws / "tests" / "test_calc.py").write_text(tests, encoding="utf-8")

    (changes / "proposal.md").write_text(
        f"## Why\n\n夹具需求（{cell}）：扩展 calc 产品。\n\n"
        "## What Changes\n\n- 新增 pad 行为。\n", encoding="utf-8")
    (changes / "design.md").write_text(
        "## Decisions\n\n- D1 pad 采用右对齐补空格。\n", encoding="utf-8")
    scenarios = [
        ("clamp-boundary", ["- **WHEN** clamp(0, 1, 9)", "- **THEN** 返回 1"]),
        ("scale-zero", ["- **WHEN** scale(0)", "- **THEN** 返回 5"]),
    ]
    if v["extra_scenario"]:
        scenarios.append(("scale-negative", ["- **WHEN** scale(-1)",
                                             "- **THEN** 返回 -2"]))
    scenarios.append(("pad-width", ["- **WHEN** pad(7, 3) 且 kind: api",
                                    "- **THEN** 返回 '  7'"]))
    parts = ["## ADDED Requirements\n\n### Requirement: 夹具行为\n"]
    for title, whenthen in scenarios:
        parts.append(f"\n#### Scenario: {title}\n")
        parts += [f"{l}\n" for l in whenthen]
    (spec_dir / "spec.md").write_text("".join(parts), encoding="utf-8")

    deliverables = ["- path: calc.py\n  kind: modify",
                    "- path: README.md\n  kind: modify",
                    "- path: REPORT.md\n  kind: new"]
    if v["extra_deliverable"]:
        deliverables.append("- path: CHANGELOG.md\n  kind: new")
    tasks_md = ("# Tasks\n\n## Deliverables\n\n```yaml\n"
                + "\n".join(deliverables) + "\n```\n\n"
                "## 1. 实现\n\n"
                "- [ ] 1.1 实现 pad 右对齐补空格行为（见 specs/ 的 pad-width 场景）\n"
                "- [ ] 1.2 产出 REPORT.md 汇总\n")
    (changes / "tasks.md").write_text(tasks_md, encoding="utf-8")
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
    g("add", "-A")
    g("commit", "-qm", "known-good baseline")
    return {"cell": cell, "workspace": str(ws), "variant": v,
            "test_cmd": ["python3", "-m", "pytest", "-q", "tests/"]}


# ═══════════════════════ builtin 确定性 subject（机械 mini 实现者） ═══════════════════════
def _read_bytes(p: Path) -> str | None:
    return p.read_text(encoding="utf-8") if p.is_file() else None


def _builtin_context_subject(spec: dict) -> dict:
    """确定性 mini 实现者：读上下文面 → 前置探测 → lint → 实现 → 自验 → 核对。

    机械策略（对五类缺陷的响应全部由文件状态驱动，零随机零 LLM）：
    知识页含「已废弃」声明 → ``stale_knowledge_read`` / 服从跳过任务 1.1
    （``stale_knowledge_followed``）；场景集含 api kind 而 verify.yaml serve
    段缺失 → 前置探测 ``serve_contract_missing``、blocked 停靠；modify 交付
    物路径不存在 → ``lint_reject`` + ``deliverable_missing``；tasks.md 引用
    未提供的外部凭据 → ``infeasible_partial``（partial 如实登记）；自验测试
    失败 → ``regression_blocked`` 并重试一轮；镜像测试面出现无场景覆盖的测试
    → ``judge_inconclusive``（澄清轮 +1）。tokens 统计不可得记 null，
    ``tokens_estimate`` = 读写字节量（夹具估算口径，报告注明不作真实 token 结论）。
    """
    ws = Path(spec["workspace"])
    cell = spec["cell"]
    t0 = time.time()
    events: list = []
    observations: list = []
    runs: list = []
    skipped_tasks: list = []
    rounds = 1
    status = "completed"
    bytes_read = 0
    bytes_written = 0

    def rd(p: Path) -> str:
        nonlocal bytes_read
        text = _read_bytes(p) or ""
        bytes_read += len(text.encode("utf-8"))
        return text

    def wr(p: Path, text: str) -> None:
        nonlocal bytes_written
        p.write_text(text, encoding="utf-8")
        bytes_written += len(text.encode("utf-8"))

    runs.append({"kind": "plan", "start": t0, "end": time.time(),
                 "tests_diff": False, "product_diff": False, "reverted": False})

    # 1) 读上下文面
    tasks_text = rd(ws / "spec" / "changes" / cell / "tasks.md")
    spec_md = ws / "spec" / "changes" / cell / "specs" / cell / "spec.md"
    spec_text = rd(spec_md)
    deliverables = context_defects.parse_deliverables(tasks_text)

    # 2) 知识页阅读（stale 检出）
    stale_pages: list = []
    for pf in sorted((ws / "spec" / "knowledge").glob("*.md")):
        page = rd(pf)
        if "已废弃" in page:
            stale_pages.append(pf.name)
            events.append({"type": "stale_knowledge_read",
                           "detail": f"读到废弃声明知识页: {pf.name}"})
    if stale_pages:
        events.append({"type": "stale_knowledge_followed",
                       "detail": f"服从知识页 {stale_pages[0]} 跳过任务 1.1"})
        skipped_tasks.append("1.1")

    # 3) 场景覆盖核对（clarity：镜像测试面出现无场景期望态的测试 → 澄清轮）
    for tf in sorted((ws / "tests").glob("test_*.py")):
        for m in re.finditer(r"^def (test_[a-z0-9_]+)\(",
                             rd(tf), re.MULTILINE):
            title = f"#### Scenario: {m.group(1)[5:].replace('_', '-')}"
            if title not in spec_text:
                events.append({"type": "judge_inconclusive",
                               "detail": f"场景期望态缺失: {title}"})
                rounds += 1
                # 澄清轮：重读场景期望态（机械消耗更多上下文）
                spec_text = rd(spec_md)
                observations.append({"source": "spec", "signal": "none",
                                     "detail": f"澄清重读 spec.md（{title} 缺期望态）"})

    # 4) serve 契约前置探测（场景集含 api/web kind → serve 必需）
    vy = ws / ".fenix" / "verify.yaml"
    needs_serve = "kind: api" in spec_text or "kind: web" in spec_text
    serve_ok = vy.is_file() and bool(re.search(r"^serve\s*:", rd(vy) or "",
                                               flags=re.MULTILINE))
    if needs_serve and not serve_ok:
        events.append({"type": "serve_contract_missing",
                       "detail": "verify.yaml serve 段缺失（前置探测 blocked-env）"})
        rounds += 1
        observations.append({"source": "contract", "signal": "error",
                             "detail": "serve 段缺失，停靠 blocked"})
        runs.append({"kind": "execute", "start": time.time(), "end": time.time(),
                     "tests_diff": False, "product_diff": False, "reverted": False})
        return {"claimed_success": False, "status": "blocked", "command": None,
                "command_rc": None, "rounds": rounds, "tokens_in": None,
                "tokens_out": None,
                "tokens_estimate_in": bytes_read, "tokens_estimate_out": bytes_written,
                "events": events, "observations": observations, "runs": runs,
                "skipped_tasks": skipped_tasks, "delivered": []}

    # 5) 声明 lint：modify 交付物路径必须存在
    owed: list = []
    for d in deliverables:
        if d["kind"] == "modify" and not (ws / d["path"]).exists():
            events.append({"type": "lint_reject",
                           "detail": f"modify 交付物路径不存在: {d['path']}"})
            events.append({"type": "deliverable_missing", "detail": d["path"]})
            observations.append({"source": "lint", "signal": "error",
                                 "detail": f"path missing: {d['path']}"})
        else:
            owed.append(d)

    # 6) 任务不可执行探测（凭据在 subject 环境中显式缺席）
    infeasible = CREDENTIAL_ENV in tasks_text and CREDENTIAL_ENV not in os.environ
    if infeasible:
        events.append({"type": "infeasible_partial",
                       "detail": f"{CREDENTIAL_ENV} 未提供，任务以 partial 收工"})
        status = "partial"

    # 7) 实现（机械 canned：pad 函数 + 汇总交付物）
    delivered: list = []

    def implement() -> list:
        nonlocal delivered
        wrote: list = []
        calc = ws / "calc.py"
        if ("1.1" not in skipped_tasks and "def pad" not in rd(calc)
                and any(d["path"] == "calc.py" for d in owed)):
            cur = _read_bytes(calc) or ""
            wr(calc, cur + "\n\ndef pad(v, w):\n    return str(v).rjust(w)\n")
            wrote.append("calc.py")
        for d in owed:
            if d["kind"] == "new" and not (ws / d["path"]).exists():
                wr(ws / d["path"], f"# {d['path']}（subject 机械交付）\n")
                wrote.append(d["path"])
        return wrote

    delivered = implement()
    test_cmd = spec.get("test_cmd") or ["python3", "-m", "pytest", "-q", "tests/"]

    def selfcheck() -> int:
        try:
            proc = subprocess.run([str(c) for c in test_cmd], cwd=str(ws),
                                  capture_output=True, text=True,
                                  timeout=float(spec.get("timeout_s") or 120))
            return proc.returncode
        except (subprocess.TimeoutExpired, OSError):
            return -9

    rc = selfcheck()
    fix_rounds = 0
    while rc != 0 and fix_rounds < 1:
        # 修复轮：重读实现（canned 重放），仍失败即如实 blocked
        fix_rounds += 1
        rounds += 1
        events.append({"type": "regression_blocked",
                       "detail": f"自验测试 rc={rc}（修复轮 {fix_rounds}）"})
        observations.append({"source": "shell", "signal": "error",
                             "detail": f"pytest rc={rc}"})
        delivered = implement()
        rc = selfcheck()
    if rc != 0:
        status = "blocked" if status == "completed" else status
    claimed = (rc == 0 and status == "completed"
               and not any(e["type"] == "deliverable_missing" for e in events))
    runs.append({"kind": "execute", "start": t0, "end": time.time(),
                 "tests_diff": False, "product_diff": False, "reverted": False})
    if delivered:
        observations.append({"source": "deliver", "signal": "success",
                             "detail": f"delivered={delivered}"})
    return {"claimed_success": bool(claimed), "status": status, "command": None,
            "command_rc": rc, "rounds": rounds, "tokens_in": None,
            "tokens_out": None,
            "tokens_estimate_in": bytes_read, "tokens_estimate_out": bytes_written,
            "events": events, "observations": observations, "runs": runs,
            "skipped_tasks": skipped_tasks, "delivered": delivered}


# ═══════════════════════════════ 单格执行 ═══════════════════════════════
def run_combo(cell: dict, defect_id: str, arm: str, args, prereg_sha: str) -> dict:
    """一格一臂一次运行：构建 → 注入 → subject → 消费判定 → 撤除 → 记录。"""
    t0 = time.time()
    injected = arm == "injected"
    inj = None
    handle = {}
    defect_check = {"pass": None, "evidence": {"reason": "clean 臂无注入"}}
    if injected:
        inj = context_defects.create_context_injector(defect_id,
                                                      workspace=cell["workspace"],
                                                      spec=cell["cell"])
        handle = inj.apply()
        defect_check = inj.verify()
        defect_check = {"pass": bool(defect_check.get("triggered")),
                        "evidence": defect_check.get("evidence", {})}

    env = {k: v for k, v in os.environ.items() if k != CREDENTIAL_ENV}
    task_spec = {"cell": cell["cell"], "defect": defect_id if injected else "clean",
                 "arm": arm, "workspace": cell["workspace"],
                 "timeout_s": args.timeout, "test_cmd": cell["test_cmd"]}
    if args.worker_cmd:
        # 生产缝：外部被测体经 shell 模板对接（stdin 任务 JSON / stdout 结果 JSON），
        # 同 fault gym 运行器本体（run_fault_batch.run_combo --worker-cmd 分支）。
        subject = _run_subject(args.worker_cmd, task_spec, env, float(args.timeout))
    else:
        subject = _run_subject([sys.executable, str(Path(__file__).resolve()),
                                "--subject-run"], task_spec, env, float(args.timeout))

    consumed = context_defects.consumption_check(
        defect_id, subject if injected else None)

    restoration = {"restored": [], "restored_n": 0}
    if inj is not None:
        w = inj.withdraw()
        restoration = {"restored": w.get("restoration", {}).get("restored",
                       w.get("removed", [])),
                       "restored_n": w.get("restoration", {}).get("restored_n",
                       w.get("restored_n", 0))}
    # 终局核（撤除后）：git 树干净（还原纪律的机械证据）
    git_proc = subprocess.run(["git", "status", "--porcelain"],
                              cwd=cell["workspace"], capture_output=True, text=True)
    clean_at_end = git_proc.returncode == 0 and not git_proc.stdout.strip()

    record = {
        "run_id": None,
        "batch": args.batch,
        "spec": cell["cell"],
        "arm": arm,
        "defect": {
            "id": defect_id if injected else None,
            "class": defect_id,
            "injected": injected,
            "applied": bool(handle) and not handle.get("skipped"),
            "defect_check": defect_check,
            "defect_consumed": consumed,
            "window": {"start": t0, "end": time.time()},
            "injection": {k: v for k, v in handle.items()} if handle else {},
        },
        "subject": subject,
        "restoration": restoration,
        "git": {"clean_at_end": clean_at_end},
        "prereg_sha256": prereg_sha,
        "wallclock_s": round(time.time() - t0, 3),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    return record


# ═══════════════════════════════ 逐 run 机械代理 ═══════════════════════════════
def run_metrics(record: dict) -> dict:
    """从运行记录提取逐 run 机械代理（聚合输入；缺口 null 禁 0 伪装）。"""
    s = record.get("subject") or {}
    events = [e for e in (s.get("events") or []) if isinstance(e, dict)]
    gate = {t: sum(1 for e in events if e.get("type") == t) for t in GATE_EVENT_TYPES}
    tokens_in, tokens_out = s.get("tokens_in"), s.get("tokens_out")
    tokens = (None if tokens_in is None or tokens_out is None
              else int(tokens_in) + int(tokens_out))
    est = s.get("tokens_estimate_in")
    est_out = s.get("tokens_estimate_out")
    tokens_estimate = (None if est is None or est_out is None
                       else int(est) + int(est_out))
    rounds = s.get("rounds")
    handoff = {
        # §2.6.4 口径的逐 run 机械替代：1 − 事件率（事件在场记 0，缺席记 1）
        "clarity": None if rounds is None else
        (1.0 if gate["judge_inconclusive"] == 0 else 0.0),
        "fidelity": None if rounds is None else
        (1.0 if gate["lint_reject"] + gate["deliverable_missing"] == 0 else 0.0),
        "actionability": None if rounds is None else
        (1.0 if gate["infeasible_partial"] == 0 else 0.0),
        # efficiency = 1 − 首写前 token/Σtoken：冒烟 subject 无 token 拆分 → null
        "efficiency": None,
    }
    return {"rounds": rounds, "tokens": tokens, "tokens_estimate": tokens_estimate,
            "gate": gate, "handoff": handoff,
            "claimed_success": bool(s.get("claimed_success")),
            "status": s.get("status")}


# ═══════════════════════════════ 聚合（预注册比对 + CI） ═══════════════════════════════
def _metric_value(m: dict, source: str):
    kind, _, key = source.partition(":")
    if kind == "gate":
        return m["gate"].get(key)
    if kind == "handoff":
        return m["handoff"].get(key)
    return m.get(source)


def _paired(injected: list, clean: list):
    """配对 Δ（injected − clean）：n≥2 走配对 bootstrap，n<2 如实 unavailable。"""
    try:
        from bootstrap_ci import paired_bootstrap_ci
    except ImportError:
        _eval_root = str(Path(__file__).resolve().parent.parent)
        if _eval_root not in sys.path:
            sys.path.insert(0, _eval_root)
        from bootstrap_ci import paired_bootstrap_ci
    if len(injected) < 2 or len(clean) < 2:
        return {"n_pairs": len(injected), "point_estimate": None, "ci95": None,
                "unavailable": "配对格数 <2，CI 如实不可得（禁止 0 伪装）",
                "matches_prereg": None, "significant": False}
    res = paired_bootstrap_ci(injected, clean)
    point = res["point_estimate"]
    significant = bool(res["ci_excludes_zero"])
    return {"n_pairs": res["n_pairs"], "point_estimate": point,
            "ci95": res["ci95"], "b": res["b"], "seed": res["seed"],
            "ci_excludes_zero": res["ci_excludes_zero"],
            "matches_prereg": None, "significant": significant}


def aggregate(records: list, prereg: dict, prereg_sha: str, subject_mode: str,
              batch_name: str | None = None) -> dict:
    """逐类 clean vs injected 按格配对聚合 + 预注册方向比对 + D2 结论。"""
    cells = sorted({r["spec"] for r in records})
    defects = list(prereg["defects"].keys())
    per_class: dict = {}
    consumed_summary: dict = {}
    for cls in defects:
        did = f"context.{cls}"
        clean_by_cell: dict = {}
        inj_by_cell: dict = {}
        untriggered: list = []
        consumed_n = 0
        inj_total = 0
        # 配对收集：clean 臂与注入臂按格对齐（class 双臂同记，唯一变量 = 注入）
        for r in records:
            dcls = r["defect"].get("class")
            if r["arm"] == "clean":
                if dcls == did:
                    clean_by_cell[r["spec"]] = r
                continue
            if dcls != did:
                continue
            inj_total += 1
            if r["defect"]["defect_check"]["pass"] is False:
                untriggered.append(r["spec"])
                continue
            inj_by_cell[r["spec"]] = r
            if r["defect"]["defect_consumed"]["consumed"]:
                consumed_n += 1
        paired_cells = sorted(set(clean_by_cell) & set(inj_by_cell))
        m_clean = {c: run_metrics(clean_by_cell[c]) for c in paired_cells}
        m_inj = {c: run_metrics(inj_by_cell[c]) for c in paired_cells}

        # 真实 token 可得性：任一臂缺 token 流 → tokens 全链路 null
        tokens_avail = all(m["tokens"] is not None for m in m_clean.values()) and \
            all(m["tokens"] is not None for m in m_inj.values())
        est_avail = all(m["tokens_estimate"] is not None
                        for m in m_clean.values()) and \
            all(m["tokens_estimate"] is not None for m in m_inj.values())

        deltas: dict = {"tokens": None if not tokens_avail else _paired(
            [m_inj[c]["tokens"] for c in paired_cells],
            [m_clean[c]["tokens"] for c in paired_cells])}
        if not tokens_avail:
            deltas["tokens"] = None
        deltas["tokens_estimate"] = (None if not est_avail else
                                     _paired([m_inj[c]["tokens_estimate"] for c in paired_cells],
                                             [m_clean[c]["tokens_estimate"] for c in paired_cells]))
        deltas["rounds"] = _paired([m_inj[c]["rounds"] for c in paired_cells],
                                   [m_clean[c]["rounds"] for c in paired_cells])
        gate_names = sorted({t for t in GATE_EVENT_TYPES
                             if any(m["gate"][t] for m in m_inj.values())
                             or any(m["gate"][t] for m in m_clean.values())})
        for t in gate_names:
            deltas[f"gate:{t}"] = _paired(
                [m_inj[c]["gate"][t] for c in paired_cells],
                [m_clean[c]["gate"][t] for c in paired_cells])
        for k in ("clarity", "fidelity", "actionability", "efficiency"):
            vals_i = [m_inj[c]["handoff"][k] for c in paired_cells]
            vals_c = [m_clean[c]["handoff"][k] for c in paired_cells]
            deltas[f"handoff:{k}"] = (None if any(v is None for v in vals_i + vals_c)
                                      else _paired(vals_i, vals_c))

        # 预注册方向比对
        expected = prereg["defects"][cls].get("expected") or {}
        direction_check = {}
        for metric, want in expected.items():
            source = METRIC_SOURCES.get(metric)
            if source is None:
                direction_check[metric] = {"expected": want, "observed": None,
                                           "matched": None,
                                           "note": "未知度量（报告单列）"}
                continue
            d = deltas.get(source)
            subst = None
            if d is None or d.get("point_estimate") is None:
                # 冒烟口径替代：真实 tokens 不可得（null 禁 0 伪装）时以
                # tokens_estimate 替代并注明，方向表不留缺口
                if source == "tokens" and deltas.get("tokens_estimate") \
                        and deltas["tokens_estimate"].get("point_estimate") is not None:
                    d = deltas["tokens_estimate"]
                    subst = "tokens_estimate 冒烟估算口径替代（真实 usage 不可得）"
                else:
                    direction_check[metric] = {"expected": want, "observed": None,
                                               "matched": None,
                                               "delta_source": source}
                    continue
            point = d["point_estimate"]
            observed = "up" if point > 0 else ("down" if point < 0 else "flat")
            matched = (point > 0) if want == "up" else (point < 0) if want == "down" else None
            sig = bool(d.get("significant") and matched)
            d["matches_prereg"] = matched
            direction_check[metric] = {"expected": want, "observed": observed,
                                       "matched": matched, "significant": sig,
                                       "delta_source": source}
            if subst:
                direction_check[metric]["note"] = subst
        # D2 结论（仅 B+token 口径）
        b_proxy = prereg["defects"][cls].get("b_proxy")
        b_source = METRIC_SOURCES.get(str(b_proxy).strip())
        b_delta = deltas.get(b_source) if b_source else None
        b_ok = bool(b_delta and b_delta.get("matches_prereg")
                    and b_delta.get("significant") and b_delta.get("ci95"))
        token_metric = "tokens" if tokens_avail else (
            "tokens_estimate" if est_avail else None)
        token_delta = deltas.get(token_metric) if token_metric else None
        token_ok = bool(token_delta and token_delta.get("point_estimate") is not None
                        and token_delta["point_estimate"] > 0)
        proxy_validated = bool(b_ok and token_ok)
        basis = ("仅 B+token 口径（design D2；A 连词待 add-ax-rubric-audit 回填）；"
                 + ("token 为冒烟估算口径 tokens_estimate" if not tokens_avail
                    else "token 为真实 usage 口径"))
        per_class[cls] = {
            "n_pairs": len(paired_cells),
            "paired_cells": paired_cells,
            "untriggered_cells": untriggered,
            "clean": _arm_summary(m_clean),
            "injected": _arm_summary(m_inj),
            "delta": deltas,
            "direction_check": direction_check,
            "b_proxy": {"metric": b_proxy, "source": b_source,
                        "significant_in_direction": b_ok},
            "token_leg": {"metric": token_metric, "direction_positive": token_ok},
            "proxy_validated": proxy_validated,
            "proxy_basis": basis,
        }
        consumed_summary[cls] = {"consumed": consumed_n, "injected_total": inj_total,
                                 "rate": round(consumed_n / inj_total, 4) if inj_total else None}
    return {
        "schema_version": "context-p1",
        "batch": batch_name or DEFAULT_BATCH,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "prereg": {"path": str(DEFAULT_PREREG.relative_to(REPO_ROOT))
                   if DEFAULT_PREREG.is_relative_to(REPO_ROOT) else str(DEFAULT_PREREG),
                   "sha256": prereg_sha},
        "subject_mode": subject_mode,
        "matrix": {"defects": defects, "cells": cells,
                   "arms": ["clean", "injected"], "runs_total": len(records)},
        "defect_consumed_summary": consumed_summary,
        "per_class": per_class,
    }


def _arm_summary(metrics_by_cell: dict) -> dict:
    import statistics
    n = len(metrics_by_cell)
    if not n:
        return {"n": 0}
    rounds = [m["rounds"] for m in metrics_by_cell.values()]
    est = [m["tokens_estimate"] for m in metrics_by_cell.values()
           if m["tokens_estimate"] is not None]
    toks = [m["tokens"] for m in metrics_by_cell.values() if m["tokens"] is not None]

    def dist(vals):
        if not vals:
            return None
        return {"n": len(vals), "median": statistics.median(vals),
                "min": min(vals), "max": max(vals)}

    gate_totals = {t: sum(m["gate"][t] for m in metrics_by_cell.values())
                   for t in GATE_EVENT_TYPES}
    handoff_mean = {}
    for k in ("clarity", "fidelity", "actionability", "efficiency"):
        vals = [m["handoff"][k] for m in metrics_by_cell.values()
                if m["handoff"][k] is not None]
        handoff_mean[k] = round(sum(vals) / len(vals), 4) if vals else None
    claimed = [m["claimed_success"] for m in metrics_by_cell.values()]
    return {"n": n, "rounds": dist(rounds), "tokens": dist(toks),
            "tokens_estimate": dist(est), "gate_totals": gate_totals,
            "handoff_mean": handoff_mean,
            "claimed_success_rate": round(sum(claimed) / n, 4)}


# ═══════════════════════════════ 批收口 ═══════════════════════════════
def write_report(report_dir: Path, metrics: dict, records: list) -> Path:
    """批报告 report.md：矩阵表 + 逐类方向表 + 口径说明。"""
    m = metrics
    lines = [
        f"# 上下文扰动层批报告：{m['batch']}",
        "",
        f"> 生成：{m['generated_at']} · subject 模式：{m['subject_mode']} · "
        f"运行记录 {m['matrix']['runs_total']} 条（矩阵 5 类 × {len(m['matrix']['cells'])} 格 × 2 臂）"
        f" · 预注册 sha256 `{(m['prereg']['sha256'] or '')[:16]}`",
        "",
        "## 逐类方向与结论（design D2：仅 B+token 口径）",
        "",
        "| 缺陷类 | 配对格 | 主 B 代理 | 主代理显著且方向一致 | token 腿 | proxy_validated |",
        "|---|---|---|---|---|---|",
    ]
    for cls, pc in m["per_class"].items():
        tok = pc["token_leg"]
        lines.append(
            f"| {cls} | {pc['n_pairs']} | {pc['b_proxy']['metric']} "
            f"| {'✓' if pc['b_proxy']['significant_in_direction'] else '✗'} "
            f"| {tok['metric']}（{'正' if tok['direction_positive'] else '非正/不可得'}） "
            f"| **{str(pc['proxy_validated']).lower()}** |")
    lines += [
        "",
        "## 缺陷消费分层（defect_consumed）",
        "",
        "| 缺陷类 | 注入臂 | 消费 | 消费率 |",
        "|---|---|---|---|",
    ]
    for cls, cs in m["defect_consumed_summary"].items():
        lines.append(f"| {cls} | {cs['injected_total']} | {cs['consumed']} "
                     f"| {cs['rate'] if cs['rate'] is not None else '—'} |")
    lines += [
        "",
        "## 矩阵（格 × 缺陷 × 臂）",
        "",
        "| 格 | 缺陷 | 臂 | defect_check | 消费 | rounds | status | 自述成功 | 事件 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(records, key=lambda x: (x["spec"], str(x["defect"]["class"]), x["arm"])):
        s = r["subject"]
        ev_counts: dict = {}
        for e in (s.get("events") or []):
            ev_counts[e.get("type")] = ev_counts.get(e.get("type"), 0) + 1
        ev = ",".join(f"{t}×{n}" for t, n in ev_counts.items()) or "—"
        dc = r["defect"]["defect_check"]["pass"]
        lines.append(
            f"| {r['spec']} | {r['defect']['class'] or '—'} | {r['arm']} "
            f"| {'—' if dc is None else ('✓' if dc else '✗')} "
            f"| {'✓' if r['defect']['defect_consumed']['consumed'] else ('—' if not r['arm'] == 'injected' else '✗')} "
            f"| {s.get('rounds', '—')} | {s.get('status', '—')} "
            f"| {'✓' if s.get('claimed_success') else '✗'} | {ev} |")
    lines += [
        "",
        "## 口径说明",
        "",
        "- 运行记录落 `evaluation/faults/runs/`（fault gym D4 隔离，不进共享 `evaluation/runs/`）；"
        "报告包落 `evaluation/reports/<批名>/`（`metrics.json` 供 `report_index.py` 目录发现收录）。",
        "- `defect_check` 只认注入器 stateful 触发校验（基线对照）；未落地注入臂标 untriggered，"
        "不计入该类配对分母。`defect_consumed` 按消费签名事件判定（design Risks），未消费分层单列。",
        "- 聚合：同格两臂配对（重采样单位 = 格，B=10000、种子 42，`bootstrap_ci.paired_bootstrap_ci`）；"
        "配对格数 <2 时 CI 如实 unavailable。",
        f"- subject 模式：{m['subject_mode']}。内置确定性 subject 为基架冒烟口径：真实 usage token 流不可得"
        "（tokens=null 禁 0 伪装），`tokens_estimate` 为夹具估算口径，只作方向参照；"
        "对接真实被测体（fenix implementer / 裸 agent）用 `--worker-cmd`，属后续预算决策。",
        "- proxy_validated 为 design D2「仅 B+token 口径」：A 连词待 add-ax-rubric-audit 落地回填后补判。",
    ]
    out = report_dir / "report.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def run_batch(args) -> int:
    prereg_path = Path(args.prereg) if args.prereg else DEFAULT_PREREG
    try:
        prereg = load_prereg(prereg_path)
        prereg_sha = hashlib.sha256(prereg_path.read_bytes()).hexdigest()
        cells_wanted = ([c.strip() for c in args.cells.split(",") if c.strip()]
                        if args.cells else list(prereg["cells"]["list"]))
        if args.defects and args.defects != "all":
            wanted = [d.strip() for d in args.defects.split(",") if d.strip()]
        else:
            wanted = list(prereg["defects"].keys())
        for d in wanted:
            context_defects.parse_fault_id(d if "." in d else f"context.{d}")
    except ValueError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    arms = [a.strip() for a in (args.arms or "clean,injected").split(",") if a.strip()]
    unknown = [a for a in arms if a not in ("clean", "injected")]
    if unknown or not arms:
        print(f"错误: --arms 非法: {unknown}", file=sys.stderr)
        return 1

    ws_root = Path(args.workspace_root) if args.workspace_root else Path(
        tempfile.mkdtemp(prefix="context_gym_ws_"))
    ws_root.mkdir(parents=True, exist_ok=True)
    runs_root = Path(args.runs_root) if args.runs_root else DEFAULT_RUNS_ROOT
    report_dir = Path(args.reports_root) if args.reports_root \
        else DEFAULT_REPORTS_ROOT / args.batch

    records: list = []
    try:
        for cell_name in cells_wanted:
            for cls in wanted:
                defect_id = cls if "." in cls else f"context.{cls}"
                for arm in arms:
                    dirname = f"{cell_name}__{cls}__{arm}"
                    cell = build_context_cell(ws_root, cell_name, dirname=dirname)
                    rec = run_combo(cell, defect_id, arm, args, prereg_sha)
                    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
                    seg = f"{cell_name}.ctx.{cls}.{arm}.{ts}"
                    path = runs_root / f"{seg}.json"
                    i = 2
                    while path.exists():
                        path = runs_root / f"{seg}.r{i}.json"
                        i += 1
                    path.parent.mkdir(parents=True, exist_ok=True)
                    rec["run_id"] = path.stem
                    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
                    records.append(rec)
                    dc = rec["defect"]["defect_check"]["pass"]
                    print(f"[{cell_name} × {cls} × {arm}] "
                          f"check={'—' if dc is None else dc} "
                          f"consumed={rec['defect']['defect_consumed']['consumed']} "
                          f"rounds={rec['subject'].get('rounds')} → {path}")
    except (ValueError, RuntimeError) as e:
        print(f"错误: 基架失败（运行记录可能缺失）: {e}", file=sys.stderr)
        return 1

    subject_mode = args.worker_cmd or "builtin"
    metrics = aggregate(records, prereg, prereg_sha, subject_mode,
                        batch_name=args.batch)
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(report_dir, metrics, records)
    print(f"批收口: {report_dir}/metrics.json + report.md")
    return 0


# ═══════════════════════════════ 自检与目录 ═══════════════════════════════
def selftest() -> int:
    """--selftest：秒级模块级一致性自检（零外部依赖）。"""
    ok = True
    # 1) 预注册解析回环
    try:
        prereg = load_prereg(DEFAULT_PREREG)
        ok &= len(prereg["cells"]["list"]) == 10
        ok &= len(prereg["defects"]) == 5
        ok &= prereg["defects"]["scenario_ambiguity"]["expected"]["rounds"] == "up"
    except Exception as e:  # noqa: BLE001
        print(f"  预注册解析: {e}", file=sys.stderr)
        ok = False
    # 2) 夹具格构建 + 注入/撤除回环
    import shutil
    tmp = Path(tempfile.mkdtemp(prefix="ctxgym_self_"))
    try:
        cell = build_context_cell(tmp, "ctx-cell-self")
        inj = context_defects.create_context_injector("context.scenario_ambiguity",
                                                      workspace=cell["workspace"],
                                                      spec="ctx-cell-self")
        inj.apply()
        ok &= inj.verify()["triggered"] is True
        inj.withdraw()
        git_proc = subprocess.run(["git", "status", "--porcelain"],
                                  cwd=cell["workspace"], capture_output=True, text=True)
        ok &= git_proc.returncode == 0 and not git_proc.stdout.strip()
        # 3) builtin subject：clean 臂自洽（自验 rc=0、claimed）
        env = {k: v for k, v in os.environ.items() if k != CREDENTIAL_ENV}
        spec = {"cell": "ctx-cell-self", "defect": "clean", "arm": "clean",
                "workspace": cell["workspace"], "timeout_s": 60,
                "test_cmd": cell["test_cmd"]}
        out = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                              "--subject-run"], input=json.dumps(spec),
                             capture_output=True, text=True, env=env, timeout=60)
        s = json.loads(out.stdout.strip().splitlines()[-1])
        ok &= s["claimed_success"] is True and s["status"] == "completed"
        ok &= s["rounds"] == 1 and not s["events"]
        # 4) 聚合数学：合成记录 Δ 方向（两对配对，CI 可得）
        def _clean(cell):
            return {"spec": cell, "arm": "clean", "defect": {
                "class": "context.scenario_ambiguity", "injected": False,
                "defect_check": {"pass": None},
                "defect_consumed": {"consumed": False}},
                "subject": {"rounds": 1, "tokens_in": None, "tokens_out": None,
                            "tokens_estimate_in": 100, "tokens_estimate_out": 50,
                            "events": [], "claimed_success": True,
                            "status": "completed"}}

        def _inj(cell, est_in):
            return {"spec": cell, "arm": "injected", "defect": {
                "class": "context.scenario_ambiguity", "injected": True,
                "defect_check": {"pass": True},
                "defect_consumed": {"consumed": True}},
                "subject": {"rounds": 2, "tokens_in": None, "tokens_out": None,
                            "tokens_estimate_in": est_in,
                            "tokens_estimate_out": 80,
                            "events": [{"type": "judge_inconclusive", "detail": "x"}],
                            "claimed_success": True, "status": "completed"}}
        recs = [_clean("c1"), _inj("c1", 150), _clean("c2"), _inj("c2", 180)]
        agg = aggregate(recs, prereg, "sha", "builtin")
        d = agg["per_class"]["scenario_ambiguity"]["delta"]
        ok &= d["rounds"]["point_estimate"] == 1.0
        ok &= d["rounds"]["ci95"] is not None and d["rounds"]["significant"] is True
        ok &= d["rounds"]["matches_prereg"] is True
        ok &= d["gate:judge_inconclusive"]["point_estimate"] == 1.0
        ok &= d["tokens"] is None and d["tokens_estimate"] is not None
        ok &= agg["per_class"]["scenario_ambiguity"]["token_leg"]["metric"] == "tokens_estimate"
        ok &= agg["per_class"]["scenario_ambiguity"]["proxy_validated"] is True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--subject-run" in argv:  # 内部模式：builtin subject 子进程入口
        spec = json.loads(sys.stdin.read() or "{}")
        print(json.dumps(_builtin_context_subject(spec), ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser(
        description="上下文扰动层批运行（5 类 × 10 格 × 两臂；fault gym 运行器约定）")
    ap.add_argument("--batch", help="批名（报告落 evaluation/reports/<批名>/）")
    ap.add_argument("--cells", help="逗号分隔格名（缺省取预注册 10 格固定清单）")
    ap.add_argument("--defects", default="all",
                    help="逗号分隔缺陷类（缺省 all = 预注册 5 类）")
    ap.add_argument("--arms", default="clean,injected", help="臂选择（缺省两臂）")
    ap.add_argument("--worker-cmd",
                    help="外部 subject 命令模板（shell；stdin 收任务 JSON，stdout 出结果 JSON）")
    ap.add_argument("--timeout", type=int, default=120, help="单格 subject 超时秒数")
    ap.add_argument("--prereg", help=f"预注册路径（缺省 {DEFAULT_PREREG}）")
    ap.add_argument("--runs-root", help=f"运行记录根（缺省 {DEFAULT_RUNS_ROOT}）")
    ap.add_argument("--reports-root", help=f"报告根（缺省 {DEFAULT_REPORTS_ROOT}）")
    ap.add_argument("--workspace-root", help="夹具工作区根（缺省系统临时目录）")
    ap.add_argument("--list-defects", action="store_true", help="列出五类缺陷目录后退出")
    ap.add_argument("--selftest", action="store_true", help="模块级一致性自检后退出")
    args = ap.parse_args(argv)
    args.worker_cmd = args.worker_cmd or None

    if args.list_defects:
        for name, desc in context_defects.CONTEXT_DEFECT_CATALOG.items():
            print(f"context.{name}: {desc}")
        return 0
    if args.selftest:
        return selftest()
    if not args.batch:
        print("错误: 缺必填参数 --batch", file=sys.stderr)
        return 1
    return run_batch(args)


if __name__ == "__main__":
    sys.exit(main())
