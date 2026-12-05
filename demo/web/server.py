#!/usr/bin/env python3
"""Demo web server for the ContextCon video (stdlib only).

Serves demo/web/index.html and a tiny JSON API that runs the REAL
Recall CLI (fresh process per command, exactly like a user typing in
a terminal) and reads REAL state from the live Meko datapack.

  GET  /                  -> index.html
  GET  /api/health        -> Meko probe (live? version?)
  GET  /api/verified      -> demo/verified-results.json (real test runs)
  GET  /api/meko          -> memories currently in Meko datapack demo-shop
  POST /api/reset         -> wipe local demo store + delete Meko datapack
                             demo-shop (fresh state for the recording)
  POST /api/run           -> {"args": [...]} runs one whitelisted
                             `recall` CLI command, returns real stdout

Run: python3 demo/web/server.py   (listens on 127.0.0.1:8931)
Only loopback; never exposes anything else.
"""
import json
import os
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WEB = HERE
STORE = os.path.join(ROOT, "demo", "store")
PORT = 8931

sys.path.insert(0, ROOT)

ALLOWED = {"init", "session-start", "session-end", "remember", "bug",
           "decide", "ask", "promote", "learnings", "stats", "traces",
           "recall"}


def _env():
    env = dict(os.environ)
    env["PATH"] = os.path.expanduser("~/.local/bin") + ":" + env.get("PATH", "")
    return env


def _run_cli(args):
    r = subprocess.run(
        [sys.executable, "-m", "recall.cli", "--project", "demo-shop",
         "--root", STORE] + args,
        cwd=ROOT, capture_output=True, text=True, timeout=90, env=_env())
    return {"code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}


def _meko_client():
    from recall.meko_adapter import MekoClient
    return MekoClient(datapack="demo-shop")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, ctype):
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == "/":
            return self._file(os.path.join(WEB, "index.html"), "text/html; charset=utf-8")
        if self.path == "/api/health":
            try:
                probe = _meko_client().probe()
                return self._json({"live": probe["live"],
                                   "detail": probe["detail"]})
            except Exception as e:  # noqa: BLE001 - report, don't crash
                return self._json({"live": False, "detail": str(e)})
        if self.path == "/api/verified":
            p = os.path.join(ROOT, "demo", "verified-results.json")
            try:
                with open(p) as f:
                    return self._json(json.load(f))
            except Exception as e:  # noqa: BLE001
                return self._json({"error": str(e)}, status=500)
        if self.path == "/api/meko":
            try:
                c = _meko_client()
                rows = c.list_memories()
                mems = []
                for r in rows:
                    text = r.get("data") if isinstance(r.get("data"), str) else (r.get("memory") or "")
                    mems.append({"id": (r.get("id") or "")[:8], "text": text})
                return self._json({"datapack": "demo-shop", "count": len(mems),
                                   "memories": mems})
            except Exception as e:  # noqa: BLE001
                return self._json({"error": str(e)}, status=500)
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "bad json"}, status=400)
        if self.path == "/api/reset":
            shutil.rmtree(STORE, ignore_errors=True)
            os.makedirs(STORE, exist_ok=True)
            try:
                _meko_client().delete_datapack_by_name("demo-shop")
            except Exception:  # noqa: BLE001 - fresh datapack is fine
                pass
            return self._json({"ok": True})
        if self.path == "/api/run":
            args = payload.get("args") or []
            if not args or args[0] not in ALLOWED:
                return self._json({"error": "command not allowed"}, status=400)
            try:
                return self._json(_run_cli([str(a) for a in args]))
            except subprocess.TimeoutExpired:
                return self._json({"error": "command timed out"}, status=500)
        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    print("Recall demo server on http://127.0.0.1:%d (loopback only)" % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
