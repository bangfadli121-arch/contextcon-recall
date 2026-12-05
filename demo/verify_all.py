#!/usr/bin/env python3
"""Re-run every proof (unit tests, live Meko tests, two-session demo,
latency bench) and write the measured results to
demo/verified-results.json — the file the demo web page shows as
"verified just before recording". Nothing here is hand-written: every
number comes from a real run in this script.

Run: python3 demo/verify_all.py
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def run(cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       timeout=300)
    return r.returncode, r.stdout + r.stderr


def count_passes(text):
    return len(re.findall(r"\[PASS\]", text))


def main():
    res = {"generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "generated_at_wib": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M") + " UTC"}
    code, out = run([sys.executable, "tests/test_memory.py"])
    res["memory_tests"] = {"passed": count_passes(out), "total": 11,
                           "exit": code}
    code, out = run([sys.executable, "tests/test_meko_live.py"])
    res["meko_tests"] = {"passed": count_passes(out), "total": 10,
                         "exit": code}
    code, out = run([sys.executable, "demo/demo.py"])
    res["demo_checks"] = {"passed": count_passes(out), "total": 7,
                          "exit": code,
                          "all_passed": "ALL CHECKS PASSED" in out}
    code, out = run([sys.executable, "demo/bench.py"])
    try:
        res["latency_ms"] = json.loads(out)
    except json.JSONDecodeError:
        res["latency_ms"] = {"error": out[-300:]}
    res["all_green"] = (res["memory_tests"]["passed"] == 11
                        and res["meko_tests"]["passed"] == 10
                        and res["demo_checks"]["passed"] == 7)
    path = os.path.join(HERE, "verified-results.json")
    with open(path, "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
    return 0 if res["all_green"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
