#!/usr/bin/env python3
"""Honest latency benchmark: local SQLite store vs live Meko mirror.

Measures what can actually be measured here (no LLM is involved, so
no token claims): time to save one memory and time to search for it,
locally and through the Meko MCP round-trip. Uses a throwaway datapack
("recall-bench") that is deleted afterwards.

Run: python3 demo/bench.py
Prints mean milliseconds over 5 samples each, as JSON.
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from recall.meko_adapter import MekoClient  # noqa: E402
from recall.store import Store  # noqa: E402


def mean(fn, n=5):
    samples = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    samples.sort()
    return {"mean_ms": round(sum(samples) / len(samples), 1),
            "min_ms": round(samples[0], 1),
            "max_ms": round(samples[-1], 1),
            "n": len(samples)}


def main():
    out = {}
    with tempfile.TemporaryDirectory() as d:
        s = Store(os.path.join(d, "bench.db"))
        i = [0]

        def local_save():
            i[0] += 1
            s.save_memory("bench", "fact", "bench memory %d about checkout cart" % i[0])

        def local_search():
            s.search("bench", "checkout cart")

        out["local_save"] = mean(local_save)
        out["local_search"] = mean(local_search)
        s.close()

    c = MekoClient(datapack="recall-bench")
    j = [0]

    def meko_save():
        j[0] += 1
        c.save_memory("bench memory %d about checkout cart" % j[0],
                      {"kind": "fact"})

    def meko_search():
        c.search_memories("checkout cart", limit=5)

    out["meko_save"] = mean(meko_save)
    out["meko_search"] = mean(meko_search)
    c.delete_datapack_by_name("recall-bench")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
