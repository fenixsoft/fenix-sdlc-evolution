#!/usr/bin/env bash
# finalize_p1.sh — P1 baseline 收口：聚合 / 噪声底线 / 报告 / 证据归档到 evaluation/reports/p1_baseline/
# 用法：bash evaluation/batches/finalize_p1.sh   （在 evaluation/runs 顶层只含有效记录时运行）
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
OUT=evaluation/reports/p1_baseline
mkdir -p "$OUT/batches" "$OUT/runs"
# 合并两份批次账本（load1 / rerun 关联）
cat evaluation/runs/batch_p1_baseline/progress.jsonl evaluation/runs/batch_p1_rerun_parking_bug/progress.jsonl \
  | grep -v '"transient": true' > /tmp/p1_ledger_merged.jsonl
python3 evaluation/aggregate_metrics.py --runs evaluation/runs --out "$OUT/metrics.json"
python3 evaluation/repeatability.py --runs evaluation/runs --out "$OUT/repeatability.json" | tail -12
python3 evaluation/baseline_report.py --runs evaluation/runs --ledger /tmp/p1_ledger_merged.jsonl \
  --out "$OUT/report.md" --title "P1 baseline 报告（Path 2 · baseline × 30 + 可重复性 6 格 × 3 · surgeon da737dd95）" \
  --meta "surgeon_base_commit=da737dd95467acd9050eba13370f6ef78907d55e,pinned_checkout=/mnt/docker-nvme/root/fenixd-eval-pinned,parallel=4,timeout= R:7200s / A,S:5400s,protocol=ablation-protocol.md v2.1"
# 证据归档：有效运行记录（不含 artifacts/日志）、两批次账本/汇总/冻结清单、作废清单
cp evaluation/runs/*.baseline.*.json "$OUT/runs/" 2>/dev/null || true
rm -f "$OUT"/runs/*.rejudge.json
for b in batch_p1_baseline batch_p1_rerun_parking_bug; do
  for f in progress.jsonl summary.json plan.resolved.json; do
    [ -f "evaluation/runs/$b/$f" ] && cp "evaluation/runs/$b/$f" "$OUT/batches/$b.$f"
  done
done
[ -d evaluation/runs/_invalidated_parking_null_bug ] && ls evaluation/runs/_invalidated_parking_null_bug/*.json \
  | xargs -n1 basename > "$OUT/batches/invalidated_parking_null_bug.txt" || true
echo "finalized → $OUT"; ls -la "$OUT" | head; echo "runs archived: $(ls $OUT/runs | wc -l)"
