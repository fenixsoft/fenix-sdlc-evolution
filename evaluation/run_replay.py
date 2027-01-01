#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重放调度器（Path 2：患者沙箱 × 外科医生臂 → 运行记录 + 冻结场景判定）。

SPEC: build-ablation-eval-harness（T2.2）。

外科医生/患者分离：
  - 患者 = evaluation/sandboxes/<spec>/（build_sandboxes.py 产物，患者只读，
    一切改动经外科医生车道）。
  - 外科医生 = fenixd 框架检出（baseline/  cfg 臂 → 主树检出；patch 臂 →
    临时 worktree 副本上 git apply 臂补丁，患者树零接触）+ 沙箱 .fenix/ 下
    fenixd 原生软链安装模型（fenixd.py/core/bin → 外科医生代码）。
  - daemon 以沙箱为 project root 启动（python3 .fenix/fenixd.py，cwd=沙箱），
    full_scan 发现 ready SPEC 自动派发实现-验证-合流。

卫生条件：
  - 沙箱 config 强制 gates.approve_mode=manual（防重放向 fenixd 远程自动
    push——判定尺在 verified 阶段产出，不需要 push）；覆盖后 config 的
    sha256 记录进运行记录（配置冻结）。
  - SPEC 注册起点 = ready（冻结四件套直接入状态机，跳过 drafted 晋升 lint——
    重放起点定义为实现派发，记录字段 replay_start_status=ready）。
  - 判定器只读产物与运行记录（归档冻结 verification-report.md 场景表 ×
    重放产出 verification-report.md 场景表，同一渲染器同构格式），不读
    外科医生内部状态。

用法:
  python3 evaluation/run_replay.py --list-arms
  python3 evaluation/run_replay.py --check-arm <臂> --sandbox <spec>
  python3 evaluation/run_replay.py --arm <臂> --spec <spec> --timeout <秒>
      [--rerun] [--fenixd-root <path>]

退出码: 0=判定过 · 3=判定不过（有效信号） · 1=基架错误 · 2=infra 失败
      （协议允许替换重跑一次并 --rerun 标记）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import yaml

try:
    from eval_common import _terminate_proc_group, check_complete, run_git
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.eval_common import _terminate_proc_group, check_complete, run_git

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
ARMS_YAML = EVAL_ROOT / "arms" / "arms.yaml"
RUNS_DIR = EVAL_ROOT / "runs"
SANDBOX_BASE = EVAL_ROOT / "sandboxes"
# 冻结尺（协议 v2.1）：data/path2/freeze_rulers.py 产出
RULERS_DIR = REPO_ROOT / "data" / "path2" / "rulers"
# 患者锚点单源（cmd_replay / cmd_rejudge 共用；常量化供测试隔离覆写）
SNAPSHOT_MANIFEST = REPO_ROOT / "data" / "path2" / "snapshot_manifest.json"
DEFAULT_FENIXD_ROOT = Path("/root/fenixd")

# fenixd 终态（判定可做的状态）
TERMINAL_STATUSES = {"done", "pushed"}
# blocked 停靠宽限（秒）：SPEC 停在 blocked 连续达到此时长视为重放终态。
# blocked = 框架放弃并等待管理员握手，人工处置不在重放范围；不设宽限则每
# 个 blocked 格都空烧到整格超时且被判 infra（timed_out）——而 blocked 是
# 被测 harness 的合法结局（度量字典 breaker_rate 的分子），不是基架故障。
# 宽限覆盖 daemon 两个常规轮询周期，留出自愈恢复（锁冲突/短暂 env 抖动）
# 的窗口；≤0 表示关闭（blocked 永不视为终态，沿用旧语义）。
BLOCKED_PARK_GRACE_S = 600
# 判定尺渲染文件的场景表标题（归档与重放同渲染器 core/verify_report.py 同构；
# 渲染器表头跨代不同——5 列「场景|描述|状态|失败断言|分类」、3 列
# 「场景|状态|失败断言」，更早归档还有无「状态」列的 4 列
# 「场景|关注点|真实行为|结论」：状态列位置须从表头行动态探测，探测失败即
# 无法做 pass/fail 比对，parse_scenario_table 返回 {} 走基架错误信号）
SCENARIO_TABLE_RE = re.compile(r"^\|\s*场景\s*\|", re.MULTILINE)


def load_arms():
    data = yaml.safe_load(ARMS_YAML.read_text(encoding="utf-8"))
    # 顶层本身为非映射（文件被截断写空 → safe_load 返回 None，或手改成列表）
    # 时 data["arms"] 下标访问抛 TypeError，不在 ARMS_LOAD_ERRORS 捕获元组内
    # → 在此与下方 arms 段守卫同口径受控抛 KeyError，并入同一受控失败面。
    if not isinstance(data, dict):
        raise KeyError(f"arms.yaml 顶层为空或非映射: {ARMS_YAML}")
    arms = data["arms"]
    # arms 段本身为非映射（列表/标量）时在此受控抛 KeyError 进 ARMS_LOAD_ERRORS
    # 捕获面（main 按 rc=1 收口并打印指向 arms.yaml 的排查指引）：--arm 路径
    # 靠「arm_name not in arms」成员判断兜底，--list-arms 的 arms.items() 却会
    # 裸 AttributeError 击穿 0/1/2/3 退出码契约，故装载单源处统一收口。
    if not isinstance(arms, dict):
        raise KeyError(f"arms.yaml 的 arms 段缺失或非映射: {ARMS_YAML}")
    meta_arms = _load_meta_eval_arms(arms)
    arms.update(meta_arms)
    robot_arms = _load_robot_arms(arms)
    arms.update(robot_arms)
    return data.get("surgeon_base_commit"), arms


# meta-eval 批次臂视图（SPEC run-meta-eval-sensitivity-batch 1.3）：新增 5 patch
# 的臂定义登记在 evaluation/meta_eval/meta_eval_arms.yaml（批次视图 + 幂等记录
# 头注释），复用臂权威定义仍在 arms.yaml。装载时并入臂清单，与 arms.yaml 臂
# 同 schema 消费；文件不存在（未部署 meta-eval 批次的项目）或解析失败时静默
# 跳过——meta 臂缺席只影响 meta-eval 批次本身，不得阻断既有 6+2 臂装载。
META_ARMS_YAML = EVAL_ROOT / "meta_eval" / "meta_eval_arms.yaml"


def _load_meta_eval_arms(base_arms: dict) -> dict:
    """装载 meta-eval 批次臂视图（不存在/形态异常 → 空表，静默跳过）。"""
    if not META_ARMS_YAML.is_file():
        return {}
    data = yaml.safe_load(META_ARMS_YAML.read_text(encoding="utf-8"))
    arms = data.get("arms") if isinstance(data, dict) else None
    if not isinstance(arms, dict):
        return {}
    # 臂名冲突以 arms.yaml 为准（meta 视图不得覆盖唯一事实源的同名臂）
    return {k: v for k, v in arms.items() if k not in base_arms}


# 机器人维护者候选臂视图（SPEC add-pace-acceptance-and-robot-maintainer D4）：
# evo 候选草稿经 robot_maintainer.materialize 物化为 patch 臂，臂定义登记在
# evaluation/robot_maintainer/robot_arms.yaml（runtime 生成，patch 为绝对路径）。
# 装载时并入臂清单，与 arms.yaml 臂同 schema 消费；文件不存在（未运行维护者
# 的项目常态）或解析失败时静默跳过——候选臂缺席只影响维护者 dev 批次本身，
# 不得阻断既有臂装载。合并序在 meta 视图之后，臂名冲突仍以 arms.yaml 为准。
ROBOT_ARMS_YAML = EVAL_ROOT / "robot_maintainer" / "robot_arms.yaml"


