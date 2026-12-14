"""build_sandboxes.py 黑盒 CLI 契约用例（design D2 矩阵第 6 行，评审实测注记在案）。

锁定契约：``--validate`` 对沙箱全缺省态（``evaluation/sandboxes/`` 不存在
——SANDBOX_BASE 写死 ``evaluation/sandboxes``（build_sandboxes.py:55）、无 CLI
参数可注入 tmp 根）→ 退出码 1，stdout failures JSON 逐条报「沙箱目录不存在」。

**只校验不构建**（design D3 禁触真实构建）；正路径 exit 0 依赖消融实验真跑
产生的沙箱、无稳定环境前提，不作主张（design D2 评审实测注记）。

环境隔离说明：``--fenixd-root`` 指向 tmp 空目录——validate 路径对该参数仅做
``is_dir()`` 存在性检查（构建/worktree prune 才触达 fenixd 树），故可安全
注入 tmp 目录，免除对 /root/fenixd 主树的环境依赖。
"""

from __future__ import annotations

import json

MANIFEST_RELPATH = "data/path2/snapshot_manifest.json"


def test_validate_all_sandboxes_absent_exit1(run_cli, project_root, iso_dir):
    """沙箱全缺省态 → rc=1，failures JSON 逐条含「沙箱目录不存在」。

    期望 invalid 数取自 manifest 条目数（当前 30，评审实测一致），不写死
    数字——manifest 随归档推进增条时契约仍锁定「逐条全报缺」语义。
    """
    manifest = json.loads(
        (project_root / MANIFEST_RELPATH).read_text(encoding="utf-8")
    )
    # --sandbox-base 指向 tmp 空根：沙箱根常量写死 evaluation/sandboxes（无参数时），
    # 主树存在真实沙箱（消融实验产物）会让「全缺省态」前提失效；密闭根保证契约可重复
    p = run_cli("build_sandboxes.py", "--validate", "--fenixd-root", str(iso_dir),
                "--sandbox-base", str(iso_dir / "sandboxes"))
    assert p.returncode == 1

    summary = json.loads(p.stdout)
    assert summary["validate"] == 0, "沙箱全缺省态不得有 valid 条目"
    assert summary["invalid"] == len(manifest), "每条 manifest 条目都应报 invalid"
    assert summary["built"] == 0 and summary["skipped"] == 0, "只校验不构建"

    failures = summary["failures"]
    assert {f["spec"] for f in failures} == {e["name"] for e in manifest}
    assert all("沙箱目录不存在" in f["reason"] for f in failures), \
        "缺省态逐条报错必须点名「沙箱目录不存在」"
