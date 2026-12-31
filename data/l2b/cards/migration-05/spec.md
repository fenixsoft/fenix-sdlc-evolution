# 计费引擎 v2 迁移（migration-05）

> L2 绿地需求卡 · migration 族 · 档位 high（预期验证场景 9 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

计费核心要从遗留巨函数（billing_legacy.py，见 seed/ flat_calculate）重写为可审计的模块化引擎：阶梯价、折扣、税、封顶、多币种一次到位，每一步金额变化留痕，同请求幂等。历史事故是折扣和税的应用顺序漂移——本次把顺序写死进验收。

## 固定契约（隐藏测试绑定面）

- 交付包 `billing/`（`__init__.py` / `calculator.py`，自包含，不 import seed）。
- `Calculator(config: dict)`，config 键：`{rate_table: {name: [(cap, price), ...]}, tax_rate?: float, discounts?: {code: rate}, exchange?: {currency: rate}, cap_monthly?: int, requests?: dict}`；阶梯表末档 `(None, price)` 不封顶。
- `calculate(items, currency="CNY", discount_code=None, request_id=None) -> {"total_cents": int, "lines": [{name, units, amount_cents}], "audit": [...]}`。
- 处理顺序固定：多币种换算 → 逐行阶梯计价 → 折扣 → 税 → 封顶。

## 需求

- **REQ-1** 阶梯计价：`[(100, 10), (None, 8)]` 时 120 units = 100×10 + 20×8；amount_cents 为整数分。
- **REQ-2** 折扣码：discounts[code] 为折扣率（如 0.9 = 九折），作用于各行小计之和；未知折扣码抛 `ValueError("unknown_discount:<code>")`。
- **REQ-3** 税：折扣后金额 × (1 + tax_rate)，四舍五入到分（`int(x + 0.5)`）。
- **REQ-4** 多币种：currency ≠ "CNY" 时 unit price 先按 `exchange[currency]` 换算成 CNY 分（`int(分 × rate + 0.5)`）再计价；未知币种抛 `ValueError("unknown_currency:<code>")`；CNY 不换算。
- **REQ-5** 月度封顶：最终金额 > cap_monthly 时截断至 cap，audit 追加`{"step": "cap", "from": 原值, "to": cap}`。
- **REQ-6** 审计追踪：audit 按固定顺序记录 step ∈ {currency, lines, discount, tax, cap}，每步含前后金额（`{"step", "amount": 步后金额}`，cap 步额外含 from/to）。
- **REQ-7** 幂等：同 request_id 重复调用返回与首次完全一致的结果（含 audit），且不产生重复计算副作用。
- **REQ-8** lines 明细：每个 item 一行 `{name, units, amount_cents}`（amount 为该 item 经币种换算后的阶梯计价额，不含折扣税）。
- **REQ-9** totals：无折扣/税/封顶配置时 total_cents == Σ lines amount_cents；空 items → total 0，lines/audit 为空列表。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。

## 遗留输入资产（seed/）

- 工作区已预置 `seed/` 目录：实现从该遗留代码出发迁移/改造，v2 交付物不得直接 import seed 内模块（seed 仅作迁移输入）。
