"""Unit tests for the recall memory store (stdlib only, no pytest needed).

Run: python3 tests/test_memory.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from recall.store import Store


def check(name, cond):
    print(("[PASS] " if cond else "[FAIL] ") + name)
    return cond


def main():
    ok = True
    with tempfile.TemporaryDirectory() as d:
        s = Store(os.path.join(d, "t.db"))
        m1 = s.save_memory("p", "decision", "Use SQLite for local store", tags="storage", session="s1")
        m2 = s.save_memory("p", "bug", "login 500 on empty password | FIX: guard empty string", tags="bug,login", session="s1")
        m3 = s.save_memory("p", "preference", "Indonesian in user-facing messages", session="s1")

        res = s.search("p", "login password bug")
        ok &= check("search finds the bug memory first", res and res[0]["id"] == m2)
        ok &= check("recall_count increments", s.get_memory(m2)["recall_count"] >= 1)

        res = s.search("p", "database storage choice")
        ok &= check("search finds the decision", any(m["id"] == m1 for m in res))

        res = s.search("p", "unrelated zebra quantum")
        ok &= check("unrelated query returns nothing", res == [])

        s.promote(m1)
        ok &= check("promoted memory appears in learnings",
                    any(m["id"] == m1 for m in s.learnings("p")))
        ok &= check("non-promoted memory not in learnings",
                    all(m["id"] != m3 for m in s.learnings("p")))

        st = s.stats("p")
        ok &= check("stats counts 3 memories", st["total_memories"] == 3)
        ok &= check("stats counts 1 promoted", st["promoted"] == 1)
        ok &= check("stats by_kind", st["by_kind"].get("bug") == 1 and st["by_kind"].get("decision") == 1)

        s.log_trace("p", "decide", "chose SQLite", session="s1", cites=str(m1))
        tr = s.list_traces("p")
        ok &= check("trace recorded with cites", tr and tr[0]["cites"] == str(m1))

        s.start_session("p", "s2")
        recent = s.list_recent("p", limit=2)
        ok &= check("recent lists newest first", recent[0]["id"] == m3)
        s.close()

    print("RESULT: %s" % ("ALL PASSED" if ok else "FAILURES"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
