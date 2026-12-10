# Ticket Desk

For the working React and FastAPI demo, build the frontend and serve both components from the same address using the [integrated demo guide](../docs/react-demo.md). The development server below also supports standalone UI testing.

Thanha Fathima owns this React/Vite workspace. From this directory, run the following commands with Node.js 22.12 or later.

```powershell
npm.cmd ci
npm.cmd run dev
```

Open the URL printed by Vite. The default demo runs without a backend. The queue contains the first 10 records from data/it_ticket_dataset_v1/demo_tickets.csv, preserving their IDs, titles, full descriptions, status and priority. Select a ticket, write a reply and click **Submit**. These unresolved dataset records have no reviewed demo procedures, so **Suggest a solution** shows **Needs review** until live analysis is connected. The workspace displays the reviewed text beside its ticket ID. Demo submissions persist under `ticket-desk.demo.replies` in browser local storage. Drafts and conversations belong to each ticket for the current page session.

## FastAPI connection

Copy `.env.example` to `.env.local`, set `VITE_API_BASE_URL=http://localhost:8000/api/v1`, and restart Vite. Allow the frontend origin in FastAPI's CORS settings or use a same-origin `/api/v1` proxy. Vite embeds these public settings at build time.

Open an existing ticket by ID in the queue or with `?ticket=<ticket_id>`. **Suggest a solution** polls the ticket's original run. The workspace displays recommendations with prerequisites, cited steps and versioned source details, or the handoff reason. It acknowledges a recommendation when displayed. Retry after an interruption reads the same run.

The [v1 contract](../docs/api-contract.md) has no queue-listing, chat, or reply-storage endpoint. The baseline UI allows local drafting and labels unavailable actions. Set `VITE_DESK_EXTENSIONS=true` when the backend also implements the guide's `GET /tickets?limit=20`, `POST /tickets/{id}/chat`, and `POST /tickets/{id}/replies` under the API prefix. These routes use the guide's summary, answer and receipt shapes. Submission sends the reviewed text with an idempotency key. The backend must enforce replay protection. Ticket details and analysis use the checked-in v1 schema.

## Verification and production build

```powershell
npx.cmd playwright install chromium
npm.cmd test
npm.cmd run build
npm.cmd run preview
```

With Microsoft Edge installed, set `$env:PLAYWRIGHT_CHANNEL="msedge"` to use Edge for testing. Browser tests exercise the demo and a simulated server using the OpenAPI examples. Serve the generated `dist/` directory on a static host.

## Enter tickets manually

Click **New ticket**, enter a title and full description, optionally choose impact and urgency, then click **Create ticket**. Repeat for each additional query. Each new ticket appears at the top of the queue and opens immediately. Demo tickets entered this way survive refresh in browser local storage. Custom demo queries show a handoff when requesting a solution because these records have no reviewed demo procedures.

In live mode, creation uses the contracted POST /api/v1/tickets route and its Idempotency-Key header. FastAPI queues the original analysis on creation. Click **Suggest a solution** to view its result.
