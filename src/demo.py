"""Serve the built React desk and the ticket API from one origin."""
import os

from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles

from .backend.contract import ROOT

dist = ROOT / "frontend" / "dist"
if not (dist / "index.html").is_file():
    raise RuntimeError("Build the React desk first with npm --prefix frontend run build.")

load_dotenv(ROOT / ".env")
try:
    import chromadb  # noqa: F401
    import sentence_transformers  # noqa: F401
    _default_retrieval = "bge"
except ImportError:
    _default_retrieval = "tfidf"
os.environ.setdefault("RETRIEVAL_MODE", _default_retrieval)
os.environ.setdefault("GENERATION_MODE", "groq" if os.getenv("GROQ_API_KEY") else "verbatim")
os.environ.setdefault("SEED_DEMO_TICKETS", "1")

from .backend.main import app

app.mount("/", StaticFiles(directory=dist, html=True), name="ticket-desk")
