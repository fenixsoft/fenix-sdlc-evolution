#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L2 特性任务自动派生器（FeatureBench 式：从单测沿依赖图反推跨 commit 特性）。

SPEC: add-l2-featurebench-derivation（T1.1 / T1.2）。

L2 路 A 解决的问题：绿地/特性任务的人工出题成本。输入一个带测试的开源仓
库钉扎克隆，自动产出任务包（实现无关描述 task.md、隐藏测试 hidden_tests.py、
P2P 测试 p2p_tests.py，附 base/reference 提交锚点）；任务自洽性由
``l2_validate.py`` 三端验证兜底（本模块内嵌同语义探测做候选预筛）。

流程（单仓库单次调用）：
  1. 克隆钉扎：URL → ``evaluation/sandboxes/l2/_repos/<name>/``（经本地代
     理，blob:none partial clone，复用 run_swebench 的缓存自愈口径）；本地
     路径 → 先克隆到 ``evaluation/sandboxes/l2/_local/<name>/`` 隔离副本再
     操作（不改动输入仓，fixture 场景同理）。钉扎 commit = --ref 解析后的
     HEAD，记录进任务包 meta 供复现。
  2. 运行测试建立基线：钉扎提交上 pytest 全量（--timeout 硬超时），记录
     passed/failed/errors 与绿色测试文件集；收集阶段崩溃 → rc=2 infra
     （提示装配仓库依赖后重试）。
  3. 单测反向依赖切片：AST 解析各测试文件的仓内 import → 仓内源码文件集
     （slice，排除测试目录/测试文件自身）。slice 为空时退化为「仅测试文件
     自身命中」段识别（描述里如实标注范围未知）。
  4. 跨 commit 特性识别（design D1：任务粒度 = 跨 ≥2 commit 的特性）：时间
     正序扫描窗口内非 merge 提交；对每个测试文件 T 维护「命中段」= 连续触
     及 slice(T)∪{T} 的提交区间；段须同时满足 ≥2 提交、触及 slice（真实代
     码变更，滤掉纯测试搬运）且触及 T（测试变更）。段 base = 段首提交的父
     提交；段尾为首个 reference 候选，向后逐提交扫描（--forward-extra，默
     认 3）寻找三端自洽的 reference。每测试文件至多取 --max-per-file（默认
     1）个段（取最新），不同测试文件各自成任务。
  5. 三端自洽探测（与 l2_validate.py 判定语义同构）：
     - base 上 hidden ≥1 败（新行为的测试在旧代码上必然失败）；
     - reference 上 hidden 全过（passed == collected > 0，零失败零错误）；
     - P2P 两端全过：P2P 取同测试目录下 base↔reference **逐字节一致**的兄
       弟测试文件（D2「同模块其余测试」的操作化：内容一致则同一份字节在两
       端语义一致，无应用歧义），按体积预排序、按 --p2p-budget 个候选逐一
       探测。
  6. 任务包落盘 ``data/l2a/tasks/<id>/``：task.md + hidden_tests.py +
     p2p_tests.py；hidden/P2P 均自上游 ``git show <commit>:<path>`` 原样抽
     取落盘不改写（D2）；task.md 为实现无关描述——只引用测试名（函数名以
     外的实现细节不引用，T1.2）、模块级影响范围、提交锚点与运行说明，末尾
     内嵌 ``<!-- l2-task-meta {...} -->`` 机器可读块（l2_validate.py 的唯
     一装载入口）。族标签（design D3）：--family 显式指定，缺省自动标注
     （切片跨 ≥2 顶层包 → cross-module，否则 library），family_source 记
     录标注来源。

许可证口径（design Risks）：只存测试与描述，不存源码；源码经克隆临时获取。

用法:
  python3 evaluation/l2_derive.py --repo <url|本地路径> [--ref <分支|提交>]
      --out data/l2a/tasks [--family web|api|cli|library|migration|cross-module]
      [--limit <N>] [--max-commits <K>] [--forward-extra <N>] [--max-per-file <N>]
      [--timeout <秒>] [--python <解释器>] [--manifest data/l2a/l2a_manifest.json]
      [--task-id-start <N>] [--exclude-file <tests/test_x.py,...>]
  python3 evaluation/l2_derive.py --validate          # 环境自检（git/pytest/代理）

退出码: 0=派生 ≥1 任务 · 3=干净跑完但 0 任务（判定不过，有效信号）
        · 1=基架错误 · 2=infra 失败（克隆失败/基线收集崩溃）
        缺 required 参数走 argparse 标准 error（rc=2，与 run_swebench 同口径）。
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from eval_common import resolve_proxy
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.eval_common import resolve_proxy

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_OUT = REPO_ROOT / "data" / "l2a" / "tasks"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "l2a" / "l2a_manifest.json"
SANDBOX_BASE = EVAL_ROOT / "sandboxes" / "l2"

FAMILIES = ("web", "api", "cli", "library", "migration", "cross-module")
META_BEGIN = "<!-- l2-task-meta"
META_END = "-->"

# 难度分档（口径见派生报告；hidden 测试数为主要维度）
DIFFICULTY_BOUNDS = ((5, "easy"), (20, "medium"))  # 上界内 → 档位，超出 → hard


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def difficulty_of(hidden_count: int) -> str:
    for bound, label in DIFFICULTY_BOUNDS:
        if hidden_count <= bound:
            return label
    return "hard"


