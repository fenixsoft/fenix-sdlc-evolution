#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""l2b_validate.py — L2B 绿地需求卡验证器（SPEC author-l2-greenfield-requirement-cards）。

对 ``data/l2b/cards/<id>/`` 下的需求卡执行四步验证并输出每卡结果：

  1. **结构校验与解包**：六件齐全（spec.md / hidden_tests.py / nfr_tests.py /
     reference.tar / card.yaml / reference_spec.md），migration / cross 族
     按族放行可选第 7 件 ``seed/``（遗留输入资产，design D4）；card.yaml
     须含 id / family / tier / req_ids / nfr / iso5055_baseline；安全解包
     reference.tar（拒绝绝对路径 / ``..`` / 链接成员）。
  2. **参考实现验证**：在参考工作区先 ``nfr_tests.py --emit-baseline`` 采
     参考基线（经环境变量 ``L2B_NFR_BASELINE`` 传递），再跑 hidden_tests.py
     与 nfr_tests.py，两者全过该卡 ``hidden_all_pass`` / ``nfr_all_pass``
     才为 true（卡自洽：隐藏测试在参考上全绿）。
  3. **覆盖对账**：hidden_tests.py 源码内 ``# covers: REQ-x`` 注解须覆盖
     card.yaml ``req_ids`` 全集；默认只上报 ``coverage.uncovered``，
     ``--coverage`` 时缺覆盖升级为卡 invalid（协议场景「覆盖对账」）。
  4. **盲解模式**（``--blind-solve``，默认关闭，design D3）：bare_agent 臂
     （SPEC add-bare-agent-control-arm，尚未实现）就绪时，把 spec.md（+
     seed/ 遗留资产）放入空工作区，经 ``--blind-cmd`` 模板派裸 agent 实现，
     再对盲解产物跑同一套隐藏测试；臂未就绪时整段跳过并记
     ``blind_solve: skipped``，不阻塞 30 卡主交付。

退出码（与 evaluation 既有工具口径一致）：0 判定过（gated 卡全部 valid）/
3 判定不过（存在 invalid 卡）/ 1 基架错误（参数或环境不可用）。

附带 ``--emit-manifest``（按卡目录实况生成 data/l2b/l2b_manifest.json，
字段：族 / 档位 / REQ 数 / 测试数 / seed 有无）与 ``--self-check``（内置
迷你卡全流程自检，工具自身冒烟通道）。

本模块零第三方依赖：card.yaml 以受限子集解析器读取（嵌套映射 + 行内列表
+ 标量，作者侧约定），arms.yaml 臂就绪探测用行锚正则（``  bare_agent:``）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# 卡六件 + 按族可选第 7 件（design D4：仅 migration / cross 族放行 seed/）
REQUIRED_FILES = (
    "spec.md",
    "hidden_tests.py",
    "nfr_tests.py",
    "reference.tar",
    "card.yaml",
    "reference_spec.md",
)
OPTIONAL_SEED_FAMILIES = {"migration", "cross"}
VALID_FAMILIES = {"web", "api", "cli", "lib", "migration", "cross"}

# card.yaml 必备键（spec 场景「结构完整」：family / tier / req_ids / nfr /
# ISO 5055 基线）
REQUIRED_CARD_KEYS = ("id", "family", "tier", "title", "req_ids", "nfr", "iso5055_baseline")

# NFR 基线握手环境变量（validator ↔ nfr_tests.py 单点约定）
NFR_BASELINE_ENV = "L2B_NFR_BASELINE"

# NFR 扫描排除目录握手环境变量（判定侧 → nfr_tests.py 单点约定，SPEC
# fix-l2-card-exec-nfr-scan-scope）：nfr_tests.py 按逗号切分并入自身扫描
# 排除集，判定侧统一注入运行时/工具目录，防 .fenix/.claude/node_modules/.git
# 等非交付目录进入 impl_files 计量。l2_card_exec 经 import 复用（两臂判定
# 路径同口径），禁止在调用方复制常量。
NFR_EXCLUDE_DIRS_ENV = "L2B_NFR_EXCLUDE_DIRS"
NFR_EXCLUDE_RUNTIME_DIRS = ".fenix,.claude,node_modules,.git"

# 档位定义：按预期验证场景数（= REQ 数）三档
TIER_DEFINITIONS = {"low": "≤3", "mid": "4-8", "high": ">8"}

