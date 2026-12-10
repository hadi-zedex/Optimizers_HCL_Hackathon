import csv
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
import ticket_api


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, *_args):
        return b'{"ticket_id":"ticket-demo-01"}'


class TicketApiTests(unittest.TestCase):
    def test_contract_fixture_contains_cited_recommendation(self):
        run = ticket_api.fixture("recommendation")
        self.assertEqual(run["status"], "recommended")
        self.assertTrue(run["suggestions"][0]["steps"][0]["citations"])

    def test_demo_queue_matches_ten_csv_tickets(self):
        tickets = ticket_api.demo_tickets()
        with ticket_api.DEMO_CSV_PATH.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(tickets), 10)
        self.assertEqual(len({t["ticket_id"] for t in tickets}), 10)
        for ticket, row in zip(tickets, rows[:10]):
            for field in ("ticket_id", "title", "description", "priority", "status"):
                self.assertEqual(ticket[field], row[field])

    def test_post_requires_idempotency_key(self):
        with patch.object(ticket_api, "DEMO_MODE", False):
            with self.assertRaises(ValueError):
                ticket_api.request("POST", "/tickets", {"title": "Printer"})

    def test_submission_uses_v1_route_and_key(self):
        captured = []

        def fake_open(req, timeout):
            captured.append((req, timeout))
            return FakeResponse()

        with patch.object(ticket_api, "DEMO_MODE", False), patch.object(
            ticket_api, "API_BASE_URL", "http://localhost:8000/api/v1"
        ), patch.object(ticket_api, "urlopen", fake_open):
            result = ticket_api.submit_ticket({"title": "Printer", "description": "Offline"}, "stable-key")
        self.assertEqual(result["ticket_id"], "ticket-demo-01")
        req, timeout = captured[0]
        self.assertEqual(req.full_url, "http://localhost:8000/api/v1/tickets")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Idempotency-key"), "stable-key")
        self.assertEqual(json.loads(req.data), {"title": "Printer", "description": "Offline"})
        self.assertEqual(timeout, 15)

    def test_validation_error_preserves_field_feedback(self):
        body = {"error": {"message": "Title is required.", "fields": [{"field": "title", "message": "Enter a title."}], "retryable": False}}

        def fail(_req, timeout):
            raise HTTPError("http://localhost/api/v1/tickets", 422, "Invalid", {}, BytesIO(json.dumps(body).encode()))

        with patch.object(ticket_api, "DEMO_MODE", False), patch.object(
            ticket_api, "API_BASE_URL", "http://localhost/api/v1"
        ), patch.object(ticket_api, "urlopen", fail):
            with self.assertRaises(ticket_api.ApiError) as caught:
                ticket_api.submit_ticket({"title": ""}, "key")
        self.assertEqual(str(caught.exception), "Title is required.")
        self.assertEqual(caught.exception.fields[0]["field"], "title")


if __name__ == "__main__":
    unittest.main()
