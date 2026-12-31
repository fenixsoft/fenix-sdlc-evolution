## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 每卡自洽：隐藏测试在参考上全绿、spec 不含实现细节、REQ 全部被至少一条测试覆盖
- 族与档位分布均衡

## Decisions

- D1 参考实现打包为 `reference.tar`（单文件交付物）
- D2 NFR 阈值相对参考实现（如异味密度 ≤ 1.5×）而非绝对值
- D3 盲解验证为可选开关，默认关闭；依赖 `add-bare-agent-control-arm` 的 `bare_agent` 臂就绪后经开关启用（当前 `evaluation/arms/arms.yaml` 尚无该臂，该 SPEC 未实现）。臂未就绪时 validate 跳过盲解并在报告记 `blind_solve: skipped`，不阻塞 30 卡主交付；臂就绪后报告须记录每卡是否盲解通过
- D4 migration / cross 族卡的遗留输入资产打包为卡目录第 7 件 `seed/`（可选件，仅这两族需要）；结构校验按族放行该可选件，manifest 登记各卡 seed 有无。盲解此类卡时先把 seed 解入空工作区再从 spec.md 实现
- D5 `nfr_tests.py` 的静态度量与安全规则只用 Python 标准库（ast / re / time / subprocess）自实现，不引入 radon / bandit 等新第三方依赖（仓库无 requirements 清单，回归环境不保证其存在）；阈值按 D2 相对参考实现取值

## Risks

- 30 卡单 SPEC 体量大 → tasks 按族分组，partial 收工可按族续做
- 需求卡出题人偏差 → 需求取材真实风格，族内主题分散