class DeriveError(RuntimeError):
    """基架错误（rc=1）：输入不合法、manifest 损坏等，重试同类入参无意义。"""


class InfraError(RuntimeError):
    """infra 失败（rc=2）：克隆/网络/目标仓基线收集崩溃，可换环境重试。"""


# ---------------------------------------------------------------------------
# 子进程与 git 助手
# ---------------------------------------------------------------------------

def sh(args, cwd=None, check=True, timeout=None, env=None):
    proc = subprocess.run(
        [str(a) for a in args], cwd=str(cwd) if cwd else None,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, env=env,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"{' '.join(map(str, args[:4]))}… 失败 (rc={proc.returncode}): "
            f"{(proc.stderr or proc.stdout).strip()[-400:]}"
        )
    return proc


def run_git(args, cwd, check=True, timeout=120):
    return sh(["git", *args], cwd=cwd, check=check, timeout=timeout)


def pytest_env(pythonpath=None):
    """判定环境与宿主解耦（同 run_swebench.judge 口径）：剥离 PYTHONPATH 防
    宿主包静默混入；PYTHONDONTWRITEBYTECODE 防 __pycache__ 散件污染工作树。
    pythonpath 注入项仅限患者克隆内部目录（--src-subdir，src-layout 仓的
    历史源码优先于已安装包，三端语义成立的前提），非宿主泄漏。"""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_pytest(python, cwd, targets, timeout, pythonpath=None):
    """跑 pytest -q --tb=no，解析摘要计数。返回 dict：
    passed/failed/errors/collected/timeout/rc/out。收集崩溃（usage error
    rc=4 等）按 collected=0 处理，交由调用方按三端语义判废。
    --continue-on-collection-errors：目标仓常有依赖可选 extras 的坏测试文件，
    默认行为会让单个收集错误中断整轮（连累无关文件的三端判定）。"""
    try:
        proc = sh(
            [python, "-m", "pytest", "-q", "--tb=no",
             "--continue-on-collection-errors", "-p", "no:cacheprovider",
             *targets],
            cwd=cwd, check=False, timeout=timeout,
            env=pytest_env(pythonpath),
        )
    except subprocess.TimeoutExpired:
        return {"passed": 0, "failed": 0, "errors": 0, "collected": 0,
                "timeout": True, "rc": None, "out": ""}
    out = proc.stdout
    counts = {"passed": 0, "failed": 0, "errors": 0}
    for key in counts:
        m = re.findall(rf"(\d+) {key.replace('errors', 'error')}", out)
        if m:
            counts[key] = sum(int(x) for x in m)
    collected = counts["passed"] + counts["failed"] + counts["errors"]
    if re.search(r"\bno tests ran\b", out):
        collected = 0
    return {**counts, "collected": collected, "timeout": False,
            "rc": proc.returncode, "out": out[-2000:]}


def collect_tests(python, cwd, target, timeout, pythonpath=None):
    """--collect-only -q 收集测试 id 列表（reference 端 hidden 清单与计数）。"""
    try:
        proc = sh(
            [python, "-m", "pytest", "--collect-only", "-q",
             "--continue-on-collection-errors", "-p", "no:cacheprovider",
             target],
            cwd=cwd, check=False, timeout=timeout, env=pytest_env(),
        )
    except subprocess.TimeoutExpired:
        return [], 0
    ids = [ln.strip() for ln in proc.stdout.splitlines() if "::" in ln]
    return ids, len(ids)


# ---------------------------------------------------------------------------
# 步骤 1：克隆钉扎
# ---------------------------------------------------------------------------

def repo_name(repo: str) -> str:
    tail = repo.rstrip("/").rsplit("/", 1)[-1]
    return re.sub(r"\.git$", "", tail) or "repo"


def is_url(repo: str) -> bool:
    return "://" in repo or repo.startswith("git@")


