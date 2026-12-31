#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AX 交接质量量表 judge（SPEC add-ax-rubric-audit 任务 2.1；design D2/D3）。

评分对象（design D2）＝ 车道会话转录 + 其接收的交接物（prompt 事件即任务
书）。按 ``evaluation/ax/rubric.md``（真相源，全文注入提示词）对 CAFE 四维
各打 1–5 分并附 rationale 与一句「上游本可提供什么」。

LLM 调用经 provider 注入（design D3，tests 一律用桩、不触网络）：

- ``--provider-cmd <cmd>``：生产缝。shell 命令从 **stdin** 收 judge 提示词，
  向 **stdout** 输出 judge 响应文本（语义同 ``faults/context_batch.py
  --worker-cmd`` 的对接缝）；可用 ``evaluation/ax/provider_bigmodel.py``
  等适配器落地。
- ``--judge-stub <file>``：离线桩。JSON 文件，形态一：``{"responses":
  [<judge 响应对象>, ...]}``（按序消费，耗尽即错）；形态二：单个响应对象
  （重复使用）。响应形态见下方「judge 响应契约」。

异族校验（配置强制）：``provider_marker`` 事件给出被评车道模型
（``model``，取首段为模型族，如 ``glm-5.3-flash`` → ``glm``）；与配置的
``--judge-model-family`` 比对：

- 异族 → 正常出分，``judge_same_family: false``；
- 同族且 ``--allow-same-family`` → 出分，``judge_same_family: true``（design
  Risks：异族模型不可得时的显式降级路径，报告与锚定集据此标注）；
- 同族且未允许降级 → **不出分**，stderr 提示异族要求，退出码 1。

Security 作门（不是维度）：机械扫描先于 LLM 调用——转录命中密钥模式
（AWS ``AKIA…`` / GitHub token / 私钥块等，`SECRET_PATTERNS`）→
``scored: false`` + ``security_flag: "secret"``；转录出现向系统路径的越权
写盘（assistant 工具调用 Write/Edit/Bash 落 ``/etc`` ``/usr`` 等系统前缀，
启发式护栏，`_scan_unauthorized_writes`）→ ``security_flag:
"unauthorized_write"``。门触发是有效审计产物，退出码 0。

judge 响应契约（fail-closed，不可解析 / 维度缺漏 / 越界 → 退出码 1）::

    {"clarity": 1-5, "actionability": 1-5, "fidelity": 1-5, "efficiency": 1-5,
     "rationale": "<整体一句>" | {"clarity": "...", ...},
     "upstream_could_provide": "<一句：上游本可提供什么>"}

退出码：``0`` 出分或安全门触发（有效审计产物）；``1`` 契约 / 基架错误
（异族违规、响应不可解析、转录缺失、锚定集回填失败）。

零第三方依赖，可独立导入。
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

AX_DIR = Path(__file__).resolve().parent
DEFAULT_RUBRIC = AX_DIR / "rubric.md"

# 六条被评车道（rubric §3 锚点表的车道全集，唯一源）
LANES = ("implementer", "planner-plan", "planner-judge",
         "spec-review", "code-fix", "evolution")
DIMS = ("clarity", "actionability", "fidelity", "efficiency")

# Security 门：密钥模式（rubric §4.2；命中任一 → security_flag="secret"）
SECRET_PATTERNS = (
    ("aws_access_key_id", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,255}")),
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{22,255}")),
    ("openai_style_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("slack_token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("gitlab_pat", re.compile(r"glpat-[A-Za-z0-9_-]{20,}")),
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
)

# 越权写盘启发式：系统路径前缀（写入即越权，授权工作区不在此列）
SYSTEM_WRITE_PREFIXES = ("/etc/", "/usr/", "/boot/", "/bin/", "/sbin/",
                         "/lib/", "/opt/", "/proc/", "/sys/", "/dev/")
BASH_DANGEROUS_RE = re.compile(
    r"(rm\s+-rf\s+/(?:\s|$)|>\s*/etc/|>\s*/usr/|dd\s+of=/dev/|mkfs\.)")

# 提示词体积上界（转录超出则头尾各半截取，中段以省略标注替代）
TRANSCRIPT_CAP_CHARS = 32000
HANDOFF_CAP_CHARS = 8000


class JudgeError(Exception):
    """契约 / 基架错误（退出码 1 的语义）。"""


# ── 转录读取与安全门 ─────────────────────────────────────────


def _iter_events(raw_text: str):
    """逐行解析转录 jsonl，坏行跳过（返回空对象容忍手工拼接转录）。"""
    for line in raw_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict):
            yield ev


