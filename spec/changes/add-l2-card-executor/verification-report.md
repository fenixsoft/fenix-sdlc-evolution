# 验证报告：add-l2-card-executor

> ⚠️ 本报告由框架于 2026-12-31T12:58:37Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T12:58:37.437893+00:00+run-result@mtime1798721917482503898

## 结论：✅ 通过（verified）

**状态：verified — 9/9 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 9/9 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 9 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 0.84M |
| 本链增量 Token（输出） | 0.04M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| l2b-fixture-cards-validate | 两张 fixture 卡五件齐备（card.yaml/spec.md/hidden_tests.py/nfr_tests.py/reference.tar）且通过 l2b_validate 参考实现全绿（结构/隐藏/NFR 全过）（出处 tasks.md:33；evaluation/l2b_validate.py:595 --cards、:618-620 --card 过滤） | pass | 0/20 | - |
| l2b-executor-cli-surface | l2_card_exec CLI 参数面：--card/--arm fenix\|bare_agent/--surgeon-root/--timeout 均在 help 中声明（出处 proposal.md:9-10，tasks.md:24-26） | pass | 0/7 | - |
| l2b-executor-contract-suite | 黑盒契约套件绿：tests/test_l2_card_exec.py 覆盖记录 schema / 两臂键集合一致 / 判定来源 status_source=l2b_validate（出处 tasks.md:38；spec.md:4 字段命名对齐 l2b_validate 输出） | pass | 0/4 | - |
| l2b-smoke-records-schema | 冒烟 4 条运行记录真值：2 卡 × 2 臂各一条，hidden_passed/nfr_pass/tokens/wallclock/rounds/终态字段齐备且 hidden_passed 为布尔，status_source=l2b_validate，同卡两臂键集合一致，arm 分别为 fenix/bare_agent（出处 spec.md:6-8 fixture 卡运行场景、:13-15 同 schema 场景；proposal.md:9-10） | pass | 0/36 | - |
| l2b-smoke-report-table | 冒烟报告存在且含 2 卡 × 2 臂四格判定表（hidden 判定列）（出处 spec.md:22；tasks.md:34） | pass | 0/7 | - |
| l2b-batch-layer-dispatch | 批量接入：run_batch.py --layer l2b 不带 --plan 即可按 data/l2b/l2b_manifest.json 生成分派 cells，dry-run 调度表含每卡 fenix/bare_agent 两臂条目（出处 proposal.md:11，tasks.md:29；evaluation/run_batch.py:429 --plan 既有必填面、:138-139 cell_id、:434 --dry-run） | pass | 0/4 | - |
| l2b-regression-suite-green | 新增执行器不破既有回归防线：tests/ 全量 pytest 契约套件保持全绿（出处 .fenix/verify.yaml regression 段；知识域 ablation-evaluation/regression-suite.md 套件稳定性纪律） | pass | 0/3 | - |
| l2b-docs-registered | 文档同步：协议指南收 L2 执行器小节，含 l2_card_exec 与 --layer 批量接入说明（出处 tasks.md:39；proposal.md:33 impacted_docs） | pass | 0/4 | - |
| l2b-executor-unknown-card-fail-closed | 失败语义（基架错误）：--card 不存在时快速显式失败 rc=1，不启动 daemon、不产运行记录（出处 design.md:15 D4 退出码协议；知识域 replay-scheduling.md 退出码约定 0/3/1/2 与未知输入 fail-closed 先例） | pass | 0/1 | - |