def ensure_repo(repo: str, ref: str | None, timeout: int):
    """克隆钉扎：返回 (clone_dir, pinned_commit)。缓存命中探测完整性：URL
    形态 rev-parse + 补代理配置；本地路径还须含源仓当前 HEAD（tmp 路径编号
    轮转会同键撞历史缓存）。残骸/陈旧删掉重克隆自愈（同
    run_swebench.repo_cache）。"""
    name = repo_name(repo)
    if is_url(repo):
        clone_dir = SANDBOX_BASE / "_repos" / name
    else:
        src = Path(repo).resolve()
        if not (src / ".git").is_dir() and not src.joinpath("HEAD").is_file():
            raise DeriveError(f"--repo 本地路径不是 git 仓库: {src}")
        # 目录名用路径摘要（进程内 hash() 随机化不可跨调用复现）
        tag = hashlib.md5(str(src).encode()).hexdigest()[:8]
        clone_dir = SANDBOX_BASE / "_local" / f"{name}-{tag}"
    if clone_dir.is_dir():
        probe = run_git(["rev-parse", "--git-dir"], clone_dir, check=False)
        stale = ""
        if probe.returncode == 0 and not is_url(repo):
            # 本地路径源内容可变（pytest tmp 编号轮转 / 原地重建）：同一
            # 路径摘要键可能命中历史缓存（上一代仓史），派生/钉扎检出拿到
            # 错代提交。缓存含源仓当前 HEAD 才算有效，缺失即陈旧 → 重克隆
            # 自愈（URL 缓存经 origin fetch 增量跟进，无此问题）。
            h = run_git(["rev-parse", "HEAD"], src, check=False).stdout.strip()
            if h and run_git(["cat-file", "-e", f"{h}^{{commit}}"],
                             clone_dir, check=False).returncode != 0:
                stale = h[:12]
        if probe.returncode == 0 and not stale:
            print(f"[clone] 缓存命中: {clone_dir}", file=sys.stderr)
            if is_url(repo):  # 历史缓存可能缺代理配置（惰性取块必需）
                proxy = resolve_proxy()
                run_git(["config", "http.proxy", proxy], clone_dir)
                run_git(["config", "https.proxy", proxy], clone_dir)
        else:  # 半成品残骸（clone 被强杀等）/ 陈旧缓存：删掉重克隆自愈
            if stale:
                print(f"[clone] 缓存陈旧（缺源仓 HEAD {stale}），重克隆: "
                      f"{clone_dir}", file=sys.stderr)
            else:
                print(f"[clone] 缓存残骸，重克隆: {clone_dir}", file=sys.stderr)
            shutil.rmtree(clone_dir, ignore_errors=True)
    if not clone_dir.is_dir():
        clone_dir.parent.mkdir(parents=True, exist_ok=True)
        if is_url(repo):
            proxy = resolve_proxy()
            cmd = ["git", "-c", f"http.proxy={proxy}", "-c",
                   f"https.proxy={proxy}", "clone", "--filter=blob:none",
                   repo, str(clone_dir)]
        else:
            if clone_dir.exists():
                shutil.rmtree(clone_dir, ignore_errors=True)
            cmd = ["git", "clone", str(Path(repo).resolve()), str(clone_dir)]
        print(f"[clone] {cmd[0]} … {repo} → {clone_dir}", file=sys.stderr)
        try:
            sh(cmd, timeout=timeout)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            raise InfraError(f"克隆失败（网络/代理/超时）: {e}") from e
        if is_url(repo):  # partial clone 补全钉扎 ref 所需对象
            # 代理持久化进仓配置：clone 后的惰性取块/后续 fetch 都从仓配置
            # 读代理（命令行 -c 不入配置，缺了会让旧提交检出失败）
            proxy = resolve_proxy()
            run_git(["config", "http.proxy", proxy], clone_dir)
            run_git(["config", "https.proxy", proxy], clone_dir)
            run_git(["fetch", "--filter=blob:none", "origin"], clone_dir,
                    timeout=timeout)
    if ref:
        r = run_git(["checkout", "-f", "--detach", ref], clone_dir, check=False)
        if r.returncode != 0:
            raise InfraError(f"钉扎 ref 不可解析（{ref}）: {r.stderr.strip()[-200:]}")
    elif is_url(repo):
        # 缓存命中的 HEAD 可能停在上次派生探测的随机提交上（probe 会移动
        # HEAD）：钉回克隆时的默认分支端点（本地引用，零网络），pin 跨
        # 运行稳定
        run_git(["checkout", "-f", "--detach", "origin/HEAD"], clone_dir)
    head = run_git(["rev-parse", "HEAD"], clone_dir).stdout.strip()
    return clone_dir, head


# ---------------------------------------------------------------------------
# 步骤 2：基线
# ---------------------------------------------------------------------------

def baseline(clone: Path, python: str, timeout: int, pythonpath=None,
             tests_root: str = ".") -> dict:
    """钉扎提交上全量测试基线：计数 + 坏文件名单（候选质量过滤器）。收集
    崩溃/超时 → infra（提示装配依赖后重试），不伪装成「0 任务判定不过」。"""
    try:
        proc = sh([python, "-m", "pytest", "-q", "--tb=no",
                   "--continue-on-collection-errors",
                   "-p", "no:cacheprovider", "--co", tests_root],
                  cwd=clone, check=False, timeout=timeout,
                  env=pytest_env(pythonpath))
    except subprocess.TimeoutExpired as e:
        raise InfraError(f"钉扎提交上测试收集超时（{timeout}s）: {e}") from e
    if proc.returncode != 0 and "collected" not in proc.stdout:
        raise InfraError(
            "钉扎提交上测试收集崩溃（依赖缺失/测试框架不兼容？）。请先装配"
            f"该仓库依赖后重试。pytest stderr 尾部: {proc.stderr.strip()[-300:]}"
        )
    run = run_pytest(python, clone, [tests_root], timeout, pythonpath)
    if run["failed"] == 0 and run["errors"] == 0 and not run["timeout"]:
        bad = None  # None = 全绿（不设文件级过滤）
    elif run["passed"] == 0 and run["failed"] == 0 and run["errors"] > 0:
        # 零通过零失败纯报错 = 环境装配破损（import 崩/生成模块缺失），
        # 探测必全灭，快速 infra 出仓并提示装配
        raise InfraError(
            "基线全灭（passed=0, errors>0）：目标仓测试环境装配破损（import "
            "错误/构建时生成模块缺失等）。请先装配该仓依赖（如 pip install "
            "-e <克隆>）后重试。pytest 输出尾部: " + run["out"][-300:])
    else:
        # 有失败/错误时复核失败文件名单（-v 行含文件路径）；超时按全量
        # 复核处理（超时轮的失败名单不完整，宁滥勿缺地全收）
        try:
            verbose = sh([python, "-m", "pytest", "-v", "--tb=no",
                          "--continue-on-collection-errors",
                          "-p", "no:cacheprovider", tests_root],
                         cwd=clone, check=False, timeout=timeout,
                         env=pytest_env(pythonpath))
        except subprocess.TimeoutExpired:
            verbose = type("P", (), {"stdout": ""})()
        bad = set()
        for ln in verbose.stdout.splitlines():
            ln = re.sub(r"\x1b\[[0-9;]*m", "", ln)  # pytest 会输出 ANSI 色码
            m = re.match(r"^(\S+?)::.*?\b(FAILED|ERROR)\b", ln)
            if m:
                bad.add(m.group(1))
                continue
            m = re.match(r"^(?:ERROR|FAILED)\s+(\S+\.py)$", ln)
            if m:  # 收集错误行（无 :: 形态）：ERROR tests/test_x.py
                bad.add(m.group(1))
    return {"passed": run["passed"], "failed": run["failed"],
            "errors": run["errors"], "timeout": run["timeout"],
            "bad_files": sorted(bad) if bad is not None else None}