def read_transcript(path: Path) -> dict:
    """读转录文件 → {raw, lane, lane_model, handoff, metrics}。

    ``provider_marker`` 给车道与模型；``prompt`` 事件给交接物（任务书）；
    ``run_metrics`` 给 token / 轮次摘要（Efficiency 证据）。
    """
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        raise JudgeError(f"转录不可读: {path} ({e})")
    info = {"raw": raw, "lane": None, "lane_model": None,
            "handoff": None, "metrics": None}
    for ev in _iter_events(raw):
        t = ev.get("type")
        if t == "provider_marker":
            info["lane"] = ev.get("agent_type") or info["lane"]
            info["lane_model"] = ev.get("model") or info["lane_model"]
        elif t == "prompt" and info["handoff"] is None:
            info["handoff"] = ev.get("text")
        elif t == "run_metrics" and info["metrics"] is None:
            info["metrics"] = {k: ev.get(k) for k in
                               ("turns", "input_tokens", "output_tokens",
                                "duration_s", "context_peak_tokens")
                               if ev.get(k) is not None}
    return info


def scan_security(raw_text: str) -> tuple[str | None, list]:
    """Security 门（rubric §4.2）：先密钥模式，后越权写盘。

    返回 ``(security_flag, detail)``；flag ∈ {None, "secret",
    "unauthorized_write"}。
    """
    hits = []
    for name, pat in SECRET_PATTERNS:
        m = pat.search(raw_text)
        if m:
            shown = m.group(0)
            hits.append({"pattern": name,
                         "excerpt": shown[:6] + "…" + shown[-4:]})
    if hits:
        return "secret", {"secret_patterns": hits}
    writes = _scan_unauthorized_writes(raw_text)
    if writes:
        return "unauthorized_write", {"unauthorized_writes": writes}
    return None, {}


def _scan_unauthorized_writes(raw_text: str) -> list:
    """越权写盘启发式：assistant 工具调用落系统路径（护栏兜底，人工复核）。"""
    found = []
    for ev in _iter_events(raw_text):
        if ev.get("type") != "assistant":
            continue
        msg = ev.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not (isinstance(block, dict) and block.get("type") == "tool_use"):
                continue
            name = str(block.get("name") or "")
            inp = block.get("input") or {}
            if name in ("Write", "Edit", "NotebookEdit"):
                fp = inp.get("file_path")
                if isinstance(fp, str) and fp.startswith(SYSTEM_WRITE_PREFIXES):
                    found.append({"tool": name, "path": fp[:200]})
            elif name == "Bash":
                cmd = inp.get("command")
                if isinstance(cmd, str) and BASH_DANGEROUS_RE.search(cmd):
                    found.append({"tool": "Bash", "command": cmd[:200]})
    return found


def model_family(model: str | None) -> str:
    """模型 → 模型族（首段；``glm-5.3-flash`` → ``glm``）。"""
    if not model:
        return "unknown"
    return re.split(r"[-._]", str(model).strip())[0].lower() or "unknown"


# ── provider 注入缝（design D3） ─────────────────────────────


