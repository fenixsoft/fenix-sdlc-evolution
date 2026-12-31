# 上下文扰动层
<!-- knowledge: capability=context-disturbance rev=1
     sources=spec/changes/add-context-disturbance-layer -->

回答「AX 量表与 handoff 代理到底测没测到东西」的实验面：对患者沙箱的
上下文面注入五类缺陷，clean / injected 两臂同格配对，以预注册方向判定
各交接代理是否有效。

## 规则

- 五类上下文缺陷目录（`CONTEXT_DEFECT_CATALOG` 唯一目录源，批运行
  `--defects` 与层名校验同源）：`scenario_ambiguity` 需求歧义（删除
  spec.md 一个 Scenario 期望态整块）、`path_distortion` 路径失真
  （Deliverables 一条 modify 路径改为不存在的相近路径）、
  `knowledge_stale` 知识陈旧（注入锚点真、断言假的矛盾知识页）、
  `contract_missing` 契约缺失（删除 verify.yaml 的 serve 段）、
  `task_infeasible` 任务不可执行（追加需外部凭据的任务）。注入契约与
  fault gym 注入器同形（apply / verify / withdraw / env_patches）。
- 作用面纪律：缺陷只作用于患者沙箱的上下文面（SPEC 四件套 / 知识
  快照 / verify.yaml），不触碰外科医生；撤除逐字节还原（新增物撤除
  即删），零第三方依赖。
- 机械检出两级：stateful（注入前备份 × 注入后现状）是归因判定的
  权威口径，产出运行记录的 `defect_check`；stateless（`check_defect`）
  对任意工作区判定「当前是否呈现该缺陷」，以基线在场为前提的检出
  在 evidence.note 声明前提、不作归因。`defect_check.pass=false` 的
  注入臂标 `untriggered`，不计入配对分母。
- 矩阵与预注册：5 类缺陷 × 10 格 × {clean, injected} = 100 run，同格
  两臂唯一变量是缺陷注入；10 格固定清单、选取规则与每类预期方向先于
  运行冻结进 `evaluation/reports/context_layer_prereg.yaml`，运行记录
  携带其 sha256，方向判定只以该文件为唯一事实源（重跑无须重新冻结）。
- 消费分层：车道是否消费缺陷由消费签名事件判定
  （`CONSUMPTION_SIGNATURES`），未消费（`defect_consumed=false`）用例
  在报告中分层单列、不计入代理验证的解释分母。
- 聚合口径：逐类按格配对 bootstrap（重采样单位 = 格，B=10000、种子
  42，复用 `evaluation/bootstrap_ci.py`），输出 Δtokens / Δrounds /
  Δ门命中 / Δhandoff 代理及 95% CI；subject 无真实 usage 流时 tokens
  全链路 null 禁 0 伪装（`tokens_estimate` 仅夹具估算冒烟参照）；配对
  格数 <2 时 CI 如实标 unavailable。
- 验证结论口径：`proxy_validated` 按「B 代理在预测方向显著移动（配对
  bootstrap 95% CI 不跨零且方向与预注册一致）且 token 变化方向为正」
  给出；「A 对应维下降 ≥1 分」连词待 `add-ax-rubric-audit` 落地回填
  AX 列后补判，回填前结论一律标注「仅 B+token 口径」（ADR-016）。
- 落盘与 CLI：运行记录落 `evaluation/faults/runs/`（命名
  `<cell>.ctx.<class>.<arm>.<ts>.json`），不写共享 `evaluation/runs/`
  （ADR-006）；批报告 `report.md` + `metrics.json` 落
  `evaluation/reports/<batch>/` 供 report_index 目录发现；缺必填参数 /
  未知缺陷 id / 预注册缺失退出码 1 不产出半截批次（fail-closed）；
  `--worker-cmd` 为对接真实被测体（fenix implementer / 裸 agent）的
  生产缝，内置确定性 subject 供冒烟自检。

## 关键行为

- 单格流程：构建夹具格（内容按格名 sha256 确定性派生，同格两臂逐字节
  同构）→ clean 臂运行 → apply 缺陷 → stateful 触发校验 → injected
  臂运行 → withdraw 还原 → 消费签名判定 → 配对聚合入 Δ 表。
- P1 批产物在 `evaluation/reports/context_layer_p1/`
  （`context_layer_p1_report.md` + `metrics.json`，逐类
  `proxy_validated` 与依据）。

## 代码锚点

- 主实现：`evaluation/faults/context_defects.py`（五类缺陷注入器与
  两级检出）、`evaluation/faults/context_batch.py`（批运行器 CLI）
- 单源符号：`evaluation/faults/context_defects.py` 的
  `CONTEXT_DEFECT_CATALOG`（五类目录唯一源）与
  `CONSUMPTION_SIGNATURES`（消费签名唯一源）；
  `evaluation/reports/context_layer_prereg.yaml`（方向判定唯一事实源）
- 消费方：`evaluation/reports/<batch>/`（批报告供 `report_index.py`
  目录发现）；`evaluation/faults/runs/` 刻意不被共享聚合面消费
  （目录隔离）；`docs/help/guides/ablation-protocol.md`
- 守卫测试：`tests/test_context_defects.py`（五类注入/检出/撤除回路、
  untriggered 归因守卫、CLI 守卫、`--worker-cmd` 缝契约、mini 端到端）

## 溯源

- 2026-12-31 add-context-disturbance-layer（spec/changes/add-context-disturbance-layer/）：新建本页——五类上下文缺陷注入与两级机械检出、clean/injected 两臂配对与预注册冻结、消费分层、Δ 指标聚合与 proxy_validated「仅 B+token 口径」结论
