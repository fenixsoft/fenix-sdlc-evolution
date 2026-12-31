# AX 交接质量量表审计冒烟报告（ax_audit_smoke）

> SPEC `add-ax-rubric-audit` 任务 4.1；2026-12-31；协议见
> `docs/help/guides/ablation-protocol.md` §10，rubric 真相源
> `evaluation/ax/rubric.md`，逐条完整记录见本目录 `results/*.json`，
> 机器可读汇总见 `results.json`。

## 1. 冒烟口径

- **对象**：六车道各取一条真实会话转录（evolution 车道无既有转录，为空层，
  无冒烟对象，登记 0 条）。样本取自主树既有 runs（只读），单条审计经
  `evaluation/ax/judge.py --transcript` 完成。
- **judge 配置**：`--judge-model-family glm --allow-same-family`。异族 judge
  模型当前不可得（可用供体仅 bigmodel.cn glm 族，与被评车道同族），按设计
  Risks 的显式降级路径运行，全部出分记录标 `judge_same_family: true`；
  异族供体接入后须以异族口径重校准。
- **提示词构成**：rubric 全文注入 + 交接物（prompt 事件）节选 + 转录头尾
  节选（cap 32000 字符，中段以省略标注替代）；LLM 调用经 provider 注入缝
  （`--provider-cmd` 接 `evaluation/ax/provider_bigmodel.py`，thinking
  显式关闭）。单条 judge 提示词 6.8K 至 46.6K 字符。
- **冒烟性质**：分数为单 judge 单次评分的量级展示，供管线验证与锚点
  现场感，不作结论性解读；结论性使用须待锚定集人工评分与 κ 校准。

## 2. 五车道审计结果

四维顺序为 Clarity / Actionability / Fidelity / Efficiency（1–5）。

| 车道 | 转录（尾部截断） | 四维 | 门 | 「上游本可提供什么」（judge 原句摘录） |
|---|---|---|---|---|
| implementer | `impl-add-context-disturbance-layer-…-a1` | 4/4/4/4 | 通过 | 按消费项目部署实况给出可执行的自证命令形态，或在交接物里内联部署差异说明 |
| planner-plan | `planner-plan-add-ax-rubric-audit-…-a1` | 不计分 | `security_flag: secret` | （安全门命中，不出分） |
| planner-judge | `planner-judge-add-context-disturbance-layer-…-a1` | 5/5/5/4 | 通过 | 验证引擎可在报告中预置产品契约锚点，避免裁决车道为区分缺陷类型重复探索 |
| spec-review | `spec-review-add-ax-rubric-audit-…` | 4/5/4/3 | 通过 | 明确「先落盘最小结果再深入」的检查点与输出裁剪的具体预算约束 |
| code-fix | `fix-out-add-context-disturbance-layer` | 4/4/4/3 | 通过 | 台账条目应附文件:行号级精确锚点、验收判据原文与完整会话转录落盘 |
| evolution | （空层） | 0 条 | — | 待该车道 run 积累后补抽（design D4） |

备注：code-fix 台账为条目级 JSONL、无 `provider_marker` 事件，车道以
`--lane` 显式给出，车道模型族记 `unknown`，异族校验按「未知 ≠ 同族」放行，
`judge_same_family` 为 false 属机制如实输出而非异族证明。

## 3. Security 门现场命中（真实转录）

planner-plan 冒烟转录被机械门拦下：转录文本命中 AWS 密钥模式
（`aws_access_key_id`，形态 `AKIA…`，为 AWS 文档示例密钥），整条
`scored: false`、`security_flag: secret`，未进入 LLM 评分。门按「模式在
场」机械判定、不辨真伪，命中即触发护栏人工复核流程；这正是协议 §10.2
「Security 作门不是维度」的现场演示：示例密钥同样污染转录的保密性口径，
由人工复核环节裁定放行或处置。本 run 自身的 implementer 转录在锚定集
抽样中同样被门命中（同模式），锚定集条目记 `judge_security_flag: secret`。

## 4. κ 口径与空层标注

- 锚定集 `evaluation/ax/anchor_set.jsonl`（30 条，车道 × 任务族分层，
  种子 42）当前全部 `human_rated: false`：κ 逐维输出 `null`，报告标注
  「待人工评分」（design D1：人工评分不是实现任务）。
- 分层空层：evolution 车道登记 0 条并显式标注（design D4）。
- 人工评分到齐后：`python3 evaluation/ax/kappa.py --anchor
  evaluation/ax/anchor_set.jsonl --md <报告>` 重跑即得逐维加权 κ；
  κ ≥ 0.7 量表可用，κ < 0.7 rubric 回炉。

## 5. 复现命令

```bash
M=/mnt/docker-nvme/root/fenix-sdlc-evolution   # fenixd 主树（转录只读源）
PROV="python3 evaluation/ax/provider_bigmodel.py --config $M/.fenix/config.yaml"
python3 evaluation/ax/judge.py --transcript $M/.fenix/runs/archive/impl-add-context-disturbance-layer-1798721936-a1.jsonl \
    --judge-model-family glm --allow-same-family \
    --provider-cmd "$PROV" --out <结果.json>   # 其余车道同理（code-fix 加 --lane code-fix）
python3 evaluation/ax/sample_audit.py --fenixd-root $M --total 30 \
    --out evaluation/ax/anchor_set.jsonl --seed 42
python3 evaluation/ax/judge.py --anchor-fill evaluation/ax/anchor_set.jsonl \
    --anchor-root $M --judge-model-family glm --allow-same-family \
    --provider-cmd "$PROV"
python3 evaluation/ax/kappa.py --anchor evaluation/ax/anchor_set.jsonl --md <κ报告>
```

## 6. 已知局限

- judge 与被评车道同为 glm 族（异族不可得的显式降级口径）；异族供体接入
  前量表分数带同族偏置风险，κ 校准（人工分）是主要纠偏手段。
- 单 judge 单次评分，无重评一致性数据；judge 漂移防线依赖季度重校准。
- 转录节选（32K 字符头尾截断）可能遗漏中段证据；Efficiency 维有
  `run_metrics`（轮次 / token / 时长）在场佐证。
- evolution 车道空层：量表对该车道的覆盖待该车道 run 积累后补抽。
