#!/usr/bin/env python3
"""check_patch_idempotency.py — meta-eval 新增臂 patch 双向幂等校验（SPEC run-meta-eval-sensitivity-batch 1.2）。

对新增 5 patch 逐一执行 arms.yaml 制作说明同款四步校验（在钉扎检出的临时
worktree 上进行，不触碰钉扎检出本身）：

    未应用正向 check（git apply --check）PASS
    → 应用（git apply）
    → 已应用反向 check（git apply --check -R）PASS
    → 反向还原（git apply -R）
    → 再正向 check（git apply --check）PASS

全程零残留判据：每步后 ``git status --porcelain`` 为空（应用态除外）；
.py 目标额外做 ``py_compile`` 语法级验证。

用法：
    python3 evaluation/meta_eval/check_patch_idempotency.py \
        --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned \
        [--arms <patch 文件>]… [--json <输出路径>]

退出码：0 全部 PASS；1 任一步 FAIL 或环境错误。``--json`` 把逐 patch 结论
（forward / reverse / forward_again / py_compile / sha256）落盘，供
meta_eval_arms.yaml 头注释登记引用。

工作树卫生：本校验脚本在独立临时 worktree 上执行（git worktree add --detach
<tmp> <HEAD>），校验完 prune 回收；对 fenixd 主检出与钉扎检出零写入。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import py_compile
import subprocess
import sys
import tempfile
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent.parent
ARMS_DIR = EVAL_ROOT / "arms"

# meta-eval P0 新增 5 patch（复用臂 wo_verify_engine / wo_attribution 的幂等
# 记录权威源仍是 evaluation/arms/arms.yaml 头注释，本校验不重复覆盖）。
DEFAULT_PATCHES = [
    "wo_blocked_env_gate.patch",
    "weak_oracle_planner.patch",
    "wo_completion_gate.patch",
    "prompt_cosmetic.patch",
    "log_format.patch",
]


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)


def _patch_target_files(patch_text: str) -> list[str]:
    """从 unified diff 头提取目标文件相对路径（含 py 目标判定的输入面）。"""
    out = []
    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            out.append(line[len("+++ b/"):].strip())
    return out


def check_one(patch_path: Path, wt: Path) -> dict:
    """单 patch 四步双向幂等校验。任一步非零退出即 FAIL（short-circuit）。"""
    sha = hashlib.sha256(patch_path.read_bytes()).hexdigest()
    rec: dict = {
        "patch": patch_path.name,
        "sha256": sha,
        "forward": None,
        "reverse": None,
        "forward_again": None,
        "py_compile": None,
        "residual_clean": None,
        "conclusion": None,
    }

    def dirty() -> bool:
        return bool(run(["git", "status", "--porcelain"], wt).stdout.strip())

    # 1) 未应用正向 check
    p = run(["git", "apply", "--check", str(patch_path.resolve())], wt)
    rec["forward"] = "PASS" if p.returncode == 0 else f"FAIL: {p.stderr.strip()[:200]}"
    if p.returncode != 0:
        rec["conclusion"] = "forward-check FAIL"
        return rec

    # 2) 应用
    p = run(["git", "apply", str(patch_path.resolve())], wt)
    if p.returncode != 0:
        rec["forward"] += "; apply FAIL: " + p.stderr.strip()[:200]
        rec["conclusion"] = "apply FAIL"
        return rec

    # 3) 已应用反向 check
    p = run(["git", "apply", "--check", "-R", str(patch_path.resolve())], wt)
    rec["reverse"] = "PASS" if p.returncode == 0 else f"FAIL: {p.stderr.strip()[:200]}"
    if p.returncode != 0:
        rec["conclusion"] = "reverse-check FAIL"
        return rec

    # .py 目标：应用态语法级验证（字节码写临时目录——不在目标树留 __pycache__，
    # 否则污染零残留判定；真实仓被 gitignore 掩盖、迷你仓裸奔，统一外置）
    targets = _patch_target_files(patch_path.read_text(encoding="utf-8", errors="replace"))
    py_targets = [t for t in targets if t.endswith(".py")]
    if py_targets:
        pyc_dir = Path(tempfile.mkdtemp(prefix="meta-eval-pyc-"))
        try:
            for i, t in enumerate(py_targets):
                py_compile.compile(str(wt / t), cfile=str(pyc_dir / f"{i}.pyc"), doraise=True)
            rec["py_compile"] = "PASS"
        except py_compile.PyCompileError as e:
            rec["py_compile"] = f"FAIL: {e}"
            rec["conclusion"] = "py_compile FAIL"
            return rec
        finally:
            subprocess.run(["rm", "-rf", str(pyc_dir)], check=False)
    else:
        rec["py_compile"] = "N/A(非 .py 目标)"

    # 4) 反向还原
    p = run(["git", "apply", "-R", str(patch_path.resolve())], wt)
    if p.returncode != 0:
        rec["reverse"] += "; revert FAIL: " + p.stderr.strip()[:200]
        rec["conclusion"] = "revert FAIL"
        return rec

    # 5) 再正向 check + 零残留判定
    p = run(["git", "apply", "--check", str(patch_path.resolve())], wt)
    rec["forward_again"] = "PASS" if p.returncode == 0 else f"FAIL: {p.stderr.strip()[:200]}"
    clean = not dirty()
    rec["residual_clean"] = clean
    rec["conclusion"] = ("PASS" if (p.returncode == 0 and clean)
                         else "forward-again/residual FAIL")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fenixd-root", required=True,
                    help="钉扎检出根（patch 制作与校验所在提交）")
    ap.add_argument("--base-commit", default=None,
                    help="校验基点提交（缺省 = fenixd-root 当前 HEAD）")
    ap.add_argument("--arms", nargs="*", default=None,
                    help="待校验 patch 文件名（缺省 = meta-eval 新增 5 patch）")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="逐 patch 结论 JSON 落盘路径（可选）")
    args = ap.parse_args(argv)

    fenixd_root = Path(args.fenixd_root).resolve()
    if not (fenixd_root / ".git").exists():
        print(f"fenixd-root 不是 git 检出: {fenixd_root}", file=sys.stderr)
        return 1
    names = args.arms if args.arms else DEFAULT_PATCHES
    patches = []
    for n in names:
        # 臂名（相对 evaluation/arms/）或直接路径（测试注入迷你仓 patch）两可
        p = Path(n)
        if not p.is_file():
            p = ARMS_DIR / n
        if not p.is_file():
            print(f"patch 文件缺失: {n}", file=sys.stderr)
            return 1
        patches.append(p)

    head = run(["git", "rev-parse", "HEAD"], fenixd_root).stdout.strip()
    base = args.base_commit or head
    results = []
    tmp_root = Path(tempfile.mkdtemp(prefix="meta-eval-idem-"))
    try:
        p = run(["git", "worktree", "add", "--detach", str(tmp_root / "wt"), base],
                fenixd_root)
        if p.returncode != 0:
            print(f"临时 worktree 创建失败: {p.stderr.strip()[:300]}", file=sys.stderr)
            return 1
        wt = tmp_root / "wt"
        for patch in patches:
            rec = check_one(patch, wt)
            results.append(rec)
            print(f"{rec['patch']:28s} sha256={rec['sha256'][:16]}…  "
                  f"forward={rec['forward']}  reverse={rec['reverse']}  "
                  f"forward_again={rec['forward_again']}  "
                  f"py_compile={rec['py_compile']}  => {rec['conclusion']}")
        # 校验完回收临时 worktree（-prune 清注册表；tmp 目录随后整体删除）
        run(["git", "worktree", "remove", "--force", str(wt)], fenixd_root)
        run(["git", "worktree", "prune"], fenixd_root)
    finally:
        subprocess.run(["rm", "-rf", str(tmp_root)], check=False)

    all_pass = all(r["conclusion"] == "PASS" for r in results)
    summary = {
        "fenixd_root": str(fenixd_root),
        "base_commit": base,
        "all_pass": all_pass,
        "results": results,
    }
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结论 JSON 已落盘: {args.json_out}")
    print("ALL PASS" if all_pass else "FAILURES PRESENT")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
