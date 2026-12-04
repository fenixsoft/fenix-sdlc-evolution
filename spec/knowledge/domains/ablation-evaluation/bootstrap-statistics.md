# bootstrap 统计推断
<!-- knowledge: capability=bootstrap-statistics rev=1
     sources=spec/changes/build-ablation-eval-harness -->

以配对 bootstrap 置信区间支撑两臂比较，并承载消融显著性的预注册判定规则，
使机制去留的结论解释在实验前就被冻结。

## 规则

- 配对 bootstrap：B=10000 次重采样（重采样单位为任务格），固定种子 42，
  输出两臂均值差的点估计与 95% CI；同一输入重复运行结果一致。
- 预注册判定规则：主指标差 ≥2 分且 95% CI 不跨零 → 该机制显著；否则该
  机制降级为 fast-track 证据（框架裁剪候选），不追问 p 值。
- `--demo` 模式内置自校验数据并打印点估计与 CI，作为工具自身的冒烟通道。
- 判定规则同时固化在 `evaluation/bootstrap_ci.py` 文件头注释与
  `docs/help/guides/ablation-protocol.md` 协议文档，两处口径一致。

## 代码锚点

- 主实现：`evaluation/bootstrap_ci.py`
- 单源符号：`paired_bootstrap_ci`（B/种子默认值即 B=10000、seed=42）
- 消费方：消融报告统计口径与 `docs/help/guides/ablation-protocol.md`
  协议判定节
- 守卫测试：SPEC 验收场景（spec/changes/build-ablation-eval-harness/specs.md
  场景 7）与验证链 bootstrap 场景（同目录 verification-report.md）

## 溯源

- 2026-12-04 build-ablation-eval-harness（spec/changes/build-ablation-eval-harness/） — 新建：配对 bootstrap 参数、固定种子可复现性与预注册显著性判定规则
