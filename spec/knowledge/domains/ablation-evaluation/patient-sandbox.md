# 患者沙箱构建
<!-- knowledge: capability=patient-sandbox rev=1
     sources=spec/changes/build-ablation-eval-harness -->

把 fenixd 历史任务冻结成隔离、可复现的患者环境：每条归档 SPEC 在其合并提交的
父提交上重建为独立沙箱，供重放调度器施加消融臂。

## 规则

- 患者锚点唯一取自 `data/path2/snapshot_manifest.json`（30 条，全部精确解析到
  归档合并提交的父提交；R 组=重放修复循环 / A 组=人工裁决归因 / S 组=基线
  流畅，各 10 条）。
- 每个沙箱 = `git worktree` 检出到 manifest 中的患者提交，落在
  `evaluation/sandboxes/<spec>/`（运行时生成，不入库）。
- 沙箱内注入归档 SPEC 四件套（proposal.md / design.md / specs / tasks.md）
  到 `spec/changes/<spec>/`；归档目录名带日期前缀，经 manifest 条目的 `dir`
  字段映射；归档中不存在 request.md，不复制。
- 知识快照回置：按条目 knowledge_tree 把 P 期知识树回置进沙箱
  `spec/knowledge/`；knowledge_n=0 的患者写 `knowledge_absent: true` 跳过。
- 沙箱 `.fenix/config.yaml` 复制工程根配置后改写 project.root 指向沙箱、
  worktree.base_dir 用沙箱内路径。
- 幂等构建：已存在且完整的沙箱默认跳过（摘要输出 skipped），`--force`
  删除重建，`--validate` 校验既有沙箱完整性（HEAD 提交与 manifest 一致 +
  四件套齐全 + config 可解析）。
- `--only` 传入不存在的 spec 名必须显式失败（退出码非 0 或摘要 failed≥1
  附原因），不得留下名义沙箱目录。
- 构建摘要 JSON 输出 stdout（built / skipped / failed 计数与失败原因）。
- 患者只读纪律：患者树不得手工改动，一切改动必须经外科医生车道。

## 代码锚点

- 主实现：`evaluation/build_sandboxes.py`
- 单源符号：`build_one`（单沙箱构建编排）、`check_complete`（完整性校验）、
  `load_manifest`（锚点装载）
- 消费方：`evaluation/run_replay.py`（重放消费沙箱与锚点）；数据源
  `data/path2/snapshot_manifest.json`
- 守卫测试：SPEC 验收场景（spec/changes/build-ablation-eval-harness/specs.md
  场景 1/2）与验证链 build-* 场景（同目录 verification-report.md）

## 溯源

- 2026-12-04 build-ablation-eval-harness（spec/changes/build-ablation-eval-harness/） — 新建：患者锚点、worktree 沙箱、四件套注入、知识快照回置、幂等/校验/强制重建语义
