"""Run with python -m unittest discover -s frontend_streamlit -p "test_*.py"."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).parent))
import ticket_api as api

APP = str(Path(__file__).with_name("app.py"))


def button(app, label):
    return next(item for item in app.button if item.label == label)


class WorkspaceTest(unittest.TestCase):
    def test_csv_queue_draft_isolation_and_submission(self):
        with patch.object(api, "DEMO", True), patch.object(api, "CAN_REPLY", True):
            app = AppTest.from_file(APP).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.session_state["tickets"]), 10)
            first = "TCK-002601"
            second = "TCK-002602"
            self.assertIn("FIN-SESSION-12", app.session_state["tickets"][first]["description"])
            app.text_area(key="draft:" + first).set_value("Please share the error.").run()
            app.button(key="select:" + second).click().run()
            self.assertEqual(app.text_area(key="draft:" + second).value, "")
            app.button(key="select:" + first).click().run()
            self.assertEqual(app.text_area(key="draft:" + first).value, "Please share the error.")
            button(app, "✧ Suggest a solution").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["work"][first]["messages"][0]["kind"], "handoff")
            button(app, "Submit").click().run()
            self.assertEqual(app.text_area(key="draft:" + first).value, "")
            self.assertEqual(app.session_state["work"][first]["receipts"][0]["text"], "Please share the error.")

    def test_manual_intake(self):
        with patch.object(api, "DEMO", True), patch.object(api, "CAN_REPLY", True):
            app = AppTest.from_file(APP).run()
            button(app, "New ticket").click().run()
            next(item for item in app.text_input if item.label == "Title").set_value("VPN access")
            next(item for item in app.text_area if item.label == "Description").set_value("Connection fails with error 812")
            button(app, "Create ticket").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.session_state["tickets"]), 11)
            ticket = app.session_state["tickets"][app.session_state["selected"]]
            self.assertEqual(ticket["title"], "VPN access")

    def test_live_recommendation_and_copy(self):
        examples = json.loads((Path(__file__).parents[1] / "docs/openapi.json").read_text(encoding="utf-8"))["components"]["examples"]
        ticket = dict(examples["ticket"]["value"], id="ticket-demo-01")
        with patch.object(api, "DEMO", False), patch.object(api, "CAN_REPLY", False), patch.object(api, "seed_tickets", return_value=[ticket]), patch.object(api, "read_run", return_value=examples["recommendation"]["value"]) as read, patch.object(api, "acknowledge") as ack:
            app = AppTest.from_file(APP).run()
            read.assert_not_called()
            button(app, "✧ Suggest a solution").click().run()
            self.assertFalse(app.exception)
            ack.assert_called_once_with("run-demo-01")
            button(app, "Copy to reply").click().run()
            self.assertFalse(app.exception)
            self.assertIn("Print a test page", app.text_area(key="draft:ticket-demo-01").value)


if __name__ == "__main__":
    unittest.main()
