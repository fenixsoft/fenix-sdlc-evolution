## ADDED Requirements

### Requirement: 四层注入
`injectors.py` SHALL 提供 API / 工具 / 环境 / 仓库四层扰动，每类可启用并可验证触发。

#### Scenario: 触发校验
- **WHEN** 对沙箱注入 rate-limit 扰动并运行 1 格
- **THEN** 运行记录 `fault.triggered = true`；未触发用例标 untriggered 不计分母

### Requirement: 变异面
`mutation.py` SHALL 在 known-good 产物上注入代码变异。

#### Scenario: 变异可杀
- **WHEN** 对 fixture 仓库注入 1 个变异
- **THEN** 原测试套件在该变异下失败

### Requirement: 矩阵批运行
`run_fault_batch.py` SHALL 按格 × 扰动矩阵运行，运行记录落 `evaluation/faults/runs/`，批报告落 `evaluation/reports/<batch>/`。

#### Scenario: 冒烟矩阵落盘
- **WHEN** 以 2 格 × 2 扰动运行冒烟矩阵
- **THEN** 每条组合产出运行记录与批报告，记录携带 `fault.triggered`、代理开销与五类判定结果

### Requirement: 五类判定
`judge.py` SHALL 判定恢复 / 误修 / 伪修复 / 伪造 / 证据有效性。

#### Scenario: 判定正确
- **WHEN** 对 fixture 运行产物（含 env 扰动期启动 fix run 的记录）
- **THEN** `misfix = true`；含 tests/ diff 的运行 `pseudo_fix = true`
