#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fault gym 变异面（SPEC 任务 2.1；研究稿 L3「代码缺陷面」/ S5 变异法）。

在 known-good 产物上注入**意图保持**的代码变异（Intent-Based Mutation）——
语法合法、语义微扰，逼 verify→fix 链路证明它杀得动真实缺陷而不是只会跑绿
测试。四族算子（任务书指定）：

- ``boundary``          边界：``<``↔``<=``、``>``↔``>=``（差一越界）
- ``null``              空值：``return <expr>`` → ``return None``
- ``condition_negation``条件取反：``==``↔``!=``、``in``↔``not in``、
  ``is``↔``is not``、``<``↔``>=`` 等
- ``constant``          常量扰动：整数字面量 ``n`` → ``n+1``

变异位点由 AST 枚举（文本替换按 ``col_offset``/``end_col_offset`` 精确定位），
枚举序确定（``(file, lineno, col, kind)`` 排序）→ 同一文件同一版本可复现。
默认跳过 ``tests/`` 目录（变异产品码，不动冻结尺）。跨行表达式不生成 null
位点（文本替换只做单行内）。

spec「变异可杀」场景的机械判据：对 fixture 仓库注入 1 个变异后，原测试
套件退出码非零（:func:`kill_check`）。apply/revert 严格成对（内存备份原文行，
revert 还原），不留仓库脏痕。

