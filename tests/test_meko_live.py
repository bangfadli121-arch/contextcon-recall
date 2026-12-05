"""Live Meko round-trip probe (ContextCon).

Reads the local client token via `meko token` (never printed), then:
  1. GET /healthz (no auth)
  2. GET /api/v1/datapacks (Bearer client token) -> default datapack id
  3. POST /api/v1/datapacks/{id}/memories {text} -> memory id
  4. POST /api/v1/datapacks/{id}/search {query} -> must contain the saved text
  5. MCP tools/call memory_search on /mcp -> same memory found
  6. MCP tools/call memory_promote on the saved id (optional, proves promote path)

Exit 0 only if save -> search -> recall all pass. Prints PASS/FAIL lines only.
"""
import json
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

BASE = "http://127.0.0.1:7777"
PROBE_TEXT = "Recall probe: checkout returns 500 when the cart has 0 items; fix is to guard the empty cart before calling the payment API."
PROBE_QUERY = "checkout bug empty cart payment"


def token():
    out = subprocess.run(["meko", "token"], capture_output=True, text=True,
                         timeout=15)
    tok = out.stdout.strip().splitlines()
    if not tok:
        raise SystemExit("meko token printed nothing: " + out.stderr.strip()[:200])
    return tok[0].strip()


def call(method, path, payload=None, tok=None, timeout=30):
    url = BASE + path
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "recall-probe/1.0"}
    if tok:
        headers["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode()
            parsed = json.loads(body) if body else {}
            # Local REST wraps replies in {"data": ...}; MCP does not.
            if isinstance(parsed, dict) and set(parsed.keys()) == {"data"}:
                parsed = parsed["data"]
            return resp.status, parsed
    except urllib.error.HTTPError as e:
        return e.code, {"_http_error": e.read().decode()[:300]}
    except Exception as e:
        return 0, {"_error": str(e)}


def mcp(tok, tool, args, timeout=60):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": tool, "arguments": args}}
    url = BASE + "/mcp"
    data = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream",
               "Authorization": "Bearer " + tok,
               "User-Agent": "recall-probe/1.0"}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode()
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        return e.code, {"_http_error": e.read().decode()[:300]}
    except Exception as e:
        return 0, {"_error": str(e)}


def main():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("[PASS] " if cond else "[FAIL] ") + name + (" | " + str(detail)[:200] if detail else ""))
        ok = ok and cond

    tok = token()

    st, health = call("GET", "/healthz")
    check("healthz ok", st == 200 and health.get("status") == "ok", health)

    st, dps = call("GET", "/api/v1/datapacks", tok=tok)
    check("list datapacks", st == 200 and isinstance(dps, list) and len(dps) >= 1, st)
    if not (st == 200 and isinstance(dps, list) and dps):
        print("RESULT: FAILED (no datapacks)")
        return 1
    dp = dps[0]
    dp_id = dp.get("datapack_id") or dp.get("id")
    print("datapack: %s (%s)" % (dp.get("datapack_name"), dp_id))

    st, saved = call("POST", "/api/v1/datapacks/%s/memories" % dp_id,
                     {"text": PROBE_TEXT, "agent_id": "recall"}, tok)
    mem_id = None
    if isinstance(saved, dict):
        res = saved.get("results") or []
        if res:
            mem_id = res[0].get("id")
    check("REST save memory", st == 200 and mem_id, "status=%s id=%s" % (st, mem_id))

    st, found = call("POST", "/api/v1/datapacks/%s/search" % dp_id,
                     {"query": PROBE_QUERY, "limit": 5}, tok)
    hit = False
    if isinstance(found, dict):
        res = found.get("results") or {}
        mems = res.get("memory") or []
        hit = any("checkout returns 500" in (m.get("memory") or m.get("data") or "") for m in mems)
    check("REST search recalls saved memory", st == 200 and hit, "status=%s" % st)

    st, mcp_res = mcp(tok, "memory_search", {"query": PROBE_QUERY, "datapack_id": dp_id})
    mcp_hit = False
    try:
        content = mcp_res.get("result", {}).get("content", [])
        text = content[0].get("text", "") if content else ""
        mcp_hit = "checkout returns 500" in text
    except Exception:
        pass
    check("MCP memory_search recalls saved memory", st == 200 and mcp_hit, "status=%s" % st)

    st, lst = mcp(tok, "datapack_list", {})
    check("MCP datapack_list", st == 200, "status=%s" % st)

    # MCP memory_add with metadata + conversation_id, then promote it.
    st, add = mcp(tok, "memory_add",
                  {"datapack_id": dp_id, "text": PROBE_TEXT,
                   "metadata": {"kind": "bug", "source": "recall-probe"},
                   "agent_id": "recall", "conversation_id": "recall-probe"})
    add_id = None
    try:
        content = add.get("result", {}).get("content", [])
        text = content[0].get("text", "") if content else ""
        add_id = json.loads(text).get("results", [{}])[0].get("id")
    except Exception:
        pass
    check("MCP memory_add with metadata", st == 200 and add_id, "status=%s id=%s" % (st, add_id))

    if add_id:
        st, prom = mcp(tok, "memory_promote",
                       {"memory_ids": [add_id], "datapack_id": dp_id,
                        "conversation_id": "recall-probe"})
        prom_ok = False
        try:
            content = prom.get("result", {}).get("content", [])
            text = content[0].get("text", "") if content else ""
            prom_ok = add_id in text
        except Exception:
            pass
        check("MCP memory_promote", st == 200 and prom_ok, "status=%s" % st)

    # Datapack create + delete round-trip (cleanup after itself).
    probe_dp = "recall-probe-%s" % uuid.uuid4().hex[:8]
    st, created = mcp(tok, "datapack_create",
                      {"name": probe_dp, "conversation_id": "recall-probe"})
    new_id = None
    try:
        content = created.get("result", {}).get("content", [])
        text = content[0].get("text", "") if content else ""
        new_id = json.loads(text).get("datapack_id")
    except Exception:
        pass
    check("MCP datapack_create", st == 200 and new_id, "status=%s id=%s" % (st, new_id))
    if new_id:
        st, dele = mcp(tok, "datapack_delete",
                       {"datapack_id": new_id, "conversation_id": "recall-probe"})
        check("MCP datapack_delete (cleanup)", st == 200, "status=%s" % st)

    print("RESULT: %s" % ("ALL PASSED" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
