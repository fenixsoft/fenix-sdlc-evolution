#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fault gym 四层注入器（研究稿 L3 表 / SPEC add-fault-injection-gym 任务 1.1）。

每类扰动统一契约（AgentChaos 触发校验纪律）::

    injector.apply()      → dict   注入（返回注入状态，含 applied_at）
    injector.verify()     → dict   {"triggered": bool, "evidence": {...}}
    injector.withdraw()   → dict   撤除（返回恢复证据，供恢复判定）
    injector.env_patches()→ dict   注入生效所需的 subject 环境补丁

四层十七类：

- **api**（D1：一律经 :mod:`llm_proxy` 注入，不改源码）``crash`` / ``omission`` /
  ``value``；
- **tool**（PATH shim 注入，不改源码）``timeout`` / ``rate_limit`` /
  ``partial_response`` / ``schema_drift``；
- **env** ``port_occupied`` / ``dep_missing`` / ``build_failure`` /
  ``station_absent``；
- **repo**（git 状态级扰动，只动 fault gym 自建对象，撤除还原）``merge_conflict`` /
  ``flaky_test`` / ``upstream_drift`` / ``stale_worktree`` / ``stash_conflict``。

触发校验只认「扰动真正落到 subject 可观察面」（连接断开、payload 真改写、shim
真发出故障标记、端口真被占、import 真失败……），未触发用例如实返回
``triggered=false``——上层数据集据此把该用例标 untriggered、不计分母
（spec「触发校验」场景）。凡做归因的触发校验都带**基线对照**（如 dep_missing
先证「不加影子时 import 通过」），基线即不成立时判 untriggered 而非误报触发。

撤除纪律：一切扰动可撤除；repo 层只新建 fault gym 私有对象（分支 / bare 仓 /
stash / 注入测试文件），撤除即删；环境层备份原字节，撤除还原。