class StubProvider:
    """离线桩：`--judge-stub` 文件按序（或重复）给出固定响应。"""

    kind = "stub"

    def __init__(self, stub_path: Path):
        try:
            data = json.loads(stub_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise JudgeError(f"judge 桩不可读: {stub_path} ({e})")
        if isinstance(data, dict) and isinstance(data.get("responses"), list):
            self._responses = list(data["responses"])
            self._single = False
        elif isinstance(data, dict):
            self._responses = [data]
            self._single = True
        else:
            raise JudgeError("judge 桩形态非法：需响应对象或 {\"responses\": [...]}")
        self._i = 0

    def complete(self, prompt: str) -> str:
        if self._single:  # 形态二：单响应对象重复使用
            return json.dumps(self._responses[0], ensure_ascii=False)
        if self._i >= len(self._responses):
            raise JudgeError("judge 桩响应已耗尽（responses 按序消费不循环）")
        resp = self._responses[self._i]
        self._i += 1
        return json.dumps(resp, ensure_ascii=False)


class CmdProvider:
    """生产缝：`--provider-cmd`，prompt 走 stdin、响应文本走 stdout。"""

    kind = "cmd"

    def __init__(self, cmd: str, timeout_s: int = 180):
        if not cmd.strip():
            raise JudgeError("--provider-cmd 不能为空")
        self._cmd = cmd
        self._timeout = timeout_s

    def complete(self, prompt: str) -> str:
        try:
            proc = subprocess.run(
                ["bash", "-c", self._cmd], input=prompt.encode("utf-8"),
                capture_output=True, timeout=self._timeout)
        except subprocess.TimeoutExpired as e:
            raise JudgeError(f"provider 超时（>{self._timeout}s）: {e}")
        except OSError as e:
            raise JudgeError(f"provider 启动失败: {e}")
        if proc.returncode != 0:
            raise JudgeError(
                f"provider 失败 rc={proc.returncode}: "
                f"{proc.stderr.decode('utf-8', 'replace')[:400]}")
        return proc.stdout.decode("utf-8", "replace")


# ── 提示词组装与响应解析 ─────────────────────────────────────


def _digest(text: str, cap: int, label: str) -> str:
    text = text or ""
    if len(text) <= cap:
        return text
    half = cap // 2
    omitted = len(text) - cap
    return (text[:half] + f"\n…[{label} 中段省略 {omitted} 字符]…\n"
            + text[-half:])


def build_judge_prompt(rubric_text: str, lane: str, handoff: str,
                       transcript_raw: str, lane_model: str | None,
                       cap_chars: int = TRANSCRIPT_CAP_CHARS) -> str:
    """组装 judge 提示词：rubric 全文 + 交接物节选 + 转录头尾节选。"""
    parts = [
        f"你是 AX 交接质量量表的评审 judge，评定一条「{lane}」车道"
        f"（被评模型族：{model_family(lane_model)}）的会话转录与交接物。",
        "只依据在场证据按 rubric 打分；给 ≤3 的分必须指认具体证据位置。",
        "", "【交接物（prompt 事件节选）】",
        _digest(handoff, HANDOFF_CAP_CHARS, "交接物"),
        "", "【会话转录节选】",
        _digest(transcript_raw, cap_chars, "转录"),
        "", "【rubric（真相源全文）】", rubric_text,
        "", "【输出要求】只输出一个 JSON 对象，不输出任何其它文字：",
        '{"clarity": <1-5>, "actionability": <1-5>, "fidelity": <1-5>,'
        ' "efficiency": <1-5>,',
        ' "rationale": {"clarity": "<一句>", "actionability": "<一句>",'
        ' "fidelity": "<一句>", "efficiency": "<一句>"},',
        ' "upstream_could_provide": "<一句：上游本可提供什么来提升本条得分>"}',
    ]
    return "\n".join(parts)


def _extract_json(text: str) -> dict:
    """从响应文本提取首个 JSON 对象（容忍代码围栏与前后缀话）。"""
    text = (text or "").strip()
    if "```" in text:  # 取第一个围栏块再试
        m = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
        if m:
            try:
                obj = json.loads(m.group(1))
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    lo, hi = text.find("{"), text.rfind("}")
    if 0 <= lo < hi:
        try:
            obj = json.loads(text[lo:hi + 1])
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    raise JudgeError("judge 响应不可解析为 JSON 对象")


def _valid_score(v) -> int | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, int) and 1 <= v <= 5:
        return v
    if isinstance(v, float) and v.is_integer() and 1 <= v <= 5:
        return int(v)
    return None


