# 参考 SPEC 金标对照实验
<!-- knowledge: capability=reference-spec-gold rev=1
     sources=spec/changes/add-reference-spec-gold-standard -->

把「fenix 交接物比金标规格差多少」变成可测量的两臂对照实验：对 L2 需求卡，
同一裸 implementer 分别拿 fenix 循环产出的 SPEC 与卡的参考规格去实现，
以隐藏测试判定，差值即交接物有效性赤字。

## 规则

- 两臂唯一实验变量是输入 SPEC 的内容来源。fenix 臂输入为该卡经 fenix
  完整循环产出的 SPEC 四件套（proposal.md / design.md / tasks.md +
  specs/ 目录，按卡 id 存放于 `--fenix-specs-root`，默认
  `data/l2b/fenix_specs`）；reference 臂输入为卡目录的
  `reference_spec.md`，统一落位为 `spec.md` 保持两臂输入形态一致。同一
  裸 implementer、同一预算（默认 3600s/臂）。
- 差值为赤字口径：`pass_diff = reference 通过 − fenix 通过`（正值 =
  fenix 交接物比金标少过关）；`tokens_diff = fenix tokens − reference
  tokens`（正值 = fenix 交接物更贵）。
- pass 判定：在该臂工作区内跑卡的 `hidden_tests.py`，`SUMMARY failed=0`
  且退出码 0。
- tokens 口径：runner 结果 JSON 的 `tokens.in + tokens.out`；统计不可得
  记 null。
- null 口径：缺 `reference_spec.md` 或缺 fenix 产出 SPEC 产物的卡跳过，
  `gap: null` 且 `skipped: true`，原因落 `skip_kinds`
  （missing_reference_spec / missing_fenix_artifacts）；runner 缺席
  （默认模板指向的 `evaluation/run_bare.py` 不在树内）同样逐卡降级 skip
  （runner_unavailable），报告分开列示。缺 reference_spec.md 不算结构
  无效，不进选卡的顺延补位池。
- 选卡规则：读 `data/l2b/l2b_manifest.json`，按 manifest 顺序取前
  `--limit`（默认 10）张有效卡；结构缺件的无效卡顺延补位并记入
  invalid_skipped，报告记录入选卡清单与实际 n。
- 聚合用配对 bootstrap CI（a=reference、b=fenix，复用
  `evaluation/bootstrap_ci.py`，口径见
  [bootstrap 统计推断](bootstrap-statistics.md)）；配对观测不足 2 对时
  如实标 unavailable。
- 诚实声明纪律：实际成跑不足入选数时报告按 `skip_kinds` 归类说明原因；
  成跑 0 卡时明确声明本批不能支撑任何赤字结论。
- 卡级 skip 是实验带内结果，脚本退出码 0；基架错误（manifest 不可读、
  参数非法、输出目录不可写）受控报错退出码 1。
- fenix 臂输入的四件套属评测集波次前置产物，不另计本实验预算；本实验
  预算只计裸臂 run（约 20）。

## 关键行为

- 单卡流程：空工作区起步（有 seed 的卡先解入 `seed/`）→ 臂输入落位
  `spec/changes/<卡>-<臂>/` → 经 `--runner-cmd` 模板派发裸 implementer →
  判定尺在派发后才注入 `hidden_tests.py`（裸 agent 工作期间不可见判定尺）
  → 跑隐藏测试出判定。
- 产物落 `evaluation/reports/reference_spec_gold/`：metrics.json 与报告
  Markdown；metrics 为入库持久物，路径一律用仓库相对路径，不携带运行
  环境绝对路径。

## 代码锚点

- 主实现：`evaluation/reference_spec_compare.py`（选卡、两臂派发、差值
  聚合、报告渲染）
- 单源符号：无独立单源符号（卡结构校验复用 `evaluation/l2b_validate.py`，
  配对 CI 复用 `evaluation/bootstrap_ci.py`；裸 implementer 执行器
  `evaluation/run_bare.py` 属依赖 SPEC add-bare-agent-control-arm 前置，
  未在位时走 runner_unavailable 跳过路径）
- 消费方：`evaluation/reports/reference_spec_gold/`（metrics 与报告入库）、
  `docs/help/guides/ablation-protocol.md`（参考 SPEC 金标对照小节）、
  `evaluation/README.md`（模块表）
- 守卫测试：`tests/test_reference_spec_compare.py`

## 溯源

- 2026-12-31 add-reference-spec-gold-standard（spec/changes/add-reference-spec-gold-standard/）：新建本页——两臂对照与赤字差值口径、null 口径与顺延选卡规则、配对 CI 聚合与诚实声明纪律
