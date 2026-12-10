import json
from pathlib import Path
from uuid import uuid4

import streamlit as st
import ticket_api as api

st.set_page_config(page_title="Ticket Desk", page_icon="🎫", layout="wide")
st.html((Path(__file__).with_name("styles.html")).read_text(encoding="utf-8-sig"))

if "tickets" not in st.session_state:
    st.session_state.tickets = {}
    st.session_state.work = {}
    st.session_state.selected = None
    st.session_state.loaded = False


def add_ticket(ticket):
    ticket_id = ticket["id"]
    st.session_state.tickets[ticket_id] = ticket
    st.session_state.work.setdefault(ticket_id, {"messages": [], "receipts": []})
    st.session_state.selected = ticket_id


def copy_reply(ticket_id, text):
    key = f"draft:{ticket_id}"
    draft = st.session_state.get(key, "")
    st.session_state.work[ticket_id]["pending_copy"] = (draft + "\n\n" + text) if draft.strip() else text
    st.session_state.work[ticket_id].pop("save_notice", None)


@st.dialog("New ticket", dismissible=False)
def new_ticket():
    with st.form("intake"):
        title = st.text_input("Title", max_chars=200)
        description = st.text_area("Description", max_chars=12000, height=170)
        impact = st.selectbox("Impact", ["Unknown", "Low", "Medium", "High"])
        urgency = st.selectbox("Urgency", ["Unknown", "Low", "Medium", "High"])
        submitted = st.form_submit_button("Create ticket", type="primary")
    if st.button("Cancel", key="cancel_intake"):
        st.session_state.creating = False
        st.rerun()
    if submitted:
        if not title.strip() or not description.strip():
            st.error("Enter a title and description.")
            return
        payload = {"title": title.strip(), "description": description.strip(),
                   "impact": None if impact == "Unknown" else impact.lower(),
                   "urgency": None if urgency == "Unknown" else urgency.lower()}
        pending = st.session_state.get("intake_pending")
        if not pending or pending["payload"] != payload:
            pending = {"payload": payload, "key": str(uuid4())}
            st.session_state.intake_pending = pending
        try:
            add_ticket(api.create_ticket(payload, pending["key"]))
            st.session_state.pop("intake_pending", None)
            st.session_state.creating = False
            st.rerun()
        except RuntimeError as error:
            st.error(str(error))


def save(ticket_id):
    work = st.session_state.work[ticket_id]
    text = st.session_state.get(f"draft:{ticket_id}", "")
    if not text.strip():
        work["save_notice"] = "Enter a reply before submitting."
        return
    pending = work.get("pending_reply")
    if not pending or pending["text"] != text:
        pending = {"text": text, "key": str(uuid4())}
        work["pending_reply"] = pending
    try:
        receipt = api.save_reply(ticket_id, text, pending["key"])
        work["receipts"].append(receipt)
        work.pop("pending_reply", None)
        st.session_state[f"draft:{ticket_id}"] = ""
        work["draft"] = ""
        work["save_notice"] = "Reply submitted."
    except RuntimeError as error:
        work["save_notice"] = str(error) + " Your draft is available to retry."


def render_recommendation(ticket_id, run, message_index):
    st.markdown("#### Suggested reply")
    st.write(run["summary"])
    st.caption(f'{run["evidence_strength"].capitalize()} evidence · {run["evidence_strength_reason"]}')
    for suggestion in run["suggestions"]:
        st.markdown("**" + suggestion["title"] + "**")
        st.write(suggestion["summary"])
        st.write(suggestion["applicability_reason"])
        for prerequisite in suggestion["prerequisites"]:
            st.write("• " + prerequisite)
        for number, step in enumerate(suggestion["steps"], 1):
            st.write(f'{number}. {step["instruction"]}')
            for citation_index, citation in enumerate(step["citations"]):
                candidate = next((c for c in run["candidates"] if c["source_id"] == citation["source_id"]), {})
                with st.expander(candidate.get("title", citation["source_id"])):
                    st.write(citation["excerpt"])
                    st.caption(citation["support_reason"])
                    key = f'source:{ticket_id}:{message_index}:{suggestion["suggestion_id"]}:{step["step_id"]}:{citation_index}'
                    if st.button("Read source", key=key):
                        try:
                            detail = api.source_detail(citation["source_id"], run["index_version"])
                            st.write(detail.get("procedure") or detail.get("description"))
                        except RuntimeError as error:
                            st.error(str(error))
        text = "\n".join(suggestion["prerequisites"] + [step["instruction"] for step in suggestion["steps"]])
        if st.button("Copy to reply", key=f'copy:{ticket_id}:{message_index}:{suggestion["suggestion_id"]}'):
            copy_reply(ticket_id, text)
            st.rerun()
    st.caption("Related sources · " + ", ".join(c["title"] for c in run["candidates"]))
    work = st.session_state.work[ticket_id]
    if not work.get("display_ack"):
        try:
            api.acknowledge(run["run_id"])
            work["display_ack"] = True
        except RuntimeError as error:
            st.warning("Could not record display. " + str(error))
            st.button("Retry display receipt", key=f"ack:{ticket_id}:{message_index}")