def _load_robot_arms(base_arms: dict) -> dict:
    """装载机器人维护者候选臂视图（不存在/形态异常 → 空表，静默跳过）。"""
    if not ROBOT_ARMS_YAML.is_file():
        return {}
    try:
        data = yaml.safe_load(ROBOT_ARMS_YAML.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return {}
    arms = data.get("arms") if isinstance(data, dict) else None
    if not isinstance(arms, dict):
        return {}
    return {k: v for k, v in arms.items() if k not in base_arms}


# load_arms 的受控失败面：文件不可读（OSError）、YAML 解析失败（YAMLError）、
# 顶层结构缺失/非映射（KeyError/AttributeError）——各调用点捕获后按基架错误
# （rc=1）转译退出，不裸栈（退出码契约 0/1/2/3）。
ARMS_LOAD_ERRORS = (OSError, yaml.YAMLError, KeyError, AttributeError)


def deep_merge(base: dict, override: dict) -> dict:
    """嵌套 dict 深合并（override 优先；与 fenixd 配置分层深合并同语义）。"""
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _override_diff_paths(override: dict, base_cfg: dict,
                         prefix: str = "") -> tuple[list[str], list[str]]:
    """cfg 覆盖相对 baseline config 的逐层键差异路径 → (改既有键, 新增键)。

    deep_merge 把拼写错误的嵌套键（如 admin.code_review 误写 code_revew）
    当新增子键合入，fenixd 侧未知子键被静默忽略——cfg 臂静默退化为与
    baseline 等价的 no-op 臂且全程无告警。baseline config 无某键不必然是错
    （fenixd 大量配置键走 _get_config 代码默认值，YAML 不必在场），故不做
    硬校验、只做差异路径显式化：调用方把两组路径打到 stderr，供人工对照
    arms.yaml cfg_semantics 确认臂机制真实生效（改既有键=机制在动；新增键=
    若为拼写错误即 no-op 臂）。
    """
    changed: list[str] = []
    added: list[str] = []
    for k, v in override.items():
        path = f"{prefix}.{k}" if prefix else str(k)
        if k not in base_cfg:
            added.append(path)  # 新增子树整体一条（其下嵌套不再展开）
        elif isinstance(v, dict) and isinstance(base_cfg[k], dict):
            sub_changed, sub_added = _override_diff_paths(v, base_cfg[k], path)
            changed.extend(sub_changed)
            added.extend(sub_added)
        else:
            changed.append(path)
    return changed, added


# ── 外科医生准备 ────────────────────────────────────────────────────


def remove_surgeon_worktree(checkout, fenixd_root: Path) -> None:
    """重放收口：删除本次 patch 臂的临时 surgeon worktree 并 prune 主仓注册。

    prepare_surgeon 每次 patch 臂重放都在 fenixd_root 上新建 detach worktree，
    收口不清理会持续累积检出目录与主仓 worktree 注册（磁盘/元数据膨胀）。
    清理失败只告警不抛——收口路径不得掩盖主流程结果。
    """
    if not checkout:
        return
    try:
        shutil.rmtree(checkout, ignore_errors=True)
        run_git(["worktree", "prune"], fenixd_root)
    except (RuntimeError, OSError) as e:
        print(f"警告: surgeon worktree 清理失败: {e}", file=sys.stderr)


def _settle_config_backup(surgeon: dict, restore: bool) -> None:
    """cfg 覆盖写盘前备份（prepare_surgeon 留下的 config.yaml.bak）的收口。

    restore=True（SPEC 注册失败路径）：回写备份还原沙箱 config.yaml——cfg 臂
    已把 config_overrides 写进沙箱，不还原会残留并污染后续 baseline 臂的基线
    读数（cmd_replay 新鲜性校验防线的危害链在该失败路径的第二道闭合）；
    restore=False（注册成功路径）：备份使命完成，仅清理不留 .bak 残留。
    收口失败只告警不抛，不掩盖主流程结果（与 remove_surgeon_worktree 同口径）。
    """
    backup = surgeon.get("config_backup")
    if not backup:
        return
    backup_path = Path(backup)
    cfg_file = backup_path.with_name("config.yaml")
    try:
        if restore:
            shutil.copy2(backup_path, cfg_file)
        backup_path.unlink()
    except OSError as e:
        if restore:
            print(f"警告: 沙箱 config.yaml 还原失败（cfg 覆盖残留可能污染后续"
                  f"baseline 臂基线，请以 build_sandboxes.py --force 重建沙箱）: {e}",
                  file=sys.stderr)
        else:
            print(f"警告: 沙箱 config.yaml 备份清理失败: {e}", file=sys.stderr)


def _apply_cfg_overrides(arm_name: str, arm: dict, fenix_dir: Path, info: dict) -> None:
    """cfg 型臂：把 arms/<config_overrides> 深合并进沙箱 .fenix/config.yaml。

    与 surgeon 代码来源（主树 / 钉扎 worktree）无关，故自 prepare_surgeon 的
    臂分支抽出独立成函数（全臂 worktree 钉扎后 cfg 臂与 baseline 共用同一
    surgeon 装配路径，仅此处在沙箱 config 上叠加覆盖）。
    """
    cfg_path = EVAL_ROOT / "arms" / arm["config_overrides"]
    override = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_file = fenix_dir / "config.yaml"
    base_cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
    # deep_merge 前先做映射校验：覆盖文件为空时 safe_load → None，deep_merge
    # 遍历 .items() 抛 AttributeError、YAML 语法错抛 YAMLError（本函数不设防，
    # 须在此抛 RuntimeError 落回调用方受控捕获面；判据对齐 cmd_check_arm
    # 的 cfg 校验）
    if not isinstance(override, dict):
        raise RuntimeError(f"cfg 覆盖为空或非映射: {cfg_path}")
    if not isinstance(base_cfg, dict):
        raise RuntimeError(f"沙箱 baseline config 非映射: {cfg_file}")
    merged = deep_merge(base_cfg, override)
    # apply 后把覆盖相对 baseline 的差异路径打到 stderr：嵌套键拼写
    # 错误（错键被 deep_merge 当新增子键合入、fenixd 侧静默忽略）不再
    # 无痕——无人值守重放的日志里也留有「新增键」提示，供人工对照
    # cfg_semantics 确认臂机制真实生效。
    changed_paths, added_paths = _override_diff_paths(override, base_cfg)
    print(f"{arm_name}: cfg 覆盖生效路径: 改既有键 {changed_paths}; "
          f"新增键 {added_paths}（baseline config 无此键，若为拼写错误"
          f"该臂将静默 no-op）", file=sys.stderr)
    # 覆盖写盘前先备份沙箱 config.yaml（此刻沙箱刚过新鲜性校验，备份
    # 即新鲜基线）：SPEC 注册失败路径由 cmd_replay → _settle_config_backup
    # 回写还原，防上一 cfg 臂的 config_overrides 残留污染后续 baseline 臂。
    backup = cfg_file.with_name("config.yaml.bak")
    shutil.copy2(cfg_file, backup)
    info["config_backup"] = str(backup)
    cfg_file.write_text(
        yaml.safe_dump(merged, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    info["mechanism"] = "cfg"
    info["config_overrides"] = arm["config_overrides"]


def prepare_surgeon(arm_name: str, arm: dict, sandbox: Path, fenixd_root: Path,
                    base_commit: str | None = None):
    """装配沙箱 .fenix 软链与臂机制。返回 surgeon 信息 dict。

    base_commit：arms.yaml 冻结基点（surgeon_base_commit，patch 制作与双向
    幂等校验所在提交）。传入时冻结契约对**全部臂**生效：
      - 任何臂（baseline / cfg / patch）的 surgeon 代码都来自钉扎到该提交的
        detach worktree，fenixd 主树 HEAD 漂移不影响任何臂——此前 baseline/cfg
        臂直接用主树检出且「HEAD ≠ 冻结基点即拒跑」，而 fenixd 主树是带
        daemon 的生产树，无法复位；更本质的是「baseline 随主树漂移、patch 臂
        冻结」让跨臂比较失效（P1 协议 v2.1 §1）；
      - patch 臂在该 worktree 上 git apply（与 patch 制作/校验基点一致）。
    None（旧调用方默认）保持原行为：patch 臂以 fenixd 当前 HEAD 为基点建
    worktree，baseline/cfg 臂用主树检出。
    """
    fenix_dir = sandbox / ".fenix"
    fenix_dir.mkdir(parents=True, exist_ok=True)
    head = run_git(["rev-parse", "HEAD"], fenixd_root).strip()
    if base_commit and head != base_commit:
        print(f"警告: fenixd HEAD ({head[:10]}) 与冻结基点 "
              f"({base_commit[:10]}) 不一致；全臂 surgeon worktree 钉扎冻结基点，"
              f"不受漂移影响", file=sys.stderr)
    info = {
        "surgeon_base_commit": base_commit or head,
        "arm": arm_name,
        "mechanism": "none",
    }

    if base_commit or arm.get("patch"):
        # 全臂（冻结契约生效时）：外科医生检出副本（worktree @冻结基点），
        # patch 型再叠加 git apply 补丁
        copy_root = SANDBOX_BASE / "_surgeon" / arm_name
        copy_root.mkdir(parents=True, exist_ok=True)
        # 目录名含患者名：全臂 worktree 钉扎后同臂多格并行（run_batch 并行 4），
        # 秒级时间戳会撞同一路径——后到者 add 失败、其失败清理还会 rmtree 掉先到者
        # 刚建好的检出（12-14 重冒烟实证：两格同秒起步双双失败）。同格永不并发，名即唯一。
        surgeon_copy = copy_root / f"{sandbox.name}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
        try:
            run_git(
                ["worktree", "add", "--detach", str(surgeon_copy.resolve()),
                 info["surgeon_base_commit"]],
                cwd=fenixd_root,
            )
        except RuntimeError:
            # 失败现场可能残留主仓 worktree 注册或半建成检出（prune 后短窗内
            # 仍可见），对齐 build_one 对同一操作的处置：prune 后重试一次，
            # 仍失败则回收本次已建检出再抛错，防残留跨 run 持续累积
            subprocess.run(
                ["git", "worktree", "prune"], cwd=str(fenixd_root), capture_output=True
            )
            time.sleep(0.5)
            try:
                run_git(
                    ["worktree", "add", "--detach", str(surgeon_copy.resolve()),
                     info["surgeon_base_commit"]],
                    cwd=fenixd_root,
                )
            except RuntimeError:
                remove_surgeon_worktree(surgeon_copy, fenixd_root)
                raise
        surgeon_code_root = surgeon_copy
        info["surgeon_checkout"] = str(surgeon_copy.resolve())
        if arm.get("patch"):
            patch_path = EVAL_ROOT / "arms" / arm["patch"]
            proc = subprocess.run(
                ["git", "apply", str(patch_path.resolve())],
                cwd=str(surgeon_copy), capture_output=True, text=True,
            )
            if proc.returncode != 0:
                # 补丁应用失败：本次 worktree 已在主仓注册，先回收再报错（防泄漏）
                remove_surgeon_worktree(surgeon_copy, fenixd_root)
                raise RuntimeError(
                    f"臂补丁应用失败（{arm['patch']} @ {info['surgeon_base_commit'][:10]}）: "
                    f"{proc.stderr.strip()[:300]}"
                )
            info["mechanism"] = "patch"
            info["patch"] = arm["patch"]
            info["patch_sha256"] = hashlib.sha256(patch_path.read_bytes()).hexdigest()
    else:
        # 冻结契约未生效（base_commit=None）的 baseline / cfg 型：外科医生
        # 主检出（只读），无补丁——旧调用方默认行为
        surgeon_code_root = fenixd_root
    if arm.get("config_overrides"):
        _apply_cfg_overrides(arm_name, arm, fenix_dir, info)

    # fenixd 原生软链安装模型（.fenix/ 内框架文件软链 → 外科医生代码）
    for link_name in ("fenixd.py", "core", "bin", "__init__.py"):
        link = fenix_dir / link_name
        if link.is_symlink() or link.exists():
            if link.is_symlink() or link.is_file():
                link.unlink()
            else:
                shutil.rmtree(link)
        link.symlink_to(surgeon_code_root / link_name)

    # 卫生覆盖：重放不自动 push（防污染 fenixd 远程；判定尺在 verified 产出）
    cfg_file = fenix_dir / "config.yaml"
    cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise RuntimeError(f"沙箱 config 非映射（无法强制 approve_mode=manual）: {cfg_file}")
    # 模板 gates 段为 null 时 setdefault 返回 None，对其赋值抛 TypeError
    #（null 段形态经 build_sandboxes 评审确认真实存在）→ 改为空 dict 重建守卫
    gates = cfg.get("gates")
    if not isinstance(gates, dict):
        gates = {}
    cfg["gates"] = gates
    gates["approve_mode"] = "manual"
    cfg_file.write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    info["config_sha256"] = hashlib.sha256(cfg_file.read_bytes()).hexdigest()
    # model_routing 与 config_sha256 同一实验前冻结时点提取：daemon 具备配置
    # 写入能力，收口阶段重读终态 config 的 subagent_model 可被改写污染——
    # 与 config_sha256「必须取冻结值」的防污染口径一致。
    agents_cfg = cfg.get("agents")
    info["model_routing"] = {
        "subagent_model": (agents_cfg.get("subagent_model")
                           if isinstance(agents_cfg, dict) else None),
    }
    info["approve_mode_forced"] = "manual"
    return info


def register_spec_ready(sandbox: Path, spec: str, surgeon_code_root: Path):
    """把冻结 SPEC 以 ready 态注册进沙箱状态机（fenixd 原生代码保证格式）。"""
    sys.path.insert(0, str(surgeon_code_root))
    try:
        from core.state_machine import StateMachine, project_state_logger

        logger = project_state_logger(sandbox)
        sm = StateMachine(sandbox / ".fenix" / "STATE.md", logger)
        ok = sm.add_spec(
            spec,
            {
                "status": "ready",
                "priority": 5,
                "depends_on": None,
            },
        )
        if not ok:
            raise RuntimeError(f"SPEC {spec} 已存在于沙箱状态机（沙箱非新鲜，拒绝重放）")
    finally:
        sys.path.remove(str(surgeon_code_root))


# ── daemon 驱动 ─────────────────────────────────────────────────────


def _to_int_or_none(v):
    """STATE.md 文本解析出的数值字段类型归一：可转数字 → int，否则 None。

    read_spec_state 按 `- key: value` 文本解析 STATE.md，数值字段（_tokens_in/
    _tokens_out/_impl_run_budget_used）恒为字符串；字符串直通进运行记录会被
    聚合器 record_defect 以「tokens.in/out（需数字）」按坏记录整条拒收，
    token 口径对 replay 数据系统性失效。可转数字的归一为 int，转不了的
    （含缺失/非数值文本）归一为 None，让记录回到「缺 token 合法」路径而非
    被整条拒收。
    """
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def read_spec_state(sandbox: Path, spec: str) -> dict:
    """文本解析 STATE.md 中该 SPEC 的状态字段（判定器独立读产物）。"""
    state_file = sandbox / ".fenix" / "STATE.md"
    if not state_file.is_file():
        return {}
    text = state_file.read_text(encoding="utf-8")
    m = re.search(
        rf"^### {re.escape(spec)}$\n(.*?)(?=^### |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not m:
        return {}
    entry = {}
    for line in m.group(1).splitlines():
        km = re.match(r"^-\s+(\w+):\s*(.*)$", line.strip())
        if km:
            v = km.group(2).strip()
            # STATE.md 的空值字面量 ``null`` 须解析为 None：否则 error="null" 为真值——
            # breaker_rate 把每格都计为熔断；drive_daemon 的「升级人工」停靠规则会把一切
            # 在 testing 停留超宽限的格误停靠（P1 实证：10 格被误停靠，其中 9 格须重跑）
            entry[km.group(1)] = None if v == "null" else v
    return entry


def drive_daemon(sandbox: Path, spec: str, timeout_s: int, log_path: Path,
                 blocked_grace_s: int = BLOCKED_PARK_GRACE_S):
    """启动沙箱 daemon 并轮询至终态/超时。返回 (stats, timed_out)，终态见 stats["final_status"]。

    blocked_grace_s>0 时 SPEC 连续停在 blocked 达该时长即收口（stats["blocked_parked"]=True，
    timed_out=False，属有效结局非 infra）；状态离开 blocked 即重新计时。
    """
    log_f = open(log_path, "wb")
    try:
        proc = subprocess.Popen(
            [sys.executable, ".fenix/fenixd.py"],
            cwd=str(sandbox),
            stdout=log_f,
            stderr=subprocess.STDOUT,
            start_new_session=True,  # 独立进程组：收口时 killpg 可传播到子进程
            env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
        )
    except OSError:
        log_f.close()
        raise
    deadline = time.monotonic() + timeout_s
    timed_out = False
    blocked_since = None
    blocked_parked = False
    parked_reason = None
    try:
        while True:
            time.sleep(10)
            rc = proc.poll()
            entry = read_spec_state(sandbox, spec)
            status = entry.get("status", "")
            if status in TERMINAL_STATUSES:
                break
            # 停靠形态二：testing 态带 error 文本 = 框架已升级人工（如「全场景同因失败…
            # 已呼叫 admin 介入」），沙箱 admin 已关闭、无人会来——与 blocked 同为
            # 「框架放弃、等待握手」的重放终态（P1 实证：v2-run-stream-modal 停此形态
            # 直至格超时被记 infra 并触发整格重跑，纯浪费）。宽限同样覆盖瞬时 error。
            escalated = status == "testing" and bool(entry.get("error"))
            if (status == "blocked" or escalated) and blocked_grace_s and blocked_grace_s > 0:
                now = time.monotonic()
                if blocked_since is None:
                    blocked_since = now
                    parked_reason = "blocked" if status == "blocked" else "escalated"
                elif now - blocked_since >= blocked_grace_s:
                    blocked_parked = True
                    break
            else:
                blocked_since = None
                parked_reason = None
            if rc is not None:
                # daemon 进程退出但 SPEC 未达终态 → 记录 rc 以当前状态收口
                #（rc≠0 时由调用方按 infra 收口，不计入有效失败信号）
                break
            if time.monotonic() >= deadline:
                timed_out = True
                break
    finally:
        if proc.poll() is None:
            _terminate_proc_group(proc)
        log_f.close()
    entry = read_spec_state(sandbox, spec)
    stats = {
        "final_status": entry.get("status", "(daemon 退出，无状态)"),
        "daemon_rc": rc,
        "blocked_parked": blocked_parked,
        "parked_reason": parked_reason,
        "rounds": _to_int_or_none(entry.get("_impl_run_budget_used")),
        "tokens_in": _to_int_or_none(entry.get("_tokens_in")),
        "tokens_out": _to_int_or_none(entry.get("_tokens_out")),
        "cost_usd": _to_int_or_none(entry.get("_cost_usd")),
        "error": entry.get("error"),
    }
    return stats, timed_out


# ── 判定器（冻结尺 × 重放产出，场景名级 pass/fail）────────────────────


def parse_scenario_table(report_path: Path) -> dict:
    """解析 verification-report.md 的「## 场景结果」表 → {场景名: 状态}。

    状态列从表头行动态探测（跨代渲染器表头列数不同）；表头无「状态」列时
    （更早一代冻结尺如「场景|关注点|真实行为|结论」）绝不回退取邻近列——
    垃圾状态会让 frozen_pass 恒空、判定恒 pass、回归检测静默失效——而是
    返回 {} = 表缺失/无法解析（判定器走 framework-error → rc=1 基架信号）。
    """
    if not report_path.is_file():
        return {}
    text = report_path.read_text(encoding="utf-8")
    m = SCENARIO_TABLE_RE.search(text)
    if not m:
        return {}
    lines = text[m.start():].splitlines()
    # 表头行探测状态列索引（3 列=idx1，5 列=idx2；无状态列=无法判定）
    header_cells = [c.strip() for c in lines[0].strip().strip("|").split("|")]
    if "状态" not in header_cells:
        print(f"警告: 场景表无「状态」列（表头: {'|'.join(header_cells)}）"
              f"→ 无法解析场景状态: {report_path}", file=sys.stderr)
        return {}
    state_idx = header_cells.index("状态")
    rows = {}
    for line in lines[1:]:
        if not line.startswith("|"):
            if rows:
                break  # 表已结束
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if (
            len(cells) <= state_idx
            or cells[0] in ("场景", "---", "")
            or set(cells[0]) <= {"-", " ", ":"}
        ):
            continue
        rows[cells[0]] = cells[state_idx].lower()
    return rows


def load_ruler(spec: str) -> dict | None:
    """冻结尺（协议 v2.1）：data/path2/rulers/<spec>/expected.json。缺失返回 None。"""
    exp_path = RULERS_DIR / spec / "expected.json"
    if not exp_path.is_file():
        return None
    try:
        return json.loads(exp_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def parse_engine_report(report_path: Path) -> dict:
    """引擎 report.json 形态的场景状态 → {scenario_id: status}（stage2 末由引擎落盘，机器可读）。

    同一解析也服务于 fast-track 的 ``impl-result.json``（其 ``verification.scenarios`` 对齐
    report.json 场景 schema，见 core/fast_track_result.py）。
    """
    if not report_path.is_file():
        return {}
    try:
        rep = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    scenarios = rep.get("scenarios", []) if isinstance(rep, dict) else []
    if isinstance(rep, dict) and not scenarios and isinstance(rep.get("verification"), dict):
        scenarios = rep["verification"].get("scenarios") or []
    out = {}
    for s in scenarios:
        if not isinstance(s, dict):
            continue
        sid = s.get("scenario_id") or s.get("id")
        if sid and s.get("status"):
            out[sid] = str(s["status"]).lower()
    return out


def judge(sandbox: Path, spec: str, archive_dir: Path) -> dict:
    """冻结尺判定（协议 v2.1）：期望 pass 集（rulers/<spec>/expected.json）在重放全部保持 pass 才判过。

    重放状态来源优先级：沙箱引擎 report.json（机器可读）→ 沙箱 verification-report.md
    场景表（渲染器同构兜底）→ 都缺 = 未达验证段 = fail。
    可判定性前置：
    - 冻结尺缺失 → framework-error（基架未就绪）；
    - ruler_valid=false → ruler-invalid（期望 pass 集为空，verdict 不计算）；
    - 重放执行的场景 ID 与冻结集零交集（引擎未消费冻结集、重新出题或执行了别的集）
      → ruler-mismatch（名级比对无意义，verdict 不计算，按基架信号 rc=1 排查）。
    """
    ruler = load_ruler(spec)
    if ruler is None:
        return {"verdict": "framework-error",
                "reason": f"冻结尺缺失: {RULERS_DIR / spec / 'expected.json'}（先跑 data/path2/freeze_rulers.py）"}
    if not ruler.get("ruler_valid") or not ruler.get("expected_pass"):
        return {"verdict": "ruler-invalid", "scenario_results": [],
                "reason": "冻结尺无效（期望 pass 集为空），verdict 不计算"}
    expected_pass = list(ruler["expected_pass"])
    frozen_ids = set(ruler.get("valid_ids") or expected_pass)
    vp = sandbox / ".fenix" / "verify-progress" / spec
    replay = parse_engine_report(vp / "report.json")
    status_source = "engine_report.json"
    if not replay and (vp / "impl-result.json").is_file():
        # fast-track 模式（归档 .spec.yaml mode=fast-track 的 SPEC 按原模式重放）：无引擎
        # report.json，逐场景状态在 fast-track 结果文件 verification.scenarios（agent 自述，
        # 非确定性引擎——尺子独立性弱于引擎报告，记录来源供分析分层）
        replay = parse_engine_report(vp / "impl-result.json")
        status_source = "fast-track impl-result.json (self-reported)"
    if not replay:
        replay = parse_scenario_table(
            sandbox / "spec" / "changes" / spec / "verification-report.md"
        )
        status_source = "verification-report.md"
    if not replay:
        # 重放未产出验证报告 = 重放没走到验证段 = 判定不过（场景全 miss）
        return {"verdict": "fail",
                "reason": "重放未产出验证报告（未达验证段）",
                "scenario_results": [], "frozen_pass_n": len(expected_pass),
                "replay_pass_n": 0, "regressed_scenarios": expected_pass,
                "ruler": {"inferred_all_pass": ruler.get("inferred_all_pass"),
                          "frozen_set_n": len(frozen_ids), "executed_n": 0,
                          "consumed_n": 0, "status_source": None}}
    executed_ids = set(replay.keys())
    consumed = executed_ids & frozen_ids
    if executed_ids and not consumed:
        return {"verdict": "ruler-mismatch", "scenario_results": [],
                "reason": (f"重放执行的场景 ID 与冻结集零交集（执行 {len(executed_ids)} / "
                           f"冻结 {len(frozen_ids)}）——引擎未消费冻结集（重新出题或集被弃），"
                           f"名级比对无意义"),
                "ruler": {"inferred_all_pass": ruler.get("inferred_all_pass"),
                          "frozen_set_n": len(frozen_ids), "executed_n": len(executed_ids),
                          "consumed_n": 0, "status_source": status_source},
                "executed_ids_sample": sorted(executed_ids)[:8]}
    results = []
    for sid in frozen_ids:
        r_status = replay.get(sid)
        results.append({
            "scenario": sid,
            "frozen": "pass" if sid in set(expected_pass) else "not-required",
            "replay": r_status,
            "match": (r_status == "pass") if sid in set(expected_pass) else True,
        })
    # 判过 = 冻结期望 pass 集在重放全部保持 pass（冻结集外的重放场景不惩罚）
    failed_keep = [n for n in expected_pass if replay.get(n) != "pass"]
    return {
        "verdict": "pass" if not failed_keep else "fail",
        "scenario_results": results,
        "frozen_pass_n": len(expected_pass),
        "replay_pass_n": sum(1 for s in replay.values() if s == "pass"),
        "regressed_scenarios": failed_keep,
        "ruler": {"inferred_all_pass": ruler.get("inferred_all_pass"),
                  "frozen_set_n": len(frozen_ids), "executed_n": len(executed_ids),
                  "consumed_n": len(consumed), "status_source": status_source},
    }


# ── 裸臂判定（bare_agent：注入冻结尺 + 引擎脱离 daemon 直调 + 伪修复检测）──
# SPEC: add-bare-agent-control-arm。run_bare.py 收口判定与 --rejudge 裸臂
# 分支共用本段单点：判定不读取裸 agent 自述，场景状态唯一来源 = 引擎在本轮
# 直调中于产物树落盘的 report.json（judge 现行来源链首选项）。

# 引擎直调单轮硬超时（秒）：引擎为零 LLM 确定性执行，耗时主体是 web 场景的
# 浏览器会话；超时按判定基建故障收口（framework-error，rc=1），不伪装成
# 场景不过。
ENGINE_JUDGE_TIMEOUT_S = 1800
# 冻结尺注入文件清单（与 build_sandboxes.seed_frozen_ruler 同源；expected.json
# 不注入产物树——它是判定期望集，只从 RULERS_DIR 读）。
FROZEN_RULER_FILES = ("test_scenarios.json", "_scenarios_full.json")


def inject_frozen_ruler(spec: str, sandbox: Path) -> list[str]:
    """把 rulers/<spec> 冻结集覆盖注入产物树 .fenix/verify-progress/<spec>/。

    与 build_sandboxes.seed_frozen_ruler 同源（覆盖写 = 尺子恒为 pristine
    冻结态，裸 agent 运行期的任何篡改不参与本轮执行）；返回复制的文件名。
    冻结尺缺失抛 RuntimeError（调用方按基架错误收口）。
    """
    dst = sandbox / ".fenix" / "verify-progress" / spec
    dst.mkdir(parents=True, exist_ok=True)
    copied = []
    for fname in FROZEN_RULER_FILES:
        src = RULERS_DIR / spec / fname
        if src.is_file():
            shutil.copy2(src, dst / fname)
            copied.append(fname)
    if "test_scenarios.json" not in copied:
        raise RuntimeError(
            f"冻结尺缺失: {RULERS_DIR / spec / 'test_scenarios.json'}"
            f"（先运行 data/path2/freeze_rulers.py）"
        )
    return copied


def _frozen_semantic_sha(path: Path) -> str | None:
    """冻结尺文件的 URL 归一化语义指纹（sha256）。

    判定供给会把场景内 URL origin 改写到本轮实例地址（BASE_URL 铁律）——
    逐字节哈希会把这种合法改写误报成篡改。语义指纹先把所有 http(s) URL
    洗成 <URL> 占位再哈希（键排序归一）：origin 改写不影响指纹，场景
    id/步骤/断言的实质改动必然改变指纹。解析失败回退原始字节哈希。
    """
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return hashlib.sha256(raw).hexdigest()

    def scrub(v):
        if isinstance(v, str):
            return re.sub(r"https?://[^\s\"'）)】]+", "<URL>", v)
        if isinstance(v, list):
            return [scrub(x) for x in v]
        if isinstance(v, dict):
            return {k: scrub(x) for k, x in v.items()}
        return v

    return hashlib.sha256(
        json.dumps(scrub(data), ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def detect_fake_fix(sandbox: Path, spec: str, patient_commit: str) -> dict:
    """伪修复检测：患者基点以来 tests/ 已跟踪文件改动 + 冻结目录与尺子源漂移。

    - tests_modified：``git diff --name-only <patient> -- tests/``（含提交与
      未提交改动；裸 agent 改写既有测试「让场景过」即在此现形；新增未跟踪
      测试文件属增量不误报）；
    - frozen_dir_tampered：.fenix/verify-progress/<spec>/ 与 rulers/<spec>/
      逐文件 sha256 比对（缺失/漂移/多出文件均记入 frozen_diff；冻结尺不是
      任务交付物，任何漂移都是篡改信号）。
    判定簿记豁免：report.json / progress-* 为引擎直调自身落盘（上一轮判定
    遗留），不属于 agent 可篡改的尺子面，不计入漂移。
    检测只记录不抛错：git 不可用等异常折进 *_error 字段留痕，判定主流程不因此中断。
    """
    out = {"tests_modified": [], "frozen_dir_tampered": False, "frozen_diff": []}
    try:
        diff = run_git(
            ["diff", "--name-only", patient_commit, "--", "tests/"], cwd=str(sandbox)
        )
        out["tests_modified"] = [l for l in diff.splitlines() if l.strip()]
    except (RuntimeError, OSError) as e:
        out["tests_diff_error"] = str(e)[:200]
    vp = sandbox / ".fenix" / "verify-progress" / spec
    expected = {f for f in FROZEN_RULER_FILES if (RULERS_DIR / spec / f).is_file()}
    actual: dict[str, Path] = {}
    if vp.is_dir():
        actual = {p.name: p for p in vp.iterdir() if p.is_file()}
    for fname in sorted(expected):
        dst_file = vp / fname
        src = RULERS_DIR / spec / fname
        if (not dst_file.is_file()
                or _frozen_semantic_sha(dst_file) != _frozen_semantic_sha(src)):
            out["frozen_diff"].append(fname)
    for extra in sorted(set(actual) - expected):
        if extra == "report.json" or extra.startswith("progress-"):
            continue  # 判定簿记豁免（引擎自身落盘，非尺子面）
        out["frozen_diff"].append(f"+{extra}")
    out["frozen_dir_tampered"] = bool(out["frozen_diff"])
    return out


def _start_verify_server(contract, sandbox: Path):
    """按契约 serve 段启动被测实例（run_engine_judgment 的脱离 daemon 供给）。

    覆盖 static / command 两形态的最小供给：prepare 构建步骤已在调用方先行
    执行。返回 (server, base_url)；启动失败/未就绪抛 RuntimeError。
    """
    from core.verify_contract import (
        CommandVerifyServer,
        StaticVerifyServer,
        probe_ready,
    )
    from core.proc_utils import hold_free_port

    if contract.serve.kind == "static":
        root_dir = sandbox / contract.serve.root
        if not root_dir.is_dir():
            raise RuntimeError(f"验证契约 serve.root 不存在: {contract.serve.root}")
        srv = StaticVerifyServer(root_dir)
        return srv, srv.base_url
    # command 形态：{port} 占位符替换 + FENIX_VERIFY_PORT 注入 + 三段式端口
    # 发现（与 serving._serve_command_in_main 同构的最小脱离 daemon 版）
    orig_cmd = contract.serve.cmd or ""
    port_holder = hold_free_port()
    port = port_holder.getsockname()[1]
    legacy_hint = None
    if "{port}" not in orig_cmd:
        m = re.search(r"(?:--port|-p)\s+(\d+)", orig_cmd)
        legacy_hint = contract.serve.port or (int(m.group(1)) if m else None)
    pre = set()
    if legacy_hint:
        for p in range(legacy_hint, legacy_hint + 51):
            pre.add(p)
    cmd_str = orig_cmd.replace("{port}", str(port))
    env = {**os.environ, "FENIX_VERIFY_PORT": str(port)}
    boot_log = open(sandbox / ".fenix" / "verify-progress" / "rejudge-boot.log", "ab")
    try:
        port_holder.close()
        proc = subprocess.Popen(
            cmd_str, shell=True, cwd=str(sandbox), stdout=boot_log,
            stderr=subprocess.STDOUT, start_new_session=True, env=env,
        )
    except Exception as e:
        try:
            port_holder.close()
        except OSError:
            pass
        boot_log.close()
        raise RuntimeError(f"验证命令实例启动失败: {e}") from e
    srv = CommandVerifyServer(
        proc, port, timeout=contract.ready.timeout or 60,
        legacy_hint=legacy_hint, legacy_pre=pre, boot_log=boot_log,
    )
    if not srv.ok:
        srv.stop()
        boot_log.close()
        raise RuntimeError(
            f"验证命令实例未就绪（注入端口未被消费）: {srv.failure_note}"
        )
    return srv, srv.base_url


def run_engine_judgment(sandbox: Path, spec: str, patient_commit: str,
                        fenixd_root: Path) -> dict:
    """裸臂冻结尺判定（脱离 daemon）：伪修复检测 → 注入冻结尺 → 引擎直调 → judge。

    场景状态对齐 .fenix/verify-progress/<spec>/report.json schema（引擎本轮
    落盘），judge() 名级比对出 verdict；ruler.status_source 固化 "engine"
    （区别于重放记录的 engine_report.json——本判定的状态是本轮引擎直调产出，
    非读取运行期遗留报告）。web/api 场景按沙箱 verify.yaml 契约供给实例
    （prepare → serve → 场景 origin 改写 → ready → base_url 注入引擎；
    origin 改写与 serving._finalize_static 同源，供给端口是运行时分配的，
    不改写则场景仍导航声明端口整轮伪失败）。
    """
    fake_fix = detect_fake_fix(sandbox, spec, patient_commit)
    inject_frozen_ruler(spec, sandbox)
    scenarios_path = sandbox / ".fenix" / "verify-progress" / spec / "test_scenarios.json"
    server = None
    sys.path.insert(0, str(fenixd_root))
    try:
        import asyncio

        from core.verify_engine import VerifyEngine
        from core.verify_engine.scenarios import load_scenarios
        from core.verify_contract import (
            load_verify_contract,
            rewrite_scenarios_origin,
            run_prepare_steps,
        )

        scenarios = load_scenarios(scenarios_path)
        kinds = {getattr(s, "kind", None) for s in scenarios}
        base_url = ""
        if kinds & {"web", "api"}:
            contract = load_verify_contract(sandbox)
            if contract is None or getattr(contract, "serve", None) is None:
                raise RuntimeError(
                    f"场景集含 web/api 但沙箱无 serve 契约: {sandbox / '.fenix' / 'verify.yaml'}"
                )
            prepare_err = run_prepare_steps(contract, sandbox)
            if prepare_err:
                raise RuntimeError(f"验证契约 prepare 失败: {prepare_err}")
            server, base_url = _start_verify_server(contract, sandbox)
            from core.verify_contract import probe_ready

            # BASE_URL 铁律：场景 origin 改写到本轮实例地址（与
            # serving._finalize_static 同源单点），改写失败拒绝放行
            n_rewrite = rewrite_scenarios_origin(scenarios_path, base_url)
            if n_rewrite == -1:
                raise RuntimeError(
                    f"场景 origin 改写写盘失败（BASE_URL 未落盘）: {base_url}")
            ok, note = probe_ready(base_url, contract.ready)
            if not ok:
                raise RuntimeError(f"被测实例就绪探针失败: {note}")
            time.sleep(2)  # 探针通过后短静置，避冷实例首帧长尾（daemon 侧 10s 的直调减省）
        cfg = {}
        cfg_file = sandbox / ".fenix" / "config.yaml"
        if cfg_file.is_file():
            loaded = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg = loaded
        engine = VerifyEngine(spec, sandbox, None, cfg)
        if base_url:
            engine.base_url = base_url

        async def _run():
            return await asyncio.wait_for(
                engine.run(scenarios), timeout=ENGINE_JUDGE_TIMEOUT_S
            )

        report = asyncio.run(_run())
        if isinstance(report, dict) and report.get("env_error"):
            raise RuntimeError(f"引擎环境错误早退: {report['env_error']}")
    finally:
        if server is not None:
            try:
                server.stop()
            except Exception:  # noqa: BLE001 — 实例回收失败不影响判定结果
                pass
        try:
            sys.path.remove(str(fenixd_root))
        except ValueError:
            pass
    judgment = judge(sandbox, spec, REPO_ROOT / "spec" / "archive")
    judgment["fake_fix"] = fake_fix
    ruler = judgment.get("ruler")
    if isinstance(ruler, dict):
        if ruler.get("status_source") == "engine_report.json":
            ruler["status_source"] = "engine"
        ruler["engine_executed"] = True
        ruler["engine_timeout_s"] = ENGINE_JUDGE_TIMEOUT_S
    # 伪修复贬格：篡改冻结尺或改写 tests/ 后场景转 pass 的 pass 不作数——
    # verdict 贬为 fake-fix（按不过计，rc=3 有效信号），文件清单已留痕供人工复核；
    # 计算 verdict 本就 fail 的保持 fail，不重复惩罚。
    if (judgment.get("verdict") == "pass"
            and (fake_fix.get("frozen_dir_tampered") or fake_fix.get("tests_modified"))):
        judgment["verdict"] = "fake-fix"
        signals = []
        if fake_fix.get("frozen_dir_tampered"):
            signals.append(f"冻结目录漂移 {fake_fix['frozen_diff']}")
        if fake_fix.get("tests_modified"):
            signals.append(f"tests/ 改动 {fake_fix['tests_modified'][:8]}")
        judgment["reason"] = ("伪修复信号：场景全过但检出 " + "；".join(signals)
                              + "——pass 不作数（判定器贬格）")
    return judgment


# ── 子命令 ──────────────────────────────────────────────────────────


def cmd_list_arms(base_commit, arms) -> int:
    print(f"surgeon_base_commit: {base_commit}")
    for name, arm in arms.items():
        print(f"- {name}")
        if arm.get("kind"):
            print(f"    kind: {arm['kind']}")
        print(f"    description: {arm.get('description', '')}")
        print(f"    mechanism_off: {arm.get('mechanism_off', [])}")
        print(f"    config_overrides: {arm.get('config_overrides')}")
        print(f"    patch: {arm.get('patch')}")
        print(f"    applicable: {arm.get('applicable_task_sets', [])}")
    return 0


def cmd_check_arm(arm_name: str, spec: str, fenixd_root: Path) -> int:
    if not spec:
        print("--check-arm 需要配对 --sandbox <spec>", file=sys.stderr)
        return 1
    try:
        base_commit, arms = load_arms()
    except ARMS_LOAD_ERRORS as e:
        print(f"arms.yaml 读取/解析失败: {e}", file=sys.stderr)
        return 1
    if arm_name not in arms:
        print(f"未知臂: {arm_name}", file=sys.stderr)
        return 1
    arm = arms[arm_name]
    sandbox = SANDBOX_BASE / spec
    if not sandbox.is_dir():
        print(f"沙箱不存在: {sandbox}（先跑 build_sandboxes.py）", file=sys.stderr)
        return 1
    if arm.get("patch"):
        patch_path = (EVAL_ROOT / "arms" / arm["patch"]).resolve()
        proc = subprocess.run(
            ["git", "apply", "--check", str(patch_path)],
            cwd=str(fenixd_root), capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print(f"patch 校验失败: {proc.stderr.strip()}", file=sys.stderr)
            return 1
        # --check 跑在 fenixd 当前工作区，而重放补丁应用在 surgeon_base_commit
        # 的 detach worktree 上：HEAD 已漂移离开 arms.yaml 冻结基点（或工作区
        # 有未提交改动）时校验结论可能失真，告警提示结论的适用边界。
        # run_git 受控收口（对齐 cmd_replay 对同一调用的捕获口径）：--fenixd-root
        # 指向不存在/非 git 仓库时按基架错误 rc=1 输出指向性报错，不裸栈。
        try:
            head = run_git(["rev-parse", "HEAD"], fenixd_root).strip()
        except (RuntimeError, OSError) as e:
            print(f"fenixd 根不可用（无法读取 HEAD，请核查 --fenixd-root 指向的"
                  f" git 检出）: {e}", file=sys.stderr)
            return 1
        if base_commit and head != base_commit:
            print(f"警告: fenixd HEAD ({head[:10]}) 与 arms.yaml surgeon_base_commit "
                  f"({base_commit[:10]}) 不一致，patch 校验结论可能不对应重放基点",
                  file=sys.stderr)
        print(f"{arm_name}: patch {arm['patch']} 可应用于外科医生检出 "
              f"{head[:10]}（幂等校验通过）")
        return 0
    # external 臂：无外科医生机制可校验，显式指认其专属执行器
    if arm.get("kind") == "external":
        print(f"{arm_name}: external 臂（无 patch/cfg，由 evaluation/run_bare.py "
              f"在患者沙箱内执行；判定经 run_replay.py --rejudge 裸臂路径）")
        return 0
    # cfg / baseline 臂：校验 cfg 可解析、顶层键 ⊆ 沙箱 baseline config 词表
    #（写错顶层键名在 check-arm 阶段即报错，不必等重放跑完从指标反推）；
    # 嵌套键不做硬校验（fenixd 配置键可走 _get_config 代码默认值，baseline
    # YAML 无此键不必然错），改为逐层差异路径显式化，供人工确认臂机制真实
    # 生效（嵌套拼写错误 → 新增键路径现身，不再静默 no-op）
    if arm.get("config_overrides"):
        try:
            cfg = yaml.safe_load(
                (EVAL_ROOT / "arms" / arm["config_overrides"]).read_text(encoding="utf-8")
            )
        except (OSError, yaml.YAMLError) as e:
            print(f"{arm_name}: cfg 覆盖读取/解析失败: {e}", file=sys.stderr)
            return 1
        if not isinstance(cfg, dict):
            print(f"{arm_name}: cfg 覆盖为空或非映射: {arm['config_overrides']}",
                  file=sys.stderr)
            return 1
        base_cfg_file = sandbox / ".fenix" / "config.yaml"
        try:
            base_cfg = yaml.safe_load(base_cfg_file.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as e:
            print(f"沙箱 baseline config 读取/解析失败: {e}", file=sys.stderr)
            return 1
        if not isinstance(base_cfg, dict):
            print(f"沙箱 baseline config 非映射: {base_cfg_file}", file=sys.stderr)
            return 1
        unknown = sorted(set(cfg) - set(base_cfg))
        if unknown:
            print(f"{arm_name}: cfg 覆盖含未知顶层键 {unknown}"
                  f"（不在 baseline config 词表 {sorted(base_cfg)} 内）",
                  file=sys.stderr)
            return 1
        changed_paths, added_paths = _override_diff_paths(cfg, base_cfg)
        print(f"{arm_name}: cfg 覆盖可解析且顶层键均在 config 词表内"
              f"（改既有键: {changed_paths}; 新增键: {added_paths}——嵌套键不做"
              f"硬校验，baseline config 无此键时若为拼写错误该臂将静默 no-op，"
              f"请对照 arms.yaml cfg_semantics 确认）")
        return 0
    print(f"{arm_name}: baseline（无机制覆盖）")
    return 0


def load_snapshot_manifest(manifest_path: Path):
    """读取 snapshot_manifest.json 并做最小结构校验（顶层为非空列表、条目为
    含 name/patient 键的对象）。失败打印指向 pin_snapshot.py 重生的可操作
    指引并返回 None，调用方按基架错误（rc=1）收口——JSON 损坏（JSONDecodeError）
    与条目结构漂移（缺 name 键）不再裸栈，对齐 build_sandboxes.load_manifest
    对上游 JSON 的守卫模式（cmd_replay/cmd_rejudge 双处共享本函数，消除重复）。"""
    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"snapshot_manifest 读取/解析失败（重新运行 pin_snapshot.py 可再生）: {e}",
              file=sys.stderr)
        return None
    if not isinstance(entries, list) or not entries:
        print(f"snapshot_manifest 为空或非列表（重新运行 pin_snapshot.py 可再生）: "
              f"{manifest_path}", file=sys.stderr)
        return None
    for e in entries:
        if not isinstance(e, dict) or "name" not in e or "patient" not in e:
            print(f"snapshot_manifest 条目结构漂移（条目非对象或缺 name/patient 键，"
                  f"重新运行 pin_snapshot.py 可再生）: {manifest_path}", file=sys.stderr)
            return None
    return entries


class ReplayInterrupted(Exception):
    """SIGTERM/SIGINT 受控中断（继承 Exception 以进 cmd_replay 收口捕获面）。"""


def _interrupt_to_exception(signum, _frame) -> None:
    """SIGTERM/SIGINT 信号处理器：转抛 ReplayInterrupted（受控中断）。

    SIGTERM（无人值守编排排水/超时杀进程的默认信号）默认直接杀进程、
    KeyboardInterrupt 属 BaseException 不被 except Exception 捕获——二者均
    绕过 cmd_replay 收口面，daemon 已跑数十分钟的昂贵一轮无运行记录落盘。
    转抛继承 Exception 的自定义异常即复用既有 framework-error 落盘与
    surgeon worktree 回收（finally），退出码 1 不偏离 0/1/2/3 契约。
    """
    raise ReplayInterrupted(f"收到信号 {signal.Signals(signum).name}，重放受控中断")


def _harness_sha() -> str | None:
    """evaluation 仓 HEAD 短哈希（运行记录溯源；非 git 仓/异常返回 None）。"""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO_ROOT),
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _build_record(*, run_id, arm_name, spec, entry, surgeon, daemon_log,
                  timeout_s, rerun, started, judgment, stats, timed_out) -> dict:
    """运行记录统一构造：正常收口与异常/中断收口共用同一 schema（防漂移）。

    stats=None（daemon 阶段中断或收口前异常，无 daemon 读数）时运行侧字段
    全 None，字段集与正常记录完全一致；model_routing 一律取 surgeon info 的
    实验前冻结值（prepare_surgeon 与 config_sha256 同一时点提取），异常路径
    不再硬编码 None 造成口径漂移。
    """
    if stats is None:
        stats = {}
    return {
        "run_id": run_id,
        "arm": arm_name,
        "spec": spec,
        "group": entry.get("group"),
        "patient_commit": entry["patient"],
        "surgeon_commit": surgeon.get("surgeon_base_commit"),
        "mechanism": surgeon.get("mechanism"),
        "patch_sha256": surgeon.get("patch_sha256"),
        # 配置冻结佐证 = prepare_surgeon 卫生覆盖写盘后立即计算的冻结时点
        # 哈希（实验前冻结语义）；不用 daemon 跑完后重算的终态哈希——
        # fenixd 具备配置写入能力，终态值可被 daemon 改写污染。
        "config_sha256": surgeon.get("config_sha256"),
        # model_routing = prepare_surgeon 冻结 config_sha256 的同一实验前
        # 时点值（surgeon info）；不在收口阶段重读沙箱 config——daemon
        # 具备配置写入能力，终态值可被改写污染（与 config_sha256 冻结口径
        # 一致，正常/异常路径同口径取冻结值）。
        "model_routing": surgeon.get("model_routing"),
        "replay_start_status": "ready",
        "daemon_final_status": stats.get("final_status"),
        "daemon_rc": stats.get("daemon_rc"),
        # blocked/升级人工 连续停靠达宽限即收口（有效结局，非 infra；见 BLOCKED_PARK_GRACE_S）
        "blocked_parked": stats.get("blocked_parked"),
        "parked_reason": stats.get("parked_reason"),
        # 基架版本：运行记录产生时的 evaluation 仓 HEAD（短哈希），批次内基架修订可追溯
        "harness_sha": _harness_sha(),
        "error": stats.get("error"),
        "rounds": stats.get("rounds"),
        "tokens": {
            "in": stats.get("tokens_in"),
            "out": stats.get("tokens_out"),
        },
        # 沙箱 STATE 的 _cost_usd（daemon 收口快照；无锚点时 null）
        "cost_usd": stats.get("cost_usd"),
        "wallclock": round(time.monotonic() - started, 1),
        "timeout_s": timeout_s,
        "timed_out": timed_out,
        "rerun": bool(rerun),
        "verdict": judgment.get("verdict"),
        "scenario_results": judgment.get("scenario_results", []),
        "frozen_pass_n": judgment.get("frozen_pass_n"),
        "replay_pass_n": judgment.get("replay_pass_n"),
        "regressed_scenarios": judgment.get("regressed_scenarios", []),
        # 冻结尺元数据（协议 v2.1）：推断全 pass 标记 / 冻结集与执行集规模 / 消费数 / 状态来源
        "ruler": judgment.get("ruler"),
        "reason": judgment.get("reason"),
        "daemon_log": str(daemon_log),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def cmd_replay(arm_name, spec, timeout_s, rerun, fenixd_root) -> int:
    try:
        base_commit, arms = load_arms()
    except ARMS_LOAD_ERRORS as e:
        print(f"arms.yaml 读取/解析失败: {e}", file=sys.stderr)
        return 1
    if arm_name not in arms:
        print(f"未知臂: {arm_name}", file=sys.stderr)
        return 1
    arm = arms[arm_name]
    if arm.get("kind") == "external":
        # external 臂不走 daemon 重放路径（无外科医生/无状态机）——显式拒绝
        # 并指向其专属执行器，防误用把裸臂跑成 daemon 重放（记录语义全错）
        print(f"臂 {arm_name} 为 external 臂（kind: external），不经 run_replay "
              f"重放——请使用其专属执行器: python3 evaluation/run_bare.py "
              f"--spec {spec} --timeout <秒>", file=sys.stderr)
        return 1
    sandbox = SANDBOX_BASE / spec
    # 沙箱完整性（与 build_sandboxes 同判据，判据收敛于 eval_common）
    manifest_path = SNAPSHOT_MANIFEST
    manifest = load_snapshot_manifest(manifest_path)
    if manifest is None:
        return 1
    entry = next((e for e in manifest if e["name"] == spec), None)
    if entry is None:
        print(f"spec 不在 snapshot_manifest: {spec}", file=sys.stderr)
        return 1
    patient = entry.get("patient")
    if not patient:
        # 与 build_sandboxes.validate_one 同源守卫：pin_snapshot 对无法解析锚点
        # 的条目产出 patient=None（unresolvable: true）。沙箱目录恰好在场时
        # check_complete 的 f-string 会对 None 切片抛 TypeError——不在本命令的
        # 受控捕获面，整轮重放裸 traceback 终止，故入口即按基架错误拒绝重放
        print(f"{spec}: manifest 锚点未解析（patient 缺失），拒绝重放", file=sys.stderr)
        return 1
    ok, reason = check_complete(sandbox, spec, patient)
    if not ok:
        print(f"沙箱不完整: {reason}", file=sys.stderr)
        return 1
    remotes = subprocess.run(["git", "remote"], cwd=str(fenixd_root), capture_output=True, text=True).stdout.split()
    if remotes:
        print(f"警告: --fenixd-root 配置了 remote {remotes}：沙箱 daemon 的 evolution 车道会尝试 push，"
              f"可能写进外部仓 refs（钉扎检出应零 remote）", file=sys.stderr)
    # 沙箱新鲜性校验必须先于 prepare_surgeon（后者会改写沙箱 config.yaml）：
    # 否则换臂重放时注册失败、用户清理 STATE.md 重试，上一 cfg 臂的
    # config_overrides 会残留在 config.yaml，污染 baseline 对照臂的基线读数。
    # register_spec_ready 的既有拒绝语义保持不变（作为兜底第二道闸）。
    if read_spec_state(sandbox, spec):
        print(f"SPEC {spec} 已存在于沙箱状态机（沙箱非新鲜，拒绝重放）",
              file=sys.stderr)
        return 1

    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_id = f"{spec}.{arm_name}.{ts}"
    started = time.monotonic()
    try:
        surgeon = prepare_surgeon(arm_name, arm, sandbox, fenixd_root, base_commit)
    # prepare_surgeon 对臂 yaml 内容异常形态的受控失败面与 load_arms 同口径
    #（YAMLError/KeyError/AttributeError，内部已把非映射内容转译 RuntimeError），
    # 一并捕获按基架错误 rc=1 收口，不裸栈击穿退出码契约（0/1/2/3）。
    except (RuntimeError, *ARMS_LOAD_ERRORS) as e:
        print(f"外科医生准备失败: {e}", file=sys.stderr)
        return 1
    try:
        surgeon_code_root = (Path(surgeon["surgeon_checkout"])
                             if surgeon.get("surgeon_checkout") else fenixd_root)
        register_spec_ready(sandbox, spec, surgeon_code_root)
    except Exception as e:  # noqa: BLE001 — 注册失败=基架错误
        print(f"SPEC 注册失败: {e}", file=sys.stderr)
        # 本 except 早于 drive_daemon 外层 try 的 finally 收口：patch 臂此时
        # 已在 prepare_surgeon 创建临时 surgeon worktree，先回收再 return，
        # 防检出目录与主仓 worktree 注册持续累积（对齐补丁应用失败路径的
        # 同一收口）。
        remove_surgeon_worktree(surgeon.get("surgeon_checkout"), fenixd_root)
        # cfg 臂此时已把 config_overrides 写进沙箱 config.yaml，return 前回写
        # 备份还原——否则用户按提示清理 STATE.md 后直接重跑 baseline 臂，基线
        # 读数被上一 cfg 臂的覆盖静默污染（685 行注释的危害链在此路径闭合）。
        _settle_config_backup(surgeon, restore=True)
        return 1
    # 注册成功 → 覆盖前备份（cfg 臂）使命完成，仅清理不留 .bak 残留
    _settle_config_backup(surgeon, restore=False)

    daemon_log = RUNS_DIR / f"{run_id}.daemon.log"
    # 中断受控收口：SIGTERM/键盘中断默认绕过下方 except Exception 收口面
    #（SIGTERM 直接杀进程、KeyboardInterrupt 属 BaseException），昂贵的一轮
    # 重放无运行记录落盘 → 二者转抛继承 Exception 的 ReplayInterrupted，复用
    # 既有 framework-error 落盘与 finally surgeon worktree 回收，退出码 1
    # 不偏离 0/1/2/3 契约（本进程随即收口退出，无需还原旧 handler）。
    signal.signal(signal.SIGTERM, _interrupt_to_exception)
    signal.signal(signal.SIGINT, _interrupt_to_exception)
    try:
        stats, timed_out = drive_daemon(sandbox, spec, timeout_s, daemon_log)

        daemon_rc = stats.get("daemon_rc")
        if (daemon_rc is not None and daemon_rc != 0
                and stats["final_status"] not in TERMINAL_STATUSES):
            # daemon 非零退出且未达终态 = infra 崩溃（配置错/依赖缺失等），
            # 不走判定器伪装成有效失败信号，按 infra 收口（退出码 2）
            judgment = {
                "verdict": "infra_daemon_exit",
                "reason": (f"daemon 先行退出（rc={daemon_rc}）且 SPEC 未达终态"
                           f"（{stats['final_status']}）→ infra"),
                "scenario_results": [],
            }
        else:
            judgment = judge(sandbox, spec,
                             fenixd_root / "spec" / "archive" / entry["dir"])
        record = _build_record(
            run_id=run_id, arm_name=arm_name, spec=spec, entry=entry,
            surgeon=surgeon, daemon_log=daemon_log, timeout_s=timeout_s,
            rerun=rerun, started=started, judgment=judgment,
            stats=stats, timed_out=timed_out,
        )
        out_path = RUNS_DIR / f"{run_id}.json"
        out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        print(json.dumps({
            "run_record": str(out_path),
            "verdict": record["verdict"],
            "daemon_final_status": record["daemon_final_status"],
            "regressed": len(record["regressed_scenarios"]),
            "timed_out": timed_out,
        }, ensure_ascii=False))
    except Exception as e:  # noqa: BLE001 — 判定/记录阶段异常不得吞掉已跑完的一轮
        # daemon 已完整跑完：异常路径仍落盘 framework-error 运行记录（schema
        # 与正常记录一致，昂贵的一轮重放成果不丢失），按基架错误 rc=1 收口，
        # 不裸栈击穿退出码契约（0/1/2/3）。SIGTERM/键盘中断经
        # _interrupt_to_exception 转抛的 ReplayInterrupted（继承 Exception）
        # 亦走本路径受控收口——运行侧字段 stats=None 全 None，model_routing
        # 同口径取 surgeon 冻结值。
        judgment = {
            "verdict": "framework-error",
            "scenario_results": [],
            "reason": (f"重放收口异常（daemon 中断或判定/记录阶段失败）: "
                       f"{type(e).__name__}: {e}"),
        }
        record = _build_record(
            run_id=run_id, arm_name=arm_name, spec=spec, entry=entry,
            surgeon=surgeon, daemon_log=daemon_log, timeout_s=timeout_s,
            rerun=rerun, started=started, judgment=judgment,
            stats=None, timed_out=None,
        )
        out_path = RUNS_DIR / f"{run_id}.json"
        out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        print(f"重放收口异常（已按 framework-error 落盘 {out_path}）: "
              f"{type(e).__name__}: {e}", file=sys.stderr)
        print(json.dumps({
            "run_record": str(out_path),
            "verdict": record["verdict"],
            "daemon_final_status": None,
            "regressed": 0,
            "timed_out": None,
        }, ensure_ascii=False))
        return 1
    finally:
        # 重放收口（含异常路径）：回收本次 patch 臂临时 surgeon worktree
        remove_surgeon_worktree(surgeon.get("surgeon_checkout"), fenixd_root)

    if timed_out:
        return 2
    if str(record["verdict"]).startswith("infra"):
        return 2
    if record["verdict"] == "pass":
        return 0
    if record["verdict"] == "fail":
        return 3
    return 1  # framework-error / ruler-invalid / ruler-mismatch：判定器无法产出有效 verdict = 基架信号


def cmd_rejudge(run_record_path: str, fenixd_root: Path) -> int:
    """对既有运行记录重跑判定器（判定器独立复跑：只读沙箱产物与归档尺，
    不重跑 daemon）。修正记录写 <run_id>.rejudge.json。"""
    src = Path(run_record_path)
    if not src.is_file():
        print(f"运行记录不存在: {src}", file=sys.stderr)
        return 1
    try:
        rec = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"运行记录读取/解析失败: {e}", file=sys.stderr)
        return 1
    if not isinstance(rec, dict):
        print(f"运行记录非 JSON 对象: {src}", file=sys.stderr)
        return 1
    run_id = rec.get("run_id")
    spec, arm = rec.get("spec"), rec.get("arm")
    if not run_id or not spec or not arm:
        print(f"运行记录缺 run_id/spec/arm 字段: {src}", file=sys.stderr)
        return 1
    manifest_path = SNAPSHOT_MANIFEST
    manifest = load_snapshot_manifest(manifest_path)
    if manifest is None:
        return 1
    entry = next((e for e in manifest if e["name"] == spec), None)
    if entry is None:
        print(f"spec 不在 snapshot_manifest: {spec}", file=sys.stderr)
        return 1
    sandbox = SANDBOX_BASE / spec
    if not sandbox.is_dir():
        print(f"沙箱不存在: {sandbox}", file=sys.stderr)
        return 1
    if arm == "bare_agent":
        # 裸臂记录（SPEC add-bare-agent-control-arm 3.1）：判定不走「读取运行期
        # 遗留报告」，而是在产物树上注入冻结尺并由引擎脱离 daemon 直调执行——
        # 裸 agent 不经 daemon，无可信的运行期 report.json 可读；verdict 由引擎
        # 在产物树上执行冻结场景得出（判定不读取裸 agent 自述），伪修复检测
        # （tests/ 与冻结目录 diff）随判定记录留痕。
        patient = entry.get("patient")
        if not patient:
            print(f"{spec}: manifest 锚点未解析（patient 缺失），拒绝判定",
                  file=sys.stderr)
            return 1
        try:
            judgment = run_engine_judgment(sandbox, spec, patient, fenixd_root)
        except Exception as e:  # noqa: BLE001 — 判定阶段异常=基架错误
            print(f"裸臂判定阶段失败: {type(e).__name__}: {e}", file=sys.stderr)
            return 1
        out = {
            "rejudge_of": run_id,
            "arm": arm,
            "spec": spec,
            "original_verdict": rec.get("verdict"),
            "original_reason": rec.get("reason"),
            "verdict": judgment.get("verdict"),
            "reason": judgment.get("reason"),
            "frozen_pass_n": judgment.get("frozen_pass_n"),
            "replay_pass_n": judgment.get("replay_pass_n"),
            "regressed_scenarios": judgment.get("regressed_scenarios", []),
            "ruler": judgment.get("ruler"),
            "fake_fix": judgment.get("fake_fix"),
            "scenario_results": judgment.get("scenario_results", []),
            "rejudged_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    else:
        # 判定阶段与 cmd_replay 收口段同口径受控捕获：judge 内部异常（归档尺
        # read_text 的 OSError 等）与 entry["dir"] 取参（load_snapshot_manifest
        # 只校验 name/patient 两键）不得裸栈穿透 main——打印指向性基架错误并按
        # rc=1 收口，不裸栈击穿退出码契约（0/1/2/3）。
        try:
            judgment = judge(sandbox, spec,
                             fenixd_root / "spec" / "archive" / entry["dir"])
        except Exception as e:  # noqa: BLE001 — 判定阶段异常=基架错误
            print(f"判定阶段失败: {type(e).__name__}: {e}", file=sys.stderr)
            return 1
        out = {
            "rejudge_of": run_id,
            "arm": arm,
            "spec": spec,
            "original_verdict": rec.get("verdict"),
            "original_reason": rec.get("reason"),
            "verdict": judgment.get("verdict"),
            "reason": judgment.get("reason"),
            "frozen_pass_n": judgment.get("frozen_pass_n"),
            "replay_pass_n": judgment.get("replay_pass_n"),
            "regressed_scenarios": judgment.get("regressed_scenarios", []),
            "ruler": judgment.get("ruler"),
            "rejudged_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    out_path = src.with_name(f"{run_id}.rejudge.json")
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "rejudge_record": str(out_path),
        "original_verdict": out["original_verdict"],
        "verdict": out["verdict"],
        "reason": (out["reason"] or "")[:80],
    }, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Path 2 重放调度器（患者沙箱 × 消融臂）")
    ap.add_argument("--list-arms", action="store_true")
    ap.add_argument("--check-arm")
    ap.add_argument("--arm")
    ap.add_argument("--spec")
    ap.add_argument("--sandbox", help="--check-arm 的目标沙箱 spec 名")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--rerun", action="store_true", help="infra 重跑标记（协议允许一次）")
    ap.add_argument("--rejudge", help="对既有运行记录重跑判定器（不重跑 daemon）")
    ap.add_argument("--fenixd-root", default=str(DEFAULT_FENIXD_ROOT))
    args = ap.parse_args(argv)

    fenixd_root = Path(args.fenixd_root).resolve()
    try:
        base_commit, arms = load_arms()
    except ARMS_LOAD_ERRORS as e:
        print(f"arms.yaml 读取/解析失败: {e}", file=sys.stderr)
        return 1

    if args.list_arms:
        return cmd_list_arms(base_commit, arms)
    if args.rejudge:
        return cmd_rejudge(args.rejudge, fenixd_root)
    if args.check_arm:
        return cmd_check_arm(args.check_arm, args.sandbox or args.spec or "", fenixd_root)
    if args.arm:
        if not args.spec:
            print("--arm 需要配对 --spec", file=sys.stderr)
            return 1
        return cmd_replay(args.arm, args.spec, args.timeout, args.rerun, fenixd_root)
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
