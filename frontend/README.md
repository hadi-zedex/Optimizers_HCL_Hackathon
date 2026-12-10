# Ticket Desk frontend

This Streamlit workspace follows the three-panel Ticket Desk guide: queue, ticket detail and reply draft, and AI analysis. The demo queue reads the 10 records in `data/it_ticket_dataset_v1/demo_tickets.csv`. The API client uses the checked-in [v1 contract](../docs/api-contract.md) and its examples. The pasted React guide's `GET /tickets`, `/analyze`, `/chat`, and `/replies` endpoints are not in this contract, so this frontend does not call them.

## Run the contract-fixture demo

From the repository root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run frontend/streamlit_app.py
```

With `TICKET_API_BASE_URL` unset, the queue contains the 10 CSV demo tickets with their IDs, titles, descriptions, statuses, and priorities. Select `TCK-002601` and click **Suggest a solution** to see an evidence-gap handoff. You can still write and submit a manual demo reply. Demo replies and drafts are limited to the current Streamlit session. The new-ticket form has been removed.

## Connect FastAPI

Set the API root including `/api/v1`, then start Streamlit:

```powershell
$env:TICKET_API_BASE_URL = "http://localhost:8000/api/v1"
python -m streamlit run frontend/streamlit_app.py
```

The live interface has no ticket-list route in v1 and no new-ticket form. Open an existing ticket by adding `?ticket_id=<ticket ID>` to the Streamlit URL. The interface reads `GET /tickets/{id}`, polls `GET /runs/{id}` while queued or running, acknowledges a displayed recommendation, and reads cited source details using the run's index version. Recording an action and confirming a ticket outcome use the v1 action and resolution routes. An in-flight POST key and payload hash are kept in the URL so a retry after refresh can reuse the same key. Backend failures leave the on-screen draft available.

The v1 contract does not define follow-up chat or final-reply submission. Those controls are demo-only or disabled in live mode. Closing a ticket is separate from submitting a demo reply. The live API also needs to be reachable from the Streamlit host; when the frontend is hosted, `localhost` points to that host, not a teammate's computer.

## Check

```powershell
python -m unittest discover -s tests -p "test_ticket_api.py"
```
