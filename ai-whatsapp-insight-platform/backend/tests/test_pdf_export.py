import tempfile
import unittest
from pathlib import Path

from app.report_export import export_pdf, render_pdf


MINIMAL_ANALYSIS_RESULT = {
    "metadata": {
        "chat_id": "chat_pdf_test",
        "chat_name": "sample.txt",
        "source_file": "sample.txt",
        "generated_at": "2026-05-21T00:00:00",
        "message_count": 2,
        "participant_count": 2,
        "date_range": {"start": "2026-05-21T00:00:00", "end": "2026-05-21T00:01:00"},
    },
    "basic_stats": {"total_messages": 2, "total_users": 2},
    "user_activity": {"top_senders": [{"sender": "Alice", "message_count": 1}]},
    "daily_message_trend": [],
    "hourly_activity_distribution": [],
    "complaint_analysis": {"total_complaints": 0, "categories": [], "top_complaints": []},
    "risk_analysis": {
        "high_risk_messages": [],
        "conflict_messages": [],
        "advertising_messages": [],
        "abusive_messages": [],
        "negative_sentiment_users": [],
    },
    "ai_insights": {"operation_suggestions": [], "key_findings": []},
    "representative_messages": [],
    "export_metadata": {"warnings": [], "export_ready": True},
}


class PdfExportTests(unittest.TestCase):
    def test_render_pdf_returns_valid_pdf_header(self):
        content = render_pdf(MINIMAL_ANALYSIS_RESULT)

        self.assertGreater(len(content), 0)
        self.assertEqual(content[:4], b"%PDF")

    def test_export_pdf_writes_existing_non_empty_pdf_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "whatsapp_insight_report_1.pdf"
            export_pdf(MINIMAL_ANALYSIS_RESULT, output_path)

            self.assertTrue(output_path.exists())
            self.assertGreater(output_path.stat().st_size, 0)
            self.assertEqual(output_path.read_bytes()[:4], b"%PDF")


if __name__ == "__main__":
    unittest.main()