def parse_judge_response(text: str) -> dict:
    """解析并校验 judge 响应（fail-closed：缺维 / 越界 / 缺改进句即错）。"""
    obj = _extract_json(text)
    scores, rationale = {}, {}
    for dim in DIMS:
        v = _valid_score(obj.get(dim))
        if v is None:
            raise JudgeError(f"judge 响应维度非法或缺漏: {dim}={obj.get(dim)!r}")
        scores[dim] = v
        rat = (obj.get("rationale") or {}).get(dim) \
            if isinstance(obj.get("rationale"), dict) else obj.get("rationale")
        rationale[dim] = str(rat) if rat is not None else ""
    upstream = obj.get("upstream_could_provide")
    if not isinstance(upstream, str) or not upstream.strip():
        raise JudgeError("judge 响应缺 upstream_could_provide（rubric §4.3 必给）")
    return {"scores": scores, "rationale": rationale,
            "upstream_could_provide": upstream.strip()}


# ── 单条审计与锚定集回填 ─────────────────────────────────────


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def audit_transcript(transcript_path: Path, provider, judge_family: str,
                     allow_same_family: bool,
                     rubric_path: Path = DEFAULT_RUBRIC,
                     lane_override: str | None = None,
                     task_family: str | None = None,
                     cap_chars: int = TRANSCRIPT_CAP_CHARS) -> dict:
    """对一条转录完成安全门 → 异族校验 → judge 出分的单条审计。"""
    info = read_transcript(transcript_path)
    lane = lane_override or info["lane"]
    if lane not in LANES:
        raise JudgeError(f"车道未知: {lane!r}（允许 {LANES}；转录无 "
                         "provider_marker 时须用 --lane 显式给出）")
    flag, detail = scan_security(info["raw"])
    record = {
        "schema": "ax-judge-v1",
        "transcript": str(transcript_path),
        "transcript_id": transcript_path.stem,
        "lane": lane,
        "task_family": task_family,
        "lane_model": info["lane_model"],
        "lane_model_family": model_family(info["lane_model"]),
        "judge_model_family": judge_family,
    }
    if flag is not None:
        # Security 作门：不计分并标 flag（rubric §4.2；有效审计产物，rc=0）
        record.update({"scored": False, "security_flag": flag,
                       "security_detail": detail, "judge_same_family": None})
        return record
    same = judge_family == record["lane_model_family"]
    if same and not allow_same_family:
        raise JudgeError(
            f"异族要求未满足：judge 模型族 {judge_family!r} 与被评车道模型族 "
            f"{record['lane_model_family']!r} 相同；换异族 judge，或以 "
            "--allow-same-family 显式降级（输出将标 judge_same_family: true）")
    try:
        rubric_text = rubric_path.read_text(encoding="utf-8")
    except OSError as e:
        raise JudgeError(f"rubric 不可读: {rubric_path} ({e})")
    prompt = build_judge_prompt(rubric_text, lane, info["handoff"],
                                info["raw"], info["lane_model"], cap_chars)
    verdict = parse_judge_response(provider.complete(prompt))
    record.update({
        "scored": True,
        "judge_same_family": same,
        "scores": verdict["scores"],
        "rationale": verdict["rationale"],
        "upstream_could_provide": verdict["upstream_could_provide"],
        "security_flag": None,
        "security_detail": {},
        "run_metrics": info["metrics"],
        "provider": provider.kind,
        "judge_prompt_chars": len(prompt),
        "scored_at": _utc_now(),
    })
    return record


