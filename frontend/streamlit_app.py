"""Ticket Desk analyst workspace, backed by docs/openapi.json."""

from __future__ import annotations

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


def queue_panel() -> None:
    st.subheader(f"Ticket queue  ·  {len(st.session_state.tickets)}")
    with st.container(height=660, border=False):
        if not st.session_state.tickets:
            st.info("Open an existing ticket with ?ticket_id=<ticket ID> in the URL.")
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
    classification = st.session_state.runs.get(ticket_id, {}).get("classification", {})
    st.caption(
        f"Priority: {classification.get('priority') or ticket.get('priority') or 'Pending'}"
        f"   ·   Category: {classification.get('category') or ticket.get('category') or 'Awaiting analysis'}"
    )
    st.divider()
    st.subheader("Description")
    st.write(ticket.get("description", ""))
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
    with submit_col:
        if DEMO_MODE:
            st.button(
                "Submit", type="primary", key=f"reply_submit_{ticket_id}",
                on_click=submit_demo_reply, args=(ticket_id,), use_container_width=True,
            )
        else:
            st.button("Submit", disabled=True, key=f"reply_submit_{ticket_id}", use_container_width=True)
    if DEMO_MODE:
        st.caption("Demo submission: saves the reply for this browser session only.")
        if ticket_id in st.session_state.reply_errors:
            st.warning(st.session_state.reply_errors[ticket_id])
        if ticket_id in st.session_state.receipts:
            st.success(f"Demo reply submitted for {ticket_id}. Ticket status is unchanged.")
            st.write(st.session_state.receipts[ticket_id])
    else:
        st.caption("Reply submission needs a backend endpoint; the v1 contract does not define one. Your draft remains in this session.")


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
        st.info("Select a ticket from the queue.")
