# Ticket Desk frontends

The repository currently contains two frontend implementations for the same v1 API contract. **Vishnu C S** owns the Streamlit analyst interface in `streamlit_app.py` and `ticket_api.py`. **Thanha Fathima** owns the React/Vite workspace in `src/`. The team plan selects Streamlit for the hosted demo; the React workspace is a separate prototype. Run one frontend at a time.

## Streamlit: panel workspace

From the repository root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run frontend/streamlit_app.py
```

With `TICKET_API_BASE_URL` unset, Vishnu's standalone workspace uses the 10 synthetic CSV tickets.
Select `TCK-002601` and click **Suggest a solution** to try a fixture handoff. You can write and
submit a demo reply for that session. For live recommendations, queue analysis, analyst outcomes,
and metrics, connect FastAPI.

For FastAPI, set `$env:TICKET_API_BASE_URL = "http://localhost:8000/api/v1"` before starting Streamlit. The live interface submits tickets with an idempotency key, reads ticket details, polls the original run, acknowledges a displayed recommendation, reads versioned sources, records actions, and confirms outcomes. The shared live queue shows synthetic incoming tickets and stored tickets across sessions. Pick an incoming ticket to preview it, then choose **Analyze ticket**. Reopen an analyzed ticket from the queue to read its original run. The selected ticket ID is kept in the URL for refresh recovery. The API must be reachable from the Streamlit host.

Repository checks:

```powershell
python -m pip install pytest
python -m pytest -q
```

In live mode, use **Related cases and feedback** to rate evidence and confirm a duplicate,
**Audit and export** to save the run record, and **Source search** for metadata filters.
The **Metrics & evaluation** view shows confirmed MTTR and the held-out results.

## Panel rehearsal

Start FastAPI using the [backend setup](../docs/backend.md), then set
`TICKET_API_BASE_URL=http://127.0.0.1:8000/api/v1` in the Streamlit terminal.
The Streamlit page should say it is connected to that API. Pick a row from the inbox and click **Analyze ticket**. Manual intake is available under **New ticket** in the sidebar.

| Ticket | Expected result |
| --- | --- |
| Finance App sign-in loop. Enter Finance App, version 5.2, Production, and FIN-SESSION-12. Set high impact and medium urgency. | P2 classification and a cited sign-in procedure. Open the source, record a simulated attempted action, and confirm resolution. |
| Same Finance App ticket with version 0.1. | No applicable evidence. Review the handoff. |
| Broken monitor stand. The monitor tilts left after a bracket snapped. | `NO_EVIDENCE` and a handoff for an analyst to follow up. |

The Streamlit integration check verified that selecting an incoming ticket creates no run until **Analyze ticket**. It also verified the metrics view after resolution. Streamlit's UI test harness submitted all three scenarios to the running FastAPI backend, verified the live Groq recommendation and its source excerpt, and confirmed that the attempted action and resolution appeared in the audit record. The rehearsal used SQLite and TF-IDF plus BM25.

For a no-key rehearsal the backend uses `GENERATION_MODE=verbatim` and shows
the exact source action. For the shared demo set the Groq key and generation
mode in the backend's environment, use PostgreSQL, and point the hosted
Streamlit app at the public FastAPI URL ending in `/api/v1`.

See the [demo readiness review](../docs/demo-readiness.md) and the [held-out results and manual MTTR protocol](../docs/evaluation.md).

## React/Vite: Thanha's Ticket Desk demo

From `frontend/`, with Node.js 22.12 or later:

```powershell
npm.cmd ci
npm.cmd run dev
```

Open the URL printed by Vite. The default demo uses the first 10 rows from `data/it_ticket_dataset_v1/demo_tickets.csv`, keeping their IDs, titles, descriptions, status, and priority. These unresolved records have no reviewed demo procedures, so **Suggest a solution** shows **Needs review** until live analysis is connected. The UI can also create tickets manually. Demo submissions persist in browser local storage under `ticket-desk.demo.replies`; drafts and conversations are per-ticket for the page session.

To connect FastAPI, copy `.env.example` to `.env.local`, set `VITE_API_BASE_URL=http://localhost:8000/api/v1`, and restart Vite. Allow the Vite origin in FastAPI CORS or use a same-origin proxy. Open an existing live ticket by ID with `?ticket=<ticket_id>`. Analysis polls the ticket's original run and shows cited steps or handoff reasons. `VITE_DESK_EXTENSIONS=true` enables queue, chat, and reply routes only if the backend implements the additional endpoints described in the frontend guide; these are outside `docs/openapi.json`.

React checks and build:

```powershell
npx.cmd playwright install chromium
npm.cmd test
npm.cmd run build
npm.cmd run preview
```

If Microsoft Edge is installed, set `$env:PLAYWRIGHT_CHANNEL="msedge"` to use it for browser tests. Serve `dist/` on a static host.
