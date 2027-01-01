# ADR-021：L2 NFR 扫描排除集经环境变量单源注入，评测卡内容不动

date: 2027-01-01
status: accepted

## Context

fenix 臂产物工作区带 `.fenix/` 注入（内含指向钉扎外科医生副本的软链），
判定启动前 surgeon worktree 已回收 → 软链悬空；卡内 `nfr_tests.py` 以
`WS.rglob("*.py")` 扫描并逐文件读源，`pathlib.rglob` 跟随目录软链触发
`FileNotFoundError` → rc=1 → fenix 臂 L2 判定被系统性压低，而 bare 臂无
`.fenix/` 注入故 pass——这是评测器缺陷而非 harness 差异。修法两条路：
改 30 张卡内 `nfr_tests.py`，或由判定侧注入排除目录。

## Decision

排除集不走修改评测卡：常量 `NFR_EXCLUDE_RUNTIME_DIRS`（`.fenix,.claude,
node_modules,.git`）单源在 `l2b_validate.py`，经环境变量
`L2B_NFR_EXCLUDE_DIRS` 传给卡内 `nfr_tests.py`（按逗号切分并入自身排除
集）；`l2_card_exec.judge_workspace` 与 `l2b_validate` 全部判定路径
（validate_card 参考基线 / 隐藏测试 / NFR 黑盒、盲解产物）import 复用
同一注入函数与摘链 helper，禁止在调用方复制常量。双保险：判定启动前
`clean_dangling_symlinks` 摘除工作区内悬空软链（只摘悬空链、不动有效链，
被摘链留痕判定记录 `cleaned_symlinks`）。

## Consequences

- L2 判定口径调整只改判定侧单源一处、全判定路径同步生效；评测集卡片
  内容保持不可变基准材料（与 ADR-014 L2 执行链防 LLM 污染同族）。
- `L2B_NFR_EXCLUDE_DIRS` 成为判定器与卡内 `nfr_tests.py` 之间的单点
  契约：卡模板须保留按逗号切分并入排除集的消费逻辑；新增运行时目录
  改常量即全路径生效。
- 两臂同口径以函数对象级共享（judge_workspace 与 validate_card / 盲解
  共用同一符号）加守卫断言锁定，不靠口头约定。
- 悬空软链摘除发生在判定侧并留痕，判定记录可审计；`OSError` 不吞、
  向上冒泡为 infra 信号，不伪装成判定失败。