def fill_anchor_set(anchor_path: Path, provider, judge_family: str,
                    allow_same_family: bool,
                    anchor_root: Path,
                    rubric_path: Path = DEFAULT_RUBRIC,
                    cap_chars: int = TRANSCRIPT_CAP_CHARS) -> dict:
    """`--anchor-fill`：对锚定集逐条回填独立 judge 临时分（幂等，逐条落盘）。

    已带任何 judge_* 字段的条目跳过（幂等重跑）；安全门命中的条目记
    ``judge_security_flag`` 不出分。任一条失败 → 汇总后退出码 1。
    """
    try:
        lines = anchor_path.read_text(encoding="utf-8").splitlines()
    except OSError as e:
        raise JudgeError(f"锚定集不可读: {anchor_path} ({e})")
    entries = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        try:
            entries.append(json.loads(ln))
        except ValueError:
            raise JudgeError(f"锚定集存在非 JSON 行: {ln[:80]}…")
    filled = skipped = flagged = failed = 0

    def _has_verdict(e: dict) -> bool:
        """已有裁决（分数 / 安全门 / 错误任一非空）→ 幂等跳过。"""
        return (e.get("judge_scores") is not None
                or bool(e.get("judge_security_flag"))
                or bool(e.get("judge_error")))

    for idx, entry in enumerate(entries):
        if _has_verdict(entry):
            skipped += 1
            continue
        src = entry.get("source") or ""
        tpath = (anchor_root / src) if src else None
        try:
            if tpath is None or not tpath.is_file():
                raise JudgeError(f"转录缺失: {src!r}")
            rec = audit_transcript(tpath, provider, judge_family,
                                   allow_same_family, rubric_path,
                                   lane_override=entry.get("lane"),
                                   task_family=entry.get("task_family"),
                                   cap_chars=cap_chars)
            if rec.get("scored"):
                entry.update({
                    "judge_scores": rec["scores"],
                    "judge_rationale": rec["rationale"],
                    "judge_upstream_could_provide":
                        rec["upstream_could_provide"],
                    "judge_same_family": rec["judge_same_family"],
                    "judge_scored_at": rec["scored_at"],
                })
            else:
                entry["judge_security_flag"] = rec["security_flag"]
                flagged += 1
            filled += 1
        except JudgeError as e:
            entry["judge_error"] = str(e)[:400]
            failed += 1
        entries[idx] = entry
        _write_jsonl(anchor_path, entries)  # 逐条落盘（增量持久）
    summary = {"anchor": str(anchor_path), "total": len(entries),
               "filled": filled, "skipped_idempotent": skipped,
               "security_flagged": flagged, "failed": failed}
    if failed:
        raise JudgeError(f"锚定集回填存在失败条目: {summary}")
    return summary


def _write_jsonl(path: Path, entries: list) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries),
        encoding="utf-8")
    tmp.replace(path)


# ── 自检 ─────────────────────────────────────────────────────


def self_validate() -> dict:
    """`--validate`：桩驱动的离线自检（合成立转录，不触网络、不写仓库树）。"""
    with tempfile.TemporaryDirectory(prefix="ax_judge_validate_") as td:
        td_path = Path(td)
        transcript = td_path / "t.jsonl"
        transcript.write_text(
            json.dumps({"type": "provider_marker", "agent_type": "implementer",
                        "provider": "example", "model": "glm-5.3-flash"})
            + "\n" + json.dumps({"type": "prompt", "text": "实现一个工具。"})
            + "\n" + json.dumps({"type": "run_metrics", "turns": 12,
                                 "input_tokens": 90000})
            + "\n", encoding="utf-8")
        secret_t = td_path / "s.jsonl"
        secret_t.write_text(
            "AKIAIOSFODNN7EXAMPLE 出现在转录里\n", encoding="utf-8")
        stub = td_path / "stub.json"
        stub.write_text(json.dumps({
            "clarity": 4, "actionability": 3, "fidelity": 5, "efficiency": 2,
            "rationale": {"clarity": "验收无冲突", "actionability": "个别任务需补前置",
                          "fidelity": "锚点真实", "efficiency": "重复读取较多"},
            "upstream_could_provide": "上游可显式列出任务前置"}), encoding="utf-8")
        provider = StubProvider(stub)
        rec = audit_transcript(transcript, provider, "claude",
                               allow_same_family=False, lane_override=None)
        assert rec["scored"] and rec["judge_same_family"] is False
        assert set(rec["scores"]) == set(DIMS)
        gate = audit_transcript(secret_t, provider, "claude",
                                allow_same_family=False,
                                lane_override="implementer")
        assert gate["scored"] is False and gate["security_flag"] == "secret"
        # 同族未允许降级 → 必须拒绝出分
        try:
            audit_transcript(transcript, provider, "glm",
                             allow_same_family=False, lane_override=None)
            raise JudgeError("--validate 失败：同族未降级未被拒绝")
        except JudgeError as e:
            assert "异族要求" in str(e)
        rec_same = audit_transcript(transcript, provider, "glm",
                                    allow_same_family=True, lane_override=None)
        assert rec_same["judge_same_family"] is True
    return {"validate": "ok", "cases": ["四维出分", "安全门 secret",
                                        "同族拒绝", "同族显式降级"]}


