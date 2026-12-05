# Recall — a coding agent that remembers

**ContextCon: Remember Everything** entry (HackerEarth, YugabyteDB / Meko).
Theme: coding agents & ADLC. Solo entry by jakeward.

## The problem

Every new session with a coding agent starts from zero. The agent
re-asks the same questions, re-learns the same architecture decisions,
and re-introduces bugs that were already fixed once. The knowledge
exists — it just doesn't survive the session boundary.

## What Recall does

Recall is a CLI coding agent whose memory persists across sessions:

- **Session brief** — every session starts by loading the project's
  memory: recent decisions, known bugs + fixes, user preferences, and
  collective learnings. A fresh session never starts from zero.
- **Memories** — facts, decisions, bugs (+fix), preferences, file notes,
  each tagged and recall-counted.
- **Collective memory (learnings)** — memories promoted with `promote`
  become shared knowledge, visible to every future session/agent —
  Meko's "learnings → collective memory" concept. Since 6 Dec 2026 the
  promotion is also **mirrored to Meko**: `remember()` stores the Meko
  memory UUID (`meko_id` column, safe migration for old DBs) and
  `promote()` calls Meko `memory_promote` on that same memory
  (fail-soft: if Meko is unreachable the local promotion still stands).
  `decide()` and `log_bug()` mirror their memories to Meko the same
  way, so every write path — not just `remember()` — lands in the
  shared datapack.
- **Decision traces** — every decision and question is logged with the
  memory IDs it was based on, so any answer can be audited back to its
  sources.
- **Meko as the context layer** — `recall/meko_adapter.py` mirrors
  memories/traces to a Meko Context Engine datapack (one datapack per
  project) whenever a Meko server is reachable; the local store is the
  offline fallback, so nothing is ever lost.

## Setup

Requirements: **Python 3.10+ only. No other dependencies, no API keys,
no accounts, no network.** (Meko itself is optional — see below.)

```bash
git clone <this repo>
cd contextcon
python3 tests/test_memory.py   # 11 checks, stdlib only
python3 demo/demo.py            # end-to-end two-session proof
```

Use it on your own project:

```bash
python3 -m recall.cli --project my-app --root .recall init
python3 -m recall.cli --project my-app session-start "fix login bug"
python3 -m recall.cli --project my-app remember decision \
  "Cart totals are computed server-side, never trust the client total" \
  --tags "cart,security"
python3 -m recall.cli --project my-app bug \
  "checkout 500 when cart has 0 items" \
  "guard empty cart before calling the payment API" --files "shop/checkout.py"
python3 -m recall.cli --project my-app ask "how do we handle checkout errors?"
python3 -m recall.cli --project my-app promote 1   # share with all future sessions
python3 -m recall.cli --project my-app session-end "checkout bug documented"
```

Next session, `session-start` prints everything above back — nothing
re-pasted.

## Optional: connect a live Meko server

Recall works fully offline. To mirror memory into Meko:

1. Install Meko (open source, Apache 2.0) — see
   https://docs.mekodata.ai — and start the local server
   (default `http://127.0.0.1:7777`), or use Meko Cloud.
2. Point Recall at it (env vars, no code change):
   ```bash
   export MEKO_BASE_URL=http://127.0.0.1:7777
   export MEKO_DATAPACK=my-app        # one datapack per project
   export MEKO_API_KEY=mko_tkn_...    # only for Meko Cloud
   ```
3. `session-start` reports `meko: live` when the server answers;
   otherwise it says so plainly and keeps working locally.

> VERIFIED LIVE 6 Des 2026 (~00:50 WIB): Meko 1.20261126.1 installed
> locally from the official yugabyte/meko release (checksum-verified),
> running at `http://127.0.0.1:7777`. `meko_adapter.py` now uses the
> real endpoints (REST `/api/v1` + MCP `/mcp`, client token from
> `meko token`) and the round-trip save → search → recall is proven
> by `tests/test_meko_live.py` (10/10 PASS). Local install needs no
> account and no `MEKO_API_KEY`; the key is only for Meko Cloud.
> Restart after a VM reboot with `meko start`
> (`~/.local/bin` on PATH). See `RESEARCH.md` → "Meko — LIVE".

