# 报表导出器 v2 迁移（migration-03）

> L2 绿地需求卡 · migration 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

导出中心要把遗留的 CSV 手拼器（report_legacy.py，见 seed/）升级为RFC4180 合规导出：历史上客户名带逗号把整列错位、金额分被当字符串拼接。迁移同时要中文表头、货币格式化与错误行收集（坏数据不许静默进报表）。

## 固定契约（隐藏测试绑定面）

- 交付模块 `report.py`（顶层单文件，自包含，不 import seed）。
- `Exporter(headers_map: dict, price_cols: tuple = (), summary_label = "合计")`；headers_map 为 `{数据键: 中文表头}` 有序映射。
- `export(rows: list) -> (csv_text, errors)`：errors 为`[{"row": 数据行号(1起), "key", "value"}, ...]`。

## 需求

- **REQ-1** 列映射：CSV 首行为 headers_map 的中文表头（按映射序）；每数据行按映射键取值，缺键以空串占位。
- **REQ-2** RFC4180 转义：值含逗号/双引号/换行时整格双引号包裹且内部双引号翻倍；干净值不加引号。
- **REQ-3** 货币格式化：price_cols 中的列，值为 int（分）→ 输出 `¥x.xx`；非 int 值（含 bool）→ 该单元格输出空串且记入 errors（行号为数据行序号）。
- **REQ-4** 汇总行：末行首格为 summary_label，各 price 列输出有效分值合计的货币格式化，其余列输出空串。
- **REQ-5** 错误收集结构：errors 按扫描顺序累积，row 从 1 起按数据行计（不含表头）。
- **REQ-6** 空输入：rows 为空时输出仅表头 + 汇总行（合计 ¥0.00），errors 为空。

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
