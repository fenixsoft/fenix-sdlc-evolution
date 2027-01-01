# meta-eval 产物卫生校验
<!-- knowledge: capability=meta-eval-hygiene-fix rev=1
     sources=spec/changes/fix-meta-eval-report-hygiene -->

守住 meta-eval 三类交付物（预注册表、臂探针、P0 报告）的结构完备性：
冻结场景检查给出机械判据，产物不全即判失败，是实验结论可信的前置条件。

## 规则

- 预注册结构完备：`evaluation/meta_eval/preregister.yaml` 覆盖全部臂，每臂
  每指标同时登记预期方向与最小效应（min_effect），direction=none 的特异性
  臂也不例外；结构检查判据为 no_effect=0 且 no_direction=0。
- 探针记录二选一：`evaluation/reports/meta_eval_p0/arm_probe.json` 每臂必须
  落 `mechanism_disabled: true`（布尔断言）或明确失败原因，不允许 null
  空挂；判据为 no_reason_when_not_disabled=0 且 missing=0。
- 报告不截断：`evaluation/reports/meta_eval_p0/meta_eval_p0_report.md` 的
  逐臂格清单与逐格 verdict 可判定标记必须全量列出，不允许「…」摘要截断；
  所列被测格全部落在 P1 baseline 30 格域内且格名并集不少于 20 格，判据为
  cells_ok=true 且 p1_cells_used>=20。
- 回归门：`tests/test_meta_eval.py` 全部通过是上述产物任何变更合入的前置
  条件。
- 分工边界：本页只管产物卫生判据；臂构成、抽样配对与统计判定等实验设计
  规则见同域「评测集灵敏度特异性检验」（meta-eval-batch.md）。

## 代码锚点

- 主实现：`evaluation/meta_eval/run_meta_eval.py`
- 数据与契约：`evaluation/meta_eval/preregister.yaml`、
  `evaluation/reports/meta_eval_p0/arm_probe.json`、
  `evaluation/reports/meta_eval_p0/meta_eval_p0_report.md`
- 守卫测试：`tests/test_meta_eval.py`

## 溯源

- 2027-01-01 fix-meta-eval-report-hygiene（spec/changes/fix-meta-eval-report-hygiene/）：新建——确立 meta-eval 三类产物的卫生判据（preregister 每臂带 min_effect、探针记录布尔或原因二选一、报告逐格不截断且 P1 格名 ≥20）与 pytest 回归门