# ---------------------------------------------------------------------------
# 步骤 3：单测反向依赖切片
# ---------------------------------------------------------------------------

def _import_top_names(content: str, test_path: str):
    """AST 解析仓内 import：返回绝对/相对 import 顶级名（含相对解析后的
    包路径前缀）。解析失败回退正则（历史 blob 语法漂移容错）。"""
    names = set()
    try:
        tree = ast.parse(content)
    except SyntaxError:
        for m in re.finditer(r"^\s*(?:from\s+([\.\w]+)\s+import|import\s+([\.\w, ]+))",
                             content, re.M):
            mod = m.group(1) or ""
            for part in (m.group(2) or "").split(","):
                names.add(part.strip().split(".")[0].lstrip("."))
            if mod:
                names.add(mod.lstrip("."))
        return names
    parts = Path(test_path).parent.parts
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level:  # 相对 import：按测试文件所在包向上解析
                base = parts[: len(parts) - (node.level - 1)] \
                    if len(parts) >= node.level else ()
                prefix = "/".join(base)
                names.add(f"{prefix}/{module.split('.')[0]}" if module
                          else f"{prefix}/" + "/".join(
                              a.name.split('.')[0] for a in node.names[:1]))
            elif module:
                names.add(module.split(".")[0])
    return names


def compute_slice(content: str, test_path: str, tree: list) -> set:
    """测试文件 → 仓内源码文件切片。映射：顶级名 → 仓内 <name>/、src/<name>/
    或 <name>.py 的全部文件；排除测试目录与测试文件自身。"""
    names = _import_top_names(content, test_path)
    t_segs = set(Path(test_path).parts)
    files = set()
    for n in names:
        cands = [f"{n}/", f"src/{n}/", f"{n}.py"]
        for f in tree:
            for c in cands:
                if f.startswith(c):
                    segs = set(Path(f).parts)
                    if segs & t_segs or Path(f).name.startswith("test_"):
                        continue  # 测试侧文件不进切片
                    files.add(f)
                    break
    return files


# ---------------------------------------------------------------------------
# 步骤 4：跨 commit 特性识别
# ---------------------------------------------------------------------------

def list_commits(clone: Path, max_commits: int) -> list:
    out = run_git(["rev-list", "--no-merges", "--max-count", str(max_commits),
                   "HEAD"], clone).stdout
    return [s for s in out.split() if s]  # rev-list 新→旧，调用方 reverse


def changed_files(clone: Path, sha: str) -> set:
    out = run_git(["diff-tree", "--no-commit-id", "--name-only", "-r",
                   sha], clone).stdout
    return {ln.strip() for ln in out.splitlines() if ln.strip()}


def parent_of(clone: Path, sha: str) -> str | None:
    r = run_git(["rev-parse", f"{sha}^"], clone, check=False)
    return r.stdout.strip() if r.returncode == 0 else None


def segments_for(commits: list, touched: dict, slice_of: dict,
                 test_path: str) -> list:
    """命中段识别：连续触及 slice(T)∪{T} 的提交区间（时间正序）。段过滤：
    ≥2 提交（D1）、触及 slice（真实代码变更，滤纯测试搬运）、触及 T。
    touched 为逐提交变更文件集（调用方一次性预计算，避免逐文件×逐提交
    重复 diff-tree）。返回段发现序（旧→新）的
    {"base", "commits", "start_idx", "end_idx"} 列表。"""
    sl = slice_of[test_path]
    segs, cur = [], None
    for i, sha in enumerate(commits):  # oldest → newest
        files = touched[sha]
        hit_t = test_path in files
        hit_s = bool(sl & files)
        if hit_t or hit_s:
            if cur is None:
                cur = {"commits": [], "start_idx": i, "hit_t": False,
                       "hit_s": False}
            cur["commits"].append(sha)
            cur["hit_t"] |= hit_t
            cur["hit_s"] |= hit_s
        elif cur is not None:
            cur["end_idx"] = i - 1
            segs.append(cur)
            cur = None
    if cur is not None:
        cur["end_idx"] = len(commits) - 1
        segs.append(cur)
    out = []
    for seg in segs:
        if not (seg["hit_t"] and seg["hit_s"]) or len(seg["commits"]) < 2:
            continue
        base = commits[seg["start_idx"] - 1] if seg["start_idx"] > 0 else None
        if base is None:
            continue
        out.append({"base": base, "commits": seg["commits"],
                    "start_idx": seg["start_idx"], "end_idx": seg["end_idx"]})
    return out


