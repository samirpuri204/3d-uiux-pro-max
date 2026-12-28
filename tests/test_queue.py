"""Resumable queue: state machine, backoff, dedupe, restart recovery."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.queue import WorkQueue, enqueue_pending  # noqa: E402
from engine.store import ReferenceStore  # noqa: E402


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


def make(tmp_path, clock, **kw):
    return WorkQueue(tmp_path / "jobs.json", now=clock, **kw)


def test_enqueue_dedupes_active_jobs(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    r1 = q.enqueue(["a", "b"])
    assert r1["added_count"] == 2
    r2 = q.enqueue(["b", "c"])
    assert r2["added_count"] == 1 and r2["skipped"] == ["b"]


def test_claim_marks_running_and_increments_attempts(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["a"])
    jobs = q.claim(1)
    assert jobs[0]["state"] == "running" and jobs[0]["attempts"] == 1
    assert q.claim(1) == []          # nothing else due


def test_claim_is_priority_ordered(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["low"], priority=0)
    q.enqueue(["high"], priority=5)
    assert q.claim(1)[0]["ref_id"] == "high"


def test_one_inflight_job_per_domain(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["a1", "a2", "b1"], domain_of=lambda r: r[0])
    claimed = q.claim(3)
    domains = [j["domain"] for j in claimed]
    assert len(domains) == len(set(domains)) == 2


def test_failure_backoff_and_recovery(tmp_path):
    c = Clock(); q = make(tmp_path, c, backoff=60.0)
    q.enqueue(["a"])
    job = q.claim(1)[0]
    q.finish(job["job_id"], False, "timeout")
    assert q.jobs[job["job_id"]]["state"] == "failed"
    assert q.jobs[job["job_id"]]["next_run_at"] == c.t + 60
    assert q.claim(1) == []                    # not due yet
    c.advance(61)
    assert len(q.claim(1)) == 1                # due again, attempts == 2


def test_max_attempts_goes_dead(tmp_path):
    c = Clock(); q = make(tmp_path, c, backoff=1.0)
    q.enqueue(["a"])
    for _ in range(3):
        job = q.claim(1)[0]
        q.finish(job["job_id"], False, "boom")
        c.advance(120)
    assert q.jobs[job["job_id"]]["state"] == "dead"
    assert q.jobs[job["job_id"]]["attempts"] == 3
    assert q.claim(1) == []


def test_success_clears_error(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["a"])
    job = q.claim(1)[0]
    q.finish(job["job_id"], True)
    assert q.jobs[job["job_id"]]["state"] == "done"
    assert q.jobs[job["job_id"]]["last_error"] is None


def test_retry_and_skip(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["a"])
    job = q.claim(1)[0]
    q.finish(job["job_id"], False, "x")
    q.retry(job["job_id"])
    assert q.jobs[job["job_id"]]["state"] == "queued"
    assert q.jobs[job["job_id"]]["attempts"] == 0
    q.skip(job["job_id"])
    assert q.jobs[job["job_id"]]["state"] == "skipped"


def test_state_survives_restart(tmp_path):
    c = Clock()
    q = make(tmp_path, c)
    q.enqueue(["a", "b"])
    q.claim(1)
    q2 = WorkQueue(tmp_path / "jobs.json", now=c)
    assert q2.stats()["total"] == 2
    assert q2.stats()["by_state"].get("running") == 1
    assert q2.stats()["by_state"].get("queued") == 1


def test_enqueue_pending_prioritises_websites_with_descriptions(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    res = enqueue_pending(ReferenceStore(), limit=5, queue=q)
    assert res["added_count"] == 5
    jobs = [q.jobs[j] for j in res["added"]]
    recs = {r["id"]: r for r in ReferenceStore().all()}
    assert all(recs[j["ref_id"]].get("description") for j in jobs)


def test_corrupt_queue_file_is_tolerated(tmp_path):
    p = tmp_path / "jobs.json"
    p.write_text("{not json")
    q = WorkQueue(p)
    assert q.stats()["total"] == 0


def test_stale_running_jobs_are_recovered(tmp_path):
    """A killed worker must not strand jobs in `running` forever."""
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["a"])
    job = q.claim(1)[0]
    assert job["state"] == "running"
    assert q.recover_stale(timeout_seconds=600) == []          # still fresh
    c.advance(601)
    assert q.recover_stale(timeout_seconds=600) == [job["job_id"]]
    rec = q.jobs[job["job_id"]]
    assert rec["state"] == "failed"
    assert "worker died" in rec["last_error"]
    assert q.claim(1)  # immediately claimable again


def test_claim_auto_recovers_stale_jobs(tmp_path):
    c = Clock(); q = make(tmp_path, c)
    q.enqueue(["a"])
    q.claim(1)
    c.advance(700)
    q2 = WorkQueue(tmp_path / "jobs.json", now=c)
    assert len(q2.claim(1)) == 1          # claim() calls recover_stale first


def test_analyze_has_no_sigalrm_watchdog():
    """Regression: SIGALRM fired inside Playwright's asyncio loop and killed the batch."""
    src = (Path(__file__).resolve().parents[1] / "engine" / "analyze.py").read_text()
    assert "signal.setitimer" not in src and "signal.signal(" not in src