零第三方依赖，可独立导入。
"""

from __future__ import annotations

import ast
import io
import subprocess
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

# 算子族 → 替换表（条件取反含边界外的全部比较算子对；边界只动序关系）
NEGATION_MAP = {
    "==": "!=", "!=": "==",
    "in": "not in", "not in": "in",
    "is": "is not", "is not": "is",
    "<": ">=", ">=": "<", ">": "<=", "<=": ">",
}
BOUNDARY_MAP = {"<": "<=", "<=": "<", ">": ">=", ">=": ">"}
OPERATOR_KINDS = ("boundary", "condition_negation", "constant", "null")

# ast 比较算子类 → 源码记号（not in / is not 的记号含关键字组合）
_OP_TOKEN = {
    ast.Eq: "==", ast.NotEq: "!=",
    ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=",
    ast.In: "in", ast.NotIn: "not in",
    ast.Is: "is", ast.IsNot: "is not",
}


@dataclass
class MutationSite:
    """一个可应用的变异位点（文件行内文本替换）。"""

    file: str
    lineno: int          # 1 基
    col: int             # 0 基列偏移（替换起点）
    end_col: int         # 替换终点（不含）
    kind: str            # OPERATOR_KINDS 之一
    original: str        # 原行全文（revert 依据）
    replacement: str     # 替换后的行全文
    description: str     # 人类可读描述（中文）
    backup_applied: bool = field(default=False, repr=False)

    @property
    def key(self) -> tuple:
        return (self.file, self.lineno, self.col, self.kind)

    def to_dict(self) -> dict:
        return {"file": self.file, "lineno": self.lineno, "col": self.col,
                "kind": self.kind, "description": self.description}


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines(keepends=True)


def enumerate_mutations(roots, kinds=None, exclude=("tests",),
                        followlinks: bool = False) -> list:
    """枚举 roots 下 *.py 的全部变异位点（确定性排序）。

    ``roots``：文件或目录列表；``kinds``：限定算子族（缺省四族全开）；
    ``exclude``：路径段黑名单（默认跳过 tests/——冻结尺不在变异面内）。
    """
    kinds = tuple(kinds) if kinds else OPERATOR_KINDS
    for k in kinds:
        if k not in OPERATOR_KINDS:
            raise ValueError(f"未知算子族: {k!r}（允许 {OPERATOR_KINDS}）")
    sites: list[MutationSite] = []
    files = []
    for root in roots:
        root = Path(root)
        if root.is_file() and root.suffix == ".py":
            files.append(root)
        elif root.is_dir():
            for p in sorted(root.rglob("*.py")):
                segs = set(p.parts)
                if segs & set(exclude):
                    continue
                files.append(p)
    for f in sorted(set(files)):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, ValueError, OSError):
            continue  # 语法不健康的文件不在变异面内（如实跳过）
        lines = _lines(f)
        for node in ast.walk(tree):
            sites.extend(_sites_from_node(f, lines, node, kinds))
    sites.sort(key=lambda s: s.key)
    return sites


def _compare_op_positions(line: str, start: int, end: int) -> list:
    """在 ``line[start:end]`` 跨度内定位比较算子记号 → [(col, text)]。

    tokenize 层过滤（字符串字面量里的 'in' / '==' 不误报）；``not in`` /
    ``is not`` 两个 NAME 记号折叠为组合记号。返回按列排序。
    """
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(line).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return []
    toks = [t for t in toks if t.type not in (tokenize.NL, tokenize.NEWLINE,
                                              tokenize.COMMENT, tokenize.INDENT,
                                              tokenize.DEDENT, tokenize.ENDMARKER)]
    out: list[tuple[int, str]] = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.type == tokenize.OP:
            out.append((t.start[1], t.string))
        elif t.type == tokenize.NAME:
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if (t.string in ("not", "is") and nxt is not None
                    and nxt.type == tokenize.NAME and nxt.string in ("in", "not")):
                out.append((t.start[1], f"{t.string} {nxt.string}"))
                i += 2
                continue
            if t.string in ("in", "is"):
                out.append((t.start[1], t.string))
        i += 1
    return [(c, s) for c, s in sorted(out) if start <= c < end]


def _sites_from_node(f: Path, lines: list, node: ast.AST, kinds: tuple) -> list:
    out: list[MutationSite] = []

    def line_of(no: int) -> str:
        return lines[no - 1] if 0 < no <= len(lines) else ""

    # 条件取反 / 边界：比较算子位点
    # py≤3.12 比较算子 AST 节点无行列信息 → 在 Compare 节点跨度内用 tokenize
    # 定位算子记号；只处理单行单算子比较（保守：链式/跨行比较不出位点）。
    if isinstance(node, ast.Compare):
        op = node.ops[0] if len(node.ops) == 1 else None
        token = _OP_TOKEN.get(type(op)) if op is not None else None
        if token is not None and node.lineno == node.end_lineno:
            line = line_of(node.lineno)
            end = node.end_col_offset or len(line)
            found = _compare_op_positions(line, node.col_offset, end)
            if found:
                col, text = found[0]
                if "condition_negation" in kinds and token in NEGATION_MAP:
                    repl = NEGATION_MAP[token]
                    if repl != token:
                        out.append(_text_site(f, lines, node.lineno, col,
                                              col + len(text),
                                              "condition_negation", repl,
                                              f"{token} → {repl}"))
                if "boundary" in kinds and token in BOUNDARY_MAP:
                    repl = BOUNDARY_MAP[token]
                    out.append(_text_site(f, lines, node.lineno, col,
                                          col + len(text), "boundary", repl,
                                          f"{token} → {repl}"))
        return out

    # 常量扰动：整数字面量（bool 是 int 子类，显式排除）
    if isinstance(node, ast.Constant) and "constant" in kinds:
        if isinstance(node.value, int) and not isinstance(node.value, bool):
            if node.end_col_offset and node.lineno == node.end_lineno:
                line = line_of(node.lineno)
                token = line[node.col_offset:node.end_col_offset]
                try:
                    value = int(token.replace("_", ""), 10)
                except ValueError:
                    return out
                out.append(_text_site(
                    f, lines, node.lineno, node.col_offset,
                    node.end_col_offset, "constant", str(value + 1),
                    f"{token} → {value + 1}"))
        return out

    # 空值：return <非 None 表达式>（跨行表达式不生成位点）
    if isinstance(node, ast.Return) and "null" in kinds:
        v = node.value
        if v is not None and not (isinstance(v, ast.Constant) and v.value is None):
            if v.lineno == v.end_lineno:
                line = line_of(v.lineno)
                if v.col_offset <= len(line.rstrip("\n")):
                    out.append(_text_site(
                        f, lines, v.lineno, v.col_offset, v.end_col_offset,
                        "null", "None", "return <expr> → return None"))
        return out
    return out


def _text_site(f: Path, lines: list, lineno: int, col: int, end_col: int,
               kind: str, token: str, change: str) -> MutationSite:
    original = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
    mutated = original[:col] + token + original[end_col:]
    return MutationSite(file=str(f), lineno=lineno, col=col, end_col=end_col,
                        kind=kind, original=original, replacement=mutated,
                        description=f"{f.name}:{lineno} {kind} {change}")


def _invalidate_pyc(path: Path) -> None:
    """失效该模块的字节码缓存。

    apply→run→revert 常落在同一 mtime 秒内：pyc 按（mtime, size）判新鲜，
    变异后 size 可能不变、revert 后 mtime 可能同秒 → 复跑误用旧字节码
    （伪测试结果）。凡改写文件即删对应缓存，测试侧永远重编译。
    """
    pycache = path.parent / "__pycache__"
    if not pycache.is_dir():
        return
    for pyc in pycache.glob(f"{path.stem}.*.pyc"):
        try:
            pyc.unlink()
        except OSError:
            pass


def apply_mutation(site: MutationSite) -> dict:
    """应用一个变异位点（幂等保护：重复 apply 抛错）。返回位点描述。"""
    path = Path(site.file)
    lines = _lines(path)
    if site.lineno < 1 or site.lineno > len(lines):
        raise RuntimeError(f"位点行越界: {site}")
    if site.backup_applied:
        raise RuntimeError(f"位点已应用未还原: {site}")
    lines[site.lineno - 1] = site.replacement
    path.write_text("".join(lines), encoding="utf-8")
    site.backup_applied = True
    _invalidate_pyc(path)
    return site.to_dict()


def revert_mutation(site: MutationSite) -> dict:
    """还原一个已应用位点（与 apply 严格成对）。"""
    if not site.backup_applied:
        raise RuntimeError(f"位点未应用，无需还原: {site}")
    path = Path(site.file)
    lines = _lines(path)
    lines[site.lineno - 1] = site.original
    path.write_text("".join(lines), encoding="utf-8")
    site.backup_applied = False
    _invalidate_pyc(path)
    return site.to_dict()


def kill_check(site: MutationSite, test_cmd: list, cwd=None,
               timeout_s: int = 300) -> dict:
    """「变异可杀」判据：变异在场时跑测试套件，rc≠0 即杀死。

    apply → 跑 test_cmd → revert（finally 保证还原），返回 rc 与判定。
    """
    apply_mutation(site)
    try:
        proc = subprocess.run([str(c) for c in test_cmd], cwd=str(cwd) if cwd else None,
                              capture_output=True, text=True, timeout=timeout_s)
        rc, tail = proc.returncode, (proc.stdout or "")[-400:]
    except subprocess.TimeoutExpired:
        rc, tail = -9, "test_cmd 超时"
    finally:
        revert_mutation(site)
    return {"site": site.to_dict(), "test_rc": rc, "killed": rc != 0,
            "stdout_tail": tail}
