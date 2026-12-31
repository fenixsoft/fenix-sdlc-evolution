## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-context-disturbance-layer。执行时机：立即。

## Goals

- rubric 本地化到车道级
- judge 异族、安全门、κ 可算

## Decisions

- D1 人工评分不是任务：脚本对 `human_rated=false` 输出 κ=null 并在报告提示
- D2 评分对象 = 车道会话转录 + 其接收的交接物（SPEC 四件套 / 知识页注入）
- D3 judge 的 LLM 调用可桩化：`judge.py` 模型调用经 provider 注入，提供 `--judge-stub <文件>` 离线桩；tests 一律用桩转录 + 桩响应，不触网络（tests/ 准入「禁触真实路径清单」，evaluation/*.py 现无 LLM 调用先例）
- D4 锚定集空层：evolution 车道现无既有转录（`.fenix/runs`/`.fenix/code-review` 实测），分层抽样对该车道登记 0 条并在报告标注，待该车道 run 积累后补抽

## Risks

- judge 漂移 → 季度重校准，κ<0.7 时 rubric 回炉
- 异族模型不可得 → 配置允许降级并标 `judge_same_family: true`
