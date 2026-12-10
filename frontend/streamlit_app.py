"""Ticket Desk analyst workspace, backed by docs/openapi.json."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import streamlit as st

from analyst_tools import evidence_controls, source_search_panel

from ticket_api import (
    API_BASE_URL,
    DEMO_MODE,
    ApiError,
    acknowledge_display,
    analyze_queue_ticket,
    demo_run,
    demo_tickets,
    fixture,
    get_metrics,
    get_queue,
    get_run,
    get_source,
    get_ticket,
    new_key,
    record_action,
    resolve_ticket,
    submit_ticket,
)


st.set_page_config(page_title="Ticket Desk", page_icon="🎫", layout="wide")

st.markdown(
    """
    <style>
    .block-container { max-width: none; padding: 1.1rem 1.5rem 1.5rem; }
    h1, h2, h3 { color: #201452; }
    [data-testid="stButton"] button[kind="primary"],
    [data-testid="stFormSubmitButton"] button[kind="primary"] {
        background: #3515a3; border-color: #3515a3;
    }
    [data-testid="stVerticalBlockBorderWrapper"] { border-radius: .75rem; }
    [data-testid="stAlert"] { border-radius: .7rem; }
    @media (max-width: 900px) { .block-container { padding: .8rem; } }
    </style>
    """,
    unsafe_allow_html=True,
)


def initialize() -> None:
    state = st.session_state
    if "tickets" not in state or (DEMO_MODE and state.get("demo_queue_source") != "demo_tickets.csv"):
        state.tickets = demo_tickets() if DEMO_MODE else []
        if DEMO_MODE:
            state.demo_queue_source = "demo_tickets.csv"
            state.selected_id = state.tickets[0]["ticket_id"] if state.tickets else None
        if not DEMO_MODE and st.query_params.get("ticket_id"):
            try:
                state.tickets.append(get_ticket(st.query_params["ticket_id"]))
            except ApiError as exc:
                state.restore_error = str(exc)
    if "selected_id" not in state:
        state.selected_id = state.tickets[0]["ticket_id"] if state.tickets else None
    for name in ("runs", "messages", "receipts", "reply_errors", "acknowledged", "drafts"):
        if name not in state:
            state[name] = {}


def selected_ticket() -> dict | None:
    return next(
        (t for t in st.session_state.tickets if t["ticket_id"] == st.session_state.selected_id),
        None,
    )


def select_ticket(ticket_id: str) -> None:
    current = st.session_state.selected_id
    if current:
        st.session_state.drafts[current] = st.session_state.get(f"draft_{current}", st.session_state.drafts.get(current, ""))
    st.session_state.selected_id = ticket_id
    st.session_state.incoming_ticket = None
    if not DEMO_MODE:
        st.query_params["ticket_id"] = ticket_id


def save_draft(ticket_id: str) -> None:
    st.session_state.drafts[ticket_id] = st.session_state.get(f"draft_{ticket_id}", "")


def copy_to_reply(ticket_id: str, answer: str) -> None:
    key = f"draft_{ticket_id}"
    existing = st.session_state.get(key, st.session_state.drafts.get(ticket_id, ""))
    updated = f"{existing.rstrip()}\n\n{answer}".strip() if existing else answer
    st.session_state.drafts[ticket_id] = updated
    st.session_state[key] = updated


def submit_demo_reply(ticket_id: str) -> None:
    key = f"draft_{ticket_id}"
    text = st.session_state.get(key, st.session_state.drafts.get(ticket_id, ""))
    if not text.strip():
        st.session_state.reply_errors[ticket_id] = "Write a reply before submitting."
        return
    st.session_state.reply_errors.pop(ticket_id, None)
    st.session_state.receipts[ticket_id] = text
    st.session_state.drafts[ticket_id] = ""
    st.session_state[key] = ""


def load_analysis(ticket: dict) -> None:
    ticket_id = ticket["ticket_id"]
    if DEMO_MODE:
        st.session_state.runs[ticket_id] = demo_run(ticket_id)
        return
    st.session_state.runs[ticket_id] = get_run(ticket["run_id"])


def retry_key(kind: str, payload: dict) -> str:
    """Keep an in-flight POST key through a browser refresh or lost response."""
    body_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    if (
        st.query_params.get("pending_kind") == kind
        and st.query_params.get("pending_hash") == body_hash
        and st.query_params.get("pending_key")
    ):
        return st.query_params["pending_key"]
    key = new_key()
    st.query_params["pending_kind"] = kind
    st.query_params["pending_hash"] = body_hash
    st.query_params["pending_key"] = key
    return key


def clear_retry_key() -> None:
    for name in ("pending_kind", "pending_hash", "pending_key"):
        if name in st.query_params:
            del st.query_params[name]


def show_api_error(exc: ApiError) -> None:
    st.error(str(exc))
    for field in exc.fields:
        st.caption(f"{field.get('field', 'Input')}: {field.get('message', 'Check this value.')}")


def new_ticket_form() -> None:
    with st.sidebar, st.expander("New ticket", expanded=DEMO_MODE):
        st.caption("Submit a ticket to start one analysis run.")
        with st.form("new_ticket", clear_on_submit=False):
            title = st.text_input("Title", max_chars=200)
            description = st.text_area("Description", max_chars=12000)
            application = st.text_input("Application", max_chars=100)
            version = st.text_input("Application version", max_chars=50)
            environment = st.text_input("Environment", max_chars=100)
            exact_error = st.text_input("Error code or message", max_chars=1000)
            impact = st.selectbox("Impact", ["Unknown", "low", "medium", "high"])
            urgency = st.selectbox("Urgency", ["Unknown", "low", "medium", "high"])
            submitted = st.form_submit_button("Submit ticket", type="primary")
        if not submitted:
            return
        if not title.strip() or not description.strip():
            st.error("Enter a title and description.")
            return
        payload = {"title": title.strip(), "description": description.strip()}
        for field, value in (
            ("application", application),
            ("app_version", version),
            ("environment", environment),
            ("exact_error", exact_error),
        ):
            if value.strip():
                payload[field] = value.strip()
        if impact != "Unknown":
            payload["impact"] = impact
        if urgency != "Unknown":
            payload["urgency"] = urgency
        if DEMO_MODE:
            ticket_id = f"IT-{1042 - len(st.session_state.tickets)}"
            ticket = {**payload, "ticket_id": ticket_id, "run_id": f"run-demo-{ticket_id[3:]}", "status": "open"}
        else:
            key = retry_key("submit-ticket", payload)
            try:
                accepted = submit_ticket(payload, key)
                ticket = get_ticket(accepted["ticket_id"])
                clear_retry_key()
            except ApiError as exc:
                show_api_error(exc)
                return
        st.session_state.tickets.insert(0, ticket)
        st.session_state.selected_id = ticket["ticket_id"]
        st.session_state.incoming_ticket = None
        if not DEMO_MODE:
            st.query_params["ticket_id"] = ticket["ticket_id"]
        st.rerun()


def queue_panel() -> None:
    if not DEMO_MODE:
        live_queue_panel()
        return
    st.subheader(f"Ticket queue  ·  {len(st.session_state.tickets)}")
    with st.container(height=660, border=False):
        if not st.session_state.tickets:
            st.info("Submit a ticket from the sidebar to begin.")
        for ticket in st.session_state.tickets:
            ticket_id = ticket["ticket_id"]
            selected = ticket_id == st.session_state.selected_id
            label = f"{'▌ ' if selected else ''}{ticket_id}\n\n{ticket['title']}"
            st.button(
                label,
                key=f"queue_{ticket_id}",
                use_container_width=True,
                type="primary" if selected else "secondary",
                on_click=select_ticket,
                args=(ticket_id,),
            )


QUEUE_STATUSES = {
    None: "All statuses", "awaiting_analysis": "Awaiting analysis", "open": "Open",
    "escalated": "Escalated", "resolved": "Resolved", "reopened": "Reopened",
}


def queue_page(offset=0) -> None:
    st.session_state.queue_offset = offset


def remember_ticket(ticket: dict) -> None:
    ticket_id = ticket["ticket_id"]
    other_tickets = [item for item in st.session_state.tickets if item["ticket_id"] != ticket_id]
    st.session_state.tickets = [ticket, *other_tickets]
    select_ticket(ticket_id)


def live_queue_panel() -> None:
    st.subheader("Ticket queue")
    query = st.text_input("Search tickets", max_chars=200, on_change=queue_page)
    status = st.selectbox("Status", list(QUEUE_STATUSES), format_func=QUEUE_STATUSES.get, on_change=queue_page)
    offset = st.session_state.get("queue_offset", 0)
    try:
        page = get_queue(query, status, offset=offset)
    except ApiError as exc:
        show_api_error(exc)
        return
    st.caption(f"{page['total']} matching tickets")
    if not page["items"]:
        st.info("No tickets match these filters.")
    with st.container(height=470, border=False):
        for item in page["items"]:
            queue_id, ticket_id = item["queue_id"], item["ticket_id"]
            selected = (item == st.session_state.get("incoming_ticket") or
                        (ticket_id and ticket_id == st.session_state.selected_id and not st.session_state.get("incoming_ticket")))
            label = f"{QUEUE_STATUSES[item['status']]} | {item['title']}"
            if selected:
                label = "? " + label
            if not st.button(label, key=f"queue_{queue_id}", use_container_width=True,
                             type="primary" if selected else "secondary"):
                continue
            if not ticket_id:
                st.session_state.incoming_ticket = item
                if "ticket_id" in st.query_params:
                    del st.query_params["ticket_id"]
                continue
            try:
                remember_ticket(get_ticket(ticket_id))
            except ApiError as exc:
                show_api_error(exc)
    if page["total"] > page["limit"] or offset:
        prev, nxt = st.columns(2)
        prev.button("Previous", disabled=offset == 0, on_click=queue_page,
                    args=(max(0, offset - page["limit"]),))
        nxt.button("Next", disabled=offset + page["limit"] >= page["total"],
                   on_click=queue_page, args=(offset + page["limit"],))


def incoming_ticket_panel(item: dict) -> None:
    st.caption(item["queue_id"])
    st.title(item["title"])
    st.write(item["description"])
    for name, field in (("Application", "application"), ("Version", "app_version"),
                        ("Environment", "environment"), ("Error", "exact_error")):
        if item.get(field):
            st.write(f"**{name}:** {item[field]}")
    if st.button("Analyze ticket", type="primary"):
        key = retry_key(f"queue:{item['queue_id']}", {})
        try:
            accepted = analyze_queue_ticket(item["queue_id"], key)
            remember_ticket(get_ticket(accepted["ticket_id"]))
            clear_retry_key()
            st.rerun()
        except ApiError as exc:
            show_api_error(exc)


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "No data"
    if seconds < 60:
        return f"{seconds:.1f} s"
    return f"{seconds / 60:.1f} min"


def metrics_panel() -> None:
    st.subheader("Service desk metrics")
    if DEMO_MODE:
        st.info("Connect FastAPI to see measured ticket outcomes.")
    else:
        try:
            metrics = get_metrics()
        except ApiError as exc:
            show_api_error(exc)
        else:
            cols = st.columns(3)
            cols[0].metric("Submitted tickets", metrics["tickets_received"])
            cols[1].metric("Confirmed resolutions", metrics["tickets_with_confirmed_resolution"])
            cols[2].metric("Without confirmed resolution", metrics["tickets_without_confirmed_resolution"])
            cols = st.columns(3)
            cols[0].metric("Mean time to resolve (MTTR)", duration(metrics["mttr_seconds"]))
            cols[1].metric("Mean recommendation latency", duration(metrics["mean_recommendation_latency_seconds"]))
            cols[2].metric("First-touch resolutions", metrics["first_touch_resolved"])
            st.caption("MTTR is measured from ticket creation to the first analyst-confirmed resolution, "
                       "including tickets resolved after a handoff. Pending inbox previews have no run.")
            st.caption("Recommendation latency measures first display. A manual MTTR comparison requires "
                       "separate timed analyst trials.")
            ratings = metrics["suggestion_feedback_counts"]
            st.caption("Recommendation feedback: " + ", ".join(f"{name} {count}" for name, count in ratings.items()))
            if metrics["escalations_by_reason"]:
                st.dataframe(metrics["escalations_by_reason"], hide_index=True)
            st.download_button("Download metrics", json.dumps(metrics, indent=2),
                               "ticket-metrics.json", "application/json")
    with st.expander("Evaluation results and manual MTTR protocol"):
        report = Path(__file__).resolve().parents[1] / "docs" / "evaluation.md"
        if report.exists():
            st.markdown(report.read_text(encoding="utf-8"))


def reply_panel(ticket: dict) -> None:
    ticket_id = ticket["ticket_id"]
    st.caption(f"{ticket_id}  ·  {ticket.get('status', 'open').title()}")
    st.title(ticket["title"])
    classification = st.session_state.runs.get(ticket_id, {}).get("classification", {})
    st.caption(
        f"Priority: {classification.get('priority') or ticket.get('priority') or 'Pending'}"
        f" | Category: {classification.get('category') or ticket.get('category') or 'Awaiting analysis'}"
    )
    if classification:
        st.caption(
            f"{classification['subcategory']} | Classifier score: {classification['model_score']:.0%}"
        )
        if classification.get("priority_review_required"):
            st.warning(classification["priority_reason"])
    st.divider()
    st.subheader("Description")
    st.write(ticket.get("description", ""))
    context = [ticket.get(field) for field in ("application", "app_version", "environment", "exact_error")]
    if any(context):
        st.caption(", ".join(value for value in context if value))
    if ticket.get("latest_handoff"):
        st.warning(ticket["latest_handoff"]["summary"])

    st.divider()
    st.subheader("Your reply" if DEMO_MODE else "Draft analyst reply")
    widget_key = f"draft_{ticket_id}"
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state.drafts.get(ticket_id, "")
    reply_col, submit_col = st.columns([4, 1], vertical_alignment="bottom")
    with reply_col:
        st.text_area(
            "Review and edit your reply", key=widget_key, height=145,
            label_visibility="collapsed", on_change=save_draft, args=(ticket_id,),
        )
    with submit_col:
        if DEMO_MODE:
            st.button(
                "Submit", type="primary", key=f"reply_submit_{ticket_id}",
                on_click=submit_demo_reply, args=(ticket_id,), use_container_width=True,
            )
    if DEMO_MODE:
        st.caption("Demo submission: saves the reply for this browser session only.")
        if ticket_id in st.session_state.reply_errors:
            st.warning(st.session_state.reply_errors[ticket_id])
        if ticket_id in st.session_state.receipts:
            st.success(f"Demo reply submitted for {ticket_id}. Ticket status is unchanged.")
            st.write(st.session_state.receipts[ticket_id])
    else:
        st.caption("Draft text stays in this session.")


    if not DEMO_MODE:
        ticket_workflow_panel(ticket)


def ticket_workflow_panel(ticket: dict) -> None:
    ticket_id = ticket["ticket_id"]
    run = st.session_state.runs.get(ticket_id)
    linked_steps = {(item["suggestion_id"], step["step_id"]): step["instruction"]
                    for item in (run or {}).get("suggestions", []) for step in item["steps"]}
    with st.expander("Record attempted action and outcome"):
        with st.form(f"action_{ticket_id}"):
            actor = st.text_input("Analyst label", value="demo-analyst", key=f"action_actor_{ticket_id}")
            action = st.text_area("Action tried", key=f"action_desc_{ticket_id}")
            outcome = st.text_input("Outcome", key=f"action_outcome_{ticket_id}")
            linked = st.selectbox("Related recommendation step", [None, *linked_steps],
                                  format_func=lambda value: linked_steps[value] if value else "Manual action") if linked_steps else None
            save_action = st.form_submit_button("Record action")
        if save_action:
            if not actor.strip() or not action.strip() or not outcome.strip():
                st.error("Complete all action fields.")
            else:
                payload = {"actor_label": actor.strip(), "description": action.strip(), "outcome": outcome.strip()}
                if linked:
                    payload.update(run_id=run["run_id"], suggestion_id=linked[0], step_id=linked[1])
                key = retry_key(f"action:{ticket_id}", payload)
                try:
                    record_action(ticket_id, payload, key)
                    clear_retry_key()
                    st.success("Action recorded.")
                except ApiError as exc:
                    show_api_error(exc)

    run = st.session_state.runs.get(ticket_id)
    if run and run["status"] in ("recommended", "escalated") and ticket.get("status") != "resolved":
        with st.expander("Confirm ticket outcome"):
            with st.form(f"resolution_{ticket_id}"):
                resolver = st.text_input("Analyst label", value="demo-analyst", key=f"resolver_{ticket_id}")
                decision = st.selectbox("Decision", ["resolved", "unresolved"], key=f"decision_{ticket_id}")
                note = st.text_area("Note (optional)", key=f"resolution_note_{ticket_id}")
                save_outcome = st.form_submit_button("Confirm outcome")
            if save_outcome:
                if not resolver.strip():
                    st.error("Enter an analyst label.")
                else:
                    payload = {"actor_label": resolver.strip(), "decision": decision}
                    if note.strip():
                        payload["note"] = note.strip()
                    key = retry_key(f"resolution:{ticket_id}", payload)
                    try:
                        updated = resolve_ticket(ticket_id, payload, key)
                        ticket.update(updated)
                        clear_retry_key()
                        st.rerun()
                    except ApiError as exc:
                        show_api_error(exc)


def source_detail(run: dict, source_id: str) -> None:
    with st.expander(f"Source: {source_id}"):
        try:
            source = fixture("sourceDetail") if DEMO_MODE else get_source(source_id, run["index_version"])
            st.write(source["title"])
            st.caption(f"Version {source['source_version']} · {source['source_type']}")
            st.write(source.get("procedure") or source.get("description") or "No source text available.")
        except ApiError as exc:
            st.error(str(exc))


def assistant_panel(ticket: dict) -> bool:
    ticket_id = ticket["ticket_id"]
    st.subheader("✦ AI assistant")
    if st.button(
        "Suggest a solution" if DEMO_MODE else "Refresh analysis",
        type="primary",
        use_container_width=True,
        key=f"analyze_{ticket_id}",
    ):
        try:
            load_analysis(ticket)
        except ApiError as exc:
            st.error(str(exc))
    st.caption("Ticket context")
    st.info(ticket.get("description", "")[:240] + ("…" if len(ticket.get("description", "")) > 240 else ""))

    run = st.session_state.runs.get(ticket_id)
    if not run and not DEMO_MODE:
        try:
            load_analysis(ticket)
            run = st.session_state.runs.get(ticket_id)
        except ApiError as exc:
            st.error(str(exc))
    if not run:
        st.caption("Ask for a solution when you are ready. Opening a ticket makes no AI call.")
        return False
    status = run["status"]
    if status in ("queued", "running"):
        st.info(f"Analysis {status}. Checking again in two seconds…")
        return True
    if status == "failed":
        st.error(run.get("error", {}).get("message", "Analysis failed."))
        return False
    if status == "escalated":
        handoff = run["handoff"]
        st.warning(f"Needs review · {handoff['reason_code']}")
        st.write(handoff["summary"])
        if handoff["missing_context"]:
            st.caption("Missing context: " + ", ".join(field.replace("_", " ") for field in handoff["missing_context"]))
        if handoff["routing_suggestion"]:
            st.caption("Suggested routing: " + handoff["routing_suggestion"])
        for source_id in handoff.get("considered_source_ids", []):
            source_detail(run, source_id)
        return False

    if not DEMO_MODE and ticket_id not in st.session_state.acknowledged:
        try:
            acknowledge_display(run["run_id"])
            st.session_state.acknowledged[ticket_id] = True
        except ApiError as exc:
            st.warning(f"Could not record display acknowledgement: {exc}")
    st.caption(f"Evidence strength: {run['evidence_strength'].title()}")
    st.write(run["evidence_strength_reason"])
    for suggestion in run.get("suggestions", []):
        with st.container(border=True):
            st.markdown(f"**{suggestion['title']}**")
            st.write(suggestion["summary"])
            for prerequisite in suggestion.get("prerequisites", []):
                st.write(f"Prerequisite: {prerequisite}")
            for step in suggestion["steps"]:
                st.write(step["instruction"])
                for citation in step["citations"]:
                    st.caption(f"Source {citation['source_id']}: {citation['excerpt']}")
                    st.write(citation["support_reason"])
                    source_detail(run, citation["source_id"])
            answer = "\n".join(step["instruction"] for step in suggestion["steps"])
            st.button(
                "Copy to reply",
                key=f"copy_{ticket_id}_{suggestion['suggestion_id']}",
                on_click=copy_to_reply,
                args=(ticket_id, answer),
            )

    st.divider()
    if DEMO_MODE:
        with st.form(f"followup_form_{ticket_id}", clear_on_submit=True):
            question_col, send_col = st.columns([5, 1], vertical_alignment="bottom")
            with question_col:
                question = st.text_input("Ask a follow-up…", key=f"followup_{ticket_id}")
            with send_col:
                sent = st.form_submit_button("Send", use_container_width=True)
        if sent and question.strip():
            st.session_state.messages.setdefault(ticket_id, []).append((question.strip(), "Check the suggested steps and verify the result. Escalate if the issue remains."))
            st.rerun()
        for asked, answer in st.session_state.messages.get(ticket_id, []):
            st.info(asked)
            st.write(answer)
    return False


initialize()
header_left, header_right = st.columns([8, 1])
with header_left:
    st.markdown("## ▣ Ticket Desk")
with header_right:
    st.markdown("**AP**")
st.caption("Contract fixture demo" if DEMO_MODE else f"Connected to {API_BASE_URL}")
if st.session_state.get("restore_error"):
    st.warning(f"Could not restore the selected ticket: {st.session_state.restore_error}")
st.divider()

views = ("Tickets", "Metrics & evaluation") if DEMO_MODE else ("Tickets", "Source search", "Metrics & evaluation")
view = st.radio("Workspace view", views, horizontal=True,
                label_visibility="collapsed")
if view == "Source search":
    source_search_panel()
    st.stop()
if view == "Metrics & evaluation":
    metrics_panel()
    st.stop()

if not DEMO_MODE:
    new_ticket_form()
queue_col, detail_col, assistant_col = st.columns([24, 45, 31], gap="medium")
with queue_col:
    queue_panel()
ticket = selected_ticket()
incoming = st.session_state.get("incoming_ticket")
if incoming:
    with detail_col:
        incoming_ticket_panel(incoming)
elif ticket:
    with detail_col:
        reply_panel(ticket)
    with assistant_col:
        pending = assistant_panel(ticket)
        run = st.session_state.runs.get(ticket["ticket_id"])
        if not DEMO_MODE and run and run["status"] in ("recommended", "escalated"):
            evidence_controls(ticket, run, retry_key=retry_key, clear_retry_key=clear_retry_key,
                              show_error=show_api_error)
    if pending:
        time.sleep(2)
        try:
            load_analysis(ticket)
        except ApiError:
            pass
        st.rerun()
else:
    with detail_col:
        st.info("Select a ticket from the queue to get started.")
