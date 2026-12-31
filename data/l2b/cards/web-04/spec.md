# 评论区嵌套渲染（web-04）

> L2 绿地需求卡 · web 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

社区产品评论区改版：支持楼中楼回复、相对时间、审核隐藏与手机号脱敏。产品给的规则残缺不全（只画了三层截图），嵌套孤儿数据、楼层口径、脱敏位数这些边界都在评审里被追问过但没结论——按最合理解释实现，以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `webapp/`，模块 `webapp/comments.py`（含 `__init__.py`）。
- `relative_time(ts: int, now: int) -> str`：ts/now 为 epoch 秒。
- `render_comments(comments: list, now: int = 0) -> str`：元素为`{"id", "author", "text", "ts", "reply_to"?, "hidden"?}`。
- 输出结构：`<div class="comments">` 内每条为 `<div class="comment" data-id=.. data-floor=..>`，含 `<b class="author">` 与 `<p class="text">`。

## 需求

- **REQ-1** 每条评论渲染 `<div class="comment">`，携带 data-id 与作者 `<b class="author">`、正文 `<p class="text">`（文本转义）。
- **REQ-2** reply_to 指向存在 id 的评论渲染为父节点内部子节点；父不存在或自引用的孤儿按顶层渲染；输入顺序为同层顺序。
- **REQ-3** relative_time 分档：差 <60 秒 `刚刚`；<60 分钟 `N 分钟前`；<24 小时 `N 小时前`；<30 天 `N 天前`；更早返回 UTC 日期 `YYYY-MM-DD`。
- **REQ-4** hidden 为 True 的评论 data-id 仍在，但正文替换为`<p class="text muted">该评论已隐藏</p>`，原文不出现在渲染结果。
- **REQ-5** 正文中 11 位连续数字按「前 3 位 + **** + 后 4 位」脱敏（如 13812345678 → 138****5678）；非 11 位数字串不动。
- **REQ-6** data-floor 按 DOM 渲染顺序（深度优先、同层按输入序）从 1 起连续递增。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
