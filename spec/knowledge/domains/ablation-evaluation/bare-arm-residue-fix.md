# 裸臂基线残留盘点
<!-- knowledge: capability=bare-arm-residue-fix rev=1
     sources=spec/changes/fix-run-bare-untracked-collapse -->

裸臂运行前「改动归属必须干净」检查的 untracked 盘点口径：以逐文件
列举的 git 盘点配白名单前缀匹配，整目录未跟踪的合法注入不判残留，
越界文件仍拦截拒跑。臂定位与整体残留守卫语义见「裸 agent 控制臂」页。

## 规则

- 盘点命令：untracked 盘点用
  `git status --porcelain --untracked-files=all`（`-uall`）逐文件列出，
  与白名单前缀精确匹配；整目录未跟踪不被折叠成单条目录项。
- 白名单：`spec/changes/<spec>/`（SPEC 四件套重注入，可修改患者已
  跟踪文件）、`.fenix/`（config / 冻结尺）、`spec/knowledge/`（知识
  快照回置）；白名单外的任何 tracked 改动或 untracked 文件判为
  残留，裸臂以 rc=1 拒绝运行。
- 整目录未跟踪不误判：`spec/` 整目录未跟踪且内容均落在白名单前缀
  内（如 R 组患者仅含 `spec/changes/<spec>/tasks.md`）时，untracked
  残留为空，放行运行。
- 目录条目兜底：盘点输出中仍以 `/` 结尾的目录条目（如 gitlink）按
  白名单前缀递归放行其下全部文件，其下越界文件逐个记为残留；目录
  为空且自身不在白名单前缀内时，目录条目按残留计。
- 越界真残留仍拦截：白名单外的未跟踪文件（如 `spec/stray.txt`）
  计入 untracked 残留清单；白名单范围不因目录形态而放宽。

## 代码锚点

- 主实现：`evaluation/run_bare.py`
- 单源符号：`_baseline_residue`（基线盘点，返回越界 tracked / untracked
  双清单）
- 消费方：`evaluation/run_bare.py::cmd_bare`（运行前盘点门，残留即
  rc=1 拒跑）
- 守卫测试：`tests/test_run_bare.py`

## 溯源

- 2027-01-01 fix-run-bare-untracked-collapse（spec/changes/fix-run-bare-untracked-collapse/）：新建本页——untracked 盘点以 `-uall` 逐文件列举、目录条目按白名单前缀递归放行，消除整目录未跟踪的折叠误判；越界文件仍拦截