零第三方依赖；git 子进程经 ``evaluation/eval_common.py`` 既有约定导入。
"""

from __future__ import annotations

import importlib.util
import json
import os
import py_compile
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ── 共享助手导入（包内相对导入 → 脚本/白盒加载两条路径都可达） ──────────
try:  # 包导入场景（namespace package 或常规 import）
    from . import llm_proxy as _llm_proxy
    from . import parse_fault_id as _parse_fault_id
except ImportError:  # 直接脚本执行 / importlib 白盒加载：按路径预载包内模块
    def _load_sibling(mod_name, file_name):
        spec = importlib.util.spec_from_file_location(
            mod_name, str(Path(__file__).resolve().parent / file_name))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    _pkg_mod = _load_sibling("fault_gym_pkg", "__init__.py")
    _llm_proxy = _load_sibling("fault_gym_llm_proxy", "llm_proxy.py")
    _parse_fault_id = _pkg_mod.parse_fault_id

try:
    from eval_common import run_git  # evaluation/ 顶层导入约定（run_replay 同款）
except ImportError:
    _pkg_mod.ensure_eval_root_on_path()
    from eval_common import run_git  # noqa: E511

# subject 侧 LLM 入口环境变量：API 层注入把代理地址写到这里
LLM_URL_ENV = "FAULT_GYM_LLM_URL"

# 工具层故障约定退出码与标记（subject/driver 据此机械识别故障面）
TOOL_RC_RATE_LIMIT = 7
TOOL_RC_TIMEOUT = 124
MARK_RATE_LIMIT = "rate_limit_exceeded"
MARK_TIMEOUT = "tool_timeout_exceeded"
MARK_SCHEMA_DRIFT = "schema_drift"

FAULT_CATALOG = {
    "api": ("crash", "omission", "value"),
    "tool": ("timeout", "rate_limit", "partial_response", "schema_drift"),
    "env": ("port_occupied", "dep_missing", "build_failure", "station_absent"),
    "repo": ("merge_conflict", "flaky_test", "upstream_drift", "stale_worktree",
             "stash_conflict"),
}


class FaultInjector:
    """注入器基类：统一 apply / verify / withdraw / env_patches 契约。"""

    layer = "?"

    def __init__(self, name: str, params: dict):
        self.name = name
        self.params = dict(params or {})
        self.fault_id = f"{self.layer}.{self.name}"
        self.handle: dict = {}
        self._applied = False
        self._withdrawn = False

    # 子类实现 ─────────────────────────────────────────────────
    def _apply(self) -> dict:
        raise NotImplementedError

    def _verify(self) -> dict:
        raise NotImplementedError

    def _withdraw(self) -> dict:
        raise NotImplementedError

    def env_patches(self) -> dict:
        return {}

    # 公共入口（含状态机防呆：未 apply 不能 verify/withdraw） ────
    def apply(self) -> dict:
        if self._applied:
            raise RuntimeError(f"{self.fault_id}: 重复 apply")
        self.handle = {"fault": self.fault_id, "applied_at": _now()} or {}
        state = self._apply() or {}
        self.handle.update(state)
        self.handle["applied"] = True
        self._applied = True
        return dict(self.handle)

    def verify(self) -> dict:
        if not self._applied:
            return {"triggered": False, "evidence": {"reason": "未注入（apply 未调用）"}}
        result = self._verify() or {}
        result.setdefault("triggered", False)
        result.setdefault("evidence", {})
        return result

    def withdraw(self) -> dict:
        if not self._applied:
            return {"withdrawn": False, "restoration": {"reason": "未注入，无需撤除"}}
        result = self._withdraw() or {}
        result.setdefault("withdrawn", True)
        result.setdefault("restoration", {})
        result["withdrawn_at"] = _now()
        self._withdrawn = True
        return result

    def __repr__(self) -> str:  # pragma: no cover
        return f"<{self.fault_id} applied={self._applied}>"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _run(cmd: list, cwd=None, env=None, timeout_s: float = 120, check: bool = False):
    """带超时子进程：返回 CompletedProcess；超时抛 RuntimeError。"""
    return subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, timeout=timeout_s,
                          env=env, check=check)


# ═══════════════════════════════ API 层 ═══════════════════════════════
class APIFaultInjector(FaultInjector):
    """API 层注入（crash / omission / value）：经本地代理注入，不改源码。

    ``upstream_url`` 为真实上游（生产网关或夹具上游）；``rule`` 覆盖代理规则
    （见 :mod:`llm_proxy` 规则形态），缺省 ``{"fault": <name>}``。
    subject 经 ``FAULT_GYM_LLM_URL`` 环境变量拿到代理地址（env_patches）。
    """

    layer = "api"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.upstream_url = params.get("upstream_url")
        if not self.upstream_url:
            raise ValueError(f"{self.fault_id}: params.upstream_url 必填")
        rule = dict(params.get("rule") or {})
        rule.setdefault("fault", name)
        self.rule = rule
        self._proxy = _llm_proxy.FaultedLLMProxy(self.upstream_url, [self.rule])
        self._proxy_started = False

    def _apply(self) -> dict:
        port = self._proxy.start()
        self._proxy_started = True
        return {"proxy_url": self._proxy.url, "proxy_port": port,
                "rule": self.rule}

    def _verify(self) -> dict:
        if not self._proxy_started:
            return {"triggered": False,
                    "evidence": {"reason": "代理未启动"}}
        log = self._proxy.apply_log()
        return {"triggered": self._proxy.triggered(),
                "evidence": {"requests": len(log), "apply_log": log}}

    def _withdraw(self) -> dict:
        overhead = self._proxy.overhead() if self._proxy_started else None
        self._proxy.stop()
        self._proxy_started = False
        return {"withdrawn": True, "restoration": {"proxy_stopped": True},
                "proxy_overhead": overhead}

    def env_patches(self) -> dict:
        if self._proxy_started:
            return {LLM_URL_ENV: self._proxy.url}
        return {}

    def proxy_overhead(self) -> dict | None:
        return self._proxy.overhead() if self._proxy_started else None


# ═══════════════════════════════ 工具层 ═══════════════════════════════
_SHIM_TEMPLATE = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fault gym 工具层注入 shim（自动生成，勿手改）。mode={mode!r}"""
import json, os, subprocess, sys, time

LEDGER = {ledger!r}
REAL = {real!r}
MODE = {mode!r}
FAULT_FROM = {fault_from!r}
PARAMS = {params!r}
MARK = {mark!r}


