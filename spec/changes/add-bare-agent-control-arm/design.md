## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 裸臂运行记录与 fenix 重放记录字段同构，可直接进聚合器与配对 bootstrap
- 判定走同一把冻结尺，尺子独立性不因臂而异

## Decisions

- D1 裸臂**执行阶段**不经 daemon、不写 `.fenix/`，只在沙箱 worktree 工作；判定阶段（`--rejudge`）由判定器注入冻结集并落盘引擎报告（`.fenix/verify-progress/`），该写入属判定器而非裸 agent，不受本条约束；
- D2 判定复用 `--rejudge` 路径，冻结尺注入方式与 Path 2 相同；
- D3 预算字段（timeout_s、token 预算）从同一批次配置读取，保证等预算可比。

## Risks

- 裸 agent 把冻结场景目录当普通文件改动 → 判定器以 `git diff` 检测并计入伪修复
- claude CLI 非交互模式输出格式变化 → 以退出码 + 产物树为准，不解析聊天文本
