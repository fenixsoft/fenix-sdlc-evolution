## Why

SPEC run-meta-eval-sensitivity-batch 的验证 12 场景中 3 项失败（preregister 两臂缺 min_effect；arm_probe 两臂缺未禁用原因；报告提及 P1 格名 12<20）。修复已在分支 fenix/run-meta-eval-sensitivity-batch-1798763896 完成（提交 8272969 → bc8207d → 2b3b266），经冻结场景原命令实测全绿，但因父 SPEC 预算耗尽未能 merge-back。本 SPEC 把这 5 个文件的修复经正式流水线合并并过验证门。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- cherry-pick 分支 fenix/run-meta-eval-sensitivity-batch-1798763896 相对 master 的全部提交（run_meta_eval.py / arm_probe.json / meta_eval_p0_report.md / tasks.md / .fenix/todo.md 五文件）到本 SPEC 分支。
- 本地运行 tests/test_meta_eval.py 与三个目标场景的冻结命令，确认 no_effect=0、no_reason_when_not_disabled=0、cells_ok=true。

## Capabilities

### New Capabilities
- `meta-eval-hygiene-fix`: meta-eval 三项验证修复入库

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/meta_eval/run_meta_eval.py
- evaluation/reports/meta_eval_p0/arm_probe.json
- evaluation/reports/meta_eval_p0/meta_eval_p0_report.md

## Docs Impact

```yaml
no_impact: 纯数据/报告修复（preregister min_effect、arm_probe 原因、报告格名清单），用户文档无变化
```
