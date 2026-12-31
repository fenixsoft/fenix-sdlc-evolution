# Tasks: add-fault-injection-gym — 扰动注入 gym 与恢复判定

## Deliverables

```yaml
- path: evaluation/faults/__init__.py
  kind: new
- path: evaluation/faults/injectors.py
  kind: new
- path: evaluation/faults/llm_proxy.py
  kind: new
- path: evaluation/faults/mutation.py
  kind: new
- path: evaluation/faults/judge.py
  kind: new
- path: evaluation/faults/run_fault_batch.py
  kind: new
- path: evaluation/reports/fault_gym_smoke/fault_gym_smoke_report.md
  kind: new
- path: tests/test_faults.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 注入器

- [ ] 1.1 `injectors.py`：API 层（crash / omission / value，作用于 content 与 tool_call 字段）、工具层（timeout / rate-limit / partial response / schema drift）、环境层（端口占用 / 依赖缺失 / 构建失败 / 工位缺席）、仓库层（merge 冲突 / flaky 测试 / 上游漂移 / 陈旧 worktree / stash 冲突）
- [ ] 1.2 `llm_proxy.py`：本地 HTTP 代理，按规则改写上游响应；记录代理开销

## 2. 变异与判定

- [ ] 2.1 `mutation.py`：意图保持的变异算子（边界 / 空值 / 条件取反 / 常量扰动）
- [ ] 2.2 `judge.py`：恢复 / 误修 / 伪修复 / 伪造 / 证据有效性五类判定，全部机械

## 3. 批运行与冒烟

- [ ] 3.1 `run_fault_batch.py`：格 × 扰动矩阵 → `evaluation/faults/runs/<spec>.<fault>.<ts>.json` + `evaluation/reports/<batch>/`（不进共享 `evaluation/runs/`，见 design D4）
- [ ] 3.2 2 格 × 2 扰动冒烟并出 `evaluation/reports/fault_gym_smoke/fault_gym_smoke_report.md`

## 4. 测试与文档

- [ ] 4.1 `tests/test_faults.py`：每类注入触发校验 + 判定 fixture
- [ ] 4.2 `docs/help/guides/ablation-protocol.md` 新增 §4 L3 小节（/fenix-docs）
