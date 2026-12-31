# 待办任务命令行（cli-05）

> L2 绿地需求卡 · cli 族 · 档位 high（预期验证场景 9 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

终端党的个人待办工具：不想开 app，就在 shell 里 add/done/rm。存储就是一个本地 JSON 文件，方便同步盘备份。优先级、标签、检索这些功能是迭代着加的，排序口径和 id 规则一直没文档——以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `toolcli/`（`__init__.py` / `__main__.py` / `main.py`）。
- 行为面：`python3 -m toolcli todo <subcommand> ... --file PATH`；库面：`toolcli.main::main(argv)`。
- 子命令：`add "文本" [-p high|mid|low] [-t TAG]...` / `list [--all] [--by-tag TAG]` / `done <id>` / `rm <id>` / `search 关键词` / `stats`。
- 存储：--file 指定 JSON 路径（`{seq, tasks: [{id, text, prio, tags, done}]}`）。
- 列表行格式：`[<id>] (<prio>) <text>[ [done]]`；优先级序 high > mid > low。

## 需求

- **REQ-1** add：新增任务返回/输出新 id，id 从 1 起且单调递增（取历史 max+1，删除不复用）；prio 缺省 mid。
- **REQ-2** list：默认只列未完成任务，按优先级序（high>mid>low）再按 id 升序；行格式如 contract。
- **REQ-3** done <id>：置完成态；list --all 包含已完成且行尾带 ` [done]`；done 不存在的 id 退出码 2。
- **REQ-4** rm <id>：删除任务；对不存在 id 退出码 2。
- **REQ-5** search 关键词：对 text 做大小写不敏感子串匹配并按 list 口径输出。
- **REQ-6** 持久化：--file 指定 JSON；同一文件跨进程调用数据保留、seq 不回退。
- **REQ-7** 标签：add -t TAG 可重复传（多标签）；list --by-tag TAG 只列含该标签任务。
- **REQ-8** 退出码约定：成功 0；未知子命令、缺参数、坏 id 均 2 且 stderr 非空。
- **REQ-9** stats：输出一行 `total=<n> open=<n> done=<n>`。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
