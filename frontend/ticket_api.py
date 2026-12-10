"""Small client for the checked-in v1 contract and its local demo fixtures."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


CONTRACT_PATH = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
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


DEMO_ROWS = [
    ("Printer stuck offline", "Printing", "The Finance printer shows Offline on my laptop. My teammates can still print to it. My print jobs stay in the queue."),
    ("Outlook won't sync", "Email", "New mail appears in webmail. Desktop Outlook shows Working Offline."),
    ("Monitor flickers", "Display", "My external monitor flickers when I connect it to the dock."),
    ("Shared drive missing", "Storage", "The team drive disappeared from File Explorer after sign-in."),
    ("Teams audio cuts out", "Meetings", "People hear gaps in my audio during team calls."),
    ("Laptop battery drains", "Hardware", "The battery runs down within an hour after a full charge."),
    ("Excel file won't open", "Office apps", "Excel opens normally but closes when I open the expense workbook."),
    ("Dock display not detected", "Display", "The dock charges the laptop, but the external screen stays blank."),
    ("Wi-Fi keeps disconnecting", "Network", "My laptop drops the office Wi-Fi connection every few minutes."),
    ("Webcam unavailable", "Hardware", "The meeting app cannot find the built-in camera."),
    ("Calendar invites missing", "Email", "Two meeting invitations are missing from my desktop calendar."),
    ("Headset microphone is quiet", "Audio", "Colleagues can barely hear my USB headset microphone."),
    ("Scanner saves blank pages", "Printing", "The reception scanner creates blank PDFs."),
    ("Project folder is read-only", "Storage", "I can view the project files but cannot save my edits."),
    ("Laptop clock is incorrect", "System", "My laptop displays the wrong time after restarting."),
    ("Presentation font changed", "Office apps", "The slides show different fonts on the conference PC."),
    ("Bluetooth mouse disconnects", "Hardware", "The mouse stops responding after the laptop wakes up."),
    ("Mailbox search is slow", "Email", "Searching older messages takes several minutes."),
    ("Second screen is mirrored", "Display", "Both screens show the same content during presentations."),
    ("Meeting room speaker is silent", "Audio", "The room speaker is selected but plays no audio."),
]


def demo_tickets() -> list[dict]:
    return [
        {
            "ticket_id": f"IT-{1042 - i}",
            "run_id": f"run-demo-{1042 - i}",
            "title": title,
            "description": description,
            "category": category,
            "status": "open",
            "impact": "medium",
            "urgency": "medium",
        }
        for i, (title, category, description) in enumerate(DEMO_ROWS)
    ]


def demo_run(ticket_id: str) -> dict:
    name = "recommendation" if ticket_id == "IT-1042" else "escalation"
    result = fixture(name)
    result["ticket_id"] = ticket_id
    result["run_id"] = f"run-demo-{ticket_id[3:]}"
    if name == "escalation":
        result["handoff"]["summary"] = "No reviewed demo procedure covers this ticket. Send it to the service desk for investigation."
        result["candidates"] = []
    return result
