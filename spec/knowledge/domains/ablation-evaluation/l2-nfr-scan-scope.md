# L2 NFR 扫描排除口径
<!-- knowledge: capability=l2-nfr-scan-scope rev=1
     sources=spec/changes/fix-l2-card-exec-nfr-scan-scope -->

L2 判定跑卡内 nfr_tests.py / hidden_tests.py 时的扫描口径：产物工作区
的运行时/工具目录不入 NFR 扫描与 impl_files 计量，悬空软链在判定启动
前摘除，fenix 与 bare 两臂判定路径单源同口径。

## 规则

- 运行时目录不入 NFR 扫描：L2 判定调用卡内 nfr_tests.py 前，把产物工作区
  内的 `.fenix` / `.claude` / `node_modules` / `.git` 统一移出扫描范围
  ——运行时/工具目录不是交付物，不得进入 impl_files 计量。
- 注入协议：排除集经环境变量 `L2B_NFR_EXCLUDE_DIRS` 由判定侧注入（值
  `.fenix,.claude,node_modules,.git`，逗号分隔），卡内 nfr_tests.py 按逗号
  切分并入自身排除集；握手变量名与排除集常量、注入函数单源在
  l2b_validate.py，判定路径 import 复用，禁止在调用方复制常量。
- 悬空软链摘除：判定启动前摘除工作区内指向不存在路径的软链（只摘悬空
  链、不动有效链，不下探符号链目录，无环路风险）；被摘链相对路径排序后
  记入判定记录 `cleaned_symlinks` 字段（无悬空链时空表，字段恒在）。
  fenix 臂产物工作区 `.fenix/` 内指向钉扎外科医生副本的软链在判定前
  副本已回收即悬空，是摘链的主要来源。摘链过程的 OSError 向上冒泡为
  infra 信号，不吞、不伪装成判定失败。
- 两臂同口径：fenix 臂（l2_card_exec.judge_workspace）与 validate_card /
  盲解产物等 l2b_validate 判定路径使用同一排除集与摘链逻辑（函数对象级
  共享），对同一 fixture 分别以 fenix / bare 臂路径调用的排除集一致。
- 注入覆盖判定子进程：hidden_tests.py 与 nfr_tests.py 两个判定子进程
  统一携带排除集环境；validate_card 的参考基线采集与盲解产物判定同此
  口径。参考工作区经 safe_extract_tar 拒链接成员，摘链为防御性 no-op。

## 关键行为

- 悬空软链场景：fixture 工作区含 `.fenix/__init__.py` → 不存在路径 的
  软链 + 合规 impl.py 时，nfr_tests rc=0 且 impl_files 仅含 impl.py。

## 代码锚点

- 主实现：`evaluation/l2b_validate.py`（排除集与摘链单源）；
  `evaluation/l2_card_exec.py`（judge_workspace 判定注入）
- 单源符号：`nfr_exclude_env`（排除集握手环境）、
  `clean_dangling_symlinks`（悬空软链摘除）、`NFR_EXCLUDE_DIRS_ENV` /
  `NFR_EXCLUDE_RUNTIME_DIRS`（握手变量名与排除集字面值）
- 消费方：`l2b_validate.py` 判定路径（validate_card 参考基线 / 隐藏测试 /
  NFR 黑盒、盲解产物判定）；`l2_card_exec.py` judge_workspace
- 守卫测试：`tests/test_l2_card_exec.py`（悬空软链 rc=0 用例、注入到达
  用例、两路径同口径断言）

## 溯源

- 2027-01-01 fix-l2-card-exec-nfr-scan-scope（spec/changes/fix-l2-card-exec-nfr-scan-scope/）：新建本页——judge_workspace 调 nfr_tests 前注入 L2B_NFR_EXCLUDE_DIRS 排除运行时目录并摘悬空软链；l2b_validate 单源常量与摘链 helper 判定路径统一注入，两臂同口径由守卫断言锁定
