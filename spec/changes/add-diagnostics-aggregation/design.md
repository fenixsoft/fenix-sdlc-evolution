## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers。执行时机：立即。

## Goals

- 诊断字段全部可从既有记录算出或为 null
- 阶段 token 之和 = 总 token

## Decisions

- D1 oracle 分类先三档（弱：仅存在性/状态码；中：含具体期望文本；强：json_path+expected / file_content / 多断言组合）
- D2 组件成本依赖 usage 事件粒度，缺则 null
- D3 占位键映射：接通 `metrics_v3.py` diagnostics 占位中的 tokenomics_stage_attribution / harness_tax / gate_hit_rates / flaky_rate 四键，新增 oracle_strength_dist 与 noise_floor；dora_four_keys / flow_five_metrics（outcome_layer 已承载 lead_time 与 flow_*，不重复接）、mutation_kill_rate / coverage（依赖 fault-injection-gym 的 L3 机制）本 SPEC 保持 null，段内 status 注明各自来源 SPEC
- D4 输入面与门事件源：per-run 转录经 run_batch `_archive_artifacts` 归档到 `<run>.artifacts/runs/`（本 SPEC 新增，此前归档清单无转录）；usage 事件仅 input/output 总量（无组件细分），组件成本按相邻调用差分近似，usage 缺失或全 0 → harness_tax 与阶段归因输出 null；门命中率事件源 = `.fenix/admin_state_history.json` changes 数组（晋升计数）+ 运行记录 daemon_final_status / blocked_parked（blocked-env）+ `.fenix/hook_audit.jsonl`，事件缺席的门类输出 null，不 0 伪装

## Risks

- run jsonl 格式随 CLI 版本变化 → 契约测试钉住字段路径
