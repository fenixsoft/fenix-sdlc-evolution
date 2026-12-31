# CSV 摘要命令行（cli-03）

> L2 绿地需求卡 · cli 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

数据组的同学每天要对着运营导出的 CSV 做同样的几步：挑几列、按数值过滤、排序、去重，再贴给业务。决定抽成一个小命令固化口径。列类型的隐式推断（数值 vs 字符串）与空输入行为评审没对齐——以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `toolcli/`（`__init__.py` / `__main__.py` / `main.py`）。
- 行为面：`python3 -m toolcli [-c COLS] [--where EXPR] [--sort COL] [--unique] [--format csv|json] [FILE]`；FILE 缺省读 stdin；库面：`toolcli.main::main(argv)`。
- EXPR 语法：`COL>=N` / `COL<=N` / `COL>N` / `COL<N` / `COL==V`（N 数值，V 任意）。
- CSV 首行为表头；--format json 输出对象数组（键 = 表头，UTF-8）。

## 需求

- **REQ-1** `-c name,age` 只输出指定列（表头与数据同步裁剪，顺序按给定列序）。
- **REQ-2** `--where "age>=30"` 按数值比较过滤行；无匹配行时输出表头（csv）或 []（json）。
- **REQ-3** `--sort age` 按该列升序、`--sort -age` 降序；数值列按数值排序（10 应排在 9 之后），非数值列按字典序。
- **REQ-4** `--unique` 按整行去重，保留首次出现顺序。
- **REQ-5** `--format json` 输出 JSON 数组，元素为 `{表头: 值}` 对象；缺省 CSV 输出。
- **REQ-6** 只有表头无数据行：csv 输出恰一行表头、json 输出 `[]`，退出码 0。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
