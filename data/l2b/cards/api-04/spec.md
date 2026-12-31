# 列表分页查询接口（api-04）

> L2 绿地需求卡 · api 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

后台的通用列表查询接口要抽成服务端 handler：现在每个页面各写一份过滤排序分页，行为不一致还漏过分页上限保护（有人传 page_size=10万 拖垮过 DB）。排序语法、字段投影这些接口风格问题以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `service/`，模块 `service/errors.py` 与 `service/api.py`（含 `__init__.py`）。
- `service/api.py::query_rows(rows: list, query: dict|None) -> dict`；query 键：`{status?, sort?, page?, page_size?, fields?}`，rows 元素为 dict。
- 返回：`{"rows", "total", "page", "page_size", "pages"}`。

## 需求

- **REQ-1** status 过滤：query.status 在场时只保留 `row["status"] == status` 的行；缺省不过滤。
- **REQ-2** 排序：sort 形如 `"field"`（升序）或 `"-field"`（降序），按该字段值排序；缺省保持输入序。
- **REQ-3** 分页：page 从 1 起，越界页返回空 rows；page <1 按 1 处理。
- **REQ-4** 投影：返回行永远剔除下划线开头的内部键；query.fields 为键列表时只保留这些键（存在的才带）。
- **REQ-5** 元信息：total 为过滤后总数；pages 为 ceil(total/page_size)，total=0 时 pages=0；返回中的 page 为实际生效页码。
- **REQ-6** page_size 非 int、≤0 或 >200 抛 `ValidationError("invalid_page_size")（缺省 20）。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