# 盲解命令默认模板（bare_agent 臂落位时若派发契约不同，以 --blind-cmd 覆盖）
DEFAULT_BLIND_CMD = (
    "python3 {repo_root}/evaluation/run_replay.py "
    "--arm bare_agent --l2b-card {card_dir} --out {workspace}"
)

# hidden_tests.py 覆盖注解与测试计数
COVERS_RE = re.compile(r"#\s*covers:\s*([^\n]*)")
REQ_ID_RE = re.compile(r"REQ-[A-Za-z0-9_.-]+")
TEST_CALL_RE = re.compile(r"(?m)^\s*check\(")
# arms.yaml 臂就绪探测：顶层 2 空格缩进的 bare_agent 臂条目
ARM_READY_RE = re.compile(r"(?m)^  bare_agent:\s*(?:#.*)?$")


class ScaffoldError(Exception):
    """基架错误（退出码 1）：参数 / 环境不可用，非卡级判定失败。"""


# ---------------------------------------------------------------------------
# card.yaml 受限子集解析
# ---------------------------------------------------------------------------


def _parse_scalar(text: str):
    """标量解析：null / bool / int / float / 行内 [a, b] / 去引号字符串。"""
    s = text.strip()
    if s in ("", "~") or s.lower() == "null":
        return None
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(x) for x in inner.split(",")]
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    for cast in (int, float):
        try:
            return cast(s)
        except ValueError:
            pass
    return s


def parse_simple_yaml(text: str) -> dict:
    """受限 YAML 子集解析（card.yaml 作者侧约定）：嵌套映射（缩进）+ 行内
    列表 + 标量；不支持块列表 / 多行字符串 / 行内注释（作者侧不使用）。"""
    root: dict = {}
    stack: list = [(-1, root)]
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        content = line.strip()
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        key, sep, rest = content.partition(":")
        if not sep:
            continue  # 作者侧约定不允许的非映射行：忽略
        key = key.strip()
        rest = rest.strip()
        if rest == "":
            child: dict = {}
            parent[key] = child
            stack.append((indent, child))
        else:
            parent[key] = _parse_scalar(rest)
    return root


# ---------------------------------------------------------------------------
# 卡结构
# ---------------------------------------------------------------------------


def tier_of(req_count: int) -> str:
    if req_count <= 3:
        return "low"
    if req_count <= 8:
        return "mid"
    return "high"


def load_card(card_dir: Path) -> dict:
    """读取卡结构，返回 ``{"dir", "yaml", "problems", "id", "family", ...}``。

    结构问题不抛异常，累积进 problems（卡级判定 = invalid）。
    """
    card = {
        "dir": card_dir,
        "id": card_dir.name,
        "yaml": {},
        "problems": [],
        "has_seed": (card_dir / "seed").is_dir(),
    }
    problems = card["problems"]
    missing = [f for f in REQUIRED_FILES if not (card_dir / f).is_file()]
    if missing:
        problems.append("结构缺件: " + ", ".join(missing))
    yaml_path = card_dir / "card.yaml"
    if yaml_path.is_file():
        try:
            card["yaml"] = parse_simple_yaml(yaml_path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001 — 解析器对任意文本须不崩
            problems.append(f"card.yaml 解析失败: {e}")
    meta = card["yaml"]
    for key in REQUIRED_CARD_KEYS:
        if key not in meta or meta[key] in ("", None):
            problems.append(f"card.yaml 缺必备键: {key}")
    family = meta.get("family")
    if family is not None and family not in VALID_FAMILIES:
        problems.append(f"family 非法: {family!r}（合法集 {sorted(VALID_FAMILIES)}）")
    if card["has_seed"] and family not in OPTIONAL_SEED_FAMILIES:
        problems.append(
            f"seed/ 仅 migration / cross 族放行（design D4），{family} 族卡不允许携带"
        )
    req_ids = meta.get("req_ids")
    if isinstance(req_ids, list) and req_ids:
        bad = [r for r in req_ids if not isinstance(r, str) or not REQ_ID_RE.fullmatch(r)]
        if bad:
            problems.append(f"req_ids 含非法条目: {bad}")
        expect = tier_of(len(req_ids))
        if meta.get("tier") is not None and meta.get("tier") != expect:
            problems.append(
                f"tier 不一致: card.yaml={meta.get('tier')!r}，REQ 数 {len(req_ids)} 应为 {expect!r}"
                f"（档位定义 {TIER_DEFINITIONS}）"
            )
    return card


# ---------------------------------------------------------------------------
# 子进程执行
# ---------------------------------------------------------------------------


def _run(cmd: list, cwd: Path, timeout: int, extra_env: dict | None = None):
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True,
            timeout=timeout, env=env,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"")
        err = (e.stderr or b"")
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return 124, out, f"[timeout {timeout}s] {err}"
    except OSError as e:
        return 127, "", f"[oserror] {e}"


