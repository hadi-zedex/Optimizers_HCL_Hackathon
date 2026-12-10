# Ticket Desk frontend

This Streamlit workspace follows the three-panel Ticket Desk guide: queue, ticket detail and reply draft, and AI analysis. The API client uses the checked-in [v1 contract](../docs/api-contract.md) and its examples. The pasted React guide's `GET /tickets`, `/analyze`, `/chat`, and `/replies` endpoints are not in this contract, so this frontend does not call them.

## Run the contract-fixture demo

From the repository root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run frontend/streamlit_app.py
```

With `TICKET_API_BASE_URL` unset, the queue contains 20 sample tickets. Select `IT-1042`, click **Suggest a solution**, inspect its cited step, copy it to the editable reply, and submit a demo reply. Other sample tickets show an evidence-gap handoff. Demo replies, drafts, and conversation are limited to the current Streamlit session.

## Connect FastAPI

Set the API root including `/api/v1`, then start Streamlit:

```powershell
$env:TICKET_API_BASE_URL = "http://localhost:8000/api/v1"
python -m streamlit run frontend/streamlit_app.py
```

The live queue contains tickets submitted during the current Streamlit session because v1 has no ticket-list route. The selected ticket ID is also kept in the URL so it can be restored after a refresh. Submission sends `POST /tickets` with an `Idempotency-Key`; the interface reads `GET /tickets/{id}`, polls `GET /runs/{id}` while queued or running, acknowledges a displayed recommendation, and reads cited source details using the run's index version. Recording an action and confirming a ticket outcome use the v1 action and resolution routes. An in-flight POST key and payload hash are kept in the URL so a retry after refresh can reuse the same key. Backend failures leave the on-screen draft available.

The v1 contract does not define follow-up chat or final-reply submission. Those controls are demo-only or disabled in live mode. Closing a ticket is separate from submitting a demo reply. The live API also needs to be reachable from the Streamlit host; when the frontend is hosted, `localhost` points to that host, not a teammate's computer.

## Check

```powershell
python -m unittest discover -s tests -p "test_ticket_api.py"
```
