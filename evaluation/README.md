# evaluation/ — 消融评测基架

> 由 SPEC `build-ablation-eval-harness` 构建。协议见 `docs/help/guides/ablation-protocol.md`，度量字典见 `docs/help/reference/metrics-dictionary.md`。

## 模块

| 文件 | 职责 |
|---|---|
| `build_sandboxes.py` | 患者沙箱构建器（Path 2：snapshot_manifest → worktree@父提交 + 四件套 + 知识快照） |
| `run_replay.py` | 重放调度器（患者 × 消融臂 → 运行记录 + 冻结场景判定） |
| `run_swebench.py` | SWE-bench Verified 执行器（Path 1：F2P/P2P 官方判定语义） |
| `aggregate_metrics.py` | P0 度量聚合器（含 593 归档离线回填支持） |
| `bootstrap_ci.py` | 配对 bootstrap CI 与预注册判定规则 |
| `arms/` | 消融臂唯一事实源（arms.yaml + patch/cfg） |
| `smoke_report.md` | 冒烟验证报告（4 格端到端证据） |

## 目录约定

- `sandboxes/` 与 `runs/` 运行时生成，不入 git。
- 种子数据在 `../data/path1/`（SWE-bench 池+30 选）与 `../data/path2/`（归档扫描+30 选+快照锚点）。

## 退出码约定（run_replay / run_swebench）

- `0` 判定过 · `3` 判定不过（有效信号） · `1` 基架错误 · `2` infra 失败（可替换重跑一次）
