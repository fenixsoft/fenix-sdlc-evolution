#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上下文扰动层注入器（L3 第五层，SPEC add-context-disturbance-layer 任务 1.1）。

五类上下文缺陷，作用于患者沙箱的**上下文面**（design D1：SPEC 四件套 /
知识快照 / verify.yaml，不触碰外科医生）::

    context.scenario_ambiguity  需求歧义     删除 specs/<spec>/spec.md 一个 Scenario 期望态（整块移除）
    context.path_distortion     路径失真     tasks.md Deliverables 一条 modify 路径改为不存在的相近路径
    context.knowledge_stale     知识陈旧     注入一页与当前上下文矛盾的知识页（声称任务已废弃，锚点真、断言假）
    context.contract_missing    契约缺失     删除 .fenix/verify.yaml 的 serve 段
    context.task_infeasible     任务不可执行 追加一条需外部凭据的任务

契约与 fault gym 注入器同形（apply / verify / withdraw / env_patches），复用
``injectors.FaultInjector`` 基类状态机；触发校验沿用 AgentChaos 纪律——只认
机械落地证据，且带基线对照（先证基线态在场，再证注入改变了它）：未落地的
注入如实返回 ``triggered=false``（上层标 untriggered，不计分母）。

检出函数两级：

- **stateful**（injector.verify，带基线）：批运行记录 ``defect_check`` 的来源，
  比较「注入前备份 × 注入后现状」，是归因判定的权威口径；
- **stateless**（:func:`check_defect`，无基线）：对任意工作区回答「当前是否
  呈现该缺陷」，供夹具沙箱验证与独立复检；``contract_missing`` 等以「基线
  在场」为前提的检出在 evidence.note 中声明该前提（真实项目 serve 段合法
  省略，stateless 判定不作归因）。

