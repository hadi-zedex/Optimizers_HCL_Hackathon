"""Ticket Desk analyst workspace, backed by docs/openapi.json."""

from __future__ import annotations

import hashlib
import json
import time

import streamlit as st

from ticket_api import (
    API_BASE_URL,
    DEMO_MODE,
    ApiError,
    acknowledge_display,
    demo_run,
    demo_tickets,
    fixture,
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
    if "tickets" not in state:
        state.tickets = demo_tickets() if DEMO_MODE else []
        if not DEMO_MODE and st.query_params.get("ticket_id"):
            try:
                state.tickets.append(get_ticket(st.query_params["ticket_id"]))
            except ApiError as exc:
                state.restore_error = str(exc)
    if "selected_id" not in state:
        state.selected_id = state.tickets[0]["ticket_id"] if state.tickets else None
    for name in ("runs", "messages", "receipts", "acknowledged", "actions", "drafts"):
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
    if not DEMO_MODE:
        st.query_params["ticket_id"] = ticket_id


def save_draft(ticket_id: str) -> None:
    st.session_state.drafts[ticket_id] = st.session_state.get(f"draft_{ticket_id}", "")


def copy_to_reply(ticket_id: str, answer: str) -> None:
    key = f"draft_{ticket_id}"
    existing = st.session_state.drafts.get(ticket_id, st.session_state.get(key, ""))
    updated = f"{existing.rstrip()}\n\n{answer}".strip() if existing else answer
    st.session_state.drafts[ticket_id] = updated
    st.session_state[key] = updated


def submit_demo_reply(ticket_id: str) -> None:
    key = f"draft_{ticket_id}"
    st.session_state.receipts[ticket_id] = st.session_state.drafts.get(ticket_id, st.session_state.get(key, ""))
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
    with st.sidebar:
        st.subheader("New ticket")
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
        if not DEMO_MODE:
            st.query_params["ticket_id"] = ticket["ticket_id"]
        st.rerun()


def queue_panel() -> None:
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


def reply_panel(ticket: dict) -> None:
    ticket_id = ticket["ticket_id"]
    st.caption(f"{ticket_id}  ·  {ticket.get('status', 'open').title()}")
    st.title(ticket["title"])
    st.caption(
        f"Priority: {st.session_state.runs.get(ticket_id, {}).get('classification', {}).get('priority', 'Pending')}"
        f"   ·   Category: {st.session_state.runs.get(ticket_id, {}).get('classification', {}).get('category', ticket.get('category', 'Pending'))}"
    )
    st.divider()
    st.subheader("Description")
    st.write(ticket.get("description", ""))
    context = [ticket.get(field) for field in ("application", "app_version", "environment", "exact_error")]
    if any(context):
        st.caption(", ".join(value for value in context if value))
    if ticket.get("latest_handoff"):
        st.warning(ticket["latest_handoff"]["summary"])

    st.divider()
    st.subheader("Your reply")
    widget_key = f"draft_{ticket_id}"
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state.drafts.get(ticket_id, "")
    reply_col, submit_col = st.columns([4, 1], vertical_alignment="bottom")
    with reply_col:
        st.text_area(
            "Review and edit your reply", key=widget_key, height=145,
            label_visibility="collapsed", on_change=save_draft, args=(ticket_id,),
        )
    draft = st.session_state.get(widget_key, "")
    with submit_col:
        if DEMO_MODE:
            st.button(
                "Submit", type="primary", disabled=not draft.strip(), key=f"reply_submit_{ticket_id}",
                on_click=submit_demo_reply, args=(ticket_id,), use_container_width=True,
            )
        else:
            st.button("Submit", disabled=True, key=f"reply_submit_{ticket_id}", use_container_width=True)
    if DEMO_MODE:
        if ticket_id in st.session_state.receipts:
            st.success("Demo reply submitted. The ticket remains open.")
            st.caption("Saved this session only; no backend reply endpoint exists in the v1 contract.")
    else:
        st.caption("Reply submission needs a backend endpoint; the v1 contract does not define one. Your draft remains in this session.")

    with st.expander("Record attempted action and outcome"):
        with st.form(f"action_{ticket_id}"):
            actor = st.text_input("Analyst label", value="demo-analyst", key=f"action_actor_{ticket_id}")
            action = st.text_area("Action tried", key=f"action_desc_{ticket_id}")
            outcome = st.text_input("Outcome", key=f"action_outcome_{ticket_id}")
            save_action = st.form_submit_button("Record action")
        if save_action:
            if not actor.strip() or not action.strip() or not outcome.strip():
                st.error("Complete all action fields.")
            elif DEMO_MODE:
                st.session_state.actions.setdefault(ticket_id, []).append({"description": action, "outcome": outcome})
                st.success("Demo action recorded for this session.")
            else:
                payload = {"actor_label": actor.strip(), "description": action.strip(), "outcome": outcome.strip()}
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
                elif DEMO_MODE:
                    ticket["status"] = "resolved" if decision == "resolved" else "escalated"
                    st.success("Demo outcome recorded for this session.")
                    st.rerun()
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
    else:
        st.text_input("Ask a follow-up…", disabled=True, key=f"followup_{ticket_id}")
        st.caption("Follow-up chat needs a backend route; it is not in the v1 contract.")
    return False


initialize()
new_ticket_form()
header_left, header_right = st.columns([8, 1])
with header_left:
    st.markdown("## ▣ Ticket Desk")
with header_right:
    st.markdown("**AP**")
st.caption("Contract fixture demo" if DEMO_MODE else f"Connected to {API_BASE_URL}")
if st.session_state.get("restore_error"):
    st.warning(f"Could not restore the selected ticket: {st.session_state.restore_error}")
st.divider()

queue_col, detail_col, assistant_col = st.columns([24, 45, 31], gap="medium")
with queue_col:
    queue_panel()
ticket = selected_ticket()
if ticket:
    with detail_col:
        reply_panel(ticket)
    with assistant_col:
        pending = assistant_panel(ticket)
    if pending:
        time.sleep(2)
        try:
            load_analysis(ticket)
        except ApiError:
            pass
        st.rerun()
else:
    with detail_col:
        st.info("Select a ticket or submit one from the sidebar.")
