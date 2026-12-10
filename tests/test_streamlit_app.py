import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class TicketDeskUiTests(unittest.TestCase):
    def setUp(self):
        app_path = Path(__file__).resolve().parents[1] / "frontend" / "streamlit_app.py"
        self.app = AppTest.from_file(str(app_path), default_timeout=20).run()
        self.assertEqual(len(self.app.exception), 0)

    def test_csv_queue_and_drafts_are_separate_by_ticket(self):
        app = self.app
        queue = [button for button in app.button if button.key and button.key.startswith("queue_")]
        self.assertEqual(len(queue), 10)
        self.assertFalse(any(button.label == "New ticket" for button in app.button))
        self.assertFalse(any("Record attempted action" in expander.label or "Confirm ticket outcome" in expander.label for expander in app.expander))
        app.text_area(key="draft_TCK-002601").set_value("My own note").run()
        app.button(key="queue_TCK-002602").click().run()
        self.assertEqual(app.text_area(key="draft_TCK-002602").value, "")
        app.button(key="queue_TCK-002601").click().run()
        self.assertEqual(app.text_area(key="draft_TCK-002601").value, "My own note")
        self.assertEqual(len(app.exception), 0)

    def test_demo_handoff_keeps_reply_editable(self):
        app = self.app
        app.button(key="analyze_TCK-002601").click().run()
        self.assertTrue(any("Needs review" in warning.value for warning in app.warning))
        app.text_area(key="draft_TCK-002601").set_value("Manual response").run()
        self.assertEqual(app.text_area(key="draft_TCK-002601").value, "Manual response")
        self.assertEqual(len(app.exception), 0)

    def test_demo_reply_gives_blank_feedback_and_shows_saved_text(self):
        app = self.app
        button = app.button(key="reply_submit_TCK-002601")
        self.assertFalse(button.disabled)
        button.click().run()
        self.assertTrue(any("Write a reply" in warning.value for warning in app.warning))
        app.text_area(key="draft_TCK-002601").set_value("Reviewed response").run()
        app.button(key="reply_submit_TCK-002601").click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Demo reply submitted for TCK-002601" in item.value for item in app.success))
        self.assertEqual(app.text_area(key="draft_TCK-002601").value, "")
        self.assertEqual(app.session_state["receipts"]["TCK-002601"], "Reviewed response")


    def test_source_search_preserves_form_and_results_separately(self):
        source = {
            "source_id": "KB-DEMO",
            "title": "Sign-in guide",
            "source_type": "knowledge_article",
            "status": "approved",
            "source_version": "1",
            "procedure": "Check the recorded version.",
        }
        page = {"items": [source], "total": 1, "index_version": "test-index"}
        with (patch("ticket_api.DEMO_MODE", False),
              patch("ticket_api.get_queue", return_value={"items": [], "total": 0, "limit": 20}),
              patch("analyst_tools.search_sources", return_value=page) as search,
              patch("analyst_tools.get_source", return_value=source)):
            app = self.app.run()
            app.radio[0].set_value("Source search").run()
            self.assertEqual(len(app.exception), 0)
            next(entry for entry in app.text_input if entry.label == "Application").set_value("Finance App")
            next(button for button in app.button if button.label == "Search sources").click().run()
            self.assertEqual(len(app.exception), 0)
            search.assert_called_once_with({"application": "Finance App"})
            self.assertEqual(app.session_state["source_search_result"]["total"], 1)


if __name__ == "__main__":
    unittest.main()
