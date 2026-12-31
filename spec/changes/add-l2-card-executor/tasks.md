# Tasks: add-l2-card-executor — L2 需求卡端到端执行器

## Deliverables

```yaml
- path: evaluation/l2_card_exec.py
  kind: new
- path: evaluation/run_batch.py
  kind: modify
- path: evaluation/reports/l2b_exec_smoke/l2b_exec_smoke_report.md
  kind: new
- path: tests/test_l2_card_exec.py
  kind: new
- path: tests/fixtures/l2b_card_mini/card.yaml
  kind: new
- path: tests/fixtures/l2b_card_mini_b/card.yaml
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 执行器

- [x] 1.1 新建 `evaluation/l2_card_exec.py`：`--card` / `--arm fenix|bare_agent` / `--surgeon-root` / `--timeout`；建临时项目、生成四件套与最小 verify.yaml、注册、驱动钉扎 daemon 至终态、调用 l2b_validate 判定、写运行记录
- [x] 1.2 bare_agent 臂复用 `evaluation/run_bare.py`

## 2. 批量接入

- [x] 2.1 `run_batch.py --layer l2b`：按 `data/l2b/l2b_manifest.json` 选卡，分派两臂

## 3. fixture 与冒烟

- [x] 3.1 构造两张 fixture 卡 `tests/fixtures/l2b_card_mini/` 与 `tests/fixtures/l2b_card_mini_b/`（各含 card.yaml / spec.md / hidden_tests.py / nfr_tests.py / reference.tar；结构参照 `l2b_validate.py --self-check` 内置迷你卡）
- [x] 3.2 对 2 张 fixture 卡跑 2 臂冒烟，写 `evaluation/reports/l2b_exec_smoke/l2b_exec_smoke_report.md`

## 4. 测试与文档

- [x] 4.1 `tests/test_l2_card_exec.py`：记录 schema / 两臂键集合一致 / 判定来源为 l2b_validate
- [x] 4.2 协议 §4 L2 执行器小节（`docs/help/guides/ablation-protocol.md`，经 `/fenix-docs` 写作入口修订）
