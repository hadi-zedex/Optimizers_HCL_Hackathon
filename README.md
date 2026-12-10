# IT Ticket Analysis & Resolution Assistant

An AI-powered IT Ticket Analysis and Resolution Assistant built by Team Optimizers for the HCLTech Hackathon. It combines a FastAPI RAG backend—featuring evidence-gated retrieval, priority assessment, cited resolution steps, and analyst outcome tracking—with a React/Vite Ticket Desk frontend.

## Run on Localhost

### Prerequisites

- Python 3.11 or newer
- Node.js 22.12 or newer

### 1. Start the Backend (`http://127.0.0.1:8000`)

From the repository root in PowerShell:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
$env:GENERATION_MODE = "verbatim"
.venv/Scripts/python.exe -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8000
```

- Uses local SQLite storage and TF-IDF/BM25 retrieval with verbatim source recommendations (no API key required).
- To use Groq instead, set `$env:GROQ_API_KEY = "<your-key>"` and `$env:GENERATION_MODE = "groq"`.
- API docs: `http://127.0.0.1:8000/docs` | Readiness check: `http://127.0.0.1:8000/readyz`

### 2. Start the Frontend (`http://localhost:5173`)

In a second PowerShell terminal:

```powershell
cd frontend
Copy-Item .env.example .env.local
```

Set `VITE_API_BASE_URL=http://localhost:8000/api/v1` in `frontend/.env.local` to connect to the local FastAPI backend (or leave it blank to run the standalone frontend demo), then run:

```powershell
npm.cmd ci
npm.cmd run dev
```

Open the localhost URL printed by Vite (typically `http://localhost:5173`) in your browser.