def safe_extract_tar(tar_path: Path, dest: Path) -> None:
    """安全解包：拒绝绝对路径 / ``..`` / 链接成员（卡内容为作者工件，仍按
    防御性解包处理）。"""
    with tarfile.open(str(tar_path), "r:*") as tf:
        for m in tf.getmembers():
            parts = Path(m.name).parts
            if m.name.startswith("/") or ".." in parts:
                raise ScaffoldError(f"reference.tar 含不安全路径成员: {m.name}")
            if m.issym() or m.islnk():
                raise ScaffoldError(f"reference.tar 含链接成员: {m.name}")
        tf.extractall(str(dest))


def copy_test_files(card_dir: Path, ws: Path) -> None:
    for name in ("hidden_tests.py", "nfr_tests.py"):
        shutil.copy2(card_dir / name, ws / name)


def nfr_exclude_env() -> dict:
    """NFR 扫描排除集握手环境（validate_card / judge_workspace 判定路径单源）。"""
    return {NFR_EXCLUDE_DIRS_ENV: NFR_EXCLUDE_RUNTIME_DIRS}


def clean_dangling_symlinks(ws: Path) -> list:
    """摘除工作区内指向不存在路径的软链，返回被摘链的相对路径列表（排序）。

    fenix 臂产物工作区的 .fenix/ 注入外科医生代码软链（run_replay.
    prepare_surgeon），判定启动前 surgeon worktree 已回收 → 软链悬空；卡内
    nfr_tests.py 以 ``WS.rglob("*.py")`` 扫描并逐文件读源，悬空链触发
    FileNotFoundError（rc=1，系统性压低 fenix 臂 L2 通过率）。与
    L2B_NFR_EXCLUDE_DIRS 注入并列的防御双保险（design D2）：只摘悬空链，
    不动有效链；os.walk 不下探符号链目录（followlinks=False 缺省），无环路
    风险。OSError 不吞（向上冒泡为 infra 信号，不伪装成判定失败）。
    """
    removed: list = []
    ws = Path(ws)
    if not ws.is_dir():
        return removed
    for dirpath, dirnames, filenames in os.walk(str(ws)):
        for name in dirnames + filenames:
            link = Path(dirpath) / name
            if link.is_symlink() and not link.exists():
                link.unlink()
                removed.append(link.relative_to(ws).as_posix())
    return sorted(removed)


# ---------------------------------------------------------------------------
# 覆盖对账
# ---------------------------------------------------------------------------


def coverage_of(hidden_source: str) -> set:
    covered: set = set()
    for m in COVERS_RE.finditer(hidden_source):
        covered.update(REQ_ID_RE.findall(m.group(1)))
    return covered


def count_hidden_tests(hidden_source: str) -> int:
    return len(TEST_CALL_RE.findall(hidden_source))


# ---------------------------------------------------------------------------
# 盲解臂就绪探测
# ---------------------------------------------------------------------------


def bare_agent_arm_ready(arms_path: Path) -> tuple[bool, str]:
    if not arms_path.is_file():
        return False, f"arms.yaml 不存在: {arms_path}"
    if ARM_READY_RE.search(arms_path.read_text(encoding="utf-8")):
        return True, "bare_agent 臂在场"
    return False, "arms.yaml 尚无 bare_agent 臂（SPEC add-bare-agent-control-arm 未实现）"


# ---------------------------------------------------------------------------
# 单卡验证
# ---------------------------------------------------------------------------


