# P1 baseline 报告包（Path 2 · surgeon da737dd95 · 协议 v2.1）

生成：2026-12-15 04:04（`bash evaluation/batches/finalize_p1.sh`）。本目录是 P1 的入库证据；原始运行产物（daemon 日志、沙箱 STATE/报告快照）在本地 `evaluation/runs/`（gitignored）。

| 文件 | 内容 |
|---|---|
| `report.md` | 每格明细（verdict / 终态 / rounds / tokens / $ / 墙钟 / 期望 pass / 回归拆分（失败/缺失）/ 保持率 / 冻结集消费 / 停靠 / load1）+ 按臂按组汇总 + 结局分布 + 可重复性 |
| `metrics.json` | `aggregate_metrics.py` 输出（spec_level / period_level / budget_aligned_comparison） |
| `repeatability.json` | 噪声底线：格级 verdict 一致率、场景保持率组内/组间 SD、rounds/墙钟组内 SD |
| `runs/*.json` | 45 条有效运行记录（不含 rerun 的 infra 首跑 3 条也在内，聚合按 infra 口径剔除） |
| `batches/` | 两批次账本 progress.jsonl / summary.json / 冻结清单 plan.resolved.json；作废记录清单 |

## 口径速览

- 批次：`p1_baseline`（30 格 42 run，16:41–23:00）+ `p1_rerun_parking_bug`（9 格 11 run，23:01–04:04，补跑被基架缺陷误杀的 11 条记录）。并行 4；单格超时 R 组 7200s / A、S 5400s。
- 冻结尺 v2.1：冻结场景集注入沙箱（引擎冻结复用）+ 引擎末轮期望状态；verdict=pass ⇔ 期望 pass 集全部保持 pass（被 judge 有理由移除的冻结场景按「缺失=回归」计，报告中以 回归(失败/缺失) 拆分）。
- 首轮口径：非 rerun、非 infra、verdict∈{pass,fail}。fast-track 重放（fix-mobile-overview-tiles）的状态源为 agent 自述（`ruler.status_source` 标记）。

## 过程中的基架事故（都已修复并有回归测试，详见 git log）

1. surgeon worktree 同秒撞名（重冒烟实证）→ 路径含患者名。
2. 「升级人工」停靠规则 + `read_spec_state` 把 STATE `null` 解析成字符串 → 一切 testing 停留 >600s 的格被误停靠（11 条记录作废、补跑 9 格 11 run；补跑 8 格中 7 格翻为 pass）。
3. 沙箱 evolution 车道尝试 `git push` → 钉扎检出零 remote + 批量驱动联锁。
4. fast-track 重放无引擎报告 → judge 增 impl-result.json 状态源（1 格复判 pass）。
5. 一次补丁脚本断言失败未落盘 + 测试文件被 heredoc 破坏，而提交信息写成已修复 → 后续提交更正（32a1abf → 6d7f426）。
