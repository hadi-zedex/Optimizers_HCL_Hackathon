"""FastAPI v1 client and CSV-backed demo for Ticket Desk."""
import csv
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = os.getenv("TICKET_API_BASE_URL", "").rstrip("/")
DEMO = not BASE
EXTENSIONS = os.getenv("TICKET_DESK_EXTENSIONS", "false").lower() == "true"
CAN_REPLY = DEMO or EXTENSIONS


def request(path, method="GET", payload=None, key=None):
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if key:
        headers["Idempotency-Key"] = key
    try:
        with urlopen(Request(BASE + path, data=body, headers=headers, method=method), timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            message = json.load(error)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = f"The API returned HTTP {error.code}."
        raise RuntimeError(message) from error
    except (URLError, TimeoutError, ValueError, OSError) as error:
        raise RuntimeError("Could not reach the API or read its response. Please retry.") from error


def seed_tickets():
    if not DEMO:
        if EXTENSIONS:
            return request("/tickets?limit=20")["items"]
        return []
    source = Path(__file__).resolve().parents[1] / "data/it_ticket_dataset_v1/demo_tickets.csv"
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))[:10]
    return [
        {
            "id": row["ticket_id"],
            "title": row["title"],
            "description": row["description"],
            "priority": row["priority"],
            "category": row["category"] or "Unclassified",
            "status": row["status"],
        }
        for row in rows
    ]


def get_ticket(ticket_id):
    ticket = request("/tickets/" + quote(ticket_id, safe=""))
    if ticket["ticket_id"] != ticket_id:
        raise RuntimeError("The API returned a different ticket ID.")
    return {**ticket, "id": ticket_id}


def create_ticket(payload, key):
    if DEMO:
        return {**payload, "id": "IT-" + str(uuid4())[:8], "status": "Open",
                "category": "Unclassified", "priority": "Awaiting analysis"}
    accepted = request("/tickets", "POST", payload, key)
    return get_ticket(accepted["ticket_id"])


def read_run(ticket):
    run = request("/runs/" + quote(ticket["run_id"], safe=""))
    if run["ticket_id"] != ticket["id"] or run["run_id"] != ticket["run_id"]:
        raise RuntimeError("The analysis does not belong to the selected ticket.")
    return run


def acknowledge(run_id):
    return request("/runs/" + quote(run_id, safe="") + "/display", "PUT")


def source_detail(source_id, version):
    return request("/sources/" + quote(source_id, safe="") + "?" + urlencode({"index_version": version}))


def follow_up(ticket_id, question, key):
    return request("/tickets/" + quote(ticket_id, safe="") + "/chat", "POST", {"question": question}, key)


def save_reply(ticket_id, text, key):
    if DEMO:
        return {"ticket_id": ticket_id, "reply_id": str(uuid4()), "text": text, "client_request_id": key}
    receipt = request("/tickets/" + quote(ticket_id, safe="") + "/replies", "POST",
                      {"text": text, "client_request_id": key}, key)
    if receipt["ticket_id"] != ticket_id or not receipt.get("reply_id"):
        raise RuntimeError("Could not confirm the reply was saved.")
    return {**receipt, "text": text}
