# ADR-015：裸 agent 分发核心函数级复用边界

date: 2026-12-31
status: accepted

## Context

`run_bare.py` 的 `cmd_bare` 入口是为患者重放语义硬性定制的：要求 spec
注册于 `data/path2/snapshot_manifest.json` 并锚定 patient 提交、沙箱含
`.fenix/sandbox-meta.json` 且运行前零残留。L2 卡执行器的 bare 臂面对的
是空仓库临时项目，不满足这些前置，也不应满足——空仓库与患者快照是两种
任务语义。而裸 agent 派发核心（prompt 构造、agent 进程、预算与 usage
统计）在两种语义下是同一套机制。

## Decision

裸 agent 分发核心以函数级 import 复用，`cmd_bare` 全流程入口只服务患者
重放语义。非患者语义的任务层（L2 卡及后续新层）接 bare 臂时，直接
import `run_bare.py` 的分发核心函数，不自建派发、也不放宽 `cmd_bare`
的患者锚定校验；运行记录 schema 与对应 fenix 臂保持一致。

## Consequences

- `cmd_bare` 的患者语义校验保持刚性，不会为迁就新任务层而软化，患者
  重放臂的行为不被稀释。
- 新任务层接 bare 臂的边际成本低：复用分发核心 + 各自的任务装配。
- 代价是复用面没有 CLI 级契约锁定，`run_bare.py` 分发核心函数签名变更
  会静默波及 L2 侧，需靠 tests/ 守卫（`tests/test_l2_card_exec.py` /
  `tests/test_run_bare.py`）双向兜住。
