# Run the backend

The FastAPI service uses the existing [v1 API contract](api-contract.md). Frontends use `http://127.0.0.1:8000/api/v1` as their local API base URL. Run these PowerShell commands from the repository root with Python 3.11 or newer.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
$env:GENERATION_MODE = "verbatim"
$env:CORS_ALLOWED_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
.venv/Scripts/python.exe -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://127.0.0.1:8000/docs). Wait for [readiness](http://127.0.0.1:8000/readyz) to return HTTP 200. This setup uses a local SQLite file to preserve tickets between restarts, TF-IDF and BM25 to retrieve evidence, and the applicable procedure's exact wording for recommendations. A run's audit identifies the retrieval and generation modes. Use synthetic tickets with this demo.

## Try a demo ticket

In a second PowerShell terminal, submit this ticket and poll the link returned by the API. Use a new idempotency key for a new ticket and keep the same key when retrying one submission.

```powershell
$api = "http://127.0.0.1:8000"
$body = @{
    title = "Finance App login sends me back to sign-in"
    description = "Login loops after entering my password on version 5.2. Error FIN-SESSION-12."
    application = "Finance App"
    app_version = "5.2"
    environment = "Production"
    impact = "high"
    urgency = "medium"
} | ConvertTo-Json
$headers = @{ "Idempotency-Key" = [guid]::NewGuid().ToString() }
$ticket = Invoke-RestMethod "$api/api/v1/tickets" -Method Post -Headers $headers -ContentType "application/json" -Body $body
do {
    Start-Sleep -Milliseconds 500
    $run = Invoke-RestMethod "$api$($ticket.run_url)"
} while ($run.status -in "queued", "running")
$run | ConvertTo-Json -Depth 10
```

Expect priority P2 and a cited sign-in procedure. In Swagger UI, acknowledge display with `PUT /api/v1/runs/{run_id}/display`, view the cited source with the run's `index_version`, then record an attempted action and confirm the outcome. To exercise a handoff, submit a second ticket with title `Broken monitor stand` and description `The monitor tilts left after a bracket snapped.` To exercise a version mismatch, repeat the finance example with `app_version` set to `0.1`.

## Configure the shared backend

For a separately hosted browser frontend, set `CORS_ALLOWED_ORIGINS` to its origin, including scheme and any port. Separate multiple origins with commas. The React frontend build uses `VITE_API_BASE_URL` ending in `/api/v1`. Server-side Streamlit requests can use the same API without browser CORS configuration.

Set `DATABASE_URL` to the team's PostgreSQL URL, `GROQ_API_KEY` to the server-side secret, and `GENERATION_MODE=groq`. For the agreed dense retrieval path, install `requirements-rag.txt` with CPU PyTorch and set `RETRIEVAL_MODE=bge`. Set `BGE_REVISION` to the approved model revision when freezing the evaluation setup. PostgreSQL stores the source snapshots and embeddings used to rebuild Chroma. Groq requests use strict structured output to choose a supplied action. The API verifies that the returned instruction exactly matches its cited procedure. [Groq structured outputs](https://console.groq.com/docs/structured-outputs)

Use a single Uvicorn worker for this demo. The server host needs to set its port and bind to `0.0.0.0`. Check `/readyz`, cold start, memory use, restart recovery, and provider quota on the chosen host. Set `FREEZE_INDEX=1` during evaluation to keep queued approvals from changing the active index. The evaluator dataset stays out of source search and prompts. Startup training joins reviewed labels to historical ticket IDs only. The applicability rule requires a matching diagnostic code and compatible context, so some relevant cases with incomplete diagnostic information will produce a handoff.

## Verify changes

```powershell
.venv/Scripts/python.exe -m pip install pytest
.venv/Scripts/python.exe -m pytest -q
```

All 11 local tests passed during integration. An HTTP smoke test against Uvicorn verified health and readiness, browser preflight, idempotent submission, a cited P2 recommendation, versioned source lookup, display acknowledgement, the no-evidence handoff, analyst closure, and metrics using temporary SQLite, TF-IDF/BM25, and verbatim generation. The integration changes include configurable browser origins and parsing semicolon-separated article versions.

The tests check the OpenAPI contract, concurrent replay, citations, display timing, escalation and closure, review publication, masking, audit, metrics, and recovery after a generation attempt was reserved. They use temporary SQLite databases and local or controlled generation. A separate BGE and Chroma smoke check produced a cited result with 1,865 stored vectors. The initial build took about five minutes here, including the model download. A repeat check restored 22 representative vectors from SQLite in a new Chroma collection without recomputing them. The shared deployment still needs verification on the configured PostgreSQL and Groq services and the selected host.
