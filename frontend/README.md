# Ticket Desk frontends

The repository currently contains two frontend implementations for the same v1 API contract. **Vishnu C S** owns the Streamlit analyst interface in `streamlit_app.py` and `ticket_api.py`. **Thanha Fathima** owns the React/Vite workspace in `src/`. The team plan selects Streamlit for the hosted demo; the React workspace is a separate prototype. Run one frontend at a time.

## Streamlit: Vishnu's contract-fixture demo

From the repository root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run frontend/streamlit_app.py
```

With `TICKET_API_BASE_URL` unset, the queue reads all 10 records from `data/it_ticket_dataset_v1/demo_tickets.csv`, preserving their IDs, titles, descriptions, statuses, and priorities. Select `TCK-002601` and click **Suggest a solution** to see an evidence-gap handoff. You can still write a manual demo reply. Demo replies and drafts last for the Streamlit session. The Streamlit new-ticket form has been removed.

For FastAPI, set `$env:TICKET_API_BASE_URL = "http://localhost:8000/api/v1"` before starting Streamlit. The live interface opens an existing ticket with `?ticket_id=<ticket ID>`, reads its details, polls the original run, acknowledges a displayed recommendation, and reads versioned sources. The Streamlit action and ticket-outcome controls have been removed. The v1 contract has no queue-listing, follow-up chat, or final-reply route. Unsupported controls are disabled in live mode. The API must be reachable from the Streamlit host.

Streamlit checks:

```powershell
python -m unittest discover -s tests -v
```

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
