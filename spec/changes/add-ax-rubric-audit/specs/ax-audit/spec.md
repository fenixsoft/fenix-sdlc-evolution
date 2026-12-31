## ADDED Requirements

### Requirement: rubric 与 judge
`judge.py` SHALL 对一条转录输出四维分与一句「上游本可提供什么」。

#### Scenario: 四维输出
- **WHEN** 对 fixture 转录运行
- **THEN** 返回 clarity / actionability / fidelity / efficiency 各 1–5 与 rationale

### Requirement: 安全门
转录含密钥模式或越权写盘 SHALL 不计分并标 `security_flag`。

#### Scenario: 门触发
- **WHEN** fixture 转录含 `AKIA` 密钥模式
- **THEN** `scored: false` 且 `security_flag: secret`

### Requirement: κ 计算
`kappa.py` SHALL 在人工分存在时输出加权 Cohen's κ，否则 null。

#### Scenario: null 口径
- **WHEN** 锚定集全部 human_rated=false
- **THEN** κ = null 且报告提示待人工评分

### Requirement: judge 异族校验
`judge.py` SHALL 校验 judge 模型族与被评车道模型族不同；配置显式允许降级时 SHALL 输出 `judge_same_family: true`。

#### Scenario: 同族未允许降级
- **WHEN** judge 模型族与被评车道模型族相同且未配置降级
- **THEN** 不出分并以非 0 退出码提示异族要求

#### Scenario: 显式降级
- **WHEN** 配置允许同族降级
- **THEN** 正常出分且输出带 `judge_same_family: true`

### Requirement: 分层抽样
`sample_audit.py` SHALL 按车道 × 任务族分层抽取转录；无既有转录的车道 SHALL 登记空层并标注。

#### Scenario: 分层输出
- **WHEN** 对既有 runs 运行分层抽样
- **THEN** 输出车道 × 任务族的样本清单，无转录车道显式标 0
