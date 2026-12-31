# Tasks: add-context-disturbance-layer — 上下文扰动层与代理验证

## Deliverables

```yaml
- path: evaluation/faults/context_defects.py
  kind: new
- path: evaluation/faults/context_batch.py
  kind: new
- path: evaluation/reports/context_layer_prereg.yaml
  kind: new
- path: evaluation/reports/context_layer_p1/metrics.json
  kind: new
- path: evaluation/reports/context_layer_p1/context_layer_p1_report.md
  kind: new
- path: tests/test_context_defects.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
- path: evaluation/README.md
  kind: modify
```

## 1. 缺陷注入器

- [x] 1.1 `context_defects.py`：五类缺陷的注入函数与机械检出函数
- [x] 1.2 `tests/test_context_defects.py` 对 fixture 沙箱验证五类注入与检出

## 2. 预注册与批运行

- [x] 2.1 写 `reports/context_layer_prereg.yaml`（每类预期方向 + 10 格固定清单与选取规则）并先于运行提交
- [x] 2.2 `context_batch.py`：5 类 × 10 格 × {clean, injected}，复用 fault gym 运行器，聚合 Δ 与 CI 写入 `context_layer_p1/metrics.json`（沿用 `reports/<批次>/` 报告包约定，供 `report_index.py` 收录），记录 defect_consumed

## 3. 执行与报告

- [x] 3.1 运行 100 run 批次（预算不足时按类分批）
- [x] 3.2 `context_layer_p1_report.md` 给出每类 proxy_validated 结论与依据

## 4. 文档

- [x] 4.1 经 `/fenix-docs` 修订协议文档 `docs/help/guides/ablation-protocol.md`：§2.6.5 C 与 §4 L3 上下文扰动层
- [x] 4.2 `evaluation/README.md` 模块表登记 `context_defects.py` / `context_batch.py` 与 `reports/context_layer_p1/` 报告包约定

## 验证修复（原地打回第 1 轮）

- [x] 先复核失败有效性：逐条核对 `spec/changes/add-context-disturbance-layer/verification-report.md` 中失败场景的期望断言（状态字面量/选择器/前置数据）与产品实际行为是否相符——断言与产品不符属场景缺陷，修场景文件；确属产品行为不符才修产品代码
- [x] 按复核结论修复：场景缺陷改场景文件，真实产品 Bug 改产品代码
- [x] 修复后重跑验证确认通过
- 派单失败指纹（受理比对基线）：ctx-batch-two-arm-delta=b7f203cd6324
- 修复申报探针义务（judge-repair-claim-gate）：product 修复申报前MUST 对被修场景做最小真机探针（针对修复后产物——重建/重载后实例或构建，不得对未加载修复的旧实例取证），并按 .fenix-run-result.json `verification.repair_probe` 字段（scenario_id/fingerprint/matches_dispatch）附探针签名与上述派单指纹的一致性标注；探针复现派单指纹不得申报成功（受理指纹门将拒收）
