## Why

设计稿 §6：接受规则是循环的心脏；「分数涨了就留」迭代几百次等于自我 p-hacking（PACE）。fenix 已暴露 `POST /api/evolution/accept|reject`，评测器作为「机器人维护者」经既有接口驱动，不改 fenix gates（§13.5）。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/acceptance.py`：配对 testing-by-betting e-process 提交门（默认假提交水平 0.10），连续指标非劣性检验，护栏检查，输出决策与证据轨迹。
- 新增 `evaluation/fenix_client.py` 与 `robot_maintainer.py`：轮询 `GET /api/evolution/items?project=`，对 pending 且含草稿与 prediction 的条目跑 dev 子集评测 → 决策 → `POST accept|reject`；dry-run 缺省开；不触碰「允许框架自改进」开关。
- `evaluation/results/` 结果卡（含 prediction 回填）。

## Capabilities

### New Capabilities
- `pace-robot-maintainer: 序贯接受规则与机器人维护者

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/
- fenix-harness 的既有 HTTP API（只读 + accept/reject）
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
