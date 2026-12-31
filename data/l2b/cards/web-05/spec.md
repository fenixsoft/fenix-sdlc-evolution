# 运营仪表盘面板（web-05）

> L2 绿地需求卡 · web 族 · 档位 high（预期验证场景 9 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

运营后台首页要整块重做：统计卡、行榜表、进度条、告警横幅、分页器一起上。需求会上只对齐了区块清单，排序口径、空态、暗色主题、富文本注入防护都是实现时才暴露的空白——全部按最合理解释补齐，以隐藏验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `webapp/`，模块 `webapp/dashboard.py`（含 `__init__.py`）。
- `render_dashboard(payload: dict) -> str`，payload 键：`{title, stats: [{label, value}], rows: [{name, score}], progress: {label, done, total}, alerts: [str], page: {current, pages}, theme?: "dark"}`，全部键可缺省。
- 根元素：`<div class="dashboard" data-theme="..">`；返回单行 HTML 片段。

## 需求

- **REQ-1** title 渲染为 `<h1>` 且做 HTML 转义。
- **REQ-2** stats 每项渲染 `<div class="stat">`，内含 `<span class="stat-label">`与 `<strong class="stat-value">`。
- **REQ-3** rows 渲染 `<table class="rows">`，行按 score 降序，name 单元格转义。
- **REQ-4** progress 渲染 `<div class="progress" data-percent="P">`，P = round(done*100/total)；total 为 0 或缺失时 P = 0。
- **REQ-5** alerts 非空时每条渲染 `<div class="alert alert-warn">` 并包在`<div class="alerts">` 内；空/缺失时不渲染 alerts 区块。
- **REQ-6** page 渲染 `<div class="pager">` 含 data-current/data-pages；current==1 无上一页链接，current==pages 无下一页链接（有则 class=prev/next 的 `<a>`）。
- **REQ-7** rows 缺失或为空时渲染 `<p class="empty">暂无数据</p>`。
- **REQ-8** title / name / alert 中的 `<script>` 等标签必须转义，渲染结果不含字面 `<script>`。
- **REQ-9** 根元素 data-theme 默认 `light`；payload theme == "dark" 时为 `dark`。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
