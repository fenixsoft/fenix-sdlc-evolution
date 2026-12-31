# 月度回放报告 — {{month}}

> 生成时间：{{generated_at}} · 抽样基数 {{pool_n}} 格 → 样本 {{sampled_n}} 格（baseline 臂）
> 抽样池：`data/path2/snapshot_manifest.json` · 池 manifest sha256：`{{manifest_sha256}}`
> 确定性口径（design D5）：同月 + 同池快照可重复；月内池变更（新归档进 manifest）后重跑按新池计，报告以本页记录的 sha256 区分。

## 1. 抽样清单

分层口径（design D3）：按池内 `group`（R/A/S）占比分配 {{sample_n}} 格（最大余数法，余数同值按组名字典序优先）；组内以月度种子 `sha256("{{month}}|{{manifest_sha256}}|<spec>")` 十六进制排名取前 k——同月同池快照必抽到同一组格子。

| 组 | 格 | 患者提交 | 锚点日期 |
|---|---|---|---|
{{sampled_table_rows}}

## 2. 回放结果（baseline 臂 × 冻结尺）

判定复用 `run_replay.py` 冻结尺（期望 pass 集在重放全部保持 pass 才判过，不重写判定器）；`verdict=fail` 的格进回归清单，framework-error / ruler-invalid / ruler-mismatch / infra 属非有效信号，不计回归（重放判定不过 ≠ 基架失败，协议 §4）。

| 格 | verdict | 冻结期望 | 重放 pass | 回归场景数 | 墙钟(s) | 备注 |
|---|---|---|---|---|---|---|
{{result_table_rows}}

## 3. 回归清单

{{regressed_section}}

## 4. 非有效信号（不计回归）

{{nonsignal_section}}

## 5. era 风险标注

池 anchor_date 区间：{{era_pool}}
样本 anchor_date 区间：{{era_sampled}}

{{era_note}}

## 6. 告警

{{alert_section}}