def added_test_names(clone: Path, base: str, ref: str, test_path: str) -> list:
    """段内新增测试名（函数级，仅供 task.md 描述与难度口径；判定始终是
    文件级三端语义）。历史 blob 语法漂移时回退正则。"""

    def names_at(commit):
        blob = read_blob(clone, commit, test_path)
        if blob is None:
            return set()
        content = blob.decode("utf-8", "replace")
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return set(re.findall(r"def\s+(test_\w+)", content))
        found = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and \
                    node.name.startswith("test_"):
                found.add(node.name)
            elif isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                            and sub.name.startswith("test_"):
                        found.add(f"{node.name}::{sub.name}")
        return found

    return sorted(names_at(ref) - names_at(base))


# ---------------------------------------------------------------------------
# 步骤 5：三端自洽探测（与 l2_validate.py 判定语义同构）
# ---------------------------------------------------------------------------

def checkout(clone: Path, sha: str):
    """钉扎检出。partial clone（blob:none）检出旧提交会触发惰性取块：缺代理
    配置时取块失败（clone 命令行 -c 不入仓配置）→ 带代理重试一次，仍败按
    infra 出仓（网络恢复后重跑即可续跑）。不 clean：目标仓的环境装配产物
    （如 hatch-vcs 生成的 _version.py）是 untracked，clean 会拆掉装配；
    滴漏面由 PYTHONDONTWRITEBYTECODE + no:cacheprovider 压住，tracked 文件
    由 checkout -f 保证与提交一致。"""
    try:
        run_git(["checkout", "-f", "--detach", sha], clone)
    except RuntimeError:
        proxy = resolve_proxy()
        r = run_git(["-c", f"http.proxy={proxy}", "-c",
                     f"https.proxy={proxy}", "checkout", "-f", "--detach",
                     sha], clone, check=False)
        if r.returncode != 0:
            raise InfraError(
                f"检出 {sha[:12]} 失败（惰性取块/代理不可达？）: "
                f"{r.stderr.strip()[-200:]}") from None


def drop_file(clone: Path, rel_path: str, content: bytes):
    p = clone / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)


def read_blob(clone: Path, commit: str, path: str) -> bytes | None:
    """git show 单 blob 原样字节（D2 抽取不改写的落盘基准；text 模式的
    stdout 经编码层会漂移，二进制安全读取必须走 byte 模式）。"""
    proc = subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=str(clone),
        capture_output=True, timeout=60,
    )
    return proc.stdout if proc.returncode == 0 else None


def _all_pass(step: dict) -> bool:
    return (not step["timeout"] and step["failed"] == 0
            and step["errors"] == 0 and step["passed"] > 0)


def pick_p2p(clone: Path, base: str, ref: str, test_path: str, tree_ref: list,
             python: str, timeout: int, budget: int, pythonpath=None):
    """P2P 兄弟文件选取：同测试目录、base↔reference 逐字节一致、含 ≥1 测试、
    两端全过。体积降序预排（代理覆盖面），取前 budget 个逐一探测。"""
    tdir = str(Path(test_path).parent)
    sibs = [f for f in tree_ref
            if f.startswith(tdir + "/") and f != test_path
            and Path(f).name.startswith("test_")
            and Path(f).name != "conftest.py"]
    ranked = []
    for s in sibs:
        b, r = read_blob(clone, base, s), read_blob(clone, ref, s)
        if b is not None and b == r:
            ranked.append((len(b), s))
    ranked.sort(reverse=True)
    for _, s in ranked[:budget]:
        content = read_blob(clone, ref, s)
        checkout(clone, base)
        drop_file(clone, s, content)
        at_base = run_pytest(python, clone, [s], timeout, pythonpath)
        checkout(clone, ref)
        at_ref = run_pytest(python, clone, [s], timeout, pythonpath)
        if _all_pass(at_base) and _all_pass(at_ref):
            return s, content, {"base": at_base, "reference": at_ref}
    return None


def probe_candidate(clone: Path, base: str, ref: str, test_path: str,
                    hidden_bytes: bytes, python: str, timeout: int,
                    p2p_budget: int, tree_ref: list, pythonpath=None):
    """三端探测。返回 (task_meta_p2p 部分, detail) 或 None（不自洽）。"""
    p2p = pick_p2p(clone, base, ref, test_path, tree_ref, python, timeout,
                   p2p_budget, pythonpath)
    if p2p is None:
        return None, {"reason": "no-stable-p2p-sibling"}
    p2p_path, p2p_bytes, p2p_detail = p2p
    # base 端：hidden@reference 放回（test_patch 语义），P2P 同步放回
    checkout(clone, base)
    drop_file(clone, test_path, hidden_bytes)
    drop_file(clone, p2p_path, p2p_bytes)
    hidden_at_base = run_pytest(python, clone, [test_path], timeout, pythonpath)
    p2p_at_base = p2p_detail["base"]
    # reference 端：checkout 后两文件天然为 reference 内容，无需放回
    checkout(clone, ref)
    hidden_at_ref = run_pytest(python, clone, [test_path], timeout, pythonpath)
    p2p_at_ref = p2p_detail["reference"]
    base_fail = (not hidden_at_base["timeout"]) and \
        (hidden_at_base["failed"] + hidden_at_base["errors"] >= 1)
    ref_pass = _all_pass(hidden_at_ref)
    detail = {"hidden_base": hidden_at_base, "hidden_reference": hidden_at_ref,
              "p2p_base": p2p_at_base, "p2p_reference": p2p_at_ref,
              "base_fail": base_fail, "reference_pass": ref_pass}
    if not (base_fail and ref_pass and _all_pass(p2p_at_ref)
            and _all_pass(p2p_at_base)):
        return None, detail
    return {"p2p_test_path": p2p_path, "p2p_test_count": p2p_at_ref["passed"]}, detail


