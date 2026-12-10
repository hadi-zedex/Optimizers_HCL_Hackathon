from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.backend.analysis import Generator
from src.backend.contract import SPEC, timestamp, validate
from src.backend.knowledge import gate
from src.backend.main import create_app
from src.backend.store import Store

MATCH = {
    "title": "Finance App login sends me back to sign-in",
    "description": "Login loops after entering my password on version 5.2. FIN-SESSION-12. Contact help@example.org.",
    "application": "Finance App", "app_version": "5.2", "environment": "Production",
    "impact": "high", "urgency": "medium", "service": "Finance Support",
}
NO_MATCH = {"title": "Broken monitor stand", "description": "The monitor tilts left after a bracket snapped."}


def url(path):
    return "/api/v1" + path


def unpack(response, status, schema):
    assert response.status_code == status, response.text
    value = response.json()
    validate({"$ref": f"#/components/schemas/{schema}"}, value)
    return value


def post(client, path, body, key=None):
    return client.post(url(path), json=body, headers={"Idempotency-Key": key or uuid4().hex})


def wait_for(fetch, predicate, seconds=15):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        result = fetch()
        if predicate(result):
            return result
        sleep(0.05)
    pytest.fail(f"API did not reach expected state: {result.text}")


def ready(client):
    result = wait_for(lambda: client.get("/readyz"), lambda response: response.status_code == 200)
    return unpack(result, 200, "Readiness")


def submit(client, body, key=None):
    result = post(client, "/tickets", body, key)
    accepted = unpack(result, 202, "AcceptedTicket")
    assert result.headers["location"] == accepted["run_url"]
    return accepted


def result(client, accepted, schema):
    response = wait_for(lambda: client.get(accepted["run_url"]), lambda r:
                        r.status_code == 200 and r.json()["status"] not in ("queued", "running"))
    return unpack(response, 200, schema)


@pytest.fixture
def db_url(tmp_path):
    return f"sqlite:///{tmp_path / 'tickets.db'}"


@pytest.fixture
def client(db_url):
    with TestClient(create_app(db_url, generator=Generator("verbatim", None), retrieval_mode="tfidf",
                               freeze_index=False)) as api:
        ready(api)
        yield api


def test_contract_and_validation(client):
    registered = {(route.path, method.lower()) for route in client.app.routes
                  for method in getattr(route, "methods", set())}
    assert {(path, method) for path, methods in SPEC["paths"].items() for method in methods} <= registered
    assert client.get("/openapi.json").json() == SPEC
    unpack(client.get("/healthz"), 200, "Health")
    bad = unpack(client.post(url("/tickets"), json=MATCH), 422, "Error")
    assert bad["error"]["fields"][0]["field"] == "Idempotency-Key"
    bad = unpack(post(client, "/tickets", {"title": "  ", "unexpected": 17}), 422, "Error")
    assert {field["field"] for field in bad["error"]["fields"]} == {"title", "description", "unexpected"}
    unpack(post(client, "/tickets", {**MATCH, "created_at": "2099-02-03T10:00:00Z"}), 422, "Error")
    unpack(client.get(url("/sources"), params={"limit": 101}), 422, "Error")
    unpack(client.get(url("/metrics"), params={"created_from": "2025-01-02T00:00:00Z",
                                              "created_to": "2025-01-01T00:00:00Z"}), 422, "Error")
    unpack(client.get(url("/sources/missing")), 404, "Error")


