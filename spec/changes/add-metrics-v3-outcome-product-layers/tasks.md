# Tasks: add-metrics-v3-outcome-product-layers — 度量字典 v3 与结果产品层指标

## Deliverables

```yaml
- path: evaluation/metrics_v3.py
  kind: new
- path: evaluation/aggregate_metrics.py
  kind: modify
- path: evaluation/backfill_archive.py
  kind: new
- path: tests/test_metrics_v3.py
  kind: new
- path: evaluation/reports/archive_backfill/archive_backfill_metrics.json
  kind: new
- path: evaluation/reports/archive_backfill/archive_backfill_report.md
  kind: new
- path: docs/help/reference/metrics-dictionary.md
  kind: modify
  note: 登记 v3 字段：口径 / 来源 / 状态
```

## 1. v3 指标模块

- [x] 1.1 新建 `evaluation/metrics_v3.py`：结果层字段函数（lead_time / rework_rate / defect_ratio / innovation_ratio / autonomous_completion_rate / flow_time_active / flow_time_wait / flow_efficiency / flow_wip / flow_distribution），输入为运行记录与 STATE 快照，缺失即 null
- [x] 1.2 实现 `handoff_*` 四代理与几何平均：事件源 = 声明 lint 拒绝、以「任务不可执行」partial 收工、交付物门缺件、judge 声明路径修正写回、spec-review 按否决理由分类（与既有机制冲突 → fidelity；goal-fit / hole → clarity）、dispute-judge 唤起、inconclusive 重跑、首次写文件前 token 占比、知识页锚点悬空命中（fidelity）、停滞事件密度（efficiency 附记）；事件全集与分母以设计稿 §2.6.4 表为准
- [x] 1.3 实现护栏字段 `pseudo_fix_rate` / `misfix_rate`：检查机制在场且零事件输出 0.0；检查机制不在场（运行产物无 `tests.diff` 类 diff、无 L3 扰动窗口）输出 null（D2 纪律，不 0 伪装）

## 2. 聚合器接入

- [x] 2.1 `aggregate_metrics.py` 调用 metrics_v3，输出 `outcome_layer` / `product_layer` / `guardrails` / `diagnostics` 四段（product_layer 与 diagnostics 为 schema 占位、值恒 null，见 D5），v2.1 字段不变
- [x] 2.2 `--schema v3` 开关：缺省输出 v2.1 + v3 两套，旧消费方零破坏

## 3. 归档回填

- [x] 3.1 新建 `evaluation/backfill_archive.py`：`--fenixd-root` 只读扫描 `spec/archive/`、`.fenix/STATE.md`、`.fenix/admin_alerts.json`，按 SPEC 聚合结果层字段
- [x] 3.2 产出 `evaluation/reports/archive_backfill/archive_backfill_metrics.json` 与 `archive_backfill_report.md`（含字段覆盖率表）
- [x] 3.3 对 `/root/fenix-harness` 运行一次回填并提交报告（只读外部检出）

## 4. 度量字典 v3

- [x] 4.1 经 `/fenix-docs` 写作入口更新度量字典：新字段口径、来源、状态（结果层 ✅ / 产品层 P1 接通 / 诊断层 P1），版本号升 v3

## 5. 测试

- [x] 5.1 `tests/test_metrics_v3.py`：构造 fixture 运行记录（`tests/fixtures/metrics_v3/runs/*.json`）与 STATE 快照（`tests/fixtures/metrics_v3/state/STATE.md`）→ 已知输出（含 null 口径）；护栏字段 0.0 vs null；几何平均短板归零
- [x] 5.2 回填脚本对 fixture 归档目录产出预期计数
