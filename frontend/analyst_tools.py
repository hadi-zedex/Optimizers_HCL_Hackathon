"""Evidence, analyst feedback, and source search views for Ticket Desk."""
import json
from datetime import timedelta

import streamlit as st

from ticket_api import ApiError, export_audit, get_source, record_feedback, search_sources, set_duplicate


def evidence_controls(ticket, run, *, retry_key, clear_retry_key, show_error):
    run_id = run["run_id"]
    candidates = run.get("candidates", [])
    suggestions = run.get("suggestions", [])
    with st.expander("Related cases and feedback"):
        for candidate in candidates:
            st.write(f"{candidate['fused_rank']}. {candidate['title']} ({candidate['source_id']})")
        targets = {
            **{("candidate", item["source_id"]): f"Candidate: {item['title']} ({item['source_id']})"
               for item in candidates},
            **{("suggestion", item["suggestion_id"]): f"Recommendation: {item['title']}" for item in suggestions},
        }
        if targets:
            with st.form(f"feedback_{run_id}"):
                actor = st.text_input("Reviewer label", value="demo-analyst", max_chars=100)
                target_type, target_id = st.selectbox("Item to rate", list(targets), format_func=targets.get)
                label = st.selectbox("Feedback", ("useful", "incorrect", "unresolved"), format_func=str.title)
                note = st.text_area("Reason (optional)", max_chars=2000)
                submitted = st.form_submit_button("Save feedback")
            if submitted:
                if not actor.strip():
                    st.error("Enter a reviewer label.")
                else:
                    payload = dict(actor_label=actor.strip(), target_type=target_type, target_id=target_id,
                                   label=label, note=note.strip() or None)
                    try:
                        record_feedback(run_id, payload, retry_key(f"feedback:{run_id}", payload))
                        clear_retry_key()
                        st.success("Feedback recorded.")
                    except ApiError as error:
                        show_error(error)

        tickets = {item["source_id"]: f"{item['title']} ({item['source_id']})" for item in candidates
                   if item["source_type"] != "knowledge_article"}
        if tickets:
            if ticket.get("confirmed_duplicate_source_id"):
                st.caption(f"Confirmed duplicate: {ticket['confirmed_duplicate_source_id']}")
            choices = [None, *tickets]
            with st.form(f"duplicate_{run_id}"):
                analyst = st.text_input("Analyst label", value="demo-analyst", max_chars=100)
                match = st.selectbox("Duplicate match", choices,
                                     format_func=lambda item: tickets[item] if item else "No confirmed duplicate")
                saved = st.form_submit_button("Save duplicate decision")
            if saved:
                if not analyst.strip():
                    st.error("Enter an analyst label.")
                else:
                    try:
                        ticket.update(set_duplicate(ticket["ticket_id"], analyst.strip(), match))
                        st.success("Duplicate decision saved.")
                    except ApiError as error:
                        show_error(error)

    with st.expander("Audit and export"):
        operator = st.text_input("Exported by", value="demo-analyst", key=f"audit_operator_{run_id}", max_chars=100)
        storage_key = f"audit_export_{run_id}"
        if st.button("Prepare audit download", key=f"audit_{run_id}"):
            if not operator.strip():
                st.error("Enter an operator label.")
            else:
                payload = {"operator_label": operator.strip()}
                try:
                    data = export_audit(run_id, payload, retry_key(f"audit:{run_id}", payload))
                    st.session_state[storage_key] = data
                    clear_retry_key()
                except ApiError as error:
                    show_error(error)
        if storage_key in st.session_state:
            st.download_button("Download audit JSON", json.dumps(st.session_state[storage_key], indent=2),
                               f"{run_id}-audit.json", "application/json")


def source_search_panel():
    st.subheader("Search ticket history and knowledge")
    with st.form("source_search"):
        query = st.text_input("Search text", max_chars=200)
        first, second, third = st.columns(3)
        application = first.text_input("Application", max_chars=100)
        environment = second.text_input("Environment", max_chars=100)
        group = third.text_input("Assignment group", max_chars=100)
        category = first.selectbox("Category", ("All", "Access and Identity", "Application Failure",
                                                "Configuration", "Network"))
        status = second.selectbox("Source status", ("All", "resolved", "approved", "reopened", "unresolved", "escalated"))
        source_type = third.selectbox("Source type", ("All", "historical_ticket", "knowledge_article", "reviewed_ticket"))
        created_from = first.date_input("Created from", value=None)
        created_through = second.date_input("Created through", value=None)
        submitted = st.form_submit_button("Search sources", type="primary")
    if submitted:
        st.session_state.pop("source_search_result", None)
        if created_from and created_through and created_from > created_through:
            st.error("The start date must be on or before the end date.")
            return
        fields = dict(q=query.strip(), application=application.strip(), environment=environment.strip(),
                      assignment_group=group.strip(), category=category, status=status, source_type=source_type)
        filters = {key: value for key, value in fields.items() if value and value != "All"}
        if created_from:
            filters["created_from"] = f"{created_from.isoformat()}T00:00:00Z"
        if created_through:
            end = created_through + timedelta(days=1)
            filters["created_to"] = f"{end.isoformat()}T00:00:00Z"
        try:
            st.session_state.source_search_result = search_sources(filters)
        except ApiError as error:
            st.error(str(error))
    result = st.session_state.get("source_search_result")
    if not result:
        return
    st.caption(f"Showing {len(result['items'])} of {result['total']} matches")
    if not result["items"]:
        return
    choices = {row["source_id"]: f"{row['title']} ({row['source_id']})" for row in result["items"]}
    source_id = st.selectbox("Source record", list(choices), format_func=choices.get)
    try:
        source = get_source(source_id, result["index_version"])
    except ApiError as error:
        st.error(str(error))
        return
    st.write(source["title"])
    st.caption(f"{source['source_type']} | {source['status']} | version {source['source_version']}")
    if source.get("description"):
        st.write(source["description"])
    if source.get("procedure"):
        st.write(source["procedure"])
