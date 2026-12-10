import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