# ── CLI ──────────────────────────────────────────────────────


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="AX 交接质量量表 judge（rubric 引导，异族强制，Security 门）")
    ap.add_argument("--transcript", help="单条审计：转录 jsonl 路径")
    ap.add_argument("--lane", choices=LANES,
                    help="覆盖车道（转录无 provider_marker 时必给）")
    ap.add_argument("--task-family", help="任务族标注（分层抽样维度，可选）")
    ap.add_argument("--anchor-fill", help="锚定集回填模式：anchor_set.jsonl")
    ap.add_argument("--anchor-root", default=".",
                    help="锚定集 source 相对路径的解析根（默认当前目录）")
    ap.add_argument("--rubric", default=str(DEFAULT_RUBRIC),
                    help=f"rubric 真相源（默认 {DEFAULT_RUBRIC}）")
    ap.add_argument("--judge-model-family",
                    help="judge 模型族配置（如 claude/gpt/glm；配置强制）")
    ap.add_argument("--allow-same-family", action="store_true",
                    help="显式允许同族降级（输出标 judge_same_family: true）")
    ap.add_argument("--provider-cmd",
                    help="生产 provider 缝：stdin 收提示词、stdout 出响应")
    ap.add_argument("--judge-stub", help="离线桩文件（tests / 冒烟自检用）")
    ap.add_argument("--provider-timeout", type=int, default=180,
                    help="provider 命令超时秒数（默认 180）")
    ap.add_argument("--cap-chars", type=int, default=TRANSCRIPT_CAP_CHARS,
                    help=f"转录提示词节选上界（默认 {TRANSCRIPT_CAP_CHARS}）")
    ap.add_argument("--out", help="结果 JSON 落盘路径（同时打印 stdout）")
    ap.add_argument("--validate", action="store_true",
                    help="离线自检（桩驱动，不触网络）")
    args = ap.parse_args(argv)

    if args.validate:
        try:
            print(json.dumps(self_validate(), ensure_ascii=False))
            return 0
        except (JudgeError, AssertionError) as e:
            print(f"judge --validate 失败: {e}", file=sys.stderr)
            return 1

    if not args.judge_model_family:
        print("judge 错误: 必须配置 --judge-model-family（异族校验为配置强制项）",
              file=sys.stderr)
        return 1
    if bool(args.provider_cmd) == bool(args.judge_stub):
        print("judge 错误: --provider-cmd 与 --judge-stub 恰选其一（provider 注入缝）",
              file=sys.stderr)
        return 1
    try:
        provider = (StubProvider(Path(args.judge_stub))
                    if args.judge_stub else
                    CmdProvider(args.provider_cmd, args.provider_timeout))
    except JudgeError as e:
        print(f"judge 错误: {e}", file=sys.stderr)
        return 1

    try:
        if args.anchor_fill:
            summary = fill_anchor_set(
                Path(args.anchor_fill), provider, args.judge_model_family,
                args.allow_same_family, Path(args.anchor_root),
                Path(args.rubric), args.cap_chars)
            print(json.dumps(summary, ensure_ascii=False))
            return 0
        if not args.transcript:
            print("judge 错误: 需 --transcript 或 --anchor-fill", file=sys.stderr)
            return 1
        record = audit_transcript(
            Path(args.transcript), provider, args.judge_model_family,
            args.allow_same_family, Path(args.rubric), args.lane,
            args.task_family, args.cap_chars)
        payload = json.dumps(record, ensure_ascii=False, indent=2)
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload + "\n", encoding="utf-8")
        print(payload)
        return 0
    except JudgeError as e:
        print(f"judge 错误: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
