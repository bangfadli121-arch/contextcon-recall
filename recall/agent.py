"""Recall agent: a coding agent that remembers a project across sessions.

Every session starts by loading the project's memory brief (decisions,
open bugs, preferences, learnings) so a fresh session never starts from
zero. Everything the agent learns is stored as a memory with a decision
trace citing the memories it was based on — the same shape Meko keeps
(memories / collective learnings / traces), so the local store and the
Meko datapack stay interchangeable.
"""
import os

from .meko_adapter import MekoClient, MekoUnavailable
from .store import Store

KINDS = ("fact", "decision", "bug", "preference", "file-note")


class RecallAgent:
    def __init__(self, project, root, meko=None):
        self.project = project
        self.root = root
        os.makedirs(root, exist_ok=True)
        self.store = Store(os.path.join(root, "memory.db"))
        self.meko = meko if meko is not None else MekoClient(datapack=project)
        self.session_name = ""
        self.session_id = None

    def close(self):
        self.store.close()

    # ---- sessions ----
    def start_session(self, name):
        self.session_name = name
        self.session_id = self.store.start_session(self.project, name)
        stats = self.store.stats(self.project)
        brief = ["== session brief: project '%s' ==" % self.project]
        brief.append("memories: %d total (%d promoted to collective), %d recalls so far"
                     % (stats["total_memories"], stats["promoted"], stats["total_recalls"]))
        if stats["by_kind"]:
            brief.append("by kind: " + ", ".join("%s=%d" % kv for kv in sorted(stats["by_kind"].items())))
        decisions = self.store.list_recent(self.project, limit=3, kind="decision")
        if decisions:
            brief.append("-- recent decisions --")
            for m in decisions:
                brief.append("[#%d] %s" % (m["id"], m["text"]))
        bugs = self.store.list_recent(self.project, limit=3, kind="bug")
        if bugs:
            brief.append("-- known bugs + fixes --")
            for m in bugs:
                brief.append("[#%d] %s" % (m["id"], m["text"]))
        prefs = self.store.list_recent(self.project, limit=5, kind="preference")
        if prefs:
            brief.append("-- preferences --")
            for m in prefs:
                brief.append("[#%d] %s" % (m["id"], m["text"]))
        learnings = self.store.learnings(self.project, limit=5)
        if learnings:
            brief.append("-- collective learnings (shared) --")
            for m in learnings:
                brief.append("[#%d] %s" % (m["id"], m["text"]))
        probe = self.meko.probe()
        brief.append("meko: %s" % ("live" if probe["live"] else "not reachable (%s) — local store active" % probe["detail"]))
        text = "\n".join(brief)
        self.store.log_trace(self.project, "session-start",
                             "session '%s' started; brief loaded with %d memories"
                             % (name, stats["total_memories"]), session=name)
        return text

    def end_session(self, summary=""):
        if self.session_id:
            self.store.end_session(self.session_id, summary)
            self.store.log_trace(self.project, "session-end",
                                 "session '%s' ended: %s" % (self.session_name, summary),
                                 session=self.session_name)

    # ---- memory ops ----
    def _mirror_save(self, mem_id, kind, text, tags=""):
        """Mirror one local memory to the Meko datapack (best-effort,
        fail-soft). Returns the Meko UUID or '' — never raises."""
        try:
            saved = self.meko.save_memory(
                text, {"kind": kind, "tags": tags, "local_id": mem_id})
            meko_id = (saved or {}).get("id") or ""
            if meko_id:
                self.store.set_meko_id(mem_id, meko_id)
            return meko_id
        except MekoUnavailable:
            return ""

    def remember(self, kind, text, tags=""):
        if kind not in KINDS:
            raise ValueError("kind must be one of %s" % (KINDS,))
        mem_id = self.store.save_memory(self.project, kind, text, tags=tags,
                                        session=self.session_name)
        self.store.log_trace(self.project, "remember",
                             "saved #%d (%s): %s" % (mem_id, kind, text[:120]),
                             session=self.session_name)
        self._mirror_save(mem_id, kind, text, tags)
        return mem_id

    def recall(self, query, limit=5, kinds=None):
        results = self.store.search(self.project, query, limit=limit, kinds=kinds)
        cites = ",".join(str(m["id"]) for m in results)
        self.store.log_trace(self.project, "recall",
                             "query '%s' -> %d memories" % (query, len(results)),
                             session=self.session_name, cites=cites)
        return results

    def decide(self, decision, rationale="", alternatives=""):
        text = decision
        if rationale:
            text += " | why: " + rationale
        if alternatives:
            text += " | considered: " + alternatives
        cites = ""
        basis = self.store.search(self.project, decision, limit=3)
        if basis:
            cites = ",".join(str(m["id"]) for m in basis)
        mem_id = self.store.save_memory(self.project, "decision", text,
                                        session=self.session_name)
        self.store.log_trace(self.project, "decide",
                             "decision #%d: %s" % (mem_id, decision[:120]),
                             session=self.session_name, cites=cites)
        self._mirror_save(mem_id, "decision", text)
        return mem_id, [m["id"] for m in basis]

    def log_bug(self, symptom, fix, files=""):
        text = "BUG: %s | FIX: %s" % (symptom, fix)
        if files:
            text += " | files: " + files
        mem_id = self.store.save_memory(self.project, "bug", text,
                                        tags="bug", session=self.session_name)
        self.store.log_trace(self.project, "bugfix",
                             "bug #%d logged: %s" % (mem_id, symptom[:100]),
                             session=self.session_name)
        self._mirror_save(mem_id, "bug", text, tags="bug")
        return mem_id

    def promote(self, mem_id):
        """Promote locally AND mirror the promotion to Meko.

        The Meko mirror is best-effort and never breaks the local
        promote: if Meko is unreachable, the local promotion still
        stands and the trace says so. If the memory has no meko_id
        yet (saved while Meko was down, or predates the meko_id
        column), it is mirrored to Meko first, then promoted there.
        """
        m = self.store.promote(mem_id)
        if m:
            mirror = "local only"
            try:
                meko_id = m.get("meko_id") or ""
                if not meko_id:
                    saved = self.meko.save_memory(
                        m["text"],
                        {"kind": m["kind"], "tags": m["tags"], "local_id": mem_id})
                    meko_id = (saved or {}).get("id") or ""
                    if meko_id:
                        self.store.set_meko_id(mem_id, meko_id)
                if meko_id:
                    res = self.meko.promote_memory(meko_id)
                    updated = (res or {}).get("updated_ids") or []
                    inserted = (res or {}).get("inserted_ids") or []
                    if meko_id in updated or meko_id in inserted:
                        mirror = "mirrored to Meko (promoted)"
                    else:
                        mirror = "Meko promote returned %s" % (res,)
            except MekoUnavailable as e:
                mirror = "Meko unreachable (%s) — local only" % e
            self.store.log_trace(self.project, "promote",
                                 "memory #%d promoted to collective memory (%s)"
                                 % (mem_id, mirror),
                                 session=self.session_name)
        return m

    def ask(self, question):
        """Answer from recalled context. No LLM call: returns a context
        brief + the memories it is based on, with citations. (An LLM can
        be layered on top of this brief; the brief is the honest core.)"""
        results = self.recall(question, limit=5)
        lines = ["== context brief for: %s ==" % question]
        if not results:
            lines.append("No relevant project memory found. This question starts from zero — "
                         "consider saving the answer as a memory when it is resolved.")
        for m in results:
            lines.append("[#%d | %s | recalled %dx] %s"
                         % (m["id"], m["kind"], m["recall_count"], m["text"]))
        lines.append("--")
        lines.append("Basis: %d memor%s cited above. If this brief is wrong, correct it "
                     "and save the correction with `remember`." % (
                         len(results), "y" if len(results) == 1 else "ies"))
        self.store.log_trace(self.project, "ask", "asked: %s" % question[:120],
                             session=self.session_name,
                             cites=",".join(str(m["id"]) for m in results))
        return "\n".join(lines)
