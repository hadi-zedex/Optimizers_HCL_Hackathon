"""Small client for the checked-in v1 contract and its local demo fixtures."""

from __future__ import annotations

import csv
import json
import os
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


CONTRACT_PATH = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
DEMO_CSV_PATH = Path(__file__).resolve().parents[1] / "data" / "it_ticket_dataset_v1" / "demo_tickets.csv"
API_BASE_URL = os.getenv("TICKET_API_BASE_URL", "").rstrip("/")
DEMO_MODE = not API_BASE_URL


class ApiError(Exception):
    def __init__(self, message: str, *, retryable: bool = False, fields: list[dict] | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.fields = fields or []


def fixture(name: str) -> dict:
    """Read the contract's example rather than maintain a second response shape."""
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    return contract["components"]["examples"][name]["value"]


def request(method: str, path: str, payload: dict | None = None, key: str | None = None) -> dict:
    if DEMO_MODE:
        raise ApiError("The API is not configured.")
    if method == "POST" and not key:
        raise ValueError("POST requests require an Idempotency-Key.")
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    if key:
        headers["Idempotency-Key"] = key
    req = Request(API_BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=15) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            detail = json.load(exc)["error"]
            message = detail.get("message", "Request failed.")
            retryable = detail.get("retryable", False)
            fields = detail.get("fields", [])
        except (ValueError, KeyError, TypeError):
            message, retryable, fields = f"Request failed ({exc.code}).", exc.code >= 500, []
        raise ApiError(message, retryable=retryable, fields=fields) from exc
    except (URLError, TimeoutError) as exc:
        raise ApiError("The API is unavailable. Please try again.", retryable=True) from exc


def new_key() -> str:
    return str(uuid.uuid4())


def submit_ticket(payload: dict, key: str) -> dict:
    return request("POST", "/tickets", payload, key)


def get_queue(query: str = "", status: str | None = None, *, offset: int = 0) -> dict:
    params = {"limit": 20, "offset": offset}
    if query.strip():
        params["q"] = query.strip()
    if status:
        params["status"] = status
    return request("GET", "/queue?" + urlencode(params))


def analyze_queue_ticket(queue_id: str, key: str) -> dict:
    return request("POST", f"/queue/{quote(queue_id, safe='')}/analysis", key=key)


def get_metrics() -> dict:
    return request("GET", "/metrics")


def search_sources(filters: dict) -> dict:
    return request("GET", "/sources?" + urlencode(filters))


def record_feedback(run_id: str, payload: dict, key: str) -> dict:
    return request("POST", f"/runs/{quote(run_id, safe='')}/feedback", payload, key)


def set_duplicate(ticket_id: str, actor: str, source_id: str | None) -> dict:
    return request("PUT", f"/tickets/{quote(ticket_id, safe='')}/duplicate",
                   {"actor_label": actor, "source_id": source_id})


def export_audit(run_id: str, payload: dict, key: str) -> dict:
    return request("POST", f"/runs/{quote(run_id, safe='')}/exports", payload, key)


def get_ticket(ticket_id: str) -> dict:
    return request("GET", f"/tickets/{quote(ticket_id, safe='')}")


def get_run(run_id: str) -> dict:
    return request("GET", f"/runs/{quote(run_id, safe='')}")


def acknowledge_display(run_id: str) -> dict:
    return request("PUT", f"/runs/{quote(run_id, safe='')}/display", {})


def get_source(source_id: str, index_version: str) -> dict:
    return request(
        "GET",
        f"/sources/{quote(source_id, safe='')}?index_version={quote(index_version, safe='')}",
    )


def record_action(ticket_id: str, payload: dict, key: str) -> dict:
    return request("POST", f"/tickets/{quote(ticket_id, safe='')}/actions", payload, key)


def resolve_ticket(ticket_id: str, payload: dict, key: str) -> dict:
    return request("POST", f"/tickets/{quote(ticket_id, safe='')}/resolution", payload, key)


def demo_tickets() -> list[dict]:
    with DEMO_CSV_PATH.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    return [
        {
            "ticket_id": row["ticket_id"],
            "run_id": f"run-demo-{row['ticket_id']}",
            "title": row["title"],
            "description": row["description"],
            "category": row["category"],
            "status": row["status"],
            "priority": row["priority"],
            "impact": row["impact"],
            "urgency": row["urgency"],
        }
        for row in rows[:10]
    ]


def demo_run(ticket_id: str) -> dict:
    ticket = next((row for row in demo_tickets() if row["ticket_id"] == ticket_id), None)
    if ticket is None:
        raise ValueError(f"Unknown demo ticket: {ticket_id}")
    result = fixture("escalation")
    result["ticket_id"] = ticket_id
    result["run_id"] = ticket["run_id"]
    result["classification"]["category"] = ticket["category"] or "Unclassified"
    result["classification"]["priority"] = ticket["priority"]
    result["handoff"]["summary"] = "No reviewed demo procedure covers this ticket. Send it to the service desk for investigation."
    result["handoff"]["considered_source_ids"] = []
    result["candidates"] = []
    return result
