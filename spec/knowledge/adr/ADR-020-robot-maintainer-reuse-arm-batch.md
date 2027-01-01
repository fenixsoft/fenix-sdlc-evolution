# ADR-020：机器人维护者复用既有臂与批次机制

date: 2027-01-01
status: accepted

## Context

机器人维护者要对每个候选跑「候选 vs 现任 baseline」的 dev 子集配对评测
才能进 PACE 序贯门。若为维护者新建一套评测运行器，会与既有重放 / 消融
批次机制（arms 臂视图、run_batch plan、账本口径）平行生长，两套链路
双份维护且配对差口径可能分叉。

## Decision

候选评测完全复用既有机制，不新建运行器：候选草稿物化为补丁臂——从草稿
文档（design → proposal）提取 git diff 围栏落
workspace/patches/<item_id>.patch，登记 robot_arms.yaml 候选臂视图
（与 meta-eval 臂视图同约定，run_replay.load_arms 合并消费）；配对评测
固定 dev 子集 10 格（data/path1|path2 各 5 格，种子 42，缓存
dev_plan.json）生成 plan，委托既有 `run_batch.py --plan` 执行，配对差
向量与护栏直接从本批账本提取。草稿无法物化为补丁的条目跳过、结果卡标
unmaterialized，不自动接受。

## Consequences

所有臂（消融臂、meta-eval 臂、机器人补丁臂）共用同一批次机制与账本
口径，配对差提取只有一份实现。代价：候选必须可物化为 patch，纯流程类
候选一律落 unmaterialized 等人工处理；dev 子集固定 10 格限制单轮证据
量，由跨批次重复配对累积 e-process 弥补；`--eval-cmd` 注入缝（占位符
{item_id} {patch} {plan} {out}）为离线契约测试与替代评测通道留口，但
替代通道须自行保证输出 JSON 同形态。
