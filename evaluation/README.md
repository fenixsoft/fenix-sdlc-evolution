# evaluation/ — 消融评测基架

> 由 SPEC `build-ablation-eval-harness` 构建并冒烟验证（4 格端到端，见 `smoke_report.md`）。
> 协议见 `docs/help/guides/ablation-protocol.md`，度量字典见 `docs/help/reference/metrics-dictionary.md`。

## 模块

| 文件 | 职责 |
|---|---|
| `build_sandboxes.py` | 患者沙箱构建器（Path 2：snapshot_manifest → worktree@父提交 + 四件套 + 知识快照） |
| `run_replay.py` | 重放调度器（患者 × 消融臂 → 运行记录 + 冻结场景判定；`--rejudge` 判定器独立复跑） |
| `run_swebench.py` | SWE-bench Verified 执行器（Path 1：F2P/P2P 官方判定语义） |
| `aggregate_metrics.py` | P0 度量聚合器（含 593 归档离线回填支持） |
| `bootstrap_ci.py` | 配对 bootstrap CI 与预注册判定规则 |
| `arms/` | 消融臂唯一事实源（arms.yaml + patch/cfg） |
| `smoke_report.md` | 冒烟验证报告（4 格端到端证据 + 基架缺陷修复清单） |

## 目录约定

- `sandboxes/` 与 `runs/` 运行时生成，不入 git。
  - `sandboxes/<spec>/`：Path 2 患者沙箱（worktree@患者提交，构建后只读）；
  - `sandboxes/swe/<instance_id>/`：Path 1 SWE-bench 沙箱（`--keep-sandbox` 保留供检视）；
  - `sandboxes/_surgeon/<arm>/<ts>/`：patch 臂的外科医生检出副本（git worktree + 臂补丁）；
  - `sandboxes/swe/_repos/`：上游仓裸仓缓存（partial clone，经本地代理）。
- `runs/<spec|instance>.<arm>.<ts>.json`：运行记录（判定唯一消费源）；
  `*.daemon.log`：沙箱 daemon 输出；`*.rejudge.json`：判定器复跑修正记录。
- 种子数据在 `../data/path1/`（SWE-bench 池+30 选）与 `../data/path2/`（归档扫描+30 选+快照锚点）。

## 用法

```bash
# T1 患者沙箱（Path 2）：构建 / 校验 / 重建；摘要 JSON 落 stdout
python3 evaluation/build_sandboxes.py --group S --only <spec1>,<spec2>
python3 evaluation/build_sandboxes.py --group A          # 全组
python3 evaluation/build_sandboxes.py --group S --validate
python3 evaluation/build_sandboxes.py --group S --only <spec> --force

# T2 重放调度器（Path 2）
python3 evaluation/run_replay.py --list-arms
python3 evaluation/run_replay.py --check-arm wo_attribution --sandbox <spec>
python3 evaluation/run_replay.py --arm baseline --spec <spec> --timeout 3600
python3 evaluation/run_replay.py --rejudge runs/<run_id>.json   # 判定器独立复跑

# T3 SWE-bench 执行器（Path 1）
python3 evaluation/run_swebench.py --instance <instance_id> --timeout 3600 [--keep-sandbox]

# T4 聚合与统计
python3 evaluation/aggregate_metrics.py --runs evaluation/runs --out evaluation/metrics.json
python3 evaluation/bootstrap_ci.py --demo
python3 evaluation/bootstrap_ci.py --a 1,0,1,1 --b 0,0,1,0
```

## 退出码约定（run_replay / run_swebench）

- `0` 判定过 · `3` 判定不过（有效信号，非基架失败） · `1` 基架错误 · `2` infra 失败
  （协议允许替换重跑一次，重跑记录带 rerun 标记）。

## 消融臂表（arms/arms.yaml 为唯一事实源）

| 臂 | 机制关闭方式 | 类型 | 可度量任务集 |
|---|---|---|---|
| baseline | 无（对照组） | — | 全部 60 |
| wo_attribution | planner-judge 归因退化为二元 pass/fail、撤销证据要件门 | patch（core/verdict_check.py） | R/A 组 20 |
| wo_verify_engine | 场景执行强制走 LLM 判定路径（= use_new_verifier 强制 false） | patch（core/pm_engine/engine.py） | Path 2 全部 |
| wo_regression | `admin.regression.enabled=false` | cfg | 有下游触碰任务 |
| wo_distill | 归档蒸馏停用（approve_push 派发点摘除） | patch（core/pm_engine/engine.py） | knowledge_n>0 的 18 条 Path 2 |
| vanilla_fasttrack | 关闭并行出题（`verify.parallel_planning=false`）+ spec-review 车道（`gates.spec_review_mode=never`） | cfg | 全部 |

- patch 臂在 fenixd 外科医生检出（`surgeon_base_commit` 钉扎）上制作，`git apply --check`
  与 `--reverse --check` 双向幂等校验通过（校验记录与 patch sha256 见 arms.yaml 头注释）；
  运行时补丁打在外科医生检出副本上，患者树与主树零接触。
- 沙箱卫生（非臂语义）：构建器统一关闭沙箱内 admin 周期任务；重放强制
  `gates.approve_mode=manual`（防自动 push 污染远程），覆盖后 config 的 sha256 记录进运行记录。

## 判定器

- Path 2：归档 `verification-report.md` 场景表为冻结尺（外在于消融臂），与重放产出报告
  场景名级 pass/fail 比对；冻结 pass 集在重放全部保持才 verdict=pass（冻结 fail 转 pass
  视为改善不惩罚）。判定器只读产物与运行记录，不读外科医生内部状态。
- Path 1：SWE-bench 官方判定语义——F2P 全过且 P2P 零回归才 verdict=pass；
  P2P 中官方数据杂项（如 `#15789`）标 `unmatched` 剔除不参与判定。
