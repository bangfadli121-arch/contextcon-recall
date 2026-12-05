#!/usr/bin/env python3
"""End-to-end demo: session 1 teaches the agent, session 2 (a FRESH
process, new session) proves it remembers — no facts re-pasted.

Run: python3 demo/demo.py
Writes the full transcript to demo/transcript.md and prints PASS/FAIL.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROJECT = "demo-shop"
STORE = os.path.join(HERE, "store")

OUT = []


def run(args, title):
    OUT.append("\n$ recall " + " ".join(args))
    OUT.append("--- " + title + " ---")
    r = subprocess.run(
        [sys.executable, "-m", "recall.cli", "--project", PROJECT, "--root", STORE] + args,
        cwd=ROOT, capture_output=True, text=True)
    text = (r.stdout + r.stderr).strip()
    OUT.append(text)
    if r.returncode != 0:
        OUT.append("[exit code %d]" % r.returncode)
    return text


def main():
    shutil.rmtree(STORE, ignore_errors=True)
    os.makedirs(STORE, exist_ok=True)

    # ---------- SESSION 1: learn ----------
    run(["init"], "session 1: init")
    run(["session-start", "s1-add-cart"], "session 1: start (empty memory)")
    run(["remember", "decision",
         "Cart totals are computed server-side, never trust the client total",
         "--tags", "cart,security,pricing"], "session 1: architecture decision")
    run(["bug", "checkout 500 when cart has 0 items",
         "guard empty cart before calling the payment API",
         "--files", "shop/checkout.py"], "session 1: bug + fix")
    run(["remember", "preference",
         "Fadli prefers Indonesian in user-facing messages, English in code comments",
         "--tags", "language,ux"], "session 1: user preference")
    run(["decide", "Use SQLite for the demo shop database",
         "--why", "single file, zero setup, enough for <10k rows",
         "--alternatives", "Postgres (overkill for the demo)"], "session 1: decision with trace")
    run(["promote", "1"], "session 1: promote the cart decision to collective memory")
    run(["session-end", "cart rules + checkout bug documented"], "session 1: end")

    # ---------- SESSION 2: fresh process, fresh session, zero re-pasting ----------
    brief = run(["session-start", "s2-fix-checkout-again"],
                "session 2: start — MUST show session-1 memories")
    answer = run(["ask", "how do we handle checkout errors and cart totals?"],
                 "session 2: ask — MUST cite session-1 memories")

    # ---------- assertions ----------
    checks = {
        "brief shows cart decision": "Cart totals are computed server-side" in brief,
        "brief shows checkout bug+fix": "checkout 500" in brief and "guard empty cart" in brief,
        "brief shows preference": "Indonesian in user-facing messages" in brief,
        "brief shows collective learning": "collective learnings" in brief,
        "ask cites cart decision": "Cart totals are computed server-side" in answer,
        "ask cites bug fix": "guard empty cart" in answer,
        "ask cites memory ids": "[#1" in answer or "[#2" in answer,
    }
    OUT.append("\n== checks ==")
    ok = True
    for name, passed in checks.items():
        OUT.append(("[PASS] " if passed else "[FAIL] ") + name)
        ok = ok and passed
    OUT.append("\nRESULT: %s" % ("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED"))

    transcript = "\n".join(OUT) + "\n"
    with open(os.path.join(HERE, "transcript.md"), "w") as f:
        f.write("# Recall demo transcript (generated)\n\n```\n" + transcript + "```\n")
    print(transcript)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
