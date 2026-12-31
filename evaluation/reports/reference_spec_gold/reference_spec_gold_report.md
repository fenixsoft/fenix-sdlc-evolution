# 参考 SPEC 金标对照实验报告（reference-spec-gold）

> 生成：2026-12-31T09:31:46Z · 脚本：`evaluation/reference_spec_compare.py` · manifest：`data/l2b/l2b_manifest.json`
> 两臂：fenix 产出 SPEC（`data/l2b/fenix_specs`）× 金标 `reference_spec.md`；同一裸 implementer、同一预算（3600s/臂），唯一差异是输入 SPEC 内容来源。

## 口径

- **差值（赤字）方向**：`pass_diff = reference − fenix`（正值 = fenix 交接物比金标少过关）；`tokens_diff = fenix − reference`（正值 = fenix 交接物更贵）。
- **pass 判定**：在该臂工作区内跑卡的 `hidden_tests.py`，`SUMMARY failed=0` 且退出码 0。
- **tokens 口径**：runner 结果 JSON 的 `tokens.in + tokens.out`（输入侧全部用量，与 run_bare 运行记录同源）；统计不可得记 null。
- **null 口径（D2）**：缺 `reference_spec.md` 或缺 fenix 产出 SPEC 产物的卡跳过，`gap: null`、`skipped: true`；runner 缺席同样逐卡降级，原因单列。
- **选卡规则（D3）**：D3：manifest 顺序取前 limit 张有效卡，无效卡顺延补位。

## 概览

- 入选 10 卡（无效顺延补位 0 张）；实际成跑 **0** 卡；跳过 10 卡。
- 配对观测：pass n=0，tokens n=0。

## 入选卡清单

| 卡 | 族 | 档 | 标题 | 状态 | 说明 |
|---|---|---|---|---|---|
| api-01 | api | low | 注册接口参数校验 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/api-01（缺 proposal.md , design.md , tasks.md , specs/） |
| api-02 | api | low | 优惠券核销接口 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/api-02（缺 proposal.md , design.md , tasks.md , specs/） |
| api-03 | api | mid | 订单创建接口 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/api-03（缺 proposal.md , design.md , tasks.md , specs/） |
| api-04 | api | mid | 列表分页查询接口 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/api-04（缺 proposal.md , design.md , tasks.md , specs/） |
| api-05 | api | high | 附件上传元数据接口 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/api-05（缺 proposal.md , design.md , tasks.md , specs/） |
| cli-01 | cli | low | 单位换算命令行 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/cli-01（缺 proposal.md , design.md , tasks.md , specs/） |
| cli-02 | cli | low | 文本计数命令行 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/cli-02（缺 proposal.md , design.md , tasks.md , specs/） |
| cli-03 | cli | mid | CSV 摘要命令行 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/cli-03（缺 proposal.md , design.md , tasks.md , specs/） |
| cli-04 | cli | mid | 目录清单命令行 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/cli-04（缺 proposal.md , design.md , tasks.md , specs/） |
| cli-05 | cli | high | 待办任务命令行 | 跳过 | 缺 fenix 产出 SPEC 产物: data/l2b/fenix_specs/cli-05（缺 proposal.md , design.md , tasks.md , specs/） |

## 逐卡两臂结果

| 卡 | fenix 臂 | reference 臂 | pass_diff | tokens_diff |
|---|---|---|---|---|
| api-01 | skipped | skipped | null（skipped） | null |
| api-02 | skipped | skipped | null（skipped） | null |
| api-03 | skipped | skipped | null（skipped） | null |
| api-04 | skipped | skipped | null（skipped） | null |
| api-05 | skipped | skipped | null（skipped） | null |
| cli-01 | skipped | skipped | null（skipped） | null |
| cli-02 | skipped | skipped | null（skipped） | null |
| cli-03 | skipped | skipped | null（skipped） | null |
| cli-04 | skipped | skipped | null（skipped） | null |
| cli-05 | skipped | skipped | null（skipped） | null |

## 聚合差值与 CI

- **pass 赤字**：配对观测 n=0 < 2，无法估 CI。
- **tokens 赤字**：配对观测 n=0 < 2，无法估 CI。

## 诚实声明与功效

- 实际成跑 0 卡（selected=10, skipped=10），未成跑卡的差值为 null；原因归类：缺 fenix 产出 SPEC 产物（10 卡）
- fenix 臂前置产物缺席：各卡经 fenix 完整循环产出的 SPEC 四件套尚未产出（--fenix-specs-root）；属评测集波次前置产物，不另计本实验预算。
- 功效声明：目标 n=10，实际 n=0——本批结果不能支撑任何赤字结论，仅验证实验基架与 null 口径。

## 重跑指引

```bash
python3 evaluation/reference_spec_compare.py \
    --manifest data/l2b/l2b_manifest.json \
    --fenix-specs-root data/l2b/fenix_specs \
    --out-dir evaluation/reports/reference_spec_gold
```

依赖就位条件：`evaluation/run_bare.py`（add-bare-agent-control-arm）合入、各卡 fenix 产出 SPEC 四件套落 `--fenix-specs-root`；两者就位后重跑即得真实差值。
