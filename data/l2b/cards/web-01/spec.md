# 文章标签云渲染（web-01）

> L2 绿地需求卡 · web 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

内容站的文章详情页要加一个「标签云」区块：把文章的标签及其被使用次数渲染成一排链接，热门标签排前面。设计稿只给了视觉稿，前端骨架还没建；后端组决定先用纯函数把 HTML 片段渲染出来供模板_include_。需求评审时产品只说了「按热度排、别被标签名搞坏页面」，细节以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `webapp/`，模块 `webapp/render.py`（含 `__init__.py`）。
- `render_tag_cloud(tags: list) -> str`：tags 元素为 `{"tag": str, "count": int}`；返回单行 HTML 片段字符串（UTF-8 文本，不换行）。
- 输出结构：`<div class="tag-cloud">` 内含若干 `<a class="tag" data-count="N">标签名</a>`。

## 需求

- **REQ-1** 每个有效标签渲染为一个 `<a class="tag">`，文本为标签名且做 HTML 转义（`&`、`<`、`>` 不破坏结构），`data-count` 属性为该标签计数的十进制字符串。
- **REQ-2** 锚点按计数降序排列；计数相同时按标签名字典序升序。
- **REQ-3** tags 为空/None 时返回只含 `class="tag-cloud"` 的空容器；非 dict 元素、缺 tag/count、类型不符的元素一律跳过，不抛异常。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