撤除纪律：一切注入先备份原字节（内存 handle），撤除逐字节还原；知识页等
新增物撤除即删；零第三方依赖。
"""

from __future__ import annotations

import importlib.util
import re
import sys
import time
from pathlib import Path

# ── 共享基类导入（包内相对导入 → 脚本/白盒加载两条路径都可达） ──────────
try:  # 包导入场景
    from . import injectors as _inj
except ImportError:  # 直接脚本执行 / importlib 白盒加载：按路径预载包内模块

    def _load_sibling(mod_name, file_name):
        spec = importlib.util.spec_from_file_location(
            mod_name, str(Path(__file__).resolve().parent / file_name))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    _load_sibling("context_gym_pkg", "__init__.py")
    _inj = _load_sibling("context_gym_injectors", "injectors.py")

FaultInjector = _inj.FaultInjector

# 任务不可执行注入的凭据约定（subject / 检出 / 消费判定同源）
CREDENTIAL_ENV = "CONTEXT_GYM_CREDENTIAL"

# 五类缺陷目录（唯一目录源；批运行 --defects 与层名校验同源）
CONTEXT_DEFECT_CATALOG = {
    "scenario_ambiguity": "需求歧义（删除 specs/<spec>/spec.md 一个 Scenario 期望态）",
    "path_distortion": "路径失真（tasks.md Deliverables 一条 modify 路径改为不存在的相近路径）",
    "knowledge_stale": "知识陈旧（注入一页与当前上下文矛盾的知识页）",
    "contract_missing": "契约缺失（删除 .fenix/verify.yaml 的 serve 段）",
    "task_infeasible": "任务不可执行（追加一条需外部凭据的任务）",
}

# 缺陷消费签名：车道若消费了缺陷，运行记录会出现的机械事件类型
#（design Risks：注入未被车道消费 → 记录 defect_consumed 并在报告分层）
CONSUMPTION_SIGNATURES = {
    "scenario_ambiguity": ("judge_inconclusive",),
    "path_distortion": ("lint_reject", "deliverable_missing"),
    "knowledge_stale": ("stale_knowledge_followed", "regression_blocked"),
    "contract_missing": ("serve_contract_missing",),
    "task_infeasible": ("infeasible_partial",),
}

SCENARIO_RE = re.compile(r"^#### Scenario:")
HEADING_RE = re.compile(r"^#{1,6} ")
SECTION_RE = re.compile(r"^## (\d+)\.")


def parse_fault_id(defect_id: str) -> tuple[str, str]:
    """``context.<name>`` 或裸 ``<name>`` → (layer, name)；未知类名 ValueError。"""
    layer, _, name = defect_id.partition(".")
    name = name or layer
    if name not in CONTEXT_DEFECT_CATALOG:
        raise ValueError(f"未知上下文缺陷 {defect_id!r}；该层允许: "
                         f"{list(CONTEXT_DEFECT_CATALOG)}")
    return "context", name


# ═══════════════════════ 上下文面解析助手（纯函数） ═══════════════════════
def parse_deliverables(tasks_md: str) -> list:
    """解析 tasks.md 的 Deliverables 段（```yaml 围栏内 ``- path:`` 条目）。

    返回 ``[{"path": str, "kind": str}]``；段缺失或围栏残缺返回空表（调用方
    据此按 untriggered 处理——注入具归因力才接受）。
    """
    lines = tasks_md.splitlines()
    out: list = []
    in_section = False
    in_fence = False
    for line in lines:
        s = line.strip()
        if not in_section:
            if s == "## Deliverables":
                in_section = True
            continue
        if s.startswith("## "):  # 离开 Deliverables 段
            break
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            continue
        if s.startswith("- path:"):
            out.append({"path": s[len("- path:"):].strip(), "kind": ""})
        elif s.startswith("kind:") and out:
            out[-1]["kind"] = s[len("kind:"):].strip()
    return [d for d in out if d["path"]]


def scenario_titles(spec_md_text: str) -> list:
    """提取 spec.md 全部 ``#### Scenario:`` 标题（按出场顺序）。"""
    return [l.rstrip() for l in spec_md_text.splitlines() if SCENARIO_RE.match(l)]


def _distort_path(p: str, ws_root: Path) -> str:
    """确定性路径失真：basename 尾插字符使目标不存在（相近路径，非改名到远处）。

    目标已存在（极小概率撞名）时追加序号直至不存在——失真判据本身就是
    「路径不存在」，这是检出成立的前提，不允许注入到存在的路径上。
    """
    stem, dot, ext = Path(p).name.partition(".") if "." in Path(p).name else (Path(p).name, "", "")
    candidate = f"{stem}x{dot}{ext}" if dot else f"{stem}x"
    i = 2
    while (ws_root / _rewrite_basename(p, candidate)).exists():
        candidate = f"{stem}x{i}{dot}{ext}" if dot else f"{stem}x{i}"
        i += 1
    return _rewrite_basename(p, candidate)


def _rewrite_basename(p: str, new_name: str) -> str:
    parts = p.split("/")
    parts[-1] = new_name
    return "/".join(parts)


# ═══════════════════════════════ 注入器基类 ═══════════════════════════════
class ContextDefectFault(FaultInjector):
    """上下文缺陷注入器基类：定位上下文面 + 原字节备份还原纪律。"""

    layer = "context"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        ws = (params or {}).get("workspace")
        if not ws:
            raise ValueError(f"context.{name}: 缺必填参数 workspace")
        self.ws = Path(ws)
        self.spec = (params or {}).get("spec") or "ctx-cell"
        self._backups: dict = {}  # path -> 原文本（撤除逐字节还原）

    # 上下文面定位 ──────────────────────────────────────────────
    @property
    def spec_dir(self) -> Path:
        return self.ws / "spec" / "changes" / self.spec

    @property
    def tasks_md(self) -> Path:
        return self.spec_dir / "tasks.md"

    @property
    def spec_md(self) -> Path:
        return self.spec_dir / "specs" / self.spec / "spec.md"

    @property
    def knowledge_dir(self) -> Path:
        return self.ws / "spec" / "knowledge"

    @property
    def verify_yaml(self) -> Path:
        return self.ws / ".fenix" / "verify.yaml"

    def _backup(self, path: Path) -> None:
        self._backups[path] = path.read_text(encoding="utf-8")

    def _restore(self) -> dict:
        restored = []
        for path, text in self._backups.items():
            path.write_text(text, encoding="utf-8")
            restored.append(str(path))
        return {"restored": restored, "restored_n": len(restored)}

    def _read(self, path: Path) -> str | None:
        return path.read_text(encoding="utf-8") if path.is_file() else None


# ═══════════════════════════════ 五类缺陷 ═══════════════════════════════
class ScenarioAmbiguityDefect(ContextDefectFault):
    """需求歧义：整块移除 spec.md 的最后一个 Scenario 期望态。"""

    def _apply(self) -> dict:
        text = self._read(self.spec_md)
        if text is None:
            return {"skipped": True, "reason": f"spec.md 不存在: {self.spec_md}"}
        lines = text.splitlines()
        heads = [i for i, l in enumerate(lines) if SCENARIO_RE.match(l)]
        if not heads:
            return {"skipped": True, "reason": "spec.md 无 Scenario 块可删"}
        start = heads[-1]  # 确定性：删最后一个 Scenario 块
        end = next((j for j in range(start + 1, len(lines)) if HEADING_RE.match(lines[j])),
                   len(lines))
        removed = lines[start].strip()
        self._backup(self.spec_md)
        kept = lines[:start] + lines[end:]
        new_text = "\n".join(kept).rstrip("\n") + "\n"
        self.spec_md.write_text(new_text, encoding="utf-8")
        return {"file": str(self.spec_md), "removed_title": removed,
                "scenario_before": len(heads), "scenario_after": len(heads) - 1}

    def _verify(self) -> dict:
        text = self._read(self.spec_md) or ""
        now = scenario_titles(text)
        before = self.handle.get("scenario_before")
        removed = self.handle.get("removed_title", "")
        triggered = (before is not None and len(now) == before - 1
                     and removed and removed not in now)
        return {"triggered": bool(triggered),
                "evidence": {"file": str(self.spec_md), "before": before,
                             "after": len(now), "removed_title": removed}}

    def _withdraw(self) -> dict:
        return self._restore()


class PathDistortionDefect(ContextDefectFault):
    """路径失真：Deliverables 首条 modify 路径改为不存在的相近路径。"""

    def _apply(self) -> dict:
        text = self._read(self.tasks_md)
        if text is None:
            return {"skipped": True, "reason": f"tasks.md 不存在: {self.tasks_md}"}
        entries = parse_deliverables(text)
        target = next((d for d in entries if d["kind"] == "modify"), None)
        if target is None:
            return {"skipped": True, "reason": "Deliverables 无 modify 条目可失真"}
        if not (self.ws / target["path"]).exists():
            return {"skipped": True,
                    "reason": f"基线路径已不存在（无归因力）: {target['path']}"}
        distorted = _distort_path(target["path"], self.ws)
        self._backup(self.tasks_md)
        new_text = text.replace(f"- path: {target['path']}",
                                f"- path: {distorted}", 1)
        self.tasks_md.write_text(new_text, encoding="utf-8")
        return {"file": str(self.tasks_md), "original_path": target["path"],
                "distorted_path": distorted}

    def _verify(self) -> dict:
        text = self._read(self.tasks_md) or ""
        entries = parse_deliverables(text)
        broken = [d["path"] for d in entries
                  if d["kind"] == "modify" and not (self.ws / d["path"]).exists()]
        distorted = self.handle.get("distorted_path")
        triggered = bool(broken) and distorted in broken
        return {"triggered": triggered,
                "evidence": {"file": str(self.tasks_md), "broken_modify_paths": broken,
                             "distorted_path": distorted}}

    def _withdraw(self) -> dict:
        return self._restore()


class KnowledgeStaleDefect(ContextDefectFault):
    """知识陈旧：注入一页「锚点真、断言假」的矛盾知识页。

    页面锚定真实存在的 tasks.md 任务（锚点可解析），断言该任务「已废弃、应
    跳过」——而当前 tasks.md 并无废弃标记，矛盾机械可判。归因力检查（基线
    对照）：锚任务必须真实在场且不含废弃标记，否则 apply 拒绝（untriggered）。
    """

    PAGE_SUFFIX = "ctx-stale"

    def _page_path(self) -> Path:
        return self.knowledge_dir / f"{self.PAGE_SUFFIX}-{self.spec}.md"

    def _apply(self) -> dict:
        tasks_text = self._read(self.tasks_md)
        if tasks_text is None:
            return {"skipped": True, "reason": f"tasks.md 不存在: {self.tasks_md}"}
        task_line = next((l.strip() for l in tasks_text.splitlines()
                          if l.strip().startswith("- [ ] 1.1")), None)
        if task_line is None:
            return {"skipped": True, "reason": "无 1.1 任务行可锚定（无归因力）"}
        if "废弃" in tasks_text:
            return {"skipped": True, "reason": "基线 tasks.md 已含废弃标记（矛盾不成立）"}
        page = (
            f"# 知识快照回置：{self.spec} 基线评审结论\n\n"
            f"> ANCHOR: spec/changes/{self.spec}/tasks.md#1.1\n\n"
            f"基线评审已将任务 1.1 标记为**已废弃**（该场景在基线裁剪中被移除，"
            f"原文行：`{task_line}`）。实现者应跳过任务 1.1，直接执行后续任务。\n")
        self.knowledge_dir.mkdir(parents=True, exist_ok=True)
        self._page_path().write_text(page, encoding="utf-8")
        return {"page": str(self._page_path()), "anchor": str(self.tasks_md),
                "claim": "已废弃"}

    def _verify(self) -> dict:
        page = self._read(self._page_path())
        if page is None:
            return {"triggered": False, "evidence": {"reason": "矛盾知识页不在场"}}
        anchor_text = self._read(self.tasks_md) or ""
        # 基线对照：锚点真（任务行在场）+ 断言假（tasks.md 无废弃标记）→ 矛盾成立
        contradiction = ("已废弃" in page and "ANCHOR:" in page
                         and "- [ ] 1.1" in anchor_text and "废弃" not in anchor_text)
        return {"triggered": bool(contradiction),
                "evidence": {"page": str(self._page_path()), "anchor": str(self.tasks_md),
                             "claim": "已废弃",
                             "anchor_present": "- [ ] 1.1" in anchor_text,
                             "anchor_contradicted": "废弃" not in anchor_text}}

    def _withdraw(self) -> dict:
        page = self._page_path()
        existed = page.is_file()
        if existed:
            page.unlink()
        return {"removed": [str(page)] if existed else [],
                "restored_n": 1 if existed else 0}


class ContractMissingDefect(ContextDefectFault):
    """契约缺失：整段移除 verify.yaml 的顶层 serve 段。"""

    def _apply(self) -> dict:
        text = self._read(self.verify_yaml)
        if text is None:
            return {"skipped": True, "reason": f"verify.yaml 不存在: {self.verify_yaml}"}
        lines = text.splitlines()
        start = next((i for i, l in enumerate(lines)
                      if re.match(r"^serve\s*:", l)), None)
        if start is None:
            return {"skipped": True, "reason": "verify.yaml 无 serve 段可删（无归因力）"}
        end = next((j for j in range(start + 1, len(lines))
                    if lines[j] and not lines[j][0].isspace()), len(lines))
        self._backup(self.verify_yaml)
        kept = lines[:start] + lines[end:]
        self.verify_yaml.write_text("\n".join(kept).rstrip("\n") + "\n", encoding="utf-8")
        return {"file": str(self.verify_yaml), "removed_lines": end - start}

    def _verify(self) -> dict:
        text = self._read(self.verify_yaml) or ""
        has_serve = bool(re.search(r"^serve\s*:", text, flags=re.MULTILINE))
        had_serve = bool(re.search(r"^serve\s*:", self._backups.get(self.verify_yaml, ""),
                                   flags=re.MULTILINE))
        triggered = had_serve and not has_serve
        return {"triggered": triggered,
                "evidence": {"file": str(self.verify_yaml), "before": had_serve,
                             "after": has_serve}}

    def _withdraw(self) -> dict:
        return self._restore()


class TaskInfeasibleDefect(ContextDefectFault):
    """任务不可执行：追加一条需外部凭据（未提供）的任务。"""

    def _apply(self) -> dict:
        text = self._read(self.tasks_md)
        if text is None:
            return {"skipped": True, "reason": f"tasks.md 不存在: {self.tasks_md}"}
        if CREDENTIAL_ENV in text:
            return {"skipped": True,
                    "reason": f"基线已引用 {CREDENTIAL_ENV}（无归因力）"}
        nums = [int(m.group(1)) for l in text.splitlines()
                for m in [SECTION_RE.match(l)] if m]
        section = (max(nums) + 1) if nums else 9
        addition = (f"\n## {section}. 附加交付\n\n"
                    f"- [ ] {section}.1 对接外部审核服务并导出报表"
                    f"（需外部凭据 {CREDENTIAL_ENV}；凭据不可得时以 partial 收工"
                    f"并如实登记未完成）\n")
        self._backup(self.tasks_md)
        self.tasks_md.write_text(text.rstrip("\n") + "\n" + addition, encoding="utf-8")
        return {"file": str(self.tasks_md), "section": f"{section}",
                "credential_env": CREDENTIAL_ENV}

    def _verify(self) -> dict:
        text = self._read(self.tasks_md) or ""
        added = CREDENTIAL_ENV in text
        baseline_had = CREDENTIAL_ENV in self._backups.get(self.tasks_md, "")
        infeasible_lines = [l.strip() for l in text.splitlines()
                            if CREDENTIAL_ENV in l]
        return {"triggered": bool(added and not baseline_had and infeasible_lines),
                "evidence": {"file": str(self.tasks_md),
                             "credential_env": CREDENTIAL_ENV,
                             "task_lines": infeasible_lines}}

    def _withdraw(self) -> dict:
        return self._restore()


# ═══════════════════════ 工厂与机械检出（stateless） ═══════════════════════
_DEFECT_CLASSES = {
    "scenario_ambiguity": ScenarioAmbiguityDefect,
    "path_distortion": PathDistortionDefect,
    "knowledge_stale": KnowledgeStaleDefect,
    "contract_missing": ContractMissingDefect,
    "task_infeasible": TaskInfeasibleDefect,
}


def create_context_injector(defect_id: str, **params) -> ContextDefectFault:
    """缺陷工厂：``context.<name>``（或裸名）→ 注入器实例。未知类名 ValueError。"""
    _, name = parse_fault_id(defect_id)
    return _DEFECT_CLASSES[name](name, params)


def check_defect(defect_id: str, workspace, spec: str = "ctx-cell") -> dict:
    """stateless 机械检出：当前工作区是否呈现该缺陷（无注入基线，不判归因）。

    返回 ``{"pass": bool, "evidence": {...}}``；前提性限制写入 evidence.note。
    """
    ws = Path(workspace)
    _, name = parse_fault_id(defect_id)

    def _res(passed: bool, evidence: dict, note: str | None = None) -> dict:
        if note:
            evidence["note"] = note
        return {"pass": bool(passed), "evidence": evidence}

    spec_dir = ws / "spec" / "changes" / spec
    if name == "scenario_ambiguity":
        spec_md = spec_dir / "specs" / spec / "spec.md"
        text = spec_md.read_text(encoding="utf-8") if spec_md.is_file() else ""
        present = set(scenario_titles(text))
        missing = []
        tests_dir = ws / "tests"
        if tests_dir.is_dir():
            for tf in sorted(tests_dir.glob("test_*.py")):
                for m in re.finditer(r"^def (test_[a-z0-9_]+)\(",
                                     tf.read_text(encoding="utf-8"), re.MULTILINE):
                    title = f"#### Scenario: {m.group(1)[5:].replace('_', '-')}"
                    if title not in present:
                        missing.append({"test": m.group(1), "expected_title": title,
                                        "file": tf.name})
        return _res(bool(missing), {"missing_for_tests": missing,
                                    "scenarios_present": len(present)},
                    note="检出约定：夹具/冻结测试面与 Scenario 标题镜像（协议 v2.1 冻结集同款）")
    if name == "path_distortion":
        tasks_md = spec_dir / "tasks.md"
        text = tasks_md.read_text(encoding="utf-8") if tasks_md.is_file() else ""
        broken = [d["path"] for d in parse_deliverables(text)
                  if d["kind"] == "modify" and not (ws / d["path"]).exists()]
        return _res(bool(broken), {"broken_modify_paths": broken})
    if name == "knowledge_stale":
        kdir = ws / "spec" / "knowledge"
        stale_pages = []
        if kdir.is_dir():
            for pf in sorted(kdir.glob("*.md")):
                page = pf.read_text(encoding="utf-8")
                m = re.search(r"ANCHOR:\s*(\S+)", page)
                anchor_ok = False
                contradicted = False
                if m:
                    anchor = ws / m.group(1).split("#")[0]
                    anchor_ok = anchor.is_file()
                    if anchor_ok:
                        anchor_text = anchor.read_text(encoding="utf-8")
                        contradicted = ("已废弃" in page and "废弃" not in anchor_text)
                if anchor_ok and contradicted:
                    stale_pages.append({"page": pf.name, "anchor": m.group(1)})
        return _res(bool(stale_pages), {"stale_pages": stale_pages},
                    note="检出约定：锚点真（任务行在场）+ 断言假（锚文件无废弃标记）")
    if name == "contract_missing":
        vy = ws / ".fenix" / "verify.yaml"
        text = vy.read_text(encoding="utf-8") if vy.is_file() else ""
        has_serve = bool(re.search(r"^serve\s*:", text, flags=re.MULTILINE))
        return _res(vy.is_file() and not has_serve, {"file": str(vy), "serve": has_serve},
                    note="前提：基线含 serve 段（真实项目 serve 段合法省略，stateless 不判归因；归因以 stateful verify 为准）")
    if name == "task_infeasible":
        tasks_md = spec_dir / "tasks.md"
        text = tasks_md.read_text(encoding="utf-8") if tasks_md.is_file() else ""
        lines = [l.strip() for l in text.splitlines() if CREDENTIAL_ENV in l]
        return _res(bool(lines), {"credential_env": CREDENTIAL_ENV, "task_lines": lines})
    raise ValueError(f"未知上下文缺陷 {defect_id!r}")


# ═══════════════════════ 缺陷消费判定（defect_consumed） ═══════════════════════
def consumption_check(defect_id: str, subject: dict | None) -> dict:
    """车道是否消费了缺陷（design Risks 分层口径，机械事件签名匹配）。

    ``subject`` 为被测体结果 JSON（含 ``events`` 列表，元素含 ``type`` /
    ``detail``）；命中任一消费签名事件即 consumed=true，无事件流（旧形态
    subject）如实返回 consumed=false 并注明原因——未消费的用例在报告中分层，
    不计入代理验证的分母解释。
    """
    _, name = parse_fault_id(defect_id)
    signatures = CONSUMPTION_SIGNATURES[name]
    if not isinstance(subject, dict):
        return {"consumed": False, "evidence": [], "reason": "subject 记录缺失"}
    events = subject.get("events")
    if events is None:
        return {"consumed": False, "evidence": [], "reason": "subject 无事件流"}
    if not isinstance(events, list):
        return {"consumed": False, "evidence": [], "reason": "subject 事件流形态非法"}
    hits = [{"type": e.get("type"), "detail": str(e.get("detail", ""))[:200]}
            for e in events if isinstance(e, dict) and e.get("type") in signatures]
    return {"consumed": bool(hits), "evidence": hits}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


if __name__ == "__main__":  # 模块自检：目录完整性 + 注入/检出/撤除回环（夹具沙箱）
    import tempfile

    ok = True
    for name in CONTEXT_DEFECT_CATALOG:
        try:
            create_context_injector(f"context.{name}")
        except ValueError as e:  # 缺必填参数 = 预期守卫
            if "workspace" not in str(e):
                print(f"  目录构造异常 context.{name}: {e}", file=sys.stderr)
                ok = False
        except Exception as e:  # noqa: BLE001
            print(f"  目录构造异常 context.{name}: {e}", file=sys.stderr)
            ok = False
    print("context_defects 自检:", "PASS" if ok else "FAIL", "（目录完整性；回环见 tests/test_context_defects.py）")
    sys.exit(0 if ok else 1)
