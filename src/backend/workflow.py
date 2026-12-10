"""Ticket lifecycle, source snapshots, audit, and metrics."""
from collections import Counter
from statistics import mean

from .analysis import handoff
from .contract import APIError, SCHEMAS, in_range, invalid, now, timestamp, uid
from .inbox import demo_inbox
from .knowledge import mask, source_text, tokens

TERMINAL = {"recommended", "escalated", "failed"}


def lookup(db, kind, key):
    result = db.get(kind, key)
    if result is None:
        raise APIError(404, "NOT_FOUND", f"The requested {kind} was not found.")
    return result


def conflict(message):
    return APIError(409, "STATE_CONFLICT", message)


def event(case, kind, actor=None, note=None, outcome=None):
    case["events"].append(dict(event_id=uid("event"), type=kind, recorded_at=now(),
                               actor_label=actor, note=note, outcome_code=outcome))


def save(db, case):
    db.put("ticket", case["ticket"]["ticket_id"], case)


def by_run(db, run_id):
    return lookup(db, "ticket", lookup(db, "run", run_id))


def by_review(db, review_id):
    case = lookup(db, "ticket", lookup(db, "review", review_id))
    return case, next(review for review in case["reviews"] if review["review_id"] == review_id)


def terminal(case):
    if case["run"]["status"] not in TERMINAL:
        raise conflict("Wait for analysis to finish.")


def add_handoff(case, value, actor=None, note=None):
    case["ticket"].update(status="escalated", latest_handoff=value)
    event(case, "escalated", actor, note or value["summary"], value["reason_code"])


def current_snapshot(db):
    return lookup(db, "meta", "active")


def sources_at(db, version):
    overlay = lookup(db, "snapshot", version)
    sources = {s["source_id"]: s for s in db.all("seed")}
    sources.update(overlay)
    return sources


def source_at(db, version, source_id):
    overlay = lookup(db, "snapshot", version)
    return overlay[source_id] if source_id in overlay else lookup(db, "seed", source_id)


def fields(record, schema):
    return {key: record[key] for key in SCHEMAS[schema]["properties"] if key in record}


def page(items, params):
    limit, offset = params.get("limit", 20), params.get("offset", 0)
    return dict(items=items[offset:offset + limit], limit=limit, offset=offset, total=len(items))


def submitTicket(db, path, query, body):
    received = now()
    created = body["created_at"]
    if created and timestamp(created) > timestamp(received):
        raise invalid("created_at", "Creation cannot be later than receipt.")
    ticket_id, run_id = uid("ticket"), uid("run")
    ticket = dict(
        **{key: value for key, value in body.items() if key != "created_at"},
        ticket_id=ticket_id, run_id=run_id, status="open", received_at=received,
        created_at=created or received, resolved_at=None, reopened_at=[], latest_handoff=None,
        confirmed_duplicate_source_id=None,
    )
    case = dict(ticket=ticket, run=dict(run_id=run_id, ticket_id=ticket_id, received_at=received, status="queued"),
                events=[], actions=[], feedback=[], reviews=[], configuration=None, retrieval_trace=[])
    event(case, "ticket_received")
    save(db, case)
    db.put("run", run_id, ticket_id)
    db.put("job", ticket_id, {"id": ticket_id, "received_at": received, "claim": None, "lease": 0})
    return dict(ticket_id=ticket_id, run_id=run_id, run_url=f"/api/v1/runs/{run_id}")


def getQueue(db, path, query, body):
    imported = {entry["queue_id"]: entry["accepted"]["ticket_id"] for entry in db.all("inbox")}
    seeded_ticket_ids = {ticket_id: queue_id for queue_id, ticket_id in imported.items()}
    cases = sorted(db.all("ticket"), key=lambda case: case["ticket"]["received_at"], reverse=True)
    items = [
        queue_item(seeded_ticket_ids.get(ticket["ticket_id"], ticket["ticket_id"]), ticket)
        for ticket in (case["ticket"] for case in cases)
    ]
    items.extend(queue_item(key, intake) for key, intake in demo_inbox().items() if key not in imported)
    q, status = query.get("q", "").casefold(), query.get("status")
    return page([item for item in items
                 if (not status or status == item["status"]) and
                 q in " ".join(item[key] or "" for key in
                               ("queue_id", "title", "description", "application")).casefold()], query)