def validate_card(card: dict, work_root: Path, opts) -> dict:
    """单卡四步验证，返回结果 dict（不抛异常，全部结论落字段）。"""
    cid = card["id"]
    meta = card["yaml"]
    result = {
        "card": cid,
        "family": meta.get("family"),
        "tier": meta.get("tier"),
        "structure_ok": not card["problems"],
        "problems": list(card["problems"]),
        "hidden_all_pass": None,
        "hidden_passed": None,
        "hidden_total": None,
        "nfr_all_pass": None,
        "nfr_baseline": None,
        "nfr_result": None,
        "coverage": {"covered": [], "uncovered": []},
        "blind_solve": {"status": "skipped", "reason": "未启用 --blind-solve"},
        "valid": None,
        "reasons": [],
    }
    if not result["structure_ok"]:
        result["valid"] = False
        result["reasons"] = list(card["problems"])
        return result

    req_ids = [str(r) for r in (meta.get("req_ids") or [])]
    hidden_src = (card["dir"] / "hidden_tests.py").read_text(encoding="utf-8")
    covered = coverage_of(hidden_src)
    uncovered = [r for r in req_ids if r not in covered]
    result["coverage"] = {
        "covered": sorted(covered & set(req_ids)),
        "uncovered": uncovered,
    }

    ws = work_root / ("ref_" + cid)
    ws.mkdir(parents=True, exist_ok=True)
    timeout = opts.per_card_timeout

    # 第 1 步：解包参考实现
    try:
        safe_extract_tar(card["dir"] / "reference.tar", ws)
    except (ScaffoldError, tarfile.TarError, OSError) as e:
        result["valid"] = False
        result["reasons"] = [f"reference.tar 解包失败: {e}"]
        return result
    copy_test_files(card["dir"], ws)
    # 运行时目录不入 NFR 扫描（SPEC fix-l2-card-exec-nfr-scan-scope）：判定
    # 路径统一摘悬空链 + 注入排除集（与 l2_card_exec.judge_workspace 同口径；
    # 参考工作区经 safe_extract_tar 拒链接成员，摘链防御性 no-op）
    clean_dangling_symlinks(ws)

    # 第 2 步：NFR 参考基线（--emit-baseline）
    rc, out, err = _run(
        [sys.executable, "nfr_tests.py", "--emit-baseline"], ws, timeout,
        nfr_exclude_env(),
    )
    baseline = None
    if rc == 0:
        try:
            baseline = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            baseline = None
    if baseline is None:
        result["valid"] = False
        result["reasons"] = [
            f"NFR 参考基线采集失败 rc={rc}: {(err or out).strip()[:300]}"
        ]
        return result
    result["nfr_baseline"] = baseline
    baseline_env = {NFR_BASELINE_ENV: json.dumps(baseline, ensure_ascii=False)}
    judge_env = {**baseline_env, **nfr_exclude_env()}

    # 第 2a 步：隐藏功能测试（参考实现上须全绿）
    rc, out, err = _run([sys.executable, "hidden_tests.py"], ws, timeout, judge_env)
    m = re.search(r"SUMMARY\s+passed=(\d+)\s+failed=(\d+)", out)
    if m:
        passed, failed = int(m.group(1)), int(m.group(2))
        result["hidden_passed"], result["hidden_total"] = passed, passed + failed
        result["hidden_all_pass"] = failed == 0 and rc == 0
        if result["hidden_all_pass"] is not True:
            fail_names = [
                line.split()[2] if len(line.split()) > 2 else line
                for line in out.splitlines() if line.startswith("FAIL")
            ]
            result["reasons"].append(
                f"隐藏测试未全绿（failed={failed}: {', '.join(fail_names[:6])}）"
            )
    else:
        result["hidden_all_pass"] = False
        result["reasons"].append(
            f"hidden_tests.py 无 SUMMARY 行 rc={rc}: {(err or out).strip()[-300:]}"
        )
    if rc != 0 and "SUMMARY" not in out:
        result["reasons"].append(f"hidden_tests.py 退出码 {rc}: {(err or out).strip()[-300:]}")
    result["hidden_output_tail"] = (out or err).strip()[-600:]

    # 第 2b 步：NFR 黑盒测试（默认模式，阈值相对参考基线）
    rc, out, err = _run([sys.executable, "nfr_tests.py"], ws, timeout, judge_env)
    nfr_detail = None
    if rc == 0:
        try:
            nfr_detail = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            nfr_detail = None
    result["nfr_result"] = nfr_detail
    result["nfr_all_pass"] = rc == 0 and nfr_detail is not None
    if not result["nfr_all_pass"]:
        result["reasons"].append(
            f"nfr_tests.py 未过 rc={rc}: {((nfr_detail or {}) .get('reason') if isinstance(nfr_detail, dict) else '') or (err or out).strip()[-300:]}"
        )

    # 第 3 步：覆盖对账（--coverage 时升级为判定门）
    if opts.coverage and uncovered:
        result["reasons"].append(f"REQ 覆盖缺口: {uncovered}")

    # 第 4 步：盲解模式（design D3）
    if opts.blind_solve:
        result["blind_solve"] = blind_solve_card(card, work_root, opts, baseline, timeout)

    gates_fail = (
        result["hidden_all_pass"] is not True
        or result["nfr_all_pass"] is not True
        or (opts.coverage and bool(uncovered))
        or result["blind_solve"].get("status") == "fail"
    )
    result["valid"] = not gates_fail
    return result


