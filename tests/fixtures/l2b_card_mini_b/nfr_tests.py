"""l2b_card_mini_b NFR 测试（--emit-baseline / 默认模式两段契约）。"""
import json, os, sys, time
from mini_shout import shout
def measure():
    t0 = time.perf_counter()
    for _ in range(100):
        shout("abc")
    return (time.perf_counter() - t0) * 1000
def main():
    if "--emit-baseline" in sys.argv:
        print(json.dumps({"smell_density_per_kloc": 0.0, "security_violations": 0, "workload_ms": measure()}))
        return 0
    base = json.loads(os.environ["L2B_NFR_BASELINE"])
    ok = measure() <= max(base["workload_ms"] * 5, base["workload_ms"] + 200)
    print(json.dumps({"nfr_pass": ok, "reason": "" if ok else "性能超预算"}))
    return 0 if ok else 1
if __name__ == "__main__":
    sys.exit(main())