def queue_item(queue_id, ticket):
    return dict(queue_id=queue_id, ticket_id=ticket.get("ticket_id"),
                status=ticket.get("status", "awaiting_analysis"),
                **{key: ticket.get(key) for key in ("title", "description", "application",
                                                      "app_version", "environment", "exact_error")})


def analyzeQueueTicket(db, path, query, body):
    queue_id = path["queue_id"]
    existing = db.get("inbox", queue_id)
    if existing:
        return existing["accepted"]
    intake = demo_inbox().get(queue_id)
    if intake is None:
        raise APIError(404, "NOT_FOUND", "This incoming ticket was not found.")
    properties = SCHEMAS["TicketSubmission"]["properties"]
    payload = {key: intake.get(key, [] if prop.get("type") == "array" else None)
               for key, prop in properties.items()}
    accepted = submitTicket(db, path, query, payload)
    db.put("inbox", queue_id, {"queue_id": queue_id, "accepted": accepted})
    return accepted


def getTicket(db, path, query, body):
    return lookup(db, "ticket", path["ticket_id"])["ticket"]


def getRun(db, path, query, body):
    return by_run(db, path["run_id"])["run"]


def acknowledgeDisplay(db, path, query, body):
    case = by_run(db, path["run_id"])
    run = case["run"]
    if run["status"] != "recommended":
        raise conflict("Display can only be acknowledged for a recommendation.")
    if not run["recommendation_at"]:
        run["recommendation_at"] = now()
        event(case, "recommendation_displayed")
        save(db, case)
    return fields(run, "DisplayReceipt")


def searchSources(db, path, query, body):
    version = query.get("index_version") or current_snapshot(db)
    search = Counter(tokens(mask(query.get("q", ""))))
    filters = ("source_type", "application", "category", "status", "assignment_group", "environment")
    ranked = []
    for source in sources_at(db, version).values():
        if any(query.get(key) and query[key].casefold() != (source[key] or "").casefold() for key in filters):
            continue
        if not in_range(source["created_at"], query):
            continue
        score = 0
        if search:
            counts = Counter(tokens(source_text(source)))
            score = sum(min(count, counts[token]) for token, count in search.items())
            if not score:
                continue
        date = timestamp(source["created_at"]).timestamp() if source["created_at"] else float("-inf")
        ranked.append((-score, -date, source["source_id"], source))
    result = [fields(item[-1], "SourceSummary") for item in sorted(ranked)]
    return {**page(result, query), "index_version": version}


def getSource(db, path, query, body):
    version = query.get("index_version") or current_snapshot(db)
    source = source_at(db, version, path["source_id"])
    return fields({**source, "index_version": version}, "SourceDetail")


def recordFeedback(db, path, query, body):
    case = by_run(db, path["run_id"])
    terminal(case)
    run = case["run"]
    targets = (("suggestions", "suggestion_id") if body["target_type"] == "suggestion"
               else ("candidates", "source_id"))
    if not any(item[targets[1]] == body["target_id"] for item in run.get(targets[0], [])):
        raise invalid("target_id", "Choose an item shown in this run.")
    feedback = dict(**body, feedback_id=uid("feedback"), run_id=run["run_id"], created_at=now())
    case["feedback"].append(feedback)
    event(case, "feedback_recorded", body["actor_label"], body["note"], body["label"])
    save(db, case)
    return feedback


