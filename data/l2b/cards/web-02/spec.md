# 文档站面包屑导航（web-02）

> L2 绿地需求卡 · web 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

文档站要给每个页面顶部加面包屑导航，URL 路径即层级（/getting-started/install 这类）。运营提的需求只有一句话：「让用户知道自己在哪、能点回去」；末级当前页不可点、根路径显示首页这两条是设计侧口头补的，其余细节以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `webapp/`，模块 `webapp/crumbs.py`（含 `__init__.py`）。
- `render_breadcrumbs(path: str) -> str`：path 形如 `/settings/profile`；返回单行 HTML 片段。
- 输出结构：`<nav class="breadcrumbs">` 内链接为 `<a href="累积路径">段名</a>`，末级为 `<span class="current">段名</span>`。

## 需求

- **REQ-1** 按 `/` 分割路径，非末级每段渲染一个链接，href 为从根到该段的累积路径（首链接为 `/` 首页）。
- **REQ-2** 最后一级渲染为 `<span class="current">`（非链接），段名与`data-path`（到该级的累积路径）可见。
- **REQ-3** 根路径 `/` 或空串只渲染「首页」current（无链接）；连续斜杠产生的空段忽略；段名与 href 做 HTML 转义。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
