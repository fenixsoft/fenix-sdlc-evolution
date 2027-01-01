# Tasks: fix-meta-eval-report-hygiene — meta-eval 三项验证修复入库

## Deliverables

```yaml
- path: evaluation/meta_eval/run_meta_eval.py
  kind: modify
- path: evaluation/reports/meta_eval_p0/arm_probe.json
  kind: modify
- path: evaluation/reports/meta_eval_p0/meta_eval_p0_report.md
  kind: modify
```

## 1. 搬运修复

- [ ] 1.1 `git cherry-pick 8272969 bc8207d 2b3b266`（分支 fenix/run-meta-eval-sensitivity-batch-1798763896 相对 master 的三提交；冲突时以 master 为基线合入同义改动，涉及 evaluation/meta_eval/run_meta_eval.py、evaluation/reports/meta_eval_p0/arm_probe.json、evaluation/reports/meta_eval_p0/meta_eval_p0_report.md）

## 2. 复核

- [ ] 2.1 运行 `python3 -m pytest tests/test_meta_eval.py -q` 全过；运行冻结场景三条检查脚本确认 no_effect=0 / no_reason_when_not_disabled=0 / cells_ok=true
