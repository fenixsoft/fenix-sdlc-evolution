## ADDED Requirements

### Requirement: 缺陷注入与检出
每类缺陷 SHALL 可注入并有机械检出（如 Scenario 数减 1、路径不存在、serve 段缺失）。

#### Scenario: 机械检出
- **WHEN** 对沙箱注入 5 类缺陷各一次
- **THEN** 每类 `defect_check.pass = true`

### Requirement: 两臂对照
`context_batch.py` SHALL 产出 clean 与 injected 两臂的 Δ 指标。

#### Scenario: Δ 表
- **WHEN** 批次完成
- **THEN** `context_layer_p1_metrics.json` 含每类缺陷的 Δtokens / Δrounds / Δhandoff_* 与 CI

### Requirement: 验证结论
报告 SHALL 按 §2.6.5 规则给出「代理有效 / 代理失效」结论。

#### Scenario: 结论字段
- **WHEN** 读取 `context_layer_p1_report.md`
- **THEN** 每类缺陷有 `proxy_validated: true|false` 与依据
