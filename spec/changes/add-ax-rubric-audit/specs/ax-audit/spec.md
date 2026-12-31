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
