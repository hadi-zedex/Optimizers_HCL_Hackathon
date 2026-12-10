# Streamlit Ticket Desk

Thanha Fathima owns this Streamlit frontend. It recreates the Ticket Desk queue, editable reply composer and assistant panel. It loads the first ten records directly from data/it_ticket_dataset_v1/demo_tickets.csv.

From the repository root, run the following commands.

```powershell
python -m venv frontend_streamlit/.venv
frontend_streamlit/.venv/Scripts/python.exe -m pip install -r frontend_streamlit/requirements.txt
frontend_streamlit/.venv/Scripts/python.exe -m streamlit run frontend_streamlit/app.py
```

Open http://localhost:8501. Click **New ticket** to enter a title and description. Select a queue row to return to its draft and conversation. **Suggest a solution** shows a handoff for these unresolved demo records. A live recommendation displays evidence strength, prerequisites, cited steps, and **Copy to reply** buttons. Copied text appends to the draft for employee review.

Click **Submit** to record the reviewed reply. The receipt appears with its ticket ID and can be downloaded as JSON. Demo tickets, replies, drafts and conversations use Streamlit session state. They last for the current connected browser session. Refreshing or restarting the server can start a new session.

## Connect FastAPI

Set environment variables in PowerShell before starting Streamlit.

```powershell
$env:TICKET_API_BASE_URL="http://localhost:8000/api/v1"
frontend_streamlit/.venv/Scripts/python.exe -m streamlit run frontend_streamlit/app.py
```

Environment settings are read on startup. The example file documents their names. Configure real environment values through your hosting service for deployment.

Live mode supports the checked-in v1 contract for creating tickets, opening tickets by ID, polling the original run, acknowledging a displayed recommendation and reading versioned sources. Creation queues analysis on the backend. The assistant starts polling when requested and polls every two seconds while queued or running. A read failure keeps the original run available for retry. Every POST includes an idempotency key retained in session state for retries.

The guide's chat, queue-listing and replies routes are extensions to the checked-in contract. Enable TICKET_DESK_EXTENSIONS=true when the server provides these routes and their documented response shapes. Baseline live mode labels unavailable chat and submission actions. Backend integration requires a running FastAPI service.

## Verification

```powershell
frontend_streamlit/.venv/Scripts/python.exe -m unittest discover -s frontend_streamlit -p "test_*.py"
```

The Streamlit AppTest checks cover the ten CSV records, independent drafts, submission, manual intake, and an OpenAPI-fixture recommendation with display acknowledgement and copying. The three-column proportions are 24/45/31 with independently scrolling areas. Streamlit controls determine responsive sizing and exact widget styling.
