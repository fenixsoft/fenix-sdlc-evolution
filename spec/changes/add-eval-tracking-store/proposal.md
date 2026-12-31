## Why

设计稿 §12.2：autoresearch 式循环需要一个运行库做跨批次比较；MLflow 本地 tracking 的 run=格 / params=行为元组 / metrics=全指标天然契合，零前端工程。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/tracking.py`：把每条运行记录写入 MLflow（默认 `sqlite:///evaluation/tracking.db`），params = spec / arm / harness_sha / config_sha256 / patch_sha256 / model_routing / surgeon_commit，metrics = 全部数值字段，按 run_id 幂等。
- `run_batch.py` 在写运行记录后调用（fail-open）。
- `evaluation/tracking.db` 加入 .gitignore。
- 引入第三方依赖 `mlflow`：评测链路此前仅 PyYAML，需一次性安装并固定版本，evaluation/README.md 记录依赖与安装方式。

## Capabilities

### New Capabilities
- `eval-tracking-store: MLflow 实验运行库接入

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/run_batch.py
- .gitignore
- evaluation/README.md
- tests/

## Docs Impact

```yaml
no_impact: 纯内部存储适配，用户文档无变化；evaluation/README.md 随实现更新模块表
```