def setDuplicate(db, path, query, body):
    case = lookup(db, "ticket", path["ticket_id"])
    terminal(case)
    key = body["source_id"]
    if key and not any(c["source_id"] == key and c["source_type"] != "knowledge_article"
                       for c in case["run"].get("candidates", [])):
        raise invalid("source_id", "Choose a ticket candidate shown in this run.")
    if key != case["ticket"]["confirmed_duplicate_source_id"]:
        case["ticket"]["confirmed_duplicate_source_id"] = key
        event(case, "duplicate_updated", body["actor_label"], key)
        save(db, case)
    return case["ticket"]


def recordAction(db, path, query, body):
    case = lookup(db, "ticket", path["ticket_id"])
    if any(body[name] for name in ("run_id", "suggestion_id", "step_id")):
        run = case["run"]
        if not (body["run_id"] == run["run_id"] and any(
            suggestion["suggestion_id"] == body["suggestion_id"] and
            any(step["step_id"] == body["step_id"] for step in suggestion["steps"])
            for suggestion in run.get("suggestions", [])
        )):
            raise invalid("step_id", "Link the run, suggestion, and step from this ticket, or omit all three.")
    if case["ticket"]["status"] == "resolved":
        raise conflict("Reopen the ticket before recording a new attempt.")
    action = dict(**body, action_id=uid("action"), ticket_id=path["ticket_id"], action_tried_at=now())
    case["actions"].append(action)
    event(case, "action_recorded", body["actor_label"], action["action_id"])
    save(db, case)
    return action


def decideResolution(db, path, query, body):
    case = lookup(db, "ticket", path["ticket_id"])
    terminal(case)
    ticket, run = case["ticket"], case["run"]
    if ticket["status"] == "resolved":
        raise conflict("The ticket is already resolved.")
    if body["decision"] == "unresolved":
        value = handoff("ANALYST_NOT_RESOLVED", ticket, run.get("candidates", []), case["actions"])
        add_handoff(case, value, body["actor_label"], body["note"])
    else:
        resolved = now()
        ticket.update(status="resolved", resolved_at=ticket["resolved_at"] or resolved)
        event(case, "resolved", body["actor_label"], body["note"])
        cycle_start = ticket["reopened_at"][-1] if ticket["reopened_at"] else ""
        linked = [a["action_id"] for a in case["actions"] if a["step_id"] and a["action_tried_at"] >= cycle_start]
        if linked:
            review = dict(
                review_id=uid("review"), ticket_id=ticket["ticket_id"], run_id=run["run_id"],
                status="pending", resolver_label=body["actor_label"], reviewer_label=None,
                relevant_action_ids=linked, decision_note=None, created_at=resolved, decided_at=None,
                index_publication="not_applicable", published_index_version=None,
            )
            case["reviews"].append(review)
            db.put("review", review["review_id"], ticket["ticket_id"])
    save(db, case)
    return ticket


def reopenTicket(db, path, query, body):
    case = lookup(db, "ticket", path["ticket_id"])
    ticket = case["ticket"]
    if ticket["status"] != "resolved":
        raise conflict("Only a resolved ticket can be reopened.")
    ticket["status"] = "reopened"
    ticket["reopened_at"].append(now())
    for review in case["reviews"]:
        if review["status"] == "pending" or review["index_publication"] == "pending":
            review.update(status="cancelled", index_publication="not_applicable")
    overlay = lookup(db, "snapshot", current_snapshot(db))
    if ticket["ticket_id"] in overlay:
        del overlay[ticket["ticket_id"]]
        version = uid("index")
        db.put("snapshot", version, overlay)
        db.put("meta", "active", version)
    event(case, "reopened", body["actor_label"], body["reason"])
    save(db, case)
    return ticket


def listReviews(db, path, query, body):
    status = query.get("status", "pending")
    reviews = [r for case in db.all("ticket") for r in case["reviews"] if r["status"] == status]
    return page(sorted(reviews, key=lambda r: (r["created_at"], r["review_id"])), query)


def getReview(db, path, query, body):
    return by_review(db, path["review_id"])[1]


