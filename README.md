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

## Files

| Path | What it is |
|---|---|
| `recall/store.py` | SQLite memory store (memories / learnings / traces / sessions) + deterministic retrieval |
| `recall/agent.py` | Session logic: brief, remember, recall, decide, bug, ask, promote |
| `recall/cli.py` | Command-line interface |
| `recall/meko_adapter.py` | Meko client (REST + MCP, fail-soft to local store) — VERIFIED LIVE 6 Des 2026 |
| `tests/test_meko_live.py` | 10 live checks vs a real Meko server (save → search → recall, promote, datapack create/delete) |
| `meko-install/` | Meko installer + checksums (official release 1.20261126.1) |
| `demo/demo.py` | Two-session end-to-end proof |
| `tests/test_memory.py` | 11 unit checks (stdlib only) |
| `RESEARCH.md` | Competition rules + Meko research + blocker note |
| `STATUS.md` | Build status and next steps |

## AI use disclosure

Built with AI assistance (Muse). All code in `recall/` is original
work written for this entry; Meko is used only as the context layer
via its public MCP/REST interface, per the competition rules.
