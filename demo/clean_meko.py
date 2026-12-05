#!/usr/bin/env python3
"""Clean the demo datapack in Meko (removes duplicate memories stacked
by repeated demo runs) and re-run the demo once for a fresh state.

Run: python3 demo/clean_meko.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from recall.meko_adapter import MekoClient  # noqa: E402


def main():
    c = MekoClient(datapack="demo-shop")
    before = c.list_memories()
    print("demo-shop rows before cleanup: %d" % len(before))
    deleted = c.delete_datapack_by_name("demo-shop")
    print("datapack demo-shop deleted: %s" % deleted)
    r = subprocess.run([sys.executable, "demo/demo.py"], cwd=ROOT,
                       capture_output=True, text=True)
    print(r.stdout[-600:])
    if r.returncode != 0:
        print(r.stderr[-600:])
        return 1
    c2 = MekoClient(datapack="demo-shop")
    after = c2.list_memories()
    print("demo-shop rows after fresh demo: %d" % len(after))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