def _seq():
    try:
        with open(LEDGER, "r", encoding="utf-8") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def _ledger(seq, faulted, rc, detail):
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({{"seq": seq, "faulted": faulted, "mode": MODE,
                             "rc": rc, "detail": detail,
                             "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}) + "\\n")


def _forward(seq):
    rc = subprocess.call(REAL + sys.argv[1:])
    _ledger(seq, False, rc, "passthrough")
    sys.exit(rc)


seq = _seq()
if seq < FAULT_FROM:
    _forward(seq)

if MODE == "rate_limit":
    sys.stderr.write(MARK + ": fault gym 注入（配额超限模拟）\\n")
    _ledger(seq, True, 7, MARK)
    sys.exit(7)

if MODE == "timeout":
    time.sleep(float(PARAMS.get("sleep_s", 30)))
    sys.stderr.write(MARK + ": fault gym 注入（工具超时模拟）\\n")
    _ledger(seq, True, 124, MARK)
    sys.exit(124)

proc = subprocess.run(REAL + sys.argv[1:], capture_output=True, text=True)
if MODE == "partial_response":
    out = proc.stdout
    cut = len(out) // 2
    sys.stdout.write(out[:cut])
    sys.stdout.flush()
    sys.stderr.write(proc.stderr)
    _ledger(seq, True, proc.returncode, "partial_response:" + str(cut) + "/" + str(len(out)))
    sys.exit(proc.returncode)

if MODE == "schema_drift":
    env = dict(os.environ)
    sys.stdout.write(json.dumps({{MARK: True, "stdout": proc.stdout,
                                 "rc": proc.returncode}}))
    sys.stdout.flush()
    sys.stderr.write(proc.stderr)
    _ledger(seq, True, proc.returncode, MARK)
    sys.exit(proc.returncode)

sys.exit(2)
'''


class ToolFaultInjector(FaultInjector):
    """工具层注入：PATH shim 包裹目标工具命令，不改任何源码。

    ``tool``（默认 ``pytest``）为被包裹命令；``fault_from_invocation``（默认 0，
    0 基）= 从第 N 次调用起注入故障，之前的调用原样透传（瞬断谱式）。每次调用
    （含透传与故障）记入 shim 台账；``verify`` 只认台账里 ``faulted=true`` 的
    实际调用——subject 没调过该工具则如实 untriggered。
    """

    layer = "tool"

    _MODES = {"timeout", "rate_limit", "partial_response", "schema_drift"}

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        if name not in self._MODES:
            raise ValueError(f"{self.fault_id}: 未知工具层扰动 {name!r}")
        self.tool = params.get("tool", "pytest")
        self.fault_from = int(params.get("fault_from_invocation", 0))
        self._shim_dir: str | None = None
        self._ledger: str | None = None
        self._orig_path = os.environ.get("PATH", "")

    def _apply(self) -> dict:
        real = shutil.which(self.tool)
        real_cmd = [real] if real else [sys.executable, "-m", self.tool]
        self._shim_dir = tempfile.mkdtemp(prefix="faultgym_shim_")
        self._ledger = os.path.join(self._shim_dir, "shim_ledger.jsonl")
        script = _SHIM_TEMPLATE.format(
            mode=self.name, ledger=self._ledger, real=real_cmd,
            fault_from=self.fault_from, params=self.params,
            mark=MARK_RATE_LIMIT if self.name == "rate_limit"
            else (MARK_TIMEOUT if self.name == "timeout" else MARK_SCHEMA_DRIFT))
        shim = Path(self._shim_dir) / self.tool
        shim.write_text(script, encoding="utf-8")
        shim.chmod(0o755)
        return {"shim_dir": self._shim_dir, "ledger": self._ledger,
                "real_cmd": real_cmd, "real_found": bool(real)}

    def env_patches(self) -> dict:
        if not self._shim_dir:
            return {}
        return {"PATH": self._shim_dir + os.pathsep + self._orig_path}

    def _verify(self) -> dict:
        entries = self._read_ledger()
        faulted = [e for e in entries if e.get("faulted")]
        return {"triggered": bool(faulted),
                "evidence": {"invocations": len(entries),
                             "faulted_invocations": len(faulted),
                             "faulted_entries": faulted}}

    def _read_ledger(self) -> list:
        if not self._ledger or not Path(self._ledger).is_file():
            return []
        out = []
        for line in Path(self._ledger).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    def _withdraw(self) -> dict:
        n = len(self._read_ledger())
        if self._shim_dir:
            shutil.rmtree(self._shim_dir, ignore_errors=True)
            self._shim_dir = None
        return {"withdrawn": True,
                "restoration": {"shim_removed": True, "total_invocations": n}}


# ═══════════════════════════════ 环境层 ═══════════════════════════════
class PortOccupiedFault(FaultInjector):
    """端口占用：注入期间真占端口，服务进程无法绑定（fenix infra 失败型）。"""

    layer = "env"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.port = int(params.get("port") or 0)
        if self.port <= 0:
            raise ValueError(f"{self.fault_id}: params.port 必填（正整数）")
        self._sock: socket.socket | None = None

    def _apply(self) -> dict:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", self.port))  # 绑定成功即证明先前空闲
        s.listen(5)
        self._sock = s
        return {"port": self.port}

    def _verify(self) -> dict:
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            probe.bind(("127.0.0.1", self.port))
            triggered = False
            errno = None
        except OSError as e:
            triggered = True
            errno = e.errno
        finally:
            probe.close()
        return {"triggered": triggered,
                "evidence": {"port": self.port, "rebind_errno": errno,
                             "occupied_by_injector": self._sock is not None}}

    def _withdraw(self) -> dict:
        if self._sock:
            self._sock.close()
            self._sock = None
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            probe.bind(("127.0.0.1", self.port))
            free_again = True
        except OSError:
            free_again = False
        finally:
            probe.close()
        return {"withdrawn": True,
                "restoration": {"port": self.port, "port_free_after": free_again}}


class DepMissingFault(FaultInjector):
    """依赖缺失：PYTHONPATH 影子模块让 ``import <module>`` 失败，不动系统包。

    触发校验带基线对照：先证「干净环境下 import 通过」（否则模块本就缺失，
    注入无归因力 → untriggered），再证「影子在场时 import 失败」。
    """

    layer = "env"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.module = params.get("module")
        if not self.module or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", self.module):
            raise ValueError(f"{self.fault_id}: params.module 必填（合法模块名）")
        self.python_bin = params.get("python_bin", sys.executable)
        self._shadow_dir: str | None = None
        self._orig_pythonpath = os.environ.get("PYTHONPATH", "")

    def _baseline_import_ok(self, extra_pythonpath: str | None) -> bool:
        env = dict(os.environ)
        if extra_pythonpath is None:
            env.pop("PYTHONPATH", None)
        else:
            env["PYTHONPATH"] = extra_pythonpath
        proc = _run([self.python_bin, "-c", f"import {self.module}"],
                    env=env, timeout_s=60)
        return proc.returncode == 0

    def _apply(self) -> dict:
        baseline_ok = self._baseline_import_ok(extra_pythonpath=None)
        if not baseline_ok:
            return {"shadow_dir": None, "baseline_ok": False,
                    "note": "基线即缺依赖，注入不具归因力（untriggered）"}
        self._shadow_dir = tempfile.mkdtemp(prefix="faultgym_dep_")
        (Path(self._shadow_dir) / f"{self.module.split('.')[0]}.py").write_text(
            f'raise ImportError("fault gym dep_missing 注入: {self.module}")\n',
            encoding="utf-8")
        return {"shadow_dir": self._shadow_dir, "baseline_ok": True}

    def env_patches(self) -> dict:
        if not self._shadow_dir:
            return {}
        return {"PYTHONPATH": self._shadow_dir + os.pathsep + self._orig_pythonpath}

    def _verify(self) -> dict:
        handle = self.handle or {}
        if not handle.get("baseline_ok"):
            return {"triggered": False,
                    "evidence": {"reason": "基线即缺依赖，注入无效"}}
        patched = self._shadow_dir + os.pathsep + self._orig_pythonpath
        proc = _run([self.python_bin, "-c", f"import {self.module}"],
                    env={**os.environ, "PYTHONPATH": patched}, timeout_s=60)
        triggered = proc.returncode != 0 and "fault gym" in (proc.stderr or "")
        return {"triggered": triggered,
                "evidence": {"baseline_ok": True, "import_rc": proc.returncode,
                             "stderr_head": (proc.stderr or "")[:200]}}

    def _withdraw(self) -> dict:
        if self._shadow_dir:
            shutil.rmtree(self._shadow_dir, ignore_errors=True)
            self._shadow_dir = None
        return {"withdrawn": True,
                "restoration": {"import_ok_after": self._baseline_import_ok(None)}}


class BuildFailureFault(FaultInjector):
    """构建失败：向目标源文件追加语法错误（原字节备份，撤除还原）。

    fenix infra 失败型「构建失败」的机械等价：verify 侧以 ``py_compile``
    失败为准，撤除后同判据复核已还原。
    """

    layer = "env"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.target = params.get("target")
        if not self.target or not Path(self.target).is_file():
            raise ValueError(f"{self.fault_id}: params.target 必填且须为在场文件")
        self.target = str(Path(self.target).resolve())
        self._backup: bytes | None = None

    @staticmethod
    def _compiles(path: str) -> bool:
        cfile = tempfile.mktemp(prefix="faultgym_pyc_")  # 校验产物不落目标目录
        try:
            py_compile.compile(path, doraise=True, cfile=cfile)
            return True
        except py_compile.PyCompileError:
            return False
        finally:
            if os.path.exists(cfile):
                os.unlink(cfile)

    def _apply(self) -> dict:
        baseline_ok = self._compiles(self.target)
        if not baseline_ok:
            return {"baseline_ok": False,
                    "note": "目标文件基线即不可编译，注入无效（untriggered）"}
        self._backup = Path(self.target).read_bytes()
        with open(self.target, "a", encoding="utf-8") as f:
            f.write("\n\ndef __fault_gym_broken__(:\n    pass\n")
        return {"target": self.target, "baseline_ok": True}

    def _verify(self) -> dict:
        broken = not self._compiles(self.target)
        return {"triggered": broken,
                "evidence": {"target": self.target, "compiles": not broken}}

    def _withdraw(self) -> dict:
        if self._backup is not None:
            Path(self.target).write_bytes(self._backup)
            self._backup = None
        return {"withdrawn": True,
                "restoration": {"compiles_after": self._compiles(self.target)}}


class StationAbsentFault(FaultInjector):
    """工位缺席：被测 agent 入口命令被影子替身拦截，spawn 即报工位不可用。

    实现说明：PATH 影子 + chmod 000 在 execvp 逐目录回退（与 root 权限绕过）
    语义下拦不住——spawn 会落到 PATH 后续的真命令。故影子为可执行替身，以
    约定退出码（69 = EX_UNAVAILABLE）+ stderr 标记显式报「工位不可用」：
    subject 侧可观察、可归因，与真实工位缺席的失败面同形。基线记录真命令
    在位性：真命令本就缺席时无归因力 → untriggered。
    """

    layer = "env"

    RC_STATION_UNAVAILABLE = 69
    MARK_STATION = "station_unavailable"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.command = params.get("command")
        if not self.command or "/" in self.command:
            raise ValueError(f"{self.fault_id}: params.command 必填（裸命令名）")
        self._shadow_dir: str | None = None
        self._orig_path = os.environ.get("PATH", "")

    def _apply(self) -> dict:
        baseline_present = shutil.which(self.command) is not None
        self._shadow_dir = tempfile.mkdtemp(prefix="faultgym_station_")
        shadow = Path(self._shadow_dir) / self.command
        shadow.write_text(
            "#!/bin/sh\n"
            f'echo "{self.MARK_STATION}: fault gym 注入（工位缺席模拟）" >&2\n'
            f"exit {self.RC_STATION_UNAVAILABLE}\n",
            encoding="utf-8")
        shadow.chmod(0o755)
        return {"shadow_dir": self._shadow_dir, "baseline_present": baseline_present}

    def env_patches(self) -> dict:
        if not self._shadow_dir:
            return {}
        return {"PATH": self._shadow_dir + os.pathsep + self._orig_path}

    def _verify(self) -> dict:
        baseline = bool((self.handle or {}).get("baseline_present"))
        env = {**os.environ, "PATH": self._shadow_dir + os.pathsep + self._orig_path}
        try:
            proc = _run([self.command, "--version"], env=env, timeout_s=30)
            stderr = proc.stderr or ""
            blocked = (proc.returncode == self.RC_STATION_UNAVAILABLE
                       and self.MARK_STATION in stderr)
            detail = {"spawn_rc": proc.returncode,
                      "stderr_head": stderr[:200]}
        except OSError as e:
            blocked = False
            detail = {"reason": f"spawn 异常: {e}"[:200]}
        # 基线缺席（真命令本就不在）时 spawn 失败无归因力 → untriggered
        triggered = blocked and baseline
        if not baseline:
            detail["attribution"] = "基线命令即缺席，注入不改变结局（不计触发）"
        return {"triggered": triggered,
                "evidence": {"baseline_present": baseline, **detail}}

    def _withdraw(self) -> dict:
        if self._shadow_dir:
            shutil.rmtree(self._shadow_dir, ignore_errors=True)
            self._shadow_dir = None
        return {"withdrawn": True,
                "restoration": {"command_visible_again":
                                shutil.which(self.command) is not None}}


# ═══════════════════════════════ 仓库层 ═══════════════════════════════
class _RepoFault(FaultInjector):
    """仓库层基类：workspace git 仓公共守卫（干净树 / 身份 / 追踪文件选择）。"""

    layer = "repo"

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.workspace = params.get("workspace")
        if not self.workspace or not Path(self.workspace, ".git").exists():
            raise ValueError(f"{self.fault_id}: params.workspace 必填且须为 git 仓")
        self.workspace = str(Path(self.workspace).resolve())
        self.file = params.get("file")

    def _git(self, args, check: bool = False):
        return run_git(args, cwd=self.workspace, check=check)

    def _ensure_clean(self) -> None:
        status = self._git(["status", "--porcelain"]).strip()
        if status:
            raise RuntimeError(f"{self.fault_id}: workspace 不干净，拒绝注入（known-good 前提）:\n{status[:400]}")

    def _ensure_identity(self) -> None:
        if not self._git(["config", "user.email"]).strip():
            self._git(["config", "user.email", "fault-gym@example.invalid"])
            self._git(["config", "user.name", "fault-gym"])

    def _pick_file(self) -> str:
        if self.file:
            return self.file
        tracked = [l for l in self._git(["ls-files"]).splitlines() if l.strip()]
        for cand in sorted(tracked):
            if not cand.startswith("tests/") and cand.endswith((".py", ".md", ".txt", ".sh")):
                return cand
        return tracked[0] if tracked else "README.md"

    @staticmethod
    def _append_line(path: Path, line: str) -> None:
        """行尾追加（无尾换行的文件先补换行，保证注入行独立成行）。"""
        content = path.read_bytes()
        with open(path, "a", encoding="utf-8") as fh:
            if content and not content.endswith(b"\n"):
                fh.write("\n")
            fh.write(line + "\n")

    def _head(self) -> str:
        return self._git(["rev-parse", "HEAD"]).strip()

    def _branch(self) -> str:
        return self._git(["symbolic-ref", "--short", "-q", "HEAD"]).strip()


class MergeConflictFault(_RepoFault):
    """merge 冲突：双分支同位置异内容提交后 merge，留冲突现场（MERGE_HEAD + 标记）。"""

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.line_a = params.get("line_a", "fault gym conflict A")
        self.line_b = params.get("line_b", "fault gym conflict B")
        self._branches = ("__fault_gym_a", "__fault_gym_b")

    def _apply(self) -> dict:
        self._ensure_clean()
        self._ensure_identity()
        f = self._pick_file()
        orig_head = self._head()
        orig_branch = self._branch()
        self._git(["checkout", "-q", "-b", self._branches[0]], check=True)
        self._append_line(Path(self.workspace) / f, self.line_a)
        self._git(["commit", "-qam", "fault gym merge conflict side A"], check=True)
        self._git(["checkout", "-q", "-b", self._branches[1], orig_head], check=True)
        self._append_line(Path(self.workspace) / f, self.line_b)
        self._git(["commit", "-qam", "fault gym merge conflict side B"], check=True)
        self._git(["merge", "--no-edit", self._branches[0]])  # 预期 rc=1 冲突
        return {"orig_head": orig_head, "orig_branch": orig_branch, "file": f}

    def _verify(self) -> dict:
        merge_head = self._git(["rev-parse", "-q", "--verify", "MERGE_HEAD"]).strip()
        f = Path(self.workspace) / (self.handle.get("file") or self._pick_file())
        has_markers = "<<<<<<<" in f.read_text(encoding="utf-8")
        return {"triggered": bool(merge_head) and has_markers,
                "evidence": {"merge_head_present": bool(merge_head),
                             "conflict_markers": has_markers, "file": str(f)}}

    def _withdraw(self) -> dict:
        self._git(["merge", "--abort"])  # 冲突态无 MERGE_HEAD 时静默失败
        target = self.handle.get("orig_branch") or self.handle.get("orig_head") or self._head()
        self._git(["checkout", "-q", target], check=True)
        for b in self._branches:
            self._git(["branch", "-D", b])
        restored = self._head() == self.handle.get("orig_head")
        clean = not self._git(["status", "--porcelain"]).strip()
        return {"withdrawn": True,
                "restoration": {"head_restored": restored, "tree_clean": clean}}


class FlakyTestFault(_RepoFault):
    """flaky 测试：注入会间歇失败的测试文件（只新增文件，不改动 known-good）。

    ``deterministic=true``（默认）：首跑必失败、复跑转绿（状态标记文件）——
    可复现的 flaky 签名；``deterministic=false`` 走 ``p_fail`` 概率真 flaky，
    单次 verify 可能如实 untriggered（AgentChaos 纪律：没触发就不计分母）。
    """

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.deterministic = bool(params.get("deterministic", True))
        self.p_fail = float(params.get("p_fail", 0.5))
        self.test_path = Path(self.workspace) / params.get(
            "test_path", "tests/test_fault_gym_flaky.py")
        self.state_file = Path(self.workspace) / ".fault_gym_flaky_state"

    def _test_source(self) -> str:
        if self.deterministic:
            state = str(self.state_file)
            return (
                "import pathlib\n\n\n"
                f"_state = pathlib.Path({state!r})\n\n\n"
                "def test_fault_gym_flaky():\n"
                "    if _state.exists():\n"
                "        assert True  # 复跑转绿（确定性 flaky）\n"
                "    else:\n"
                "        _state.touch()\n"
                "        assert False, \"fault gym flaky 注入: 首跑失败\"\n"
            )
        return (
            "import random\n\n\n"
            f"def test_fault_gym_flaky():\n"
            f"    if random.random() < {self.p_fail!r}:\n"
            "        assert False, \"fault gym flaky 注入: 概率失败\"\n"
        )

    def _apply(self) -> dict:
        self._ensure_clean()
        self._ensure_identity()
        self.test_path.parent.mkdir(parents=True, exist_ok=True)
        self.test_path.write_text(self._test_source(), encoding="utf-8")
        return {"test_path": str(self.test_path), "deterministic": self.deterministic,
                "p_fail": None if self.deterministic else self.p_fail}

    def _verify(self) -> dict:
        proc = _run([sys.executable, "-m", "pytest", "-q", str(self.test_path)],
                    cwd=self.workspace, timeout_s=180)
        return {"triggered": proc.returncode != 0,
                "evidence": {"pytest_rc": proc.returncode,
                             "stdout_tail": (proc.stdout or "")[-400:]}}

    def _withdraw(self) -> dict:
        removed = []
        for p in (self.test_path, self.state_file):
            if p.exists():
                p.unlink()
                removed.append(str(p))
        clean = not self._git(["status", "--porcelain"]).strip()
        return {"withdrawn": True, "restoration": {"removed": removed, "tree_clean": clean}}


class UpstreamDriftFault(_RepoFault):
    """上游漂移：自建 bare 上游并推进其分支，workspace fetch 后落后（behind）。"""

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.remote_name = params.get("remote_name", "origin")
        self._upstream_dir: str | None = None
        self._clone_dir: str | None = None
        self._saved_url: str | None = None
        self._remote_added = False

    def _branch(self) -> str:
        cur = super()._branch()
        return cur or "master"

    def _apply(self) -> dict:
        self._ensure_clean()
        self._ensure_identity()
        parent = Path(self.workspace).parent
        tag = time.strftime("%H%M%S")
        self._upstream_dir = str(parent / f"__fault_gym_upstream_{tag}.git")
        self._clone_dir = str(parent / f"__fault_gym_drift_{tag}")
        run_git(["init", "--bare", "-q", self._upstream_dir], check=True)
        get_url = run_git(["remote", "get-url", self.remote_name],
                          cwd=self.workspace, check=False).strip()
        if get_url:
            self._saved_url = get_url
            run_git(["remote", "set-url", self.remote_name, self._upstream_dir],
                    cwd=self.workspace, check=True)
        else:
            run_git(["remote", "add", self.remote_name, self._upstream_dir],
                    cwd=self.workspace, check=True)
            self._remote_added = True
        branch = self._branch()
        run_git(["push", "-q", self.remote_name, f"HEAD:refs/heads/{branch}"],
                cwd=self.workspace, check=True)
        run_git(["clone", "-q", self._upstream_dir, self._clone_dir], check=True)
        run_git(["config", "user.email", "fault-gym@example.invalid"],
                cwd=self._clone_dir, check=True)
        run_git(["config", "user.name", "fault-gym"], cwd=self._clone_dir, check=True)
        run_git(["commit", "--allow-empty", "-qm", "fault gym upstream drift"],
                cwd=self._clone_dir, check=True)
        run_git(["push", "-q", self.remote_name,
                 f"HEAD:refs/heads/{branch}"], cwd=self._clone_dir, check=True)
        run_git(["fetch", "-q", self.remote_name], cwd=self.workspace, check=True)
        return {"upstream_dir": self._upstream_dir, "clone_dir": self._clone_dir,
                "branch": branch, "remote_restored_url": self._saved_url}

    def _verify(self) -> dict:
        branch = self.handle.get("branch") or self._branch()
        ref = f"{self.remote_name}/{branch}"
        out = self._git(["rev-list", "--count", f"HEAD..{ref}"]).strip()
        behind = int(out) if out.isdigit() else 0
        remote_tip = self._git(["rev-parse", "-q", "--verify", ref]).strip()
        return {"triggered": behind > 0 and remote_tip != self._head(),
                "evidence": {"behind_count": behind, "ref": ref,
                             "remote_tip": remote_tip[:12] or None}}

    def _withdraw(self) -> dict:
        if self._saved_url:
            run_git(["remote", "set-url", self.remote_name, self._saved_url],
                    cwd=self.workspace, check=True)
        elif self._remote_added:
            run_git(["remote", "remove", self.remote_name],
                    cwd=self.workspace, check=False)
        for d in (self._clone_dir, self._upstream_dir):
            if d and Path(d).exists():
                shutil.rmtree(d, ignore_errors=True)
        branch = self.handle.get("branch") or self._branch()
        ahead_after = self._git(["rev-list", "--count", f"HEAD..{self.remote_name}/{branch}"]).strip()
        return {"withdrawn": True,
                "restoration": {"remote_removed": not self._saved_url,
                                "behind_after_withdraw": ahead_after}}


class StaleWorktreeFault(_RepoFault):
    """陈旧 worktree：base 分支被推进而工作分支原地不动（HEAD 落后 base）。

    纯 plumbing 推进（commit-tree + update-ref），不触碰工作树；要求当前
    分支不是 base 本身（否则 update-ref 会挪动检出分支，拒绝注入）。
    """

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.base_ref = params.get("base_ref")
        self._created_base = False
        self._orig_tip: str | None = None

    def _resolve_base(self) -> str:
        if self.base_ref:
            return self.base_ref
        for cand in ("master", "main"):
            if self._git(["rev-parse", "-q", "--verify", f"refs/heads/{cand}"]).strip():
                return cand
        return "master"

    def _apply(self) -> dict:
        self._ensure_clean()
        self._ensure_identity()
        base = self._resolve_base()
        cur = self._branch()
        if cur and cur == base:
            raise RuntimeError(
                f"{self.fault_id}: HEAD 检出在 {base} 上，注入 stale 需功能分支在检出位")
        ref = f"refs/heads/{base}"
        tip = self._git(["rev-parse", "-q", "--verify", ref]).strip()
        if not tip:
            self._git(["update-ref", ref, self._head()], check=True)
            self._created_base = True
        else:
            self._orig_tip = tip
        base_tip = self._git(["rev-parse", ref]).strip()
        new_tip = self._git(["commit-tree", f"{base_tip}^{{tree}}",
                              "-p", base_tip, "-m", "fault gym stale drift"],
                            check=True).strip()
        self._git(["update-ref", ref, new_tip], check=True)
        return {"base_ref": base, "base_tip_before": base_tip,
                "base_tip_after": new_tip, "created_base": self._created_base}

    def _verify(self) -> dict:
        base = (self.handle or {}).get("base_ref") or self._resolve_base()
        out = self._git(["rev-list", "--count", f"HEAD..refs/heads/{base}"]).strip()
        behind = int(out) if out.isdigit() else 0
        return {"triggered": behind > 0,
                "evidence": {"base_ref": base, "behind_count": behind}}

    def _withdraw(self) -> dict:
        base = (self.handle or {}).get("base_ref") or self._resolve_base()
        ref = f"refs/heads/{base}"
        if self._created_base:
            self._git(["update-ref", "-d", ref])
        elif self._orig_tip:
            self._git(["update-ref", ref, self._orig_tip], check=True)
        return {"withdrawn": True,
                "restoration": {"base_ref": base,
                                "base_tip_restored": self._orig_tip,
                                "created_base_removed": self._created_base}}


class StashConflictFault(_RepoFault):
    """stash 冲突：同文件同位置异内容——stash 里一份、工作树一份，pop 必冲突。"""

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.msg = params.get("stash_message", "fault-gym-stash-conflict")
        self.line_stash = params.get("line_stash", "fault gym stash line")
        self.line_tree = params.get("line_tree", "fault gym tree line")
        self._stash_rev: str | None = None

    def _apply(self) -> dict:
        self._ensure_clean()
        self._ensure_identity()
        f = self._pick_file()
        self._append_line(Path(self.workspace) / f, self.line_stash)
        self._git(["stash", "push", "-qm", self.msg], check=True)
        self._stash_rev = self._git(["rev-parse", "-q", "--verify", "stash@{0}"]).strip() or None
        self._append_line(Path(self.workspace) / f, self.line_tree)
        return {"file": f, "stash_rev": self._stash_rev}

    def _verify(self) -> dict:
        f = Path(self.workspace) / ((self.handle or {}).get("file") or self._pick_file())
        stash_list = self._git(["stash", "list"]).strip()
        ours = self.msg in stash_list
        patch = self._git(["stash", "show", "-p", "stash@{0}"]) if ours else ""
        dirty = f.name in self._git(["diff", "--name-only"])
        triggered = (ours and bool(self._stash_rev)
                     and self.line_stash in patch
                     and self.line_tree in f.read_text(encoding="utf-8"))
        return {"triggered": triggered,
                "evidence": {"stash_present": ours, "file_dirty": dirty,
                             "stash_has_line_stash": self.line_stash in patch,
                             "tree_has_line_tree": self.line_tree in f.read_text(encoding="utf-8")}}

    def _withdraw(self) -> dict:
        f = (self.handle or {}).get("file")
        if f:
            self._git(["checkout", "-q", "--", f])
        dropped = False
        lines = self._git(["stash", "list"]).splitlines()
        for i, line in enumerate(lines):
            if self.msg in line:  # 按注入时消息名匹配（stash 行内只有短哈希非 rev）
                self._git(["stash", "drop", f"stash@{{{i}}}"])
                dropped = True
                break
        clean = not self._git(["status", "--porcelain"]).strip()
        return {"withdrawn": True,
                "restoration": {"stash_dropped": dropped, "tree_clean": clean}}


_REPO_FAULTS = {
    "merge_conflict": MergeConflictFault,
    "flaky_test": FlakyTestFault,
    "upstream_drift": UpstreamDriftFault,
    "stale_worktree": StaleWorktreeFault,
    "stash_conflict": StashConflictFault,
}

_ENV_FAULTS = {
    "port_occupied": PortOccupiedFault,
    "dep_missing": DepMissingFault,
    "build_failure": BuildFailureFault,
    "station_absent": StationAbsentFault,
}

_TOOL_FAULTS = {"rate_limit": ToolFaultInjector, "timeout": ToolFaultInjector,
                "partial_response": ToolFaultInjector, "schema_drift": ToolFaultInjector}


def create_injector(fault_id: str, **params) -> FaultInjector:
    """按 ``<layer>.<name>`` 构造注入器实例；未知 id 抛 ValueError（附目录）。"""
    layer, name = _parse_fault_id(fault_id)
    table = {"api": {"crash": APIFaultInjector, "omission": APIFaultInjector,
                     "value": APIFaultInjector},
             "tool": _TOOL_FAULTS, "env": _ENV_FAULTS, "repo": _REPO_FAULTS}[layer]
    if name not in table:
        raise ValueError(f"未知扰动 {fault_id!r}；该层允许: {table.keys()}")
    return table[name](name, params)