@st.fragment(run_every="2s")
def assistant(ticket_id):
    st.html((Path(__file__).with_name("styles.html")).read_text(encoding="utf-8-sig"))
    ticket = st.session_state.tickets[ticket_id]
    work = st.session_state.work[ticket_id]
    st.subheader("✧ AI assistant")
    if st.button("✧ Suggest a solution", type="primary", use_container_width=True,
                 disabled=work.get("polling", False), key=f"suggest:{ticket_id}"):
        work.pop("analysis_error", None)
        if api.DEMO:
            work["messages"].append({"kind": "handoff", "text": "No reviewed demo procedure covers this ticket. Send the description to the service desk for investigation."})
        else:
            work["polling"] = True
    if work.get("polling"):
        try:
            run = api.read_run(ticket)
            status = run["status"]
            if status in ("queued", "running"):
                st.info("Checking the ticket…")
            elif status == "failed":
                work["polling"] = False
                work["analysis_error"] = run["error"]["message"]
            elif status in ("recommended", "escalated"):
                work["polling"] = False
                if not any(message.get("run", {}).get("run_id") == run["run_id"] for message in work["messages"]):
                    work["messages"].append({"kind": status, "run": run})
                if status == "escalated":
                    ticket["status"] = "escalated"
            else:
                raise RuntimeError("Unknown analysis status.")
        except RuntimeError as error:
            work["polling"] = False
            work["analysis_error"] = str(error)
    with st.container(height=440, border=False):
        st.caption("Ticket context · " + ticket_id)
        st.info(ticket["description"][:160] + ("…" if len(ticket["description"]) > 160 else ""))
        for index, message in enumerate(work["messages"]):
            with st.container(border=True):
                if message["kind"] == "recommended":
                    render_recommendation(ticket_id, message["run"], index)
                elif message["kind"] == "escalated":
                    handoff = message["run"]["handoff"]
                    st.markdown("#### Needs review")
                    st.warning(handoff["reason_code"] + " · " + handoff["summary"])
                    for item in handoff["missing_context"]:
                        st.write(item)
                    if handoff.get("routing_suggestion"):
                        st.write(handoff["routing_suggestion"])
                else:
                    st.markdown("#### " + ("Your question" if message["kind"] == "question" else "Needs review" if message["kind"] == "handoff" else "Suggested reply"))
                    st.write(message["text"])
                    if message.get("source"):
                        st.caption("Source · " + message["source"])
                        if st.button("Copy to reply", key=f"chatcopy:{ticket_id}:{index}"):
                            copy_reply(ticket_id, message["text"])
                            st.rerun()
        if work.get("analysis_error"):
            st.error(work["analysis_error"])
            if st.button("Retry analysis", key=f"retry:{ticket_id}"):
                work["polling"] = True
                work.pop("analysis_error", None)
                st.rerun(scope="fragment")
    with st.form(f"followup:{ticket_id}", clear_on_submit=False):
        question = st.text_input("Ask a follow-up", disabled=not api.CAN_REPLY)
        send = st.form_submit_button("Send follow-up", disabled=not api.CAN_REPLY)
    if send and question.strip():
        pending = work.get("pending_question")
        if not pending or pending["question"] != question.strip():
            pending = {"question": question.strip(), "key": str(uuid4())}
            work["pending_question"] = pending
        try:
            if api.DEMO:
                answer = {"kind": "handoff", "text": "No reviewed demo procedure is available. Contact the service desk."}
            else:
                result = api.follow_up(ticket_id, pending["question"], pending["key"])
                if result.get("ticket_id") != ticket_id:
                    raise RuntimeError("The assistant returned a different ticket ID.")
                if result["status"] == "recommendation" and result.get("reply_text") and result.get("source_label"):
                    answer = {"kind": "answer", "text": result["reply_text"], "source": result["source_label"]}
                elif result["status"] == "escalate" and result.get("reason"):
                    answer = {"kind": "handoff", "text": result["reason"]}
                else:
                    raise RuntimeError("Unsupported assistant response.")
            work["messages"].extend([{"kind": "question", "text": pending["question"]}, answer])
            work.pop("pending_question", None)
            st.rerun(scope="fragment")
        except RuntimeError as error:
            st.error(str(error) + " Send the same question to retry.")
    if not api.CAN_REPLY:
        st.caption("Follow-up chat requires the backend chat route.")


