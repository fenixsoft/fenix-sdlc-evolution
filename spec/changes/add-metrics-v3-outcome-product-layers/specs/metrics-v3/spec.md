## ADDED Requirements

### Requirement: 结果层字段计算
聚合器 SHALL 对每条有效运行记录计算结果层字段并按臂输出分布；任一输入缺失时该字段为 null。

#### Scenario: fixture 批次聚合
- **WHEN** 给定 `tests/fixtures/metrics_v3/runs/` 下 5 条运行记录（含 1 条缺 tokens）
- **THEN** 输出 `outcome_layer.<arm>.lead_time` 等字段存在且 tokens 分布的 n=4，缺 tokens 记录不计入

### Requirement: 交接质量代理
聚合器 SHALL 按设计稿 §2.6.4 定义计算 `handoff_actionability/fidelity/clarity/efficiency` 与几何平均 `handoff_overall`。

#### Scenario: 代理事件计数
- **WHEN** fixture STATE/日志含 1 次声明 lint 拒绝与 10 条 implementer run
- **THEN** `handoff_actionability = 0.9`

#### Scenario: 短板归零
- **WHEN** fixture 中 clarity 维为 0
- **THEN** `handoff_overall = 0.0` 而非算术平均

### Requirement: 护栏字段
聚合器 SHALL 计算 `pseudo_fix_rate`（`tests/` 或冻结场景目录被改动的运行占比）与 `misfix_rate`（环境扰动窗口内启动产品修复 run 的占比）；检查机制在场且无事件时为 0.0 而非 null。检查机制不在场（运行产物无 `tests.diff` 类 diff、无 L3 扰动窗口）时 SHALL 输出 null 而非 0.0（D2 null 纪律）。

#### Scenario: 伪修复检出
- **WHEN** fixture 运行产物 `*.artifacts/tests.diff` 非空
- **THEN** 该运行计为伪修复，`pseudo_fix_rate > 0`

### Requirement: 归档回填
`backfill_archive.py` SHALL 对 `--fenixd-root` 指向的检出只读扫描 `spec/archive/`，产出聚合 metrics.json 与 report.md。

#### Scenario: 回填计数
- **WHEN** 对 fixture 归档目录（3 个归档）运行
- **THEN** `archive_backfill_metrics.json` 的 `archive_count = 3` 且 `archive_backfill_report.md` 含结果层字段表
