# 商品价格表渲染（web-03）

> L2 绿地需求卡 · web 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

电商后台的商品列表页要渲染价格表：金额一律以「分」存库，展示层负责格式化。营销侧还要求支持划线价（原价）展示。PRD 只写了「价格显示两位小数、贵的排前面」与一张截图，货币符号、合计口径、脏数据怎么办都没写——以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `webapp/`，模块 `webapp/pricetable.py`（含 `__init__.py`）。
- `format_price(cents: int, currency: str = "CNY") -> str`：分转元两位小数。
- `render_price_table(items: list) -> str`：items 元素为`{"name": str, "cents": int, "currency"?: str, "original_cents"?: int}`。

## 需求

- **REQ-1** format_price：1234 → `¥12.34`；CNY/USD/EUR 分别以 `¥`/`$`/`€` 前缀，其余货币以货币代码为前缀（如 `AUD9.90`）；负数以 `-` 开头（负号在符号前）。
- **REQ-2** render_price_table 返回 `<table class="price-table">`，表头含「商品」「价格」，每行 `<tr data-name="...">`（name 做 HTML 转义）。
- **REQ-3** 数据行按 cents 降序排列。
- **REQ-4** 条目含 original_cents 时，价格单元格先渲染 `<s>原价格式化</s>` 再渲染现价。
- **REQ-5** 表格末尾渲染 `<tr class="total">`：单元格为「合计」与全部有效条目 cents 之和的 CNY 格式化。
- **REQ-6** 无有效条目时返回 `<p class="empty">暂无商品</p>`；缺 name 或 cents 非 int 的条目跳过且不抛异常。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