header, actions = st.columns([3, 2])
with header:
    st.title("▱ Ticket Desk")
with actions:
    st.caption(("Demo workspace" if api.DEMO else "Live workspace") + " · AP")
    if st.button("New ticket", type="primary"):
        st.session_state.creating = True
if st.session_state.get("creating"):
    new_ticket()
st.divider()
if not st.session_state.loaded:
    try:
        for ticket in api.seed_tickets():
            ticket_id = ticket["id"]
            st.session_state.tickets[ticket_id] = ticket
            st.session_state.work[ticket_id] = {"messages": [], "receipts": []}
        st.session_state.selected = next(iter(st.session_state.tickets), None)
        st.session_state.loaded = True
    except RuntimeError as error:
        st.error(str(error))
        if st.button("Retry queue"):
            st.rerun()

queue, details, ai = st.columns([24, 45, 31], gap="medium")
with queue:
    st.subheader(f"Ticket queue · {len(st.session_state.tickets)}")
    if not api.DEMO:
        with st.form("lookup"):
            lookup = st.text_input("Ticket ID")
            if st.form_submit_button("Open") and lookup.strip():
                try:
                    add_ticket(api.get_ticket(lookup.strip()))
                    st.rerun()
                except RuntimeError as error:
                    st.error(str(error))
    with st.container(height=600, border=False):
        for ticket_id, ticket in st.session_state.tickets.items():
            if st.button(ticket_id + "\n\n" + ticket["title"], key=f"select:{ticket_id}",
                         type="primary" if ticket_id == st.session_state.selected else "secondary",
                         use_container_width=True):
                st.session_state.selected = ticket_id
                st.rerun()

selected = st.session_state.selected
if selected:
    ticket = st.session_state.tickets[selected]
    if "description" not in ticket:
        try:
            ticket = api.get_ticket(selected)
            st.session_state.tickets[selected] = ticket
        except RuntimeError as error:
            st.error(str(error))
            st.stop()
    work = st.session_state.work[selected]
    with details:
        with st.container(height=480, border=False):
            st.caption(selected + " · " + ticket["status"].capitalize())
            st.header(ticket["title"])
            classification = next((m["run"].get("classification", {}) for m in work["messages"] if "run" in m), {})
            st.caption("Priority · " + classification.get("priority", ticket.get("priority", "Awaiting analysis")) +
                       "    |    Category · " + classification.get("category", ticket.get("category", "Awaiting analysis")))
            st.divider()
            st.subheader("Description")
            st.write(ticket["description"])
            if work["receipts"]:
                st.subheader("Last submitted reply")
                st.caption(selected)
                st.write(work["receipts"][-1]["text"])
                st.download_button("Download saved reply", json.dumps(work["receipts"][-1], indent=2),
                                   file_name=selected + "-reply.json", mime="application/json")
        st.divider()
        draft_key = f"draft:{selected}"
        if "pending_copy" in work:
            work["draft"] = work.pop("pending_copy")
            st.session_state[draft_key] = work["draft"]
        if draft_key not in st.session_state:
            st.session_state[draft_key] = work.get("draft", "")
        def remember_draft():
            st.session_state.work[selected]["draft"] = st.session_state[draft_key]
        st.text_area("Your reply", key=draft_key, height=110, on_change=remember_draft)
        st.button("Submit", type="primary", key=f"submit:{selected}",
                  disabled=not api.CAN_REPLY or not st.session_state.get(f"draft:{selected}", "").strip(),
                  on_click=save, args=(selected,))
        if work.get("save_notice"):
            st.info(work["save_notice"])
        if not api.CAN_REPLY:
            st.caption("Submission requires the backend replies route.")
    with ai:
        assistant(selected)
else:
    with details:
        st.info("Create a ticket or open an existing ticket by ID.")
