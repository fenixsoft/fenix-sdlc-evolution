# Tasks: add-bare-agent-control-arm — 裸 agent 控制臂

## Deliverables

```yaml
- path: evaluation/run_bare.py
  kind: new
- path: evaluation/run_batch.py
  kind: modify
- path: evaluation/run_replay.py
  kind: modify
- path: evaluation/arms/arms.yaml
  kind: modify
- path: evaluation/reports/bare_agent_smoke/bare_agent_smoke_report.md
  kind: new
- path: tests/test_run_bare.py
  kind: new
- path: evaluation/README.md
  kind: modify
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 裸臂执行器

- [ ] 1.1 新建 `evaluation/run_bare.py`：参数 `--spec` / `--sandbox` / `--timeout` / `--agent claude|dsh`；在沙箱 worktree 内以非交互模式运行裸 agent，prompt 只含 SPEC 四件套路径与仓库说明
- [ ] 1.2 运行记录与 `run_replay.py` 同 schema：`arm: bare_agent`、tokens（从 CLI 输出或 usage 事件统计）、wallclock、rounds=1、`harness_sha` = 患者基点、`model_routing` 记录裸 agent 与模型
- [ ] 1.3 退出码约定与协议一致（0 过 / 3 不过 / 1 基架 / 2 infra）

## 2. 臂注册与分派

- [ ] 2.1 `arms.yaml` 增 `bare_agent` 条目（kind: external，无 patch/cfg）
- [ ] 2.2 `run_batch.py` 对 external 臂分派到 run_bare，其余臂路径不变

## 3. 独立判定

- [ ] 3.1 `run_replay.py --rejudge` 接受 `arm: bare_agent` 记录：在产物树上注入冻结集（`data/path2/rulers/<spec>/test_scenarios.json` + `expected.json`）并由引擎**脱离 daemon 直调**执行，场景状态对齐 `.fenix/verify-progress/<spec>/report.json` schema（judge 现行来源链首选项，run_replay.py:593）；伪修复检测纳入 tests/ 与冻结目录 diff

## 4. 冒烟与报告

- [ ] 4.1 选 S 组 2 格 + A 组 2 格运行裸臂并重判
- [ ] 4.2 产出 `evaluation/reports/bare_agent_smoke/bare_agent_smoke_report.md`：每格 verdict / tokens / wallclock 与 P1 baseline 同格并排

## 5. 测试与文档

- [ ] 5.1 `tests/test_run_bare.py`：mock agent 下记录 schema 校验；rejudge 路径可消费裸臂记录
- [ ] 5.2 更新 `evaluation/README.md` 模块表与协议 §2 臂表（`docs/help/guides/ablation-protocol.md`，经 `/fenix-docs` 写作入口修订）