def test_concurrent_replay_and_search(client):
    with ThreadPoolExecutor(max_workers=4) as pool:
        outputs = list(pool.map(lambda _: submit(client, MATCH, "same-action"), range(4)))
    assert all(item == outputs[0] for item in outputs)
    conflicting = unpack(post(client, "/tickets", NO_MATCH, "same-action"), 409, "Error")
    assert conflicting["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    submission = submit(client, {**MATCH, "title": " " + MATCH["title"], "symptoms": []}, "same-action")
    assert submission == outputs[0]
    search = unpack(client.get(url("/sources"), params={"q": "FIN-SESSION-12", "application": "finance app",
                                                        "status": "APPROVED", "limit": 1}), 200, "SourcePage")
    assert search["total"] >= 1
    assert search["items"][0]["source_type"] == "knowledge_article"
    assert unpack(client.get(url("/sources"), params={"offset": 9999}), 200, "SourcePage")["items"] == []
    assert unpack(client.get(url("/metrics")), 200, "Metrics")["tickets_received"] == 1


def test_recommendation_lifecycle_and_review(client):
    accepted = submit(client, MATCH)
    run = result(client, accepted, "RecommendedRun")
    assert run["recommendation_at"] is None
    assert run["classification"]["priority"] == "P2"
    run_path, ticket_path = accepted["run_url"], url(f"/tickets/{accepted['ticket_id']}")
    suggestion = run["suggestions"][0]
    step = suggestion["steps"][0]
    citation = step["citations"][0]
    assert citation["source_id"] in [candidate["source_id"] for candidate in run["candidates"]]
    evidence = unpack(client.get(url(f"/sources/{citation['source_id']}"),
                                 params={"index_version": run["index_version"]}), 200, "SourceDetail")
    assert step["instruction"] == citation["excerpt"]
    assert citation["excerpt"] in evidence["procedure"]
    receipt = unpack(client.put(run_path + "/display"), 200, "DisplayReceipt")
    assert unpack(client.put(run_path + "/display"), 200, "DisplayReceipt") == receipt

    feedback = {"actor_label": "Analyst One", "target_type": "suggestion",
                "target_id": suggestion["suggestion_id"], "label": "useful"}
    path = f"/runs/{run['run_id']}/feedback"
    assert unpack(post(client, path, feedback, "feedback-one"), 201, "Feedback") == unpack(
        post(client, path, feedback, "feedback-one"), 201, "Feedback")
    path = f"/tickets/{accepted['ticket_id']}"
    action = {"actor_label": "Analyst One", "description": step["instruction"], "outcome": "Sign-in worked.",
              "run_id": run["run_id"], "suggestion_id": suggestion["suggestion_id"], "step_id": step["step_id"]}
    unpack(post(client, path + "/actions", {**action, "step_id": "wrong"}), 422, "Error")
    unpack(post(client, path + "/actions", action), 201, "Action")
    resolution = {"actor_label": "Analyst One", "decision": "resolved"}
    closed = unpack(post(client, path + "/resolution", resolution, "resolution-one"), 200, "Ticket")
    assert closed["status"] == "resolved"
    assert unpack(post(client, path + "/resolution", resolution, "resolution-one"), 200, "Ticket") == closed
    review = unpack(client.get(url("/reviews")), 200, "ReviewPage")["items"][0]
    review_path = url(f"/reviews/{review['review_id']}")
    decision = {"reviewer_label": " analyst one ", "decision": "approved", "note": "Fix confirmed."}
    unpack(client.put(review_path + "/decision", json=decision), 409, "Error")
    decision["reviewer_label"] = "Reviewer Two"
    unpack(client.put(review_path + "/decision", json=decision), 200, "Review")
    approved = unpack(wait_for(lambda: client.get(review_path), lambda r:
                               r.status_code == 200 and r.json()["index_publication"] == "published"),
                      200, "Review")
    reviewed_path = url(f"/sources/{accepted['ticket_id']}")
    assert unpack(client.get(reviewed_path), 200, "SourceDetail")["source_type"] == "reviewed_ticket"
    reopened = unpack(post(client, path + "/reopen", {"actor_label": "Analyst One", "reason": "Issue returned."}),
                      200, "Ticket")
    assert reopened["status"] == "reopened" and reopened["resolved_at"] == closed["resolved_at"]
    ready(client)
    unpack(client.get(reviewed_path), 404, "Error")
    unpack(client.get(reviewed_path, params={"index_version": approved["published_index_version"]}),
           200, "SourceDetail")
    assert unpack(client.get(ticket_path), 200, "Ticket") == reopened
    metrics = unpack(client.get(url("/metrics")), 200, "Metrics")
    assert metrics["first_touch_resolved"] == metrics["reopened_tickets"] == metrics["recommendations_displayed"] == 1
    audit = unpack(client.get(run_path + "/audit"), 200, "RunAudit")
    assert len(audit["feedback"]) == 1
    assert sum(item["type"] == "generation_started" for item in audit["events"]) == 1
    exported = post(client, f"/runs/{run['run_id']}/exports", {"operator_label": "Reviewer Two"})
    export = unpack(exported, 201, "AuditExport")
    assert export["audit"]["events"][-1]["type"] == "exported"
    assert "help@example.org" not in exported.text
    assert "[email]" in export["audit"]["ticket"]["description"]


@pytest.mark.parametrize("body,expected", [
    (NO_MATCH, "NO_EVIDENCE"),
    ({**MATCH, "app_version": None}, "AMBIGUOUS"),
    ({**MATCH, "app_version": "0.1"}, "NO_EVIDENCE"),
])
def test_handoff_then_resolution(client, body, expected):
    accepted = submit(client, body)
    run = result(client, accepted, "EscalatedRun")
    assert run["handoff"]["reason_code"] == expected
    assert "suggestions" not in run
    if not body.get("urgency"):
        assert run["classification"]["priority"] == "unknown"
    path = f"/tickets/{accepted['ticket_id']}"
    action = unpack(post(client, path + "/actions", {
        "actor_label": "Analyst", "description": "Checked the installation record.", "outcome": "Escalated to support.",
    }), 201, "Action")
    ticket = unpack(post(client, path + "/resolution", {"actor_label": "Analyst", "decision": "unresolved"}),
                    200, "Ticket")
    assert ticket["latest_handoff"]["attempted_actions"] == [action]
    assert ticket["latest_handoff"]["reason_code"] == "ANALYST_NOT_RESOLVED"
    closed = unpack(post(client, path + "/resolution", {"actor_label": "Analyst", "decision": "resolved"}),
                    200, "Ticket")
    assert closed["status"] == "resolved"
    assert unpack(client.get(accepted["run_url"]), 200, "EscalatedRun") == run
    assert unpack(client.get(url("/metrics")), 200, "Metrics")["first_touch_resolved"] == 0


class BadGenerator(Generator):
    def generate(self, ticket, choices):
        return {**choices[0], "instruction": "Unrelated action that is absent from the citation."}


@pytest.mark.parametrize("generator,reason", [
    (Generator("groq", None), "GENERATION_UNAVAILABLE"),
    (BadGenerator("verbatim", None), "VALIDATION_FAIL"),
])
def test_provider_outcomes(db_url, generator, reason):
    with TestClient(create_app(db_url, generator=generator, retrieval_mode="tfidf")) as api:
        ready(api)
        assert result(api, submit(api, MATCH), "EscalatedRun")["handoff"]["reason_code"] == reason


def test_restart_recovers_reserved_job_without_calling_provider(db_url):
    with TestClient(create_app(db_url, generator=Generator("verbatim", None), retrieval_mode="tfidf")) as api:
        ready(api)
        submitted = submit(api, MATCH, "retry-after-restart")
        run = result(api, submitted, "RecommendedRun")
    store = Store(db_url)
    with store.transaction(write=True) as db:
        ticket_id = submitted["ticket_id"]
        case = db.get("ticket", ticket_id)
        case["run"] = {key: run[key] for key in ("run_id", "ticket_id", "received_at")}
        case["run"]["status"] = "running"
        db.put("ticket", ticket_id, case)
        db.put("job", ticket_id, {"id": ticket_id, "received_at": run["received_at"], "claim": "old", "lease": 0})
    with TestClient(create_app(db_url, generator=BadGenerator("verbatim", None), retrieval_mode="tfidf")) as api:
        ready(api)
        assert submit(api, MATCH, "retry-after-restart") == submitted
        recovered = result(api, submitted, "EscalatedRun")
        assert recovered["handoff"]["reason_code"] == "GENERATION_UNAVAILABLE"
        audit = unpack(api.get(submitted["run_url"] + "/audit"), 200, "RunAudit")
        assert sum(item["type"] == "generation_started" for item in audit["events"]) == 1


def test_shared_queue_previews_without_analysis_and_reuses_run(client):
    queue = unpack(client.get(url("/queue"), params={"q": "Finance App", "status": "awaiting_analysis"}),
                   200, "QueuePage")
    assert any(item["queue_id"] == "demo-finance" and item["ticket_id"] is None for item in queue["items"])
    assert unpack(client.get(url("/metrics")), 200, "Metrics")["tickets_received"] == 0

    path = "/queue/demo-finance/analysis"
    with ThreadPoolExecutor(max_workers=2) as pool:
        submissions = list(pool.map(lambda _: unpack(post(client, path, {}), 202, "AcceptedTicket"), range(2)))
    assert submissions[0] == submissions[1]
    accepted = submissions[0]
    run = result(client, accepted, "RecommendedRun")
    assert run["classification"]["priority"] == "P2"
    assert unpack(client.get(url("/metrics")), 200, "Metrics")["tickets_received"] == 1
    open_queue = unpack(client.get(url("/queue"), params={"status": "open"}), 200, "QueuePage")
    assert [(item["queue_id"], item["ticket_id"]) for item in open_queue["items"]] == [
        ("demo-finance", accepted["ticket_id"]),
    ]
    closed = unpack(post(client, f"/tickets/{accepted['ticket_id']}/resolution",
                        {"actor_label": "Analyst", "decision": "resolved"}), 200, "Ticket")
    assert closed["status"] == "resolved"
    metrics = unpack(client.get(url("/metrics")), 200, "Metrics")
    assert metrics["tickets_with_confirmed_resolution"] == 1
    assert metrics["mttr_seconds"] == (timestamp(closed["resolved_at"]) -
                                       timestamp(closed["created_at"])).total_seconds()


def test_conflicting_procedures_cannot_pass_the_evidence_gate():
    ticket = {
        "title": "Finance App sign-in loop", "description": "Returned to sign-in with FIN-SESSION-12.",
        "application": "Finance App", "app_version": "5.2", "environment": "Production",
    }
    common = {
        "source_type": "knowledge_article", "description": None,
        "prerequisites": ["FIN-SESSION-12"], "application": "Finance App",
        "applicable_versions": ["5.2"], "environment": "Production",
    }
    sources = [
        {**common, "procedure": "1. Clear the saved Finance App session."},
        {**common, "procedure": "1. Keep the current Finance App session and contact its owner."},
    ]
    assert gate(ticket, sources) == ("CONFLICT", [])