def blind_solve_card(card: dict, work_root: Path, opts, baseline: dict, timeout: int) -> dict:
    """盲解：空工作区 + spec.md（+ seed/）→ 裸 agent → 同套隐藏测试。"""
    ready, why = bare_agent_arm_ready(Path(opts.arms))
    if not ready:
        return {"status": "skipped", "reason": why}
    ws = work_root / ("blind_" + card["id"])
    ws.mkdir(parents=True, exist_ok=True)
    shutil.copy2(card["dir"] / "spec.md", ws / "spec.md")
    if card["has_seed"]:
        shutil.copytree(card["dir"] / "seed", ws / "seed")
    template = opts.blind_cmd or DEFAULT_BLIND_CMD
    cmd = template.format(
        repo_root=str(REPO_ROOT),
        card_dir=str(card["dir"].resolve()),
        workspace=str(ws),
        spec=str((card["dir"] / "spec.md").resolve()),
        seed=str((card["dir"] / "seed").resolve()) if card["has_seed"] else "",
    )
    argv = cmd.split()
    rc, out, err = _run(argv, ws, max(timeout * 20, 600))
    blind = {"status": "fail", "agent_rc": rc, "reason": "", "hidden_all_pass": False,
             "hidden_passed": None, "hidden_total": None, "output_tail": (out or err).strip()[-600:]}
    if rc != 0:
        blind["reason"] = f"裸 agent 派发失败 rc={rc}: {(err or out).strip()[-300:]}"
        return blind
    copy_test_files(card["dir"], ws)
    clean_dangling_symlinks(ws)  # 盲解产物同口径（运行时目录不入 NFR 扫描）
    rc, out, err = _run(
        [sys.executable, "hidden_tests.py"], ws, timeout,
        {**nfr_exclude_env(), NFR_BASELINE_ENV: json.dumps(baseline, ensure_ascii=False)},
    )
    m = re.search(r"SUMMARY\s+passed=(\d+)\s+failed=(\d+)", out)
    if m:
        b_passed, b_failed = int(m.group(1)), int(m.group(2))
        blind["hidden_passed"], blind["hidden_total"] = b_passed, b_passed + b_failed
    blind["hidden_all_pass"] = rc == 0 and bool(m)
    blind["status"] = "pass" if blind["hidden_all_pass"] else "fail"
    if not blind["hidden_all_pass"]:
        blind["reason"] = f"盲解产物隐藏测试未全绿 rc={rc}: {(err or out).strip()[-300:]}"
    return blind


# ---------------------------------------------------------------------------
# 清单生成（--emit-manifest）
# ---------------------------------------------------------------------------


def build_manifest(cards: list, cards_root: Path) -> dict:
    entries = []
    for card in cards:
        meta = card["yaml"]
        req_ids = [str(r) for r in (meta.get("req_ids") or [])]
        hidden_src = ""
        hp = card["dir"] / "hidden_tests.py"
        if hp.is_file():
            hidden_src = hp.read_text(encoding="utf-8")
        entries.append({
            "id": card["id"],
            "family": meta.get("family"),
            "tier": meta.get("tier"),
            "title": meta.get("title"),
            "req_count": len(req_ids),
            "hidden_test_count": count_hidden_tests(hidden_src),
            "seed": card["has_seed"],
            "dir": str(Path("data/l2b/cards") / card["id"]),
        })
    return {
        "schema": "l2b-manifest/1",
        "generated_by": "evaluation/l2b_validate.py --emit-manifest",
        "card_root": "data/l2b/cards",
        "tier_definitions": TIER_DEFINITIONS,
        "card_count": len(entries),
        "cards": entries,
    }


