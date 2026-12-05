"""Meko Context Engine adapter (ContextCon entry).

VERIFIED LIVE 6 Des 2026 against Meko 1.20261126.1 running locally
(http://127.0.0.1:7777, installed from the official yugabyte/meko
release, checksum-verified). Full round-trip proven by
tests/test_meko_live.py (10/10 PASS): REST save -> search -> recall
AND the same over MCP, plus memory_promote and datapack create/delete.

Verified facts (from the repo's own src/meko/docs/api.md + live probes):
- Local server: port 7777. MCP at POST /mcp (Streamable HTTP,
  stateless JSON-RPC; REQUIRES header
  `Accept: application/json, text/event-stream`, else HTTP 400).
  REST at /api/v1. GET /healthz needs no auth.
- Auth: `Authorization: Bearer <client token>`; the token is what
  `meko token` prints (32 random bytes hex, file client.token 0600).
  With MEKO_AUTH=none the server takes unauthenticated loopback calls;
  this adapter always sends the token when it has one.
- REST replies are wrapped in {"data": ...}; MCP tool replies are
  JSON-as-text in content[0].text, plus structuredContent.
- REST: GET /datapacks (list), POST /datapacks (create),
  POST /datapacks/{id}/memories {text, agent_id?, conversation_id?}
  (= memory_add; conversation_id defaults to a fixed id),
  POST /datapacks/{id}/search {query, limit?, ...} (= context_search).
- MCP tools: datapack_list (bare array), datapack_create {name}
  -> {datapack_id, agent_id, name}, datapack_delete,
  memory_add {datapack_id, text, metadata, agent_id, conversation_id}
  -> {"results": [{id, memory, event: "ADD", ...}]},
  memory_search {query, datapack_id, conversation_id, ...}
  -> {"results": [{id, memory, score, ...}]} (cosine < 0.2 dropped),
  memory_get_all, memory_promote {memory_ids} ->
  {inserted_ids, updated_ids, not_found_ids}.
- GOTCHA: most MCP tools answer `conversation_id_required` when
  conversation_id is empty (memory_search takes a blank one, the rest
  do not). This adapter always sends conversation_id "recall-agent".
- GOTCHA: memory ids are UUIDs; a blank datapack_id means the
  default datapack; datapack names are 3-60 chars, no HTML.
- Traces: Meko has NO trace-write route — decision traces are
  derived server-side from the MCP call log. log_trace() below is
  therefore local-only by design (the local store keeps the trace);
  it never pretends to write to Meko.

Design: when Meko is reachable the agent mirrors memories there;
when it is not, every method raises MekoUnavailable and the caller
falls back to the local SQLite store, so nothing is lost.
"""
import json
import os
import subprocess
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "http://127.0.0.1:7777"
AGENT_ID = "recall"
CONVERSATION_ID = "recall-agent"


class MekoUnavailable(Exception):
    pass


