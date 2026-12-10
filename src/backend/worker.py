"""Durable analysis queue and reviewed-source publication."""
import logging
import os
from threading import Event, Thread
from time import time

from .analysis import InvalidOutput, PROMPT_VERSION, Unavailable, handoff, plan, recommendation
from .contract import now, uid
from .workflow import add_handoff, current_snapshot, event, reviewed_source, save, seedDemoTickets, sources_at

LOG = logging.getLogger(__name__)


class Worker:
    def __init__(self, store, knowledge, generator, freeze_index):
        self.store = store
        self.knowledge = knowledge
        self.generator = generator
        self.freeze_index = freeze_index
        self.stop = Event()
        self.wake = Event()
        self.ready = Event()
        self.thread = Thread(target=self.run, daemon=True, name="ticket-worker")

    def run(self):
        initialized = False
        while not self.stop.is_set():
            try:
                if not initialized:
                    self.store.initialize()
                    self.knowledge.initialize()
                    if os.getenv("SEED_DEMO_TICKETS") == "1":
                        with self.store.transaction(write=True) as db:
                            seedDemoTickets(db)
                    initialized = True
                self.sync_index()
                self.ready.set()
                if self.process_one():
                    continue
                if not self.freeze_index:
                    self.publish_one()
            except Exception as error:
                self.ready.clear()
                LOG.error("Background worker retrying after %s.", type(error).__name__)
                self.stop.wait(2)
            self.wake.wait(1)
            self.wake.clear()

    def sync_index(self):
        with self.store.transaction() as db:
            version = current_snapshot(db)
            if self.knowledge.index_version == version:
                return
            sources = sources_at(db, version)
        self.knowledge.load_index(version, sources.values())

    def process_one(self):
        version = self.knowledge.index_version
        with self.store.transaction() as db:
            available = any(job["lease"] < time() for job in db.all("job"))
        if not available:
            return False
        with self.store.transaction(write=True) as db:
            if current_snapshot(db) != version:
                return False
            jobs = [job for job in db.all("job") if job["lease"] < time()]
            if not jobs:
                return False
            job = min(jobs, key=lambda item: (item["received_at"], item["id"]))
            claim = uid("claim")
            job.update(claim=claim, lease=time() + 180)
            db.put("job", job["id"], job)
            case = db.get("ticket", job["id"])
            if case["run"]["status"] == "queued":
                case["run"]["status"] = "running"
                event(case, "run_started")
                save(db, case)
        try:
            self.analyze(job["id"], claim, case, version)
        except Exception as error:
            LOG.error("Ticket analysis failed (%s).", type(error).__name__)
            with self.store.transaction(write=True) as db:
                case = self.claimed(db, job["id"], claim)
                if case:
                    case["run"].update(status="failed", completed_at=now(), error=dict(
                        code="RUN_FAILED", message="Analysis could not complete.",
                        fields=[], retryable=False,
                    ))
                    event(case, "run_failed", outcome="ANALYSIS_FAILED")
                    self.finish(db, case)
        return True

    def claimed(self, db, ticket_id, claim):
        job = db.get("job", ticket_id)
        return db.get("ticket", ticket_id) if job and job["claim"] == claim else None

    def finish(self, db, case):
        save(db, case)
        db.execute("DELETE FROM records WHERE kind=? AND id=?", "job", case["ticket"]["ticket_id"])

    def analyze(self, ticket_id, claim, case, version):
        ticket = case["ticket"]
        reserved = case.get("attempt")
        if reserved:
            classification, candidates = reserved["classification"], reserved["candidates"]
            version = case["configuration"]["index_version"]
            reason = "GENERATION_UNAVAILABLE"
        else:
            classification, trace, candidates, reason, applicable = plan(
                ticket, self.knowledge, self.knowledge.index,
            )
            with self.store.transaction(write=True) as db:
                case = self.claimed(db, ticket_id, claim)
                if not case:
                    return
                # Requeue if a reviewed source was withdrawn while retrieval was running.
                if current_snapshot(db) != version:
                    job = db.get("job", ticket_id)
                    job.update(claim=None, lease=0)
                    db.put("job", ticket_id, job)
                    return
                case["configuration"] = dict(
                    dataset_version="1.0.0", classifier_version="tfidf-logistic-v1",
                    embedding_model_revision=self.knowledge.embedding_version, index_version=version,
                    generation_model=self.generator.name, prompt_version=PROMPT_VERSION,
                    rrf_c=60, vector_top_k=10, keyword_top_k=10,
                )
                case["retrieval_trace"] = trace
                event(case, "classified")
                event(case, "retrieved")
                event(case, "gate_decided", outcome=reason or "APPLICABLE")
                if not reason:
                    case["attempt"] = dict(classification=classification, candidates=candidates)
                    event(case, "generation_started")
                save(db, case)

        result = None
        if not reason:
            try:
                result = recommendation(ticket, self.generator, applicable)
            except InvalidOutput:
                reason = "VALIDATION_FAIL"
            except Unavailable:
                reason = "GENERATION_UNAVAILABLE"

        with self.store.transaction(write=True) as db:
            case = self.claimed(db, ticket_id, claim)
            if not case:
                return
            if case.get("attempt"):
                event(case, "generation_completed", outcome=reason or "OK")
                if reason != "GENERATION_UNAVAILABLE":
                    event(case, "validation_completed", outcome=reason or "VALID")
            if reason:
                value = handoff(reason, ticket, candidates, case["actions"])
                add_handoff(case, value)
                result = dict(status="escalated", handoff=value)
            case["run"].update(**result, classification=classification, candidates=candidates,
                               index_version=version, completed_at=now())
            self.finish(db, case)

    def publish_one(self):
        with self.store.transaction() as db:
            pending = [(r, c) for c in db.all("ticket") for r in c["reviews"]
                       if r["index_publication"] == "pending"]
            if not pending:
                return
            review, case = min(pending, key=lambda pair: (pair[0]["created_at"], pair[0]["review_id"]))
            old_version = current_snapshot(db)
            overlay = db.get("snapshot", old_version)
            source = reviewed_source(case, review)
            overlay[source["source_id"]] = source
            sources = {s["source_id"]: s for s in db.all("seed")}
            sources.update(overlay)
        version = uid("index")
        self.knowledge.load_index(version, sources.values())
        with self.store.transaction(write=True) as db:
            case = db.get("ticket", source["source_id"])
            review = next(r for r in case["reviews"] if r["review_id"] == review["review_id"])
            if current_snapshot(db) != old_version or review["index_publication"] != "pending":
                return
            db.put("snapshot", version, overlay)
            db.put("meta", "active", version)
            review.update(index_publication="published", published_index_version=version)
            event(case, "source_published", outcome=version)
            save(db, case)
