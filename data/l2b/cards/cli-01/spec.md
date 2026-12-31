# 单位换算命令行（cli-01）

> L2 绿地需求卡 · cli 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

嵌入式设备的诊断工具箱要补一个离线单位换算小命令（不能上 web）。常用就长度几档和重量几档。产品只给了两张截图，精度位数、未知单位的行为都是实现时才定的——以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `toolcli/`（`__init__.py` / `__main__.py` / `main.py`）。
- 行为面：`python3 -m toolcli len <value> <from> <to>` 与 `python3 -m toolcli weight <value> <from> <to>`；库面：`toolcli.main::main(argv: list) -> int`。
- 长度单位：m / km / cm / mi / ft；重量单位：kg / g / lb / t。
- 输出：stdout 一行数值（最多 4 位小数，去尾零）；用法/未知单位/非法数值退出码 2 且 stderr 说明。

## 需求

- **REQ-1** 长度换算正确：`len 2 km m` 输出 `2000`，`len 1.5 m cm` 输出 `150`；重量换算正确：`weight 500 g kg` 输出 `0.5`（同一套 4 位小数去尾零口径）。
- **REQ-2** 未知单位（如 `len 1 m ly`）或非法数值（如 `len abc m km`）：退出码 2，stderr 非空且 stdout 无结果数字。
- **REQ-3** 无参数或未知子命令：退出码 2，stderr 含 usage 说明并提及 len 与 weight 两个子命令（大小写不敏感）。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