# ---------------------------------------------------------------------------
# 步骤 6：任务包落盘
# ---------------------------------------------------------------------------

def encode_meta(meta: dict) -> str:
    return f"{META_BEGIN}\n{json.dumps(meta, ensure_ascii=False, indent=2)}\n{META_END}"


def parse_meta(text: str) -> dict:
    """task.md 内嵌 meta 块解析（l2_validate.py 亦消费此函数）。"""
    i = text.find(META_BEGIN)
    j = text.find(META_END, i)
    if i < 0 or j < 0:
        raise DeriveError("task.md 缺少 l2-task-meta 块（机器可读锚点）")
    try:
        meta = json.loads(text[i + len(META_BEGIN):j].strip())
    except ValueError as e:
        raise DeriveError(f"l2-task-meta 块不是合法 JSON: {e}") from e
    need = ("task_id", "repo", "base_commit", "reference_commit",
            "hidden_test_path", "p2p_test_path", "family")
    missing = [k for k in need if not meta.get(k)]
    if missing:
        raise DeriveError(f"l2-task-meta 缺少必需键: {', '.join(missing)}")
    return meta


def render_task_md(meta: dict, added: list, slice_files: list) -> str:
    """实现无关描述（T1.2）：目标行为由测试名定义（函数名以外的实现细节不
    引用），模块级影响范围，提交锚点与运行说明。"""
    shown = added[:6]
    more = f"（另有 {len(added) - len(shown)} 条未列出）" if len(added) > len(shown) else ""
    tests_bullet = "\n".join(f"- `{t}`" for t in shown) or "-（测试名解析为空：见 hidden_tests.py）"
    slice_bullet = "\n".join(f"- `{p}`" for p in slice_files[:8]) or \
        "-（依赖切片为空：影响范围以测试为准）"
    return f"""# {meta['task_id']}：{meta['family']} 特性任务（{meta['repo_name']}）

## 背景

仓库 `{meta['repo']}`（钉扎于 {meta['pinned_commit']}）在 **base_commit**
`{meta['base_commit']}` 状态下缺少一组可观察行为。你的任务：在 base 状态上
实现这些行为，使 hidden 测试全部通过、既有测试零回归。

## 目标行为

由 hidden 测试定义（下列测试在 base 上失败、在 reference_commit 上全部通
过；共 {meta['hidden_test_count']} 条）：

{tests_bullet}
{more}

## 影响范围（单测反向依赖切片）

{slice_bullet}

## 运行说明（判定协议）

1. 判定基址为 base_commit 工作树；
2. 将任务包 `hidden_tests.py` 原样放回 `{meta['hidden_test_path']}`，
   `p2p_tests.py` 原样放回 `{meta['p2p_test_path']}`；
3. F2P：`python -m pytest {meta['hidden_test_path']} -q` 全部通过；
4. P2P：`python -m pytest {meta['p2p_test_path']} -q` 在实现前后均零回归
   （本任务 P2P 文件在 base↔reference 间逐字节一致）。

## 提交锚点

- base_commit: `{meta['base_commit']}`
- reference_commit: `{meta['reference_commit']}`（特性跨度 {meta['span_commits']} 个提交）
- family: {meta['family']}（{meta['family_source']}）

{encode_meta(meta)}
"""


def next_task_id(out_dir: Path, start: int | None):
    """下一个任务 id。start=None 时扫 out 目录取最大已用号续号；
    start 为显式起始序号（下一个可用号）。返回 (task_id, 已用号)。"""
    if start is None:
        n = 0
        if out_dir.is_dir():
            for d in out_dir.iterdir():
                m = re.fullmatch(r"l2a-(\d+)", d.name)
                if m:
                    n = max(n, int(m.group(1)))
    else:
        n = start - 1
    # 第二返回值 = 下一次调用的 start（比本次 id 大 1），不能回喂本 id
    # （否则 next_task_id(start=16) 恒返 16 死循环，多包覆写同目录）
    return f"l2a-{n + 1:02d}", n + 2


