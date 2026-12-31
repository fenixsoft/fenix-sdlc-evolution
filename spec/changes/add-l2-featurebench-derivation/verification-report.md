# 验证报告：add-l2-featurebench-derivation

> ⚠️ 本报告由框架于 2026-12-31T10:03:31Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T10:03:31.462053+00:00+run-result@mtime1798711411513496349

## 结论：✅ 通过（verified）

**状态：verified — 11/11 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 11/11 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 11 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 2.43M |
| 本链增量 Token（输出） | 0.09M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| l2-deliverables-present | 交付物骨架在场：evaluation/l2_derive.py、evaluation/l2_validate.py、tests/test_l2_derive.py、tests/fixtures/l2_mini_repo/（README+test_sample.py）、data/l2a/l2a_manifest.json、evaluation/reports/l2a_derivation/l2a_derivation_report.md，以及 data/l2a/tasks/l2a-01..20 每包三件（task.md 非空，hidden_tests.py/p2p_tests.py 在场）。出处 spec/changes/add-l2-featurebench-derivation/tasks.md Deliverables 与任务 2.2/3.2。 | pass | 0/9 | - |
| l2-fixture-derive-one-package | 任务派生（fixture 派生）：按 tests/fixtures/l2_mini_repo/README.md 演进表把 fixture 种子组装成带真实 git 历史的迷你仓（c1..c4，组装方式同 tests/test_l2_derive.py::build_mini_repo），对迷你仓运行派生器，产出恰好 1 个任务包 l2a-01，--manifest 指定的临时 manifest 记录 family 与 base/reference 提交，task.md 含 reference 提交锚点与运行说明。CLI 契约：python3 evaluation/l2_derive.py --repo <本地 git 仓库> --out <输出目录> --manifest <manifest.json>，产物 <out>/<任务id>/{task.md,hidden_tests.py,p2p_tests.py}，stdout JSON 含 derived；退出码 0=判定过/1=基架错误/2=infra。出处 spec/changes/add-l2-featurebench-derivation/specs/l2-derivation/spec.md:6-8、tasks.md 1.1/1.2。 | pass | 0/13 | - |
| l2-manifest-20-valid-tasks | 规模（计数）：data/l2a/l2a_manifest.json 含 20 个有效任务，valid_count=20，每任务有 family（族标签限定 web/api/cli/library/migration/cross-module，design.md D3），每任务 base_commit≠reference_commit（design.md D1 跨 ≥2 commit）且 task_id 与 data/l2a/tasks/l2a-01..20 目录一一对应（manifest 元素标识字段为 task_id），提交值回写进对应 task.md。出处 spec/changes/add-l2-featurebench-derivation/specs/l2-derivation/spec.md:17-22、tasks.md 3.1。 | pass | 0/8 | - |
| l2-manifest-packages-complete | 20 个任务包文件完整性：data/l2a/tasks/l2a-01..20 每包含 task.md/hidden_tests.py/p2p_tests.py 三件且 task.md 非空。出处 spec/changes/add-l2-featurebench-derivation/tasks.md Deliverables（l2a-01..20 各三件，第 22-141 行）。 | pass | 0/5 | - |
| l2-data-tasks-quality | 任务包质量：20 包 hidden_tests.py 均含 def test 测试定义（design.md D2 上游原样抽取落盘不改写），task.md 均含运行说明（pytest/运行/How to run/用法任一，tasks.md 1.2 实现无关描述 + 运行说明）。 | pass | 0/3 | - |
| l2-derivation-report-distributions | 派生报告在场且含分布：evaluation/reports/l2a_derivation/l2a_derivation_report.md 非空，含族（family/族）、难度、测试数三分布与规模 20、来源仓库的记载。出处 spec/changes/add-l2-featurebench-derivation/tasks.md 3.2。 | pass | 0/8 | - |
| l2-unit-test-and-docs-registration | 测试与文档：python3 -m pytest tests/test_l2_derive.py -q 全绿（fixture 派生 1 任务且 validate 通过，黑盒 CLI 契约风格、无网络用例，对齐知识页 ablation-evaluation/regression-suite 套件纪律）；docs/help/guides/ablation-protocol.md 新增「L2 路 A 派生」小节；evaluation/README.md 模块表登记 l2_derive.py/l2_validate.py、目录约定登记 data/l2a/。出处 spec/changes/add-l2-featurebench-derivation/tasks.md 4.1/4.2/4.3。 | pass | 0/10 | - |
| l2-derive-missing-repo-error | 派生器容错：--repo 指向不存在路径时显式失败（退出码 1=基架错误，与 evaluation 五工具退出码约定一致），输出携带错误信息，不静默成功。出处 spec/changes/add-l2-featurebench-derivation/design.md Goals（管线可重复、可判定）与知识页 ablation-evaluation/regression-suite 退出码约定。 | pass | 0/2 | - |
| l2-validate-empty-manifest-error | 验证器容错：--tasks 指向空任务包目录时显式失败（退出码 1=基架错误，与 evaluation 工具退出码约定一致），输出错误信息，拒绝静默空过（对齐知识页 ablation-evaluation/regression-suite「空 runs 目录报错非 0」容错语义）。CLI 契约：python3 evaluation/l2_validate.py --tasks <任务包目录>；空目录 → 「基架错误: 没有可验证的任务包」（l2_validate.py:246）。出处 spec/changes/add-l2-featurebench-derivation/tasks.md 2.1。 | pass | 0/2 | - |
| l2-fixture-validate-three-end-pass | 自洽验证（验证通过）：对派生的 fixture 任务包目录运行验证器（--repo 指迷你仓），三端全过——reference 端隐藏测试 F2P 全过（reference_f2p_pass）、base 端隐藏测试至少一个失败（base_fail）、P2P 两端全过（p2p_base_pass/p2p_reference_pass）；任务 valid 且保留在派生 manifest。CLI 契约：python3 evaluation/l2_validate.py --tasks <任务包目录> --repo <仓库> --results <判定记录目录>，退出码 0=全部 valid/3=存在 invalid/1=基架错误；判定记录 <results>/<task-id>.json 含 valid 与 checks（JSON 布尔）。出处 spec/changes/add-l2-featurebench-derivation/specs/l2-derivation/spec.md:10-15、tasks.md 2.1。 | pass | 0/7 | - |
| l2-fixture-validate-invalid-marked | 自洽验证负路径（invalid 不入 manifest）：把派生 fixture 任务 l2a-01 的 hidden_tests.py 篡改为恒过用例（base 端不再失败，三端条件破坏），验证器应判该任务 invalid（退出码 3=判定不过）、判定记录标 valid=false 且 --update-manifest 重建 manifest 时剔除该任务 id。CLI 契约：python3 evaluation/l2_validate.py --tasks <目录> --repo <仓库> --results <目录> --manifest <manifest.json> --update-manifest。出处 spec/changes/add-l2-featurebench-derivation/specs/l2-derivation/spec.md:15、tasks.md 2.1；退出码口径对齐知识页 ablation-evaluation/regression-suite。 | pass | 0/5 | - |

## 本轮场景集变更

当前稳定场景集共 11 个（第 1 轮）。

- 首轮写入 11 个场景

