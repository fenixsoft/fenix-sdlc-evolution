# 月度回放调度说明（replay_job.py）

> SPEC: add-monthly-replay-job · 设计稿 §6.2 第 3 条「回放不伤老行为」（SEAGym replay 视图）。
> cron 安装是**人工步骤**（design D2）；协议背景见 `docs/help/guides/ablation-protocol.md` 月度回放小节。

## 作业内容

每月从 Path 2 池（`data/path2/snapshot_manifest.json`）按月种子分层抽 10 格 L1，
以当前外科医生跑 baseline 臂，对照冻结期望 → 回归清单 → 产出
`evaluation/reports/replay_<YYYY-MM>/`（`report.md` + `report.html` +
`metrics.json` + `alert.json`）。批次目录含 `metrics.json`/`report.html`，
`report_index.py` 的目录发现会自动收录进跨批索引。

## cron 行（每月 1 日 03:17，报告月份 = 上个自然月）

```cron
17 3 1 * * cd /mnt/docker-nvme/root/fenix-sdlc-evolution && python3 evaluation/replay_job.py --month $(date -d "last month" +\%Y-\%m) --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned --env-file /root/fenixd/.fenix/systemd.env --parallel 4 >> evaluation/runs/replay_cron.log 2>&1
```

注意：crontab 里 `%` 必须转义为 `\%`（cron 把未转义的 `%` 当作 stdin 分隔符，
`date` 的格式串会被截断）。

## 人工安装步骤

1. **前置条件核查**（三件齐备才可安装）：
   - 抽样池与冻结尺在位：`data/path2/snapshot_manifest.json` 与
     `data/path2/rulers/<spec>/expected.json`（由 `pin_snapshot.py` /
     `freeze_rulers.py` 产出；缺尺的格会以非有效信号单列，不进回归清单）；
   - 外科医生钉扎检出可用且**零 remote**：
     `/mnt/docker-nvme/root/fenixd-eval-pinned`（协议 §1.1；带 remote 会被
     `run_replay.py` 告警——沙箱 evolution 车道可能写外部仓 refs）；
   - 生产 daemon 环境文件在位：`/root/fenixd/.fenix/systemd.env`
     （协议 §3.8：重放必须与生产同网关/同模型路由，否则冻结闸拦截首派发）。
2. **安装 crontab**（以运行评测的账号执行 `crontab -e`，加入上面的 cron 行）。
3. **安装后首验**（人工，一次性）：把 cron 行里的 `date -d "last month"` 临时
   换成已知月份手工跑一次（或直接
   `python3 evaluation/replay_job.py --month <YYYY-MM> --dry-run`），
   确认抽样 JSON 输出正常、`--fenixd-root`/`--env-file` 路径无误。

## 产物与告警消费

- 批次目录：`evaluation/reports/replay_<YYYY-MM>/`（可入库工件，检视后
  `git add` 提交）；单格步骤日志落 `evaluation/runs/replay_<YYYY-MM>/`
  （不入库），cron 汇总日志 `evaluation/runs/replay_cron.log`。
- 告警判定：`alert.json` 的 `regressed_n > 0` 即触发（schema 见 design.md D1）。
  观测面 v2 发布门面板承接前由**人工消费**：月检 `alert.json`，回归格按
  `metrics.json` 的 `results[].regressed_scenarios` 逐场景排查。
- 跨批索引刷新（可选）：`python3 evaluation/report_index.py`。

## 运行语义备查

- **确定性**（D5）：同月 + 同池快照必抽同一组格子；月内池变更后重跑按新池
  计，报告以池 manifest sha256 区分。
- **沙箱**：增量就绪——完整且新鲜则 skip；上月回放残留（STATE 有注册）自动
  `--force` 重建。患者只读纪律不受影响（一切改动经外科医生车道）。
- **infra 重跑**：单格 rc=2 按协议替换重跑一次（`--rerun` 标记），再失败定格；
  rc=1 基架失败不重试，以非有效信号单列进报告 §4。
- **断点补报**：回放中断后可
  `python3 evaluation/replay_job.py --month <YYYY-MM> --from-runs`
  用既有运行记录直接补报告（不回放）。
- **预算参考**：P1 实测单格墙钟 p50 31 分钟 / p90 91 分钟；10 格并行 4 约
  1.5–4 小时，03:17 起跑可覆盖。