def merge_manifest(manifest_path: Path, entries: list):
    data = {"spec": "add-l2-featurebench-derivation", "generated_at": utc_now(),
            "generator": "evaluation/l2_derive.py --manifest（初稿；终稿由"
                          " l2_validate.py --update-manifest 仅含 valid 任务重建）",
            "tasks": [], "valid_count": 0}
    if manifest_path.is_file():
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise DeriveError(f"manifest 损坏（{manifest_path}）: {e}")
    tasks = {t["task_id"]: t for t in data.get("tasks", []) if
             isinstance(t, dict) and t.get("task_id")}
    for e in entries:
        tasks[e["task_id"]] = e
    ordered = [tasks[k] for k in sorted(tasks)]
    data["tasks"] = ordered
    data["valid_count"] = len(ordered)
    data["generated_at"] = utc_now()
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def derive(args) -> dict:
    clone, pinned = ensure_repo(args.repo, args.ref, args.timeout * 3)
    name = repo_name(args.repo)
    print(f"[pin] {name} @ {pinned[:12]}", file=sys.stderr)
    srcpath = (clone / args.src_subdir) if args.src_subdir else None
    tests_root = args.tests_subdir or "."

    base_info = baseline(clone, args.python, args.timeout, srcpath, tests_root)
    known_bad = base_info["bad_files"] or set()
    print(f"[baseline] passed={base_info['passed']} failed={base_info['failed']}"
          f" errors={base_info['errors']}", file=sys.stderr)

    commits = list(reversed(list_commits(clone, args.max_commits)))
    idx = {sha: i for i, sha in enumerate(commits)}
    touched = {sha: changed_files(clone, sha) for sha in commits}
    tree_ref = run_git(["ls-tree", "-r", "--name-only", pinned],
                       clone).stdout.splitlines()
    tprefix = "" if args.tests_subdir is None else args.tests_subdir.rstrip("/") + "/"
    test_files = [f for f in tree_ref
                  if f.endswith(".py") and Path(f).name.startswith("test_")
                  and f.startswith(tprefix)]
    slice_of = {}
    for t in test_files:
        content = read_blob(clone, pinned, t)
        if content is not None:
            slice_of[t] = compute_slice(content.decode("utf-8", "replace"),
                                        t, tree_ref)

    exclude = {e.strip() for e in (args.exclude_file or "").split(",") if e.strip()}
    candidates = []  # (seg, test_path) 段尾新→旧、同段内文件名序
    for t in sorted(test_files):
        if t in exclude or t not in slice_of:
            continue
        if known_bad and t in known_bad:
            continue  # 基线坏文件名单：当前就跑不绿的测试不做候选
        segs = segments_for(commits, touched, slice_of, t)
        for seg in segs[-max(1, args.max_per_file):]:  # 最新优先，段数限额
            candidates.append((seg, t))
    candidates.sort(key=lambda c: (c[0]["end_idx"], c[1]), reverse=True)
    print(f"[scan] 窗口 {len(commits)} 提交 / 候选段 {len(candidates)}"
          f" / 测试文件 {len(test_files)}", file=sys.stderr)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    # 续跑防重：已落盘任务包的 (hidden_test_path, base, ref) 锚点集合——
    # 长派生被杀后重跑时同候选直接跳过；--limit 是本轮产出上限（跨仓库
    # 多轮派生时各轮独立配额），防重只作用于锚点维度
    existing = set()
    for d in sorted(out_dir.iterdir()) if out_dir.is_dir() else []:
        try:
            m = parse_meta((d / "task.md").read_text(encoding="utf-8"))
            existing.add((m["hidden_test_path"], m["base_commit"],
                          m["reference_commit"]))
        except (OSError, KeyError, DeriveError):
            continue
    quota = args.limit
    derived, attempts, rejections = [], 0, []
    used_ids = set()  # (test_path, ref) 去重：同文件同锚点只出一个任务
    for seg, t in candidates:
        if len(derived) >= quota:
            break
        if (t, seg["commits"][-1]) in used_ids:
            continue
        used_ids.add((t, seg["commits"][-1]))
        # reference 向后扫描：段尾起最多 forward_extra 个后续提交
        window_end = min(len(commits), seg["end_idx"] + args.forward_extra + 1)
        for ri in range(seg["end_idx"], window_end):
            ref = commits[ri]
            if (t, seg["base"], ref) in existing:
                continue  # 已派生过：续跑跳过
            if len(derived) >= quota:
                break
            attempts += 1
            hidden = read_blob(clone, ref, t)
            if hidden is None:
                continue
            span = ri - idx[seg["base"]] + 1
            if span < 2:  # D1：任务粒度跨 ≥2 commit
                continue
            if len(derived) >= quota:
                break
            added = added_test_names(clone, seg["base"], ref, t)
            if not added and t in touched[ref]:
                continue  # 无新增测试的纯搬运不算特性任务
            print(f"[probe] {t} base={seg['base'][:10]} ref={ref[:10]}",
                  file=sys.stderr)
            tree_at_ref = run_git(["ls-tree", "-r", "--name-only", ref],
                                  clone).stdout.splitlines()
            p2p_part, detail = probe_candidate(
                clone, seg["base"], ref, t, hidden, args.python, args.timeout,
                args.p2p_budget, tree_at_ref, srcpath)
            if p2p_part is None:
                rejections.append({"test_file": t, "base": seg["base"],
                                   "reference": ref, "reason":
                                       detail.get("reason", "not-self-consistent")})
                continue
            task_id, args.task_id_start = next_task_id(
                out_dir, args.task_id_start)
            hidden_ids, hidden_count = collect_tests(
                args.python, clone, t, args.timeout, srcpath)
            top_pkgs = {Path(p).parts[0] for p in slice_of[t]}
            family = args.family or (
                "cross-module" if len(top_pkgs) >= 2 else "library")
            meta = {
                "task_id": task_id, "repo": args.repo, "repo_name": name,
                "ref": args.ref or "HEAD", "pinned_commit": pinned,
                "base_commit": seg["base"], "reference_commit": ref,
                "span_commits": span,
                "hidden_test_path": t, "p2p_test_path": p2p_part["p2p_test_path"],
                "hidden_test_count": hidden_count or len(added),
                "p2p_test_count": p2p_part["p2p_test_count"],
                "hidden_test_ids": hidden_ids,
                "added_tests": added, "slice_files": sorted(slice_of[t]),
                "family": family,
                "family_source": "operator" if args.family else "auto",
                "difficulty": difficulty_of(hidden_count or len(added)),
                "derived_at": utc_now(),
                "deriver": "evaluation/l2_derive.py",
            }
            tdir = out_dir / task_id
            tdir.mkdir(parents=True, exist_ok=True)
            (tdir / "hidden_tests.py").write_bytes(hidden)
            (tdir / "p2p_tests.py").write_bytes(
                read_blob(clone, ref, p2p_part["p2p_test_path"]))
            (tdir / "task.md").write_text(
                render_task_md(meta, added, sorted(slice_of[t])),
                encoding="utf-8")
            derived.append(meta)
            print(f"[derive] {task_id}: {t} "
                  f"(hidden={meta['hidden_test_count']}, "
                  f"p2p={meta['p2p_test_count']}, family={family})",
                  file=sys.stderr)

    if args.manifest and derived:
        merge_manifest(Path(args.manifest), [
            {"task_id": m["task_id"], "repo": m["repo"], "repo_name": m["repo_name"],
             "family": m["family"], "family_source": m["family_source"],
             "difficulty": m["difficulty"], "base_commit": m["base_commit"],
             "reference_commit": m["reference_commit"],
             "span_commits": m["span_commits"],
             "hidden_test_path": m["hidden_test_path"],
             "p2p_test_path": m["p2p_test_path"],
             "hidden_test_count": m["hidden_test_count"],
             "p2p_test_count": m["p2p_test_count"],
             "derived_at": m["derived_at"]}
            for m in derived])

    return {"repo": args.repo, "repo_name": name, "pinned_commit": pinned,
            "baseline": base_info, "scanned_commits": len(commits),
            "candidate_segments": len(candidates), "probe_attempts": attempts,
            "derived": [m["task_id"] for m in derived], "rejections": rejections[:20],
            "rejected_count": len(rejections)}


