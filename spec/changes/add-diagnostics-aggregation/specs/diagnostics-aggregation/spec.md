## ADDED Requirements

### Requirement: 阶段归因
诊断 SHALL 输出按阶段的 token 分布，各阶段之和等于总 token。

#### Scenario: 和等于总
- **WHEN** fixture run jsonl 含 3 阶段事件
- **THEN** Σ stage_tokens = tokens.in+tokens.out

### Requirement: oracle 强度分布
诊断 SHALL 对冻结场景集断言分类并输出分布。

#### Scenario: 分类正确
- **WHEN** fixture 场景含 element_exists / text_contains / json_path+expected 各 1
- **THEN** 分布 weak=1 / medium=1 / strong=1

### Requirement: 门命中率
诊断 SHALL 输出各类门的命中次数与率。

#### Scenario: 命中计数
- **WHEN** fixture STATE 含 2 次声明 lint 拒绝 / 10 次晋升
- **THEN** declaration_lint_hit_rate = 0.2
