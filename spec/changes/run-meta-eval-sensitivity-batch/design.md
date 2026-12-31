## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-bare-agent-control-arm。执行时机：立即。

## Goals

- 预注册先于运行，报告不能被事后挑选
- 坏变体在对应维度显著掉分；无关改动不显著移动

## Decisions

- D1 坏变体 patch 目标为钉扎外科医生检出（`/mnt/docker-nvme/root/fenixd-eval-pinned`），制作时只读该检出
- D2 特异性臂只改 prompt 措辞与日志格式，不改任何逻辑
- D3 报告验收 = 字段齐全 + 预注册表存在；**不**把「结果显著」写成验收。

## Risks

- patch 在新基点语义漂移 → 双向幂等校验 + 臂生效性探针（冒烟 1 格确认机制确被关闭）
- 成本超预算 → 每臂先 10 格，余 10 格按预算追加
