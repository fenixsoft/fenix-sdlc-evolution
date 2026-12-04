# 消融评测集构建与重放基架

## 背景

fenixd 已积累 593 条 SPEC 归档（fenixd 主树）与两篇外部论文（arXiv 2605.25665 Meta-Engineering Harnesses、arXiv 2609.01481 Harness-of-Harness）的对照结论。对照发现的主要差距之一是 harness 级度量学未成形：fenixd 宣称的机制（零 LLM 验证引擎、judge 四分类归因、回归闸门、知识蒸馏、并行出题、fast-track）没有机制级消融证据。HoH 论文给出了消融方法论样板（三臂消融各 −6.28/−7.85/−8.13 分、预算对齐基线、bootstrap CI），fenixd 应建立同等严格度的自证能力。

本工程（fenix-sdlc-evolution）已落地种子数据：
- `data/path2/`：593 条归档扫描（longlist.json）、分层抽选 30 条（selected30.json，R 组=重放修复循环 10 / A 组=人工裁决归因校准 10 / S 组=基线流畅 10）、快照锚点清单（snapshot_manifest.json，30/30 精确解析到合并提交父提交）
- `data/path1/`：SWE-bench Verified 全池元数据（pool.json，500 条）与分层抽选 30 条（selected30.json，9 仓库、2022–2023、F2P 中位 1、补丁中位 801 字符）

## 问题定义

缺少一个把「消融假设」变成「可复现测量」的执行基架：
1. Path 2 重放需要患者环境构建（按 snapshot_manifest 在合并父提交检出患者树 + P 期知识快照 + 归档 SPEC 四件套注入）与外科医生调度（当前 fenixd 检出 + 消融臂补丁/配置覆盖，在患者沙箱上跑 daemon）。
2. Path 1 需要 SWE-bench 执行器（按 environment_setup_commit 装环境、以 problem_statement 走 fenix-new 流程、以 FAIL_TO_PASS/PASS_TO_PASS 判定）。
3. 缺少 SPEC 级/周期级 P0 度量聚合器与统计推断工具（bootstrap CI、预算对齐比较）。

## 目标

- `evaluation/` 下交付五个可独立运行的模块：患者沙箱构建器、重放调度器（含消融臂机制）、SWE-bench 执行器、度量聚合器、bootstrap 统计工具。
- 完成冒烟验证：baseline 臂跑通 2 条 Path 2 重放（1 条 S 组 + 1 条 R 组）与 2 条 Path 1 任务，产出 smoke_report.md，证明基架端到端可用。
- `docs/help/guides/ablation-protocol.md` 与 `docs/help/reference/metrics-dictionary.md` 与实现同步定稿。

## 非目标

- 不执行完整消融矩阵（6 臂 × 60 任务），完整矩阵是后续 SPEC，需要预算决策。
- 不做多项目跨仓评测（单 fenixd 患者树 + SWE-bench 外部尺）。
- 不改动 fenixd 主树任何文件（外科医生以只读检出 + git apply 打臂补丁，患者树在隔离沙箱）。
- 不构建黄金标尺外部验收套件（Path 2 尺子 = 归档冻结场景，构造上外在于消融臂；完整标尺集是后续 SPEC）。

## New Capabilities

- `evaluation/build_sandboxes`：按 snapshot_manifest.json 批量构建患者沙箱（git worktree @父提交、注入 spec/changes/<spec>/ 四件套、知识快照回置、沙箱配置落盘）
- `evaluation/run_replay`：重放调度器（患者沙箱 × 外科医生臂 → 运行记录、场景判定、结果 JSON）
- `evaluation/run_swebench`：SWE-bench Verified 执行器（环境装配、fenix-new 流程驱动、pytest 判定）
- `evaluation/aggregate_metrics`：P0 度量聚合器（SPEC 级首轮通过率/修复循环数/token/归因分布/熔断率 + 周期级回归逃逸/评审门精度/知识页命中）
- `evaluation/bootstrap_ci`：配对 bootstrap 置信区间与预算对齐比较工具

## Modified Capabilities

- `docs/help/guides/ablation-protocol`：从讨论稿定稿为与实现一致的实验协议
- `docs/help/reference/metrics-dictionary`：从讨论稿定稿为与实现一致的度量字段字典

## Docs Impact

```yaml
impacted_docs:
  - guides/ablation-protocol.md
  - reference/metrics-dictionary.md
knowledge_pages: []
```