## Proof it remembers

`demo/demo.py` runs two separate processes: session 1 saves a decision,
a bug+fix and a preference; session 2 (fresh process, fresh session)
loads them in its brief and cites them in its answer — 7/7 checks pass.
Transcript: [demo/transcript.md](demo/transcript.md).

The video demo ([demo-video.mp4](demo-video.mp4) — 77 s, 1280×720,
recorded 6 Dec 2026) shows the same flow **live, not a slideshow**:
real keystrokes in a terminal UI, each command a fresh `recall` process
against the live Meko server — session 1 teaches, session 2 (new
process) remembers everything, the answer cites memories by id, and the
right-hand panel shows the same memories mirrored in the Meko datapack
`demo-shop`. Reproduce the recording setup with
`demo/web/server.py` + `node demo/web/record.mjs`.

## Measured proof (all numbers from real runs, 6 Dec 2026 ~01:35 WIB)

Reproduce with `python3 demo/verify_all.py` (writes
`demo/verified-results.json`):

| Check | Result |
|---|---|
| Memory unit tests (`tests/test_memory.py`) | **11/11 PASS** |
| Live Meko round-trip (`tests/test_meko_live.py`) | **10/10 PASS** |
| Two-session demo checks (`demo/demo.py`) | **7/7 PASS** |
| Session 2 recall of session-1 memories | **4/4** (decision, bug+fix, preference, decision-with-trace) |
| Facts re-pasted into session 2 | **0** |
| Meko mirror latency, save (5 samples, local server) | ~30–70 ms (mean 31 ms in the latest run) |
| Meko mirror latency, search (5 samples) | ~55 ms (mean 57 ms in the latest run) |
| Local SQLite save / search (same bench) | 0.1 ms / 0.3 ms |

What this honestly means: the shared-memory round-trip costs tens of
milliseconds per write/read on the local Meko server, versus
sub-millisecond local-only — the price of memory that survives the
session boundary and is shared across agents. No token-saving numbers
are claimed: no LLM is involved in this entry, so no token baseline
was measured.

## Files

| Path | What it is |
|---|---|
| `recall/store.py` | SQLite memory store (memories / learnings / traces / sessions) + deterministic retrieval |
| `recall/agent.py` | Session logic: brief, remember, recall, decide, bug, ask, promote — every write path mirrors to Meko (fail-soft) |
| `recall/cli.py` | Command-line interface |
| `recall/meko_adapter.py` | Meko client (REST + MCP, fail-soft to local store) — VERIFIED LIVE 6 Des 2026; `list_memories()` + datapack delete for cleanup |
| `tests/test_meko_live.py` | 10 live checks vs a real Meko server (save → search → recall, promote, datapack create/delete) |
| `meko-install/` | Meko installer + checksums (official release 1.20261126.1) |
| `demo/demo.py` | Two-session end-to-end proof |
| `demo/bench.py` | Honest latency benchmark: local SQLite vs live Meko (save/search, 5 samples) |
| `demo/verify_all.py` | Re-runs all proofs + bench, writes `demo/verified-results.json` |
| `demo/clean_meko.py` | Deletes the demo datapack in Meko (dedup) + fresh demo run |
| `demo/web/` | Interactive demo page (`index.html`), loopback API server (`server.py`), Playwright recorder (`record.mjs`) — produces `demo-video.mp4` |
| `demo/verified-results.json` | Measured results from the latest `verify_all.py` run |
| `tests/test_memory.py` | 11 unit checks (stdlib only) |
| `RESEARCH.md` | Competition rules + Meko research + blocker note |
| `STATUS.md` | Build status and next steps |

## AI use disclosure

Built with AI assistance (Muse). All code in `recall/` is original
work written for this entry; Meko is used only as the context layer
via its public MCP/REST interface, per the competition rules.
