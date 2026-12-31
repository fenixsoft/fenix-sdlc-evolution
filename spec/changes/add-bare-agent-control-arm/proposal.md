## Why

设计稿 §8 指出评测集的第一 duty 是回答「fenix 相对裸 coding agent 在同一任务上好在哪、贵在哪、在哪一族根本不需要」——文献（How Much of a Harness Does a Strong Agent Need）在 MLE 任务上发现复杂 harness 相对最小 harness 无优势，这是对 fenix 论点的直接实证威胁。现有 6 臂全是「fenix 减一机制」，缺一个「无 fenix」的对照。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/run_bare.py`：在患者沙箱 worktree 内以裸 coding agent（默认 Claude Code `-p` 非交互，可切 DSH）只给 SPEC 四件套与仓库，同预算（timeout / token 预算）执行，产出与 fenix 重放同 schema 的运行记录（`arm: bare_agent`）。
- 判定独立性：裸臂完成后由 `run_replay.py --rejudge` 用冻结尺（冻结 `test_scenarios.json` + 期望状态）在产物树上独立执行判定，不依赖任何 daemon。
- `arms.yaml` 增 `bare_agent`（kind: external）；`run_batch.py` 按臂分派。
- 4 格冒烟（S 组 2 + A 组 2）并出报告。

## Capabilities

### New Capabilities
- `bare-agent-arm: 裸 agent 控制臂

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/run_batch.py
- evaluation/run_replay.py
- evaluation/arms/arms.yaml
- evaluation/README.md
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
