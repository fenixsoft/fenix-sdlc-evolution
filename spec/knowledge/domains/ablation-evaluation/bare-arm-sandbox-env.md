# 裸臂沙箱环境自洽
<!-- knowledge: capability=bare-arm-sandbox-env rev=1
     sources=spec/changes/fix-run-bare-sandbox-env -->

裸 agent 控制臂子进程环境的沙箱标记自洽：`run_bare.py` 派发裸 agent 时
显式注入 IS_SANDBOX=1，使评测器从任意 shell 启动裸臂均可运行。裸臂整体
执行形态与隔离边界见「裸 agent 控制臂」页。

## 规则

- 裸 agent 子进程 env 必含 `IS_SANDBOX=1`，由派发处显式设置，不依赖父
  进程环境继承：父 shell 无该变量（评测器从 DSH shell 等任意环境启动）时，
  构造出的子进程 env 仍含 `IS_SANDBOX=1`。
- 显式设置一律覆盖父值：父 env 即使携带 `IS_SANDBOX=0` 等其他值，子进程
  env 仍以 `1` 为准。
- 运行时动因：claude CLI 在 root/sudo 下以 bypassPermissions
  （`--dangerously-skip-permissions`）运行必须见到 IS_SANDBOX=1，否则拒绝
  启动（`--dangerously-skip-permissions cannot be used with root/sudo
  privileges`）；裸臂正以此模式运行。
- 注入点与范围：与每 run 独立 CLAUDE_CONFIG_DIR 隔离同点合并进子进程
  env；claude 与 dsh 两种 agent 分支同样生效。除该显式键外，其余 env
  透传语义不变（父 env 剥掉 PYTHONPATH 后透传）。

## 关键行为

- 父 env 无 IS_SANDBOX → 子进程 env 含 IS_SANDBOX=1；父 env 有任意值 →
  被覆盖为 1。两种形态均以 monkeypatch 父 env + 探针 mock agent 读子进程
  实收值的方式锁定。

## 代码锚点

- 主实现：`evaluation/run_bare.py`（`run_bare_agent` 内子进程 env 构造处
  显式 `env["IS_SANDBOX"] = "1"`，与 `_prepare_isolated_config_dir` 的
  CLAUDE_CONFIG_DIR 注入同点合并）
- 消费方：`evaluation/run_bare.py::cmd_bare`（单格执行收口经
  `run_bare_agent` 派发）
- 守卫测试：`tests/test_run_bare.py::test_child_env_has_is_sandbox_without_parent_var`、
  `tests/test_run_bare.py::test_child_env_overrides_parent_is_sandbox_value`

## 溯源

- 2027-01-01 fix-run-bare-sandbox-env（spec/changes/fix-run-bare-sandbox-env/）：新建本页——裸臂子进程 env 显式设 IS_SANDBOX=1 不依赖父环境继承，评测器从任意 shell 启动裸臂均可运行
