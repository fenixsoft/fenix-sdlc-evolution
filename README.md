# fenix-sdlc-evolution

Harness 消融评测集与实验基础设施——为 fenixd 框架的 harness 级度量学与消融实验提供独立于被测流水线的"外部标尺"。

## 背景

对照 arXiv 2609.01481《Harness-of-Harness》的消融方法论与 arXiv 2605.25665《Meta-Engineering Harnesses》的 harness 度量词表，fenixd 缺少机制级消融证据与 harness 级度量学。本工程承载：

- **Path 1**：SWE-bench Verified 分层抽样 30 任务（外部效度副尺，pass_to_pass 作稠密回归指标）
- **Path 2**：fenixd SPEC 归档重放 30 任务（主尺，真实负载保真；含人工裁决归因校准子集）
- **标尺纪律**：被消融的机制不得同时是尺子——黄金标尺独立于 fenixd 场景车道

## 结构

- `data/` — 立项输入种子数据（候选长名单、分层池）
- `evaluation/` — 最终评测集（清单、标尺、重放工具）
- `docs/` — 度量学定义与实验协议
- `spec/` — Fenix SPEC（本工程由 fenixd 自举驱动）
