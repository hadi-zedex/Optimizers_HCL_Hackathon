"""Synthetic incoming tickets for rehearsing a support desk inbox."""
from functools import lru_cache

from .knowledge import DATA, csv_rows, mask


def dataset_intake(row):
    """Load the same masked intake fields for the inbox and offline evaluation."""
    reporter = row.get("reporter_name")
    fields = ("title", "description", "application", "app_version", "environment", "service", "impact", "urgency")
    payload = {field: mask(row[field], reporter) if row[field] else None for field in fields}
    payload["symptoms"] = [mask(row["symptoms"], reporter)] if row.get("symptoms") else []
    payload["actions_already_tried"] = [mask(row["actions_tried"], reporter)] if row.get("actions_tried") else []
    return payload


@lru_cache(maxsize=1)
def demo_inbox():
    finance = {
        "title": "Finance App sign-in loop",
        "description": "Login loops after entering my password. The screen showed FIN-SESSION-12.",
        "application": "Finance App", "app_version": "5.2", "environment": "Production",
        "exact_error": "FIN-SESSION-12", "impact": "high", "urgency": "medium",
    }
    inbox = {
        "demo-finance": finance,
        "demo-version": {
            **finance, "title": "Finance App sign-in loop on a different version", "app_version": "0.1",
        },
        "demo-monitor": {
            "title": "Broken monitor stand", "description": "The monitor tilts left after a bracket snapped.",
        },
    }
    inbox.update({
        row["ticket_id"]: dataset_intake(row) for row in csv_rows(DATA / "demo_tickets.csv")
    })
    return inbox
