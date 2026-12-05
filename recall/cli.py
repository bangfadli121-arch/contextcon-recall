#!/usr/bin/env python3
"""recall CLI — coding agent with project memory.

Usage (run from the project directory, or pass --root):
  python -m recall.cli --project my-app --root .recall init
  python -m recall.cli --project my-app session-start "fix login bug"
  python -m recall.cli --project my-app remember decision "Use SQLite, not Postgres, for the local store" --tags "storage,sqlite"
  python -m recall.cli --project my-app bug "login 500 on empty password" "guard empty string before hashing" --files "auth/login.py"
  python -m recall.cli --project my-app decide "Cache session tokens in memory" --why "DB roundtrip was 40ms" --alternatives "Redis (overkill for now)"
  python -m recall.cli --project my-app recall "login bug"
  python -m recall.cli --project my-app ask "how do we handle login errors?"
  python -m recall.cli --project my-app promote 3
  python -m recall.cli --project my-app stats
  python -m recall.cli --project my-app session-end "fixed login, added guard"
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from recall.agent import RecallAgent  # noqa: E402
from recall.meko_adapter import MekoClient  # noqa: E402


def build_parser():
    p = argparse.ArgumentParser(prog="recall", description="Coding agent with project memory")
    p.add_argument("--project", required=True, help="project name (one datapack per project)")
    p.add_argument("--root", default=".recall", help="memory directory (default .recall)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create the project memory store")

    s = sub.add_parser("session-start", help="start a session, load the memory brief")
    s.add_argument("name")

    s = sub.add_parser("session-end", help="end the session with a summary")
    s.add_argument("summary", nargs="?", default="")

    s = sub.add_parser("remember", help="save a memory")
    s.add_argument("kind", choices=["fact", "decision", "bug", "preference", "file-note"])
    s.add_argument("text")
    s.add_argument("--tags", default="")

    s = sub.add_parser("recall", help="search project memory")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=5)

    s = sub.add_parser("decide", help="record an architecture decision with trace")
    s.add_argument("decision")
    s.add_argument("--why", default="")
    s.add_argument("--alternatives", default="")

    s = sub.add_parser("bug", help="log a bug and its fix")
    s.add_argument("symptom")
    s.add_argument("fix")
    s.add_argument("--files", default="")

    s = sub.add_parser("ask", help="answer a question from recalled context")
    s.add_argument("question")

    s = sub.add_parser("promote", help="promote a memory to collective (shared) memory")
    s.add_argument("id", type=int)

    sub.add_parser("learnings", help="list collective (promoted) memories")
    sub.add_parser("stats", help="memory stats for the project")
    sub.add_parser("traces", help="recent decision/action traces")
    return p


def fmt_mem(m):
    return "[#%d | %s | recalled %dx] %s" % (m["id"], m["kind"], m["recall_count"], m["text"])


def main(argv=None):
    args = build_parser().parse_args(argv)
    agent = RecallAgent(args.project, args.root, meko=MekoClient(datapack=args.project))
    try:
        if args.cmd == "init":
            print("memory store ready at %s (project '%s')" % (os.path.abspath(args.root), args.project))
            return 0
        if args.cmd == "session-start":
            print(agent.start_session(args.name))
        elif args.cmd == "session-end":
            agent.end_session(args.summary)
            print("session ended.")
        elif args.cmd == "remember":
            mid = agent.remember(args.kind, args.text, tags=args.tags)
            print("saved memory #%d (%s)" % (mid, args.kind))
        elif args.cmd == "recall":
            res = agent.recall(args.query, limit=args.limit)
            print("\n".join(fmt_mem(m) for m in res) if res else "no memories match.")
        elif args.cmd == "decide":
            mid, basis = agent.decide(args.decision, args.why, args.alternatives)
            print("decision saved as #%d (based on memories %s)" % (mid, basis or "none yet"))
        elif args.cmd == "bug":
            mid = agent.log_bug(args.symptom, args.fix, args.files)
            print("bug+fix saved as #%d" % mid)
        elif args.cmd == "ask":
            print(agent.ask(args.question))
        elif args.cmd == "promote":
            m = agent.promote(args.id)
            print("promoted #%d to collective memory" % args.id if m else "memory #%d not found" % args.id)
        elif args.cmd == "learnings":
            items = agent.store.learnings(args.project)
            print("\n".join(fmt_mem(m) for m in items) if items else "no collective learnings yet.")
        elif args.cmd == "stats":
            st = agent.store.stats(args.project)
            print("project: %s" % args.project)
            print("memories: %d (promoted %d, total recalls %d)" % (
                st["total_memories"], st["promoted"], st["total_recalls"]))
            for k, v in sorted(st["by_kind"].items()):
                print("  %s: %d" % (k, v))
        elif args.cmd == "traces":
            for t in agent.store.list_traces(args.project):
                print("[trace #%d | %s] %s (cites: %s)" % (t["id"], t["action"], t["detail"], t["cites"] or "-"))
        return 0
    finally:
        agent.close()


if __name__ == "__main__":
    raise SystemExit(main())