# ---------------------------------------------------------------------------
# --self-check：内置迷你卡全流程自检（工具自身冒烟通道）
# ---------------------------------------------------------------------------


SELF_CHECK_IMPL = "def add(a, b):\n    return a + b\n"


def _build_self_check_card(root: Path) -> Path:
    card_dir = root / "cards" / "self-check-01"
    card_dir.mkdir(parents=True)
    (card_dir / "mini_calc.py").write_text(SELF_CHECK_IMPL, encoding="utf-8")
    hidden = (
        '"""self-check 迷你卡隐藏测试。"""\n'
        "import sys\n"
        "from mini_calc import add\n"
        "RESULTS = []\n"
        "def check(name, req, fn):\n"
        "    try:\n"
        "        fn()\n"
        "        RESULTS.append((name, True))\n"
        "    except Exception as e:\n"
        "        RESULTS.append((name, False))\n"
        "def main():\n"
        '    check("加法", "REQ-1", lambda: (lambda r: (_ for _ in ()).throw(AssertionError()) if r != 3 else None)(add(1, 2)))  # covers: REQ-1\n'
        '    print("SUMMARY passed=%d failed=%d" % (sum(1 for _, ok in RESULTS if ok), sum(1 for _, ok in RESULTS if not ok)))\n'
        "    return 1 if any(not ok for _, ok in RESULTS) else 0\n"
        'if __name__ == "__main__":\n'
        "    sys.exit(main())\n"
    )
    (card_dir / "hidden_tests.py").write_text(hidden, encoding="utf-8")
    nfr = (
        '"""self-check 迷你卡 NFR 测试。"""\n'
        "import json, os, sys, time\n"
        "from mini_calc import add\n"
        "def measure():\n"
        "    t0 = time.perf_counter()\n"
        "    for _ in range(100):\n"
        "        add(1, 2)\n"
        "    return (time.perf_counter() - t0) * 1000\n"
        "def main():\n"
        '    if "--emit-baseline" in sys.argv:\n'
        '        print(json.dumps({"smell_density_per_kloc": 0.0, "security_violations": 0, "workload_ms": measure()}))\n'
        "        return 0\n"
        '    base = json.loads(os.environ["L2B_NFR_BASELINE"])\n'
        "    ok = measure() <= max(base[\"workload_ms\"] * 5, base[\"workload_ms\"] + 200)\n"
        '    print(json.dumps({"nfr_pass": ok, "reason": "" if ok else "性能超预算"}))\n'
        "    return 0 if ok else 1\n"
        'if __name__ == "__main__":\n'
        "    sys.exit(main())\n"
    )
    (card_dir / "nfr_tests.py").write_text(nfr, encoding="utf-8")
    (card_dir / "spec.md").write_text("# self-check 迷你卡\n\n- REQ-1 add(1,2)==3\n", encoding="utf-8")
    (card_dir / "reference_spec.md").write_text("# 参考规格（金标对照）\n\nadd 返回两数之和。\n", encoding="utf-8")
    (card_dir / "card.yaml").write_text(
        "id: self-check-01\n"
        "family: lib\n"
        "tier: low\n"
        "title: 自检迷你卡\n"
        "req_ids: [REQ-1]\n"
        "nfr:\n"
        "  smell_density_max_ratio: 1.5\n"
        "  security_violations_max: 0\n"
        "  workload_time_ratio: 5.0\n"
        "iso5055_baseline:\n"
        "  security:\n"
        "    critical_findings: 0\n"
        "  maintainability:\n"
        "    smell_density_per_kloc: 0.0\n",
        encoding="utf-8",
    )
    with tarfile.open(str(card_dir / "reference.tar"), "w") as tf:
        tf.add(str(card_dir / "mini_calc.py"), arcname="mini_calc.py")
    (card_dir / "mini_calc.py").unlink()
    return card_dir.parent


