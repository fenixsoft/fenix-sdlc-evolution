## Why

设计稿 §4 L2 路 A：绿地/特性任务的最大缺口是标尺成本。FeatureBench 式「从单测沿依赖图反推跨 commit 特性任务」可自动派生并自带隐藏测试与 P2P，人工只抽检描述自洽。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/l2_derive.py`：输入带测试的开源仓库钉扎克隆，输出任务包（实现无关描述 task.md、隐藏测试、P2P 测试、base/reference 提交）。
- 新增 `evaluation/l2_validate.py`：参考提交上隐藏测试 F2P 全过、base 提交上失败、P2P 两端全过。
- `data/l2a/`：20 个任务包与 `data/l2a/l2a_manifest.json`（族标签）。

## Capabilities

### New Capabilities
- `l2-derivation: L2 特性任务自动派生

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/
- data/l2a/
- tests/
- 外部输入：目标仓库克隆（经本地代理）

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
