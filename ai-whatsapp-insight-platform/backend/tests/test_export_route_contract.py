import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.responses import FileResponse

from app.main import export_ai_whatsapp_insight_report


MINIMAL_ANALYSIS_RESULT = {
    "metadata": {
        "chat_id": "chat_test",
        "chat_name": "sample.txt",
        "source_file": "sample.txt",
        "generated_at": "2026-05-21T00:00:00",
        "message_count": 1,
        "participant_count": 1,
        "date_range": {"start": "2026-05-21T00:00:00", "end": "2026-05-21T00:00:00"},
    },
    "basic_stats": {"total_messages": 1, "total_users": 1},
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


class ExportRouteContractTests(unittest.TestCase):
    def test_existing_analysis_result_returns_pdf_file_response(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("app.main.REPORT_EXPORT_DIR", Path(temp_dir)), patch(
                "app.main._analysis_result_for_import", return_value=MINIMAL_ANALYSIS_RESULT
            ):
                response = asyncio.run(export_ai_whatsapp_insight_report(14, "pdf", db=None))

        self.assertIsInstance(response, FileResponse)
        self.assertEqual(response.media_type, "application/pdf")

    def test_missing_analysis_result_returns_409_with_expected_path(self):
        detail = {
            "message": "analysis_result.json not found",
            "import_id": 14,
            "chat_id": "chat_000014",
            "expected_path": "backend/data/analysis_results/chat_000014.json",
        }
        with patch("app.main._analysis_result_for_import", side_effect=HTTPException(status_code=409, detail=detail)):
            with self.assertRaises(HTTPException) as context:
                asyncio.run(export_ai_whatsapp_insight_report(14, "pdf", db=None))

        self.assertEqual(context.exception.status_code, 409)
        self.assertIn("expected_path", context.exception.detail)

    def test_missing_import_returns_404(self):
        with patch("app.main._analysis_result_for_import", side_effect=HTTPException(status_code=404, detail="Import record not found")):
            with self.assertRaises(HTTPException) as context:
                asyncio.run(export_ai_whatsapp_insight_report(999999, "pdf", db=None))

        self.assertEqual(context.exception.status_code, 404)

    def test_invalid_export_type_returns_400(self):
        with self.assertRaises(HTTPException) as context:
            asyncio.run(export_ai_whatsapp_insight_report(14, "docx", db=None))

        self.assertEqual(context.exception.status_code, 400)
        self.assertEqual(context.exception.detail, "Unsupported export type")


if __name__ == "__main__":
    unittest.main()