def selfcheck(args) -> dict:
    """--validate：环境自检（git / pytest / 代理配置可解析 / out 可写）。"""
    checks = {}
    checks["git"] = sh(["git", "--version"], check=False,
                       timeout=15).returncode == 0
    checks["pytest"] = sh([sys.executable, "-m", "pytest", "--version"],
                          check=False, timeout=30).returncode == 0
    checks["proxy_config"] = bool(resolve_proxy())
    out = Path(args.out) if args.out else DEFAULT_OUT
    try:
        out.mkdir(parents=True, exist_ok=True)
        checks["out_writable"] = out.is_dir() and os.access(out, os.W_OK)
    except OSError:
        checks["out_writable"] = False
    return checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="L2 特性任务自动派生器（FeatureBench 式）")
    ap.add_argument("--repo", help="上游仓库 URL 或本地 git 路径")
    ap.add_argument("--ref", default=None, help="钉扎分支/提交（缺省 clone HEAD）")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="任务包输出目录")
    ap.add_argument("--family", default=None, choices=FAMILIES,
                    help="族标签（缺省自动：切片跨 ≥2 顶层包 → cross-module）")
    ap.add_argument("--limit", type=int, default=10, help="本次最多派生任务数")
    ap.add_argument("--max-commits", type=int, default=400,
                    help="历史扫描窗口（提交数，自 HEAD 向回溯）")
    ap.add_argument("--forward-extra", type=int, default=3,
                    help="reference 自段尾向后扫描的额外提交数")
    ap.add_argument("--max-per-file", type=int, default=1,
                    help="每测试文件最多取几个段")
    ap.add_argument("--p2p-budget", type=int, default=4,
                    help="P2P 兄弟候选探测预算")
    ap.add_argument("--timeout", type=int, default=120,
                    help="单次 pytest / 克隆 硬超时（秒）")
    ap.add_argument("--python", default=sys.executable,
                    help="运行目标仓测试的解释器")
    ap.add_argument("--src-subdir", default=None,
                    help="src-layout 仓的源码子目录（注入 PYTHONPATH 使历史"
                         "工作树优先于已安装包，如 src）")
    ap.add_argument("--tests-subdir", default=None,
                    help="测试根目录（缺省整仓；目标仓根还有其它依赖未装"
                         "插件的 conftest 目录时限定如 tests）")
    ap.add_argument("--manifest", default=None,
                    help="manifest 路径（提供则合并派生任务初稿）")
    ap.add_argument("--task-id-start", type=int, default=None,
                    help="任务 id 起始序号（缺省自动扫描 out 目录续号）")
    ap.add_argument("--exclude-file", default="",
                    help="逗号分隔的测试文件排除清单")
    ap.add_argument("--validate", action="store_true", help="环境自检模式")
    args = ap.parse_args(argv)

    if args.validate:
        checks = selfcheck(args)
        print(json.dumps({"validate": "ok" if all(checks.values()) else "failed",
                          "checks": checks}, ensure_ascii=False))
        return 0 if all(checks.values()) else 1
    if not args.repo:
        ap.error("--repo 缺失（或用 --validate 做环境自检）")

    try:
        summary = derive(args)
    except DeriveError as e:
        print(f"基架错误: {e}", file=sys.stderr)
        return 1
    except InfraError as e:
        print(f"infra 失败: {e}", file=sys.stderr)
        return 2
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["derived"] else 3


if __name__ == "__main__":
    sys.exit(main())
