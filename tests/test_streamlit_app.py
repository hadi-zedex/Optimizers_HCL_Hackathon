import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class TicketDeskUiTests(unittest.TestCase):
    def setUp(self):
        app_path = Path(__file__).resolve().parents[1] / "frontend" / "streamlit_app.py"
        self.app = AppTest.from_file(str(app_path), default_timeout=20).run()
        self.assertEqual(len(self.app.exception), 0)

    def test_copy_preserves_draft_across_ticket_switches(self):
        app = self.app
        app.button(key="analyze_IT-1042").click().run()
        self.assertEqual(len(app.exception), 0)
        app.text_area(key="draft_IT-1042").set_value("My own note").run()
        app.button(key="copy_IT-1042_suggestion-demo-01").click().run()
        self.assertIn("My own note\n\nRemove", app.text_area(key="draft_IT-1042").value)
        app.button(key="queue_IT-1041").click().run()
        self.assertEqual(app.text_area(key="draft_IT-1041").value, "")
        app.button(key="queue_IT-1042").click().run()
        self.assertIn("My own note\n\nRemove", app.text_area(key="draft_IT-1042").value)
        self.assertEqual(len(app.exception), 0)

    def test_demo_handoff_keeps_reply_editable(self):
        app = self.app
        app.button(key="queue_IT-1040").click().run()
        app.button(key="analyze_IT-1040").click().run()
        self.assertTrue(any("Needs review" in warning.value for warning in app.warning))
        app.text_area(key="draft_IT-1040").set_value("Manual response").run()
        self.assertEqual(app.text_area(key="draft_IT-1040").value, "Manual response")
        self.assertEqual(len(app.exception), 0)


if __name__ == "__main__":
    unittest.main()