def self_check() -> int:
    with tempfile.TemporaryDirectory(prefix="l2b_selfcheck_") as td:
        root = Path(td)
        cards_root = _build_self_check_card(root)
        cards = [load_card(cards_root / "self-check-01")]

        class _Opts:
            coverage = True
            blind_solve = False
            blind_cmd = None
            arms = REPO_ROOT / "evaluation" / "arms" / "arms.yaml"
            per_card_timeout = 60

        result = validate_card(cards[0], root, _Opts())
        if not result["valid"]:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            print("self-check: FAIL")
            return 1
        manifest = build_manifest(cards, cards_root)
        assert manifest["card_count"] == 1 and manifest["cards"][0]["hidden_test_count"] == 1
    print("self-check: PASS（迷你卡结构/隐藏/NFR/覆盖/清单全流程通过）")
    return 0


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def parse_args(argv: list) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="L2B 绿地需求卡验证器（结构 / 参考实现全绿 / 覆盖对账 / 盲解）",
    )
    ap.add_argument("--cards", default="data/l2b/cards", help="卡目录根（默认 data/l2b/cards）")
    ap.add_argument("--card", action="append", default=[], help="只验证指定卡 id（可重复）")
    ap.add_argument("--family", action="append", default=[], help="只验证指定族（可重复）")
    ap.add_argument("--coverage", action="store_true", help="把 REQ 覆盖缺口升级为卡 invalid")
    ap.add_argument("--blind-solve", action="store_true", help="启用盲解模式（bare_agent 臂未就绪时自动跳过）")
    ap.add_argument("--blind-cmd", default=None, help="盲解派发命令模板（占位符 {card_dir} {workspace} {spec} {seed} {repo_root}）")
    ap.add_argument("--arms", default="evaluation/arms/arms.yaml", help="臂清单路径（就绪探测）")
    ap.add_argument("--json-out", default=None, help="结果报告 JSON 落盘路径")
    ap.add_argument("--emit-manifest", default=None, help="按卡目录实况生成清单 JSON 落盘路径")
    ap.add_argument("--per-card-timeout", type=int, default=120, help="每段子进程超时秒数（默认 120）")
    ap.add_argument("--self-check", action="store_true", help="内置迷你卡全流程自检（不依赖 data/l2b）")
    return ap.parse_args(argv)


def main(argv: list | None = None) -> int:
    opts = parse_args(sys.argv[1:] if argv is None else argv)
    if opts.self_check:
        return self_check()

    cards_root = Path(opts.cards)
    if not cards_root.is_dir():
        print(f"[scaffold] 卡目录不存在: {cards_root}", file=sys.stderr)
        return 1
    dirs = sorted(p for p in cards_root.iterdir() if p.is_dir())
    if opts.card:
        dirs = [d for d in dirs if d.name in set(opts.card)]
    if opts.family:
        dirs = [d for d in dirs if load_card(d)["yaml"].get("family") in set(opts.family)]
    if not dirs:
        print("[scaffold] 未发现任何卡目录（检查 --cards / --card / --family）", file=sys.stderr)
        return 1

    cards = [load_card(d) for d in dirs]
    if opts.emit_manifest:
        manifest_path = Path(opts.emit_manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(build_manifest(cards, cards_root), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"[manifest] 已生成 {manifest_path}（{len(cards)} 卡）")

    report = {
        "schema": "l2b-validate/1",
        "cards_root": str(cards_root),
        "coverage_gate": bool(opts.coverage),
        "blind_solve_mode": bool(opts.blind_solve),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "summary": {},
        "cards": [],
    }
    invalid = 0
    with tempfile.TemporaryDirectory(prefix="l2b_validate_") as td:
        work_root = Path(td)
        for card in cards:
            result = validate_card(card, work_root, opts)
            report["cards"].append(result)
            if result["valid"]:
                blind = result["blind_solve"].get("status", "-")
                print(
                    f"PASS {result['card']} (hidden {result['hidden_passed']}/{result['hidden_total']}"
                    f", nfr ok, coverage {len(result['coverage']['covered'])}/{len(result['coverage']['covered']) + len(result['coverage']['uncovered'])}"
                    f", blind {blind})"
                )
            else:
                invalid += 1
                print(f"FAIL {result['card']} — {'; '.join(result['reasons'])}", file=sys.stderr)
    report["summary"] = {
        "cards": len(cards),
        "valid": len(cards) - invalid,
        "invalid": invalid,
    }
    if opts.json_out:
        out_path = Path(opts.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"[report] 已生成 {out_path}")
    print(
        f"[summary] cards={report['summary']['cards']} valid={report['summary']['valid']}"
        f" invalid={report['summary']['invalid']}"
    )
    return 3 if invalid else 0


if __name__ == "__main__":
    sys.exit(main())
