"""recall — coding agent with project memory (ContextCon entry).

Memory layer implementing Meko's semantics locally (stdlib only):
- datapack: one per project (a directory with memory.db)
- memories: per-agent facts/decisions/bugs/preferences, with recall tracking
- learnings: memories promoted to collective (shared) memory
- traces: decision/action audit trail citing the memories used

When a live Meko server is reachable, MekoClient (meko_adapter.py) mirrors
writes/reads there; the local store is always the fallback so the agent
works fully offline.
"""
import re
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project TEXT NOT NULL,
    kind TEXT NOT NULL,          -- fact | decision | bug | preference | file-note
    text TEXT NOT NULL,
    tags TEXT DEFAULT '',        -- comma-separated
    source_session TEXT DEFAULT '',
    confidence REAL DEFAULT 1.0,
    created_at INTEGER NOT NULL,
    last_recalled_at INTEGER DEFAULT 0,
    recall_count INTEGER DEFAULT 0,
    promoted INTEGER DEFAULT 0,  -- 1 = promoted to collective memory (learning)
    meko_id TEXT DEFAULT ''      -- Meko memory UUID from save_memory ('' = not mirrored yet)
);
CREATE TABLE IF NOT EXISTS traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project TEXT NOT NULL,
    session TEXT DEFAULT '',
    action TEXT NOT NULL,        -- e.g. decide | ask | recall | remember | bugfix
    detail TEXT NOT NULL,
    cites TEXT DEFAULT '',       -- comma-separated memory ids used as basis
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project TEXT NOT NULL,
    name TEXT NOT NULL,
    started_at INTEGER NOT NULL,
    ended_at INTEGER DEFAULT 0,
    summary TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_mem_project ON memories(project);
CREATE INDEX IF NOT EXISTS idx_mem_kind ON memories(kind);
"""

_STOP = set("the a an and or of to in on for with is are was were be by at as it its this that from into about over under after before between".split())


def _tokens(text):
    toks = [t for t in re.split(r"[^a-z0-9_]+", text.lower()) if t and t not in _STOP]
    return set(toks)


class Store:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.executescript(SCHEMA)
        # Safe migration for DBs created before meko_id existed:
        # ALTER TABLE appends the column last, matching _row_to_mem order.
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(memories)")]
        if "meko_id" not in cols:
            self.conn.execute("ALTER TABLE memories ADD COLUMN meko_id TEXT DEFAULT ''")
        self.conn.commit()

    def close(self):
        self.conn.close()

    # ---- memories ----
    def save_memory(self, project, kind, text, tags="", session="", confidence=1.0):
        now = int(time.time())
        cur = self.conn.execute(
            "INSERT INTO memories (project, kind, text, tags, source_session, confidence, created_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (project, kind, text, tags, session, confidence, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def set_meko_id(self, mem_id, meko_id):
        """Record the Meko memory UUID for a local memory, so promote()
        can mirror to the same Meko memory instead of creating a copy."""
        self.conn.execute("UPDATE memories SET meko_id=? WHERE id=?",
                          (meko_id or "", mem_id))
        self.conn.commit()

    def get_memory(self, mem_id):
        row = self.conn.execute("SELECT * FROM memories WHERE id=?", (mem_id,)).fetchone()
        return _row_to_mem(row) if row else None

    def search(self, project, query, limit=5, kinds=None, promoted_only=False):
        """Deterministic keyword retrieval: token overlap + tag bonus + recency."""
        qtok = _tokens(query)
        sql = "SELECT * FROM memories WHERE project=?"
        params = [project]
        if kinds:
            sql += " AND kind IN (%s)" % ",".join("?" * len(kinds))
            params += list(kinds)
        if promoted_only:
            sql += " AND promoted=1"
        rows = self.conn.execute(sql, params).fetchall()
        scored = []
        now = int(time.time())
        for row in rows:
            m = _row_to_mem(row)
            mtok = _tokens(m["text"] + " " + m["tags"])
            overlap = len(qtok & mtok)
            if not qtok:
                overlap = 1  # empty query: rank by recency
            tag_bonus = 2 if any(t.strip() in query.lower() for t in m["tags"].split(",") if t.strip()) else 0
            recency = 1.0 / (1.0 + (now - m["created_at"]) / 86400.0)
            score = overlap * 10 + tag_bonus + recency + min(m["recall_count"], 5) * 0.1
            if overlap or not qtok:
                scored.append((score, m))
        scored.sort(key=lambda s: -s[0])
        out = [m for _, m in scored[:limit]]
        if out:
            ids = ",".join(str(m["id"]) for m in out)
            self.conn.execute(
                "UPDATE memories SET recall_count = recall_count + 1, last_recalled_at = ?"
                " WHERE id IN (%s)" % ids, (now,),
            )
            self.conn.commit()
            for m in out:  # reflect the increment in the returned rows
                m["recall_count"] += 1
                m["last_recalled_at"] = now
        return out

    def list_recent(self, project, limit=10, kind=None):
        sql = "SELECT * FROM memories WHERE project=?"
        params = [project]
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
        params.append(limit)
        return [_row_to_mem(r) for r in self.conn.execute(sql, params).fetchall()]

    def promote(self, mem_id):
        self.conn.execute("UPDATE memories SET promoted=1 WHERE id=?", (mem_id,))
        self.conn.commit()
        return self.get_memory(mem_id)

    def learnings(self, project, limit=20):
        return [_row_to_mem(r) for r in self.conn.execute(
            "SELECT * FROM memories WHERE project=? AND promoted=1 ORDER BY created_at DESC LIMIT ?",
            (project, limit)).fetchall()]

    def stats(self, project):
        row = self.conn.execute(
            "SELECT COUNT(*), SUM(promoted), SUM(recall_count) FROM memories WHERE project=?",
            (project,)).fetchone()
        kinds = self.conn.execute(
            "SELECT kind, COUNT(*) FROM memories WHERE project=? GROUP BY kind",
            (project,)).fetchall()
        return {
            "total_memories": row[0] or 0,
            "promoted": row[1] or 0,
            "total_recalls": row[2] or 0,
            "by_kind": dict(kinds),
        }

    # ---- traces ----
    def log_trace(self, project, action, detail, session="", cites=""):
        now = int(time.time())
        cur = self.conn.execute(
            "INSERT INTO traces (project, session, action, detail, cites, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (project, session, action, detail, cites, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_traces(self, project, limit=20):
        return [_row_to_trace(r) for r in self.conn.execute(
            "SELECT * FROM traces WHERE project=? ORDER BY created_at DESC, id DESC LIMIT ?",
            (project, limit)).fetchall()]

    # ---- sessions ----
    def start_session(self, project, name):
        now = int(time.time())
        cur = self.conn.execute(
            "INSERT INTO sessions (project, name, started_at) VALUES (?,?,?)",
            (project, name, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def end_session(self, session_id, summary=""):
        self.conn.execute(
            "UPDATE sessions SET ended_at=?, summary=? WHERE id=?",
            (int(time.time()), summary, session_id),
        )
        self.conn.commit()


def _row_to_mem(row):
    keys = ["id", "project", "kind", "text", "tags", "source_session", "confidence",
            "created_at", "last_recalled_at", "recall_count", "promoted", "meko_id"]
    return dict(zip(keys, row))


def _row_to_trace(row):
    keys = ["id", "project", "session", "action", "detail", "cites", "created_at"]
    return dict(zip(keys, row))
