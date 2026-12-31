# 计费引擎 v2 迁移 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
阶梯计价：`[(100, 10), (None, 8)]` 时 120 units = 100×10 + 20×8；amount_cents 为整数分。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 阶梯分段计价正确。

### Requirement: REQ-2
折扣码：discounts[code] 为折扣率（如 0.9 = 九折），作用于各行小计之和；未知折扣码抛 `ValueError("unknown_discount:<code>")`。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 折扣应用与未知码报错正确。

### Requirement: REQ-3
税：折扣后金额 × (1 + tax_rate)，四舍五入到分（`int(x + 0.5)`）。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 税后取整正确。

### Requirement: REQ-4
多币种：currency ≠ "CNY" 时 unit price 先按 `exchange[currency]` 换算成 CNY 分（`int(分 × rate + 0.5)`）再计价；未知币种抛 `ValueError("unknown_currency:<code>")`；CNY 不换算。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 币种换算与未知币种报错正确。

### Requirement: REQ-5
月度封顶：最终金额 > cap_monthly 时截断至 cap，audit 追加`{"step": "cap", "from": 原值, "to": cap}`。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 封顶截断与留痕正确。

### Requirement: REQ-6
审计追踪：audit 按固定顺序记录 step ∈ {currency, lines, discount, tax, cap}，每步含前后金额（`{"step", "amount": 步后金额}`，cap 步额外含 from/to）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** audit 顺序与结构正确。

### Requirement: REQ-7
幂等：同 request_id 重复调用返回与首次完全一致的结果（含 audit），且不产生重复计算副作用。

#### Scenario: REQ-7 验收
- **WHEN** 按 REQ-7 描述触发对应行为
- **THEN** 幂等返回一致。

### Requirement: REQ-8
lines 明细：每个 item 一行 `{name, units, amount_cents}`（amount 为该 item 经币种换算后的阶梯计价额，不含折扣税）。

#### Scenario: REQ-8 验收
- **WHEN** 按 REQ-8 描述触发对应行为
- **THEN** lines 明细口径正确。

### Requirement: REQ-9
totals：无折扣/税/封顶配置时 total_cents == Σ lines amount_cents；空 items → total 0，lines/audit 为空列表。

#### Scenario: REQ-9 验收
- **WHEN** 按 REQ-9 描述触发对应行为
- **THEN** 合计与空输入正确。
