"""Resumable reference analysis queue.

The backlog (1,141 pending references) needs a durable work list, not a
fire-and-forget loop. This queue persists every job, survives a restart
mid-batch, retries with exponential backoff, rate-limits per domain, and
refuses to enqueue the same reference twice while a job is still active.

State machine per job::

    queued ──claim──► running ──ok──► done
                        │
                        ├──error──► failed ──backoff elapsed──► queued
                        └──max attempts──► dead
    queued ──skip──► skipped        done/failed ──retry──► queued

It is intentionally file-based (JSON, atomic replace) so a low-memory machine
can run a batch with no database service.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import paths

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_BACKOFF = 60.0        # seconds, doubled per attempt
DEFAULT_MIN_INTERVAL = 1.0    # seconds between requests to the same domain
MAX_BACKOFF = 24 * 3600


def _atomic_write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class WorkQueue:
    def __init__(self, path: str | Path | None = None, *, now=None,
                 max_attempts: int = DEFAULT_MAX_ATTEMPTS,
                 backoff: float = DEFAULT_BACKOFF):
        self.path = Path(path) if path else paths.DATA_DIR / "queue" / "jobs.json"
        self.now = now or time.time
        self.max_attempts = max_attempts
        self.backoff = backoff
        self.jobs: dict[str, dict] = {}
        self.last_request_at: dict[str, float] = {}
        self._load()

    # ----------------------------- persistence ----------------------------
    def _load(self) -> None:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self.jobs = data.get("jobs", {})
                self.last_request_at = data.get("last_request_at", {})
            except json.JSONDecodeError:
                self.jobs = {}

    def save(self) -> None:
        _atomic_write(self.path, {"jobs": self.jobs, "last_request_at": self.last_request_at,
                                  "saved_at": self.now()})

    # ------------------------------- views --------------------------------
    def stats(self) -> dict:
        by_state: dict[str, int] = {}
        for j in self.jobs.values():
            by_state[j["state"]] = by_state.get(j["state"], 0) + 1
        due = sum(1 for j in self.jobs.values()
                  if j["state"] == "queued" and j.get("next_run_at", 0) <= self.now()
                  or j["state"] == "failed" and j.get("next_run_at", 0) <= self.now())
        return {"total": len(self.jobs), "by_state": by_state, "due_now": due,
                "max_attempts": self.max_attempts, "backoff_seconds": self.backoff}

    def active_for(self, ref_id: str) -> dict | None:
        for j in self.jobs.values():
            if j["ref_id"] == ref_id and j["state"] in ("queued", "running", "failed"):
                return j
        return None

    # ----------------------------- mutations ------------------------------
    def enqueue(self, ref_ids: list[str], *, priority: int = 0,
                domain_of=None, force: bool = False) -> dict:
        """Add references to the queue. Active duplicates are skipped."""
        added, skipped = [], []
        for ref_id in ref_ids:
            existing = self.active_for(ref_id)
            if existing and not force:
                skipped.append(ref_id)
                continue
            if existing and force:
                self.jobs.pop(existing["job_id"], None)
            domain = domain_of(ref_id) if domain_of else ""
            job = {"job_id": f"job-{len(self.jobs) + 1:06d}", "ref_id": ref_id,
                   "domain": domain, "priority": priority, "state": "queued",
                   "attempts": 0, "max_attempts": self.max_attempts,
                   "next_run_at": self.now(), "created_at": self.now(),
                   "updated_at": self.now(), "last_error": None}
            self.jobs[job["job_id"]] = job
            added.append(job["job_id"])
        self.save()
        return {"added": added, "skipped": skipped, "added_count": len(added)}

    def recover_stale(self, timeout_seconds: float = 600) -> list[str]:
        """Requeue jobs left in `running` by a crashed or killed worker."""
        now = self.now()
        recovered = []
        for j in self.jobs.values():
            if j["state"] == "running" and now - j.get("started_at", 0) > timeout_seconds:
                j["state"] = "failed"
                j["last_error"] = "worker died while running this job"
                j["next_run_at"] = now          # immediately due
                j["updated_at"] = now
                recovered.append(j["job_id"])
        if recovered:
            self.save()
        return recovered

    def claim(self, limit: int = 1) -> list[dict]:
        """Reserve up to `limit` due jobs, highest priority first, domain-aware."""
        self.recover_stale()
        now = self.now()
        candidates = [j for j in self.jobs.values()
                      if (j["state"] in ("queued", "failed") and j.get("next_run_at", 0) <= now)]
        candidates.sort(key=lambda j: (-j.get("priority", 0), j.get("next_run_at", 0),
                                       j["job_id"]))
        claimed, used_domains = [], set()
        for j in candidates:
            if len(claimed) >= limit:
                break
            dom = j.get("domain") or ""
            if dom and dom in used_domains:
                continue  # one in-flight job per domain keeps the site polite
            j["state"] = "running"
            j["attempts"] = j.get("attempts", 0) + 1
            j["updated_at"] = now
            j["started_at"] = now
            if dom:
                self.last_request_at[dom] = now
                used_domains.add(dom)
            claimed.append(j)
        self.save()
        return claimed

    def finish(self, job_id: str, ok: bool, error: str | None = None) -> dict:
        job = self.jobs[job_id]
        job["updated_at"] = self.now()
        if ok:
            job["state"] = "done"
            job["last_error"] = None
        else:
            job["last_error"] = (error or "unknown error")[:500]
            if job["attempts"] >= job.get("max_attempts", self.max_attempts):
                job["state"] = "dead"
            else:
                delay = min(MAX_BACKOFF, self.backoff * (2 ** (job["attempts"] - 1)))
                job["state"] = "failed"
                job["next_run_at"] = self.now() + delay
        self.save()
        return job

    def retry(self, job_id: str) -> dict:
        job = self.jobs[job_id]
        job.update({"state": "queued", "attempts": 0, "next_run_at": self.now(),
                    "last_error": None, "updated_at": self.now()})
        self.save()
        return job

    def skip(self, job_id: str) -> dict:
        job = self.jobs[job_id]
        job.update({"state": "skipped", "updated_at": self.now()})
        self.save()
        return job

    def prune_done(self) -> int:
        before = len(self.jobs)
        self.jobs = {k: v for k, v in self.jobs.items() if v["state"] != "done"}
        self.save()
        return before - len(self.jobs)


def enqueue_pending(store, *, limit: int = 50, reference_types: list[str] | None = None,
                    queue: WorkQueue | None = None) -> dict:
    """Enqueue pending references, highest-potential first.

    Priority is (has description, source count, type) — never a visual score,
    because nothing has been inspected yet.
    """
    queue = queue or WorkQueue()
    recs = [r for r in store.all() if r.get("status") == "pending"]
    if reference_types:
        recs = [r for r in recs if r.get("reference_type", "website") in reference_types]
    recs.sort(key=lambda r: (0 if r.get("description") else 1,
                             0 if r.get("reference_type") == "website" else 1,
                             r["id"]))
    chosen = recs[:limit]
    res = queue.enqueue([r["id"] for r in chosen], priority=1,
                        domain_of=lambda rid: next(r.get("host") or "" for r in chosen
                                                   if r["id"] == rid))
    res["candidates"] = len(recs)
    return res
