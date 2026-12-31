# 日期解析统一迁移（migration-02）

> L2 绿地需求卡 · migration 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

报表系统里日期字符串来源混杂：ISO、美式、欧式并存，遗留工具（date_legacy.py，见 seed/）只认两种且无越界校验，2 月 30 日能静默通过。要收敛成单一入口并显式报错。

## 固定契约（隐藏测试绑定面）

- 交付模块 `dates.py`（顶层单文件，自包含，不 import seed）。
- `parse_any(text: str) -> datetime.date`。
- `format_iso(date) -> str`。

## 需求

- **REQ-1** 分隔符路由：含 `-` 按 ISO `YYYY-MM-DD`；含 `/` 按美式 `M/D/YYYY`；含 `.` 按欧式 `D.M.YYYY`。各自正确解析为 date 对象。
- **REQ-2** 越界与格式非法（13 月、2 月 30 日、段数不对、空串）一律抛 `ValueError` 且消息以 `unparseable:` 开头并含原文。
- **REQ-3** format_iso 输出补零 `YYYY-MM-DD`；对任意合法 date，`parse_any(format_iso(d)) == d` 往返一致。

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
