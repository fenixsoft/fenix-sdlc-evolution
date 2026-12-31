## ADDED Requirements

### Requirement: 批次报告渲染
`report_html.py` SHALL 渲染设计稿 §12.3 全部区块，缺口显「—」。

#### Scenario: null 口径
- **WHEN** metrics.json 中 `rework_loop_tokens.sum = null`
- **THEN** HTML 对应单元格为「—」而非 0

#### Scenario: 臂对照表
- **WHEN** 批次含 N 格 × M 臂
- **THEN** 表体行数 = N，列头含 M 臂与配对 CI

### Requirement: 索引页
`report_index.py` SHALL 列出 `reports/` 下全部批次及日期、臂数、格数。

#### Scenario: 索引完整
- **WHEN** reports/ 下有 3 个批次目录
- **THEN** index.html 含 3 行

### Requirement: 批末自动生成
`run_batch.py` SHALL 在批次收尾时调用报告生成，失败不阻断批次（fail-open 日志）。

#### Scenario: 自动生成
- **WHEN** 批次完成
- **THEN** `reports/<batch>/report.html` 存在且含该批所有格
