# Run the React ticket demo

This branch combines the React Ticket Desk from `Thanha_HCL` with the FastAPI worker from `backend`. Python 3.12, Node.js 22.12 or newer, and npm are required. Run the following PowerShell commands from the repository root.

```powershell
git switch demo/react
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-rag.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

For Groq generation, set `GROQ_API_KEY` in the root `.env` on the server. Keep this file local. The production frontend uses the relative API path `/api/v1`. Remove any development override for `VITE_API_BASE_URL` before building.

```powershell
.venv/Scripts/python.exe -m uvicorn src.demo:app --host 127.0.0.1 --port 8000
```

Wait for HTTP 200 at [readiness](http://127.0.0.1:8000/readyz), then open [Ticket Desk](http://127.0.0.1:8000). The first launch downloads the embedding model and indexes the synthetic corpus. Later launches restore its vectors from the database. Use one worker. Local tickets and embeddings persist in the ignored `ticket-demo.sqlite3` file. Set `DATABASE_URL` to use PostgreSQL.

## Demonstrate the workflow

1. Click **New ticket**, then **Fill example ticket**. Expand **Diagnostic context** to see Finance App, version 5.2, Production, and error FIN-SESSION-12. Create the ticket.
2. Click **Suggest a solution**. Inspect the P2 classification and open the citation to see the procedure from the run's index version.
3. Enter an **Analyst label** and an **Observed outcome or note**. Save feedback, record the attempted step, and confirm resolution once the example issue is fixed. Open **View run audit** for retrieval ranks, model configuration, display time, feedback, and the linked action. The page URL retains the ticket ID for reopening or sharing on the same instance.
4. Create a second ticket titled `Broken monitor stand` with description `The monitor tilts left after a bracket snapped.`. Request a solution and inspect the `NO_EVIDENCE` handoff.

The integrated entry point defaults to BGE embeddings, Chroma, and BM25 retrieval. With a Groq key, LangChain sends a masked ticket and applicable evidence to Groq. The backend checks the model's selected instruction against its source before display. Without a key the integrated entry point uses the verbatim procedure. Select `GENERATION_MODE=groq` explicitly to exercise provider-unavailable handoffs. For a smaller local setup, install `requirements.txt` and set `RETRIEVAL_MODE=tfidf` before starting the server.

## Repeat the live browser check

With the server ready, run these commands. The test creates synthetic tickets and records a resolution in the connected database. Use a separate local database for test runs when preserving demo metrics.

```powershell
cd frontend
$env:PLAYWRIGHT_CHANNEL = "msedge"
npm.cmd exec -- playwright test --config playwright.live.config.js
```

The test submits both cases through the production browser UI. It checks the source version and excerpt, feedback and action receipts, saved resolution after refresh, and the handoff. Use `DEMO_URL` to target a different instance. Without Microsoft Edge, install Playwright Chromium and leave `PLAYWRIGHT_CHANNEL` unset.

## Verification on this branch

The 11 backend tests and three existing React browser tests passed. The production build passed. A separate Edge run against FastAPI and real Groq generation verified the finance recommendation, exact versioned citation, display receipt, analyst feedback, linked action, persisted closure and the monitor handoff. That run used SQLite and TF-IDF/BM25. The broader evaluation scorecard and a public deployment remain pending.