class MekoClient:
    def __init__(self, base_url=None, api_key=None, datapack=None):
        self.base_url = (base_url or os.environ.get("MEKO_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.api_key = api_key or os.environ.get("MEKO_API_KEY", "")
        self.datapack = datapack or os.environ.get("MEKO_DATAPACK", "default")
        self._token_tried = False
        self._resolved_datapack_id = None

    # ---- auth ----
    def _token(self):
        """Client token: env first, else `meko token` (local file read).
        Never logged. Empty string when Meko is not installed."""
        if self.api_key:
            return self.api_key
        if self._token_tried:
            return ""
        self._token_tried = True
        try:
            out = subprocess.run(["meko", "token"], capture_output=True,
                                 text=True, timeout=10)
            tok = out.stdout.strip().splitlines()
            if tok:
                self.api_key = tok[0].strip()
        except Exception:
            pass
        return self.api_key

    def _headers(self, accept_mcp=False):
        h = {"Content-Type": "application/json", "User-Agent": "recall/1.0"}
        tok = self._token()
        if tok:
            h["Authorization"] = "Bearer " + tok
        if accept_mcp:
            h["Accept"] = "application/json, text/event-stream"
        return h

    # ---- low level ----
    def _call(self, method, path, payload=None, timeout=10):
        """REST call. Unwraps the {"data": ...} envelope."""
        url = self.base_url + path
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(),
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode()
                parsed = json.loads(body) if body else {}
                if isinstance(parsed, dict) and set(parsed.keys()) == {"data"}:
                    parsed = parsed["data"]
                return parsed
        except urllib.error.HTTPError as e:
            raise MekoUnavailable("HTTP %s on %s %s" % (e.code, method, path))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise MekoUnavailable(str(e))

    def _mcp(self, tool, args, timeout=30):
        """MCP tools/call. Returns the tool's parsed JSON reply.
        In-band {"error": code} replies raise MekoUnavailable."""
        payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": tool, "arguments": args}}
        req = urllib.request.Request(
            self.base_url + "/mcp", data=json.dumps(payload).encode(),
            headers=self._headers(accept_mcp=True), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                envelope = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise MekoUnavailable("HTTP %s on MCP %s" % (e.code, tool))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise MekoUnavailable(str(e))
        try:
            text = envelope["result"]["content"][0]["text"]
            parsed = json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError):
            raise MekoUnavailable("unreadable MCP reply for %s" % tool)
        if isinstance(parsed, dict) and "error" in parsed:
            raise MekoUnavailable("%s: %s" % (parsed.get("error"),
                                              parsed.get("detail", "")[:200]))
        return parsed

    # ---- datapacks ----
    def _datapack_id(self):
        """Resolve the configured datapack name to its UUID, creating it
        when missing. Falls back to the default datapack."""
        if self._resolved_datapack_id:
            return self._resolved_datapack_id
        try:
            packs = self.list_datapacks()
        except MekoUnavailable:
            raise
        for p in packs:
            if p.get("datapack_name") == self.datapack:
                self._resolved_datapack_id = p["datapack_id"]
                return self._resolved_datapack_id
        if self.datapack != "default":
            try:
                created = self._mcp("datapack_create",
                                    {"name": self.datapack,
                                     "conversation_id": CONVERSATION_ID})
                self._resolved_datapack_id = created["datapack_id"]
                return self._resolved_datapack_id
            except MekoUnavailable:
                pass  # fall through to the default datapack
        if packs:
            self._resolved_datapack_id = packs[0]["datapack_id"]
            return self._resolved_datapack_id
        raise MekoUnavailable("no datapack available")

    def list_datapacks(self):
        """MCP datapack_list: bare array of datapack rows."""
        res = self._mcp("datapack_list", {"conversation_id": CONVERSATION_ID})
        if not isinstance(res, list):
            raise MekoUnavailable("datapack_list did not return an array")
        return res

    # ---- probe ----
    def probe(self):
        """Return {'live': bool, 'detail': str}. Never raises."""
        try:
            health = self._call("GET", "/healthz", timeout=5)
            version = health.get("version", "?") if isinstance(health, dict) else "?"
            packs = self._call("GET", "/api/v1/datapacks", timeout=5)
            n = len(packs) if isinstance(packs, list) else 0
            return {"live": True,
                    "detail": "Meko %s, %d datapack(s) on %s"
                              % (version, n, self.base_url)}
        except MekoUnavailable as e:
            return {"live": False, "detail": str(e)}

    # ---- memories ----
    def save_memory(self, text, metadata=None):
        """MCP memory_add. Returns the created memory row
        {id, memory, event, actor_id, role}."""
        dp_id = self._datapack_id()
        res = self._mcp("memory_add",
                        {"datapack_id": dp_id, "text": text,
                         "metadata": metadata or {},
                         "agent_id": AGENT_ID,
                         "conversation_id": CONVERSATION_ID})
        results = res.get("results") or []
        if not results:
            raise MekoUnavailable("memory_add returned no results")
        return results[0]

    def search_memories(self, query, limit=5):
        """MCP memory_search. Returns the list of memory rows
        [{id, memory, score, ...}]."""
        dp_id = self._datapack_id()
        res = self._mcp("memory_search",
                        {"query": query, "datapack_id": dp_id,
                         "conversation_id": CONVERSATION_ID,
                         "limit": limit})
        return res.get("results") or []

    def promote_memory(self, memory_id):
        """MCP memory_promote. Returns {inserted_ids, updated_ids,
        not_found_ids}."""
        dp_id = self._datapack_id()
        return self._mcp("memory_promote",
                         {"memory_ids": [memory_id], "datapack_id": dp_id,
                          "conversation_id": CONVERSATION_ID})

    def list_memories(self):
        """MCP memory_get_all. Returns the list of memory rows in this
        datapack [{id, memory, ...}]. Shape varies by version, so both
        a bare list and {"results": [...]} are accepted."""
        dp_id = self._datapack_id()
        res = self._mcp("memory_get_all",
                        {"datapack_id": dp_id,
                         "conversation_id": CONVERSATION_ID})
        if isinstance(res, list):
            return res
        if isinstance(res, dict):
            rows = res.get("results") or res.get("memories") or []
            return rows if isinstance(rows, list) else []
        return []

    def delete_datapack(self, datapack_id):
        """MCP datapack_delete. Returns the raw reply."""
        return self._mcp("datapack_delete",
                         {"datapack_id": datapack_id,
                          "conversation_id": CONVERSATION_ID})

    def delete_datapack_by_name(self, name):
        """Delete the datapack with this name, if it exists.
        Returns True when a datapack was deleted, False otherwise."""
        for p in self.list_datapacks():
            if p.get("datapack_name") == name:
                self.delete_datapack(p["datapack_id"])
                self._resolved_datapack_id = None
                return True
        return False

    def log_trace(self, action, detail, cites=None):
        """Local-only BY DESIGN: Meko has no trace-write route; its
        decision traces are derived server-side from the MCP call log
        (every memory_add/search above is already recorded there).
        The agent's local store keeps the trace row. Returns a note
        instead of pretending a remote write happened."""
        return {"stored": "local-only",
                "note": "Meko derives traces from its call log; no write route exists"}