def decideReview(db, path, query, body):
    case, review = by_review(db, path["review_id"])
    reviewer = body["reviewer_label"]
    status = body["decision"]
    if review["status"] != "pending":
        if (review["status"] == status and review["reviewer_label"].casefold() == reviewer.casefold()
                and review["decision_note"] == body["note"]):
            return review
        raise conflict("A different decision cannot replace this review.")
    if reviewer.casefold() == review["resolver_label"].casefold():
        raise conflict("A different analyst must review the resolution.")
    review.update(status=status, reviewer_label=reviewer, decision_note=body["note"], decided_at=now(),
                  index_publication="pending" if status == "approved" else "not_applicable")
    event(case, "review_decided", reviewer, body["note"], status)
    save(db, case)
    return review


def reviewed_source(case, review):
    ticket, run = case["ticket"], case["run"]
    steps = {step["step_id"]: step for suggestion in run["suggestions"] for step in suggestion["steps"]}
    actions = [a for a in case["actions"] if a["action_id"] in review["relevant_action_ids"]]
    procedure = "\n".join(dict.fromkeys(steps[a["step_id"]]["instruction"] for a in actions))
    return dict(
        source_id=ticket["ticket_id"], source_type="reviewed_ticket", status="approved",
        title=ticket["title"], application=ticket["application"],
        applicable_versions=[ticket["app_version"]] if ticket["app_version"] else [],
        environment=ticket["environment"], service=ticket["service"], assignment_group=None,
        category=run["classification"]["category"], source_version=review["review_id"],
        created_at=ticket["resolved_at"], description=ticket["description"],
        procedure=procedure, prerequisites=[], access_level=None,
    )


def getRunAudit(db, path, query, body):
    case = by_run(db, path["run_id"])
    case["events"].sort(key=lambda item: (item["recorded_at"], item["event_id"]))
    return fields(case, "RunAudit")


def exportRunAudit(db, path, query, body):
    case = by_run(db, path["run_id"])
    export_id, exported_at = uid("export"), now()
    event(case, "exported", body["operator_label"], export_id)
    save(db, case)
    return dict(export_id=export_id, exported_at=exported_at, **body, audit=fields(case, "RunAudit"))


def getMetrics(db, path, query, body):
    cases = [c for c in db.all("ticket") if in_range(c["ticket"]["created_at"], query)]
    resolved = [c for c in cases if c["ticket"]["resolved_at"]]
    displays = [c["run"] for c in cases if c["run"].get("recommendation_at")]
    reasons = Counter(e["outcome_code"] for c in cases for e in c["events"] if e["type"] == "escalated")
    feedback = Counter(f["label"] for c in cases for f in c["feedback"] if f["target_type"] == "suggestion")
    first_touch = sum(not any(e["type"] == "escalated" and
                              timestamp(e["recorded_at"]) < timestamp(c["ticket"]["resolved_at"])
                              for e in c["events"]) for c in resolved)
    return dict(
        tickets_received=len(cases), tickets_with_confirmed_resolution=len(resolved),
        tickets_without_confirmed_resolution=len(cases) - len(resolved),
        mttr_seconds=mean((timestamp(c["ticket"]["resolved_at"]) - timestamp(c["ticket"]["created_at"])).total_seconds()
                          for c in resolved) if resolved else None,
        recommendations_displayed=len(displays),
        mean_recommendation_latency_seconds=mean(
            (timestamp(r["recommendation_at"]) - timestamp(r["received_at"])).total_seconds()
            for r in displays) if displays else None,
        first_touch_resolved=first_touch, reopened_tickets=sum(bool(c["ticket"]["reopened_at"]) for c in cases),
        escalations_by_reason=[dict(reason_code=key, count=count) for key, count in sorted(reasons.items())],
        suggestion_feedback_counts={key: feedback[key] for key in ("useful", "incorrect", "unresolved")},
    )
