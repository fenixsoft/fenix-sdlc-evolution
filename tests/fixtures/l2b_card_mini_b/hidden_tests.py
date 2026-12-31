"""l2b_card_mini_b 隐藏功能测试（fixture 卡）。"""
import sys
from mini_shout import shout
RESULTS = []
def check(name, req, fn):
    try:
        fn()
        RESULTS.append((name, True))
    except Exception:
        RESULTS.append((name, False))
def main():
    check("大写化", "REQ-1", lambda: (_ for _ in ()).throw(AssertionError()) if shout("abc") != "ABC" else None)  # covers: REQ-1
    print("SUMMARY passed=%d failed=%d" % (sum(1 for _, ok in RESULTS if ok), sum(1 for _, ok in RESULTS if not ok)))
    return 1 if any(not ok for _, ok in RESULTS) else 0
if __name__ == "__main__":
    sys.exit(main())
