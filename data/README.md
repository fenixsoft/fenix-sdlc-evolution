# 评测种子数据出处

- `path1/`：SWE-bench Verified（princeton-nlp/SWE-bench_Verified，HF parquet 经 hf-mirror.com 获取，2026-12-04）。池 500 条元数据（pool.json）+ 分层抽选 30 条（selected30.json，含 problem_statement/test_patch/FAIL_TO_PASS/PASS_TO_PASS 全字段）。选样标准：2022–2023 优先、仓库分散（django≤8 其余≤4）、F2P 1–3 优先、补丁 ≤1500 字符优先、固定种子 42 可复现。
- `path2/`：fenixd 主树 `/root/fenixd` 归档扫描（2026-12-04，593 条 SPEC）。scan_archive.py 生成 longlist.json；select30.py 分层抽选（R=重放修复 10 / A=人工裁决校准 10 / S=基线流畅 10）；pin_snapshot.py 解析合并提交父锚点（30/30 精确）。扫描脚本与选择逻辑同目录入库，抽选可复现（种子 42）。
