# ADR-017：集成运行器缺席容忍与不造桩

date: 2026-12-31
status: accepted

## Context

评测集程序按设计稿 §13.2 清单拆成多个 SPEC 分批交付，集成运行器
（add-evaluation-integration-runner）声明的依赖（l2_card_exec、tracking、
autonomy_level 派生等）在集成 SPEC 交付时可能尚未完成实现；同时一次
评估跨 L1 / L2 / L3 三层 × 两臂，任一层失败若阻断整次评估，部分交付
状态下的评测集就完全不可用。

## Decision

集成运行器对「部分缺席」统一容忍语义：任一层失败或依赖组件缺席都不
阻断其他层，分别标 layer_error / skipped 并在报告与 eval_run_state.json
显式标注；autonomy_level 未接通时在 metrics.json 置 null 占位（报告显
「—」）；禁止为缺席依赖自行造桩——依赖 SPEC 交付后即接通其真实现。
冒烟验收口径 = 已交付依赖链路跑通 + 缺席依赖显式标注。

## Consequences

评测集可在部分交付状态下持续增量演进，后续依赖 SPEC 交付时集成器无需
改容错语义；代价是报告读者必须按标注判读（layer_error / skipped /
null 占位都不是 0 值），验收与结论口径一律以显式标注为准。
