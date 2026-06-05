import inspect
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.analysis_result import generate_analysis_result, save_analysis_result
from app.parser import parse_whatsapp_file
from app import report_export
from app.report_export import (
    export_excel_by_chat_id,
    export_markdown_by_chat_id,
    export_pdf_by_chat_id,
    report_sections,
)


class ReportExportConsistencyTests(unittest.TestCase):
    def test_excel_pdf_markdown_render_from_same_analysis_result(self):
        sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sample_whatsapp_chat.txt"
        parsed = parse_whatsapp_file(
            sample_path.read_bytes(),
            sample_path.name,
            chat_id="chat_export_consistency",
            default_year=2024,
        )
        analysis_result = generate_analysis_result(parsed.messages, chat_name=sample_path.name)
        consistency = report_export.core_consistency_values(analysis_result)
        date_range = consistency["date_range"]

        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            save_analysis_result(analysis_result, output_dir=output_dir)
            excel_path = export_excel_by_chat_id("chat_export_consistency", output_dir / "report.xlsx", analysis_results_dir=output_dir)
            pdf_path = export_pdf_by_chat_id("chat_export_consistency", output_dir / "report.pdf", analysis_results_dir=output_dir)
            markdown_path = export_markdown_by_chat_id("chat_export_consistency", output_dir / "report.md", analysis_results_dir=output_dir)

            self.assertTrue(excel_path.exists())
            self.assertTrue(pdf_path.exists())
            self.assertTrue(markdown_path.exists())

            excel_text = _xlsx_text(excel_path)
            pdf_text = pdf_path.read_bytes().decode("utf-8", errors="ignore")
            markdown_text = markdown_path.read_text(encoding="utf-8")

        for rendered in (excel_text, pdf_text, markdown_text):
            self.assertIn(str(consistency["total_messages"]), rendered)
            self.assertIn(str(consistency["total_users"]), rendered)
            self.assertIn(str(date_range["start"]), rendered)
            self.assertIn(str(date_range["end"]), rendered)

        self.assertEqual(
            report_sections,
            [
                "overview",
                "daily_message_trend",
                "hourly_activity_distribution",
                "top_senders",
                "complaint_categories",
                "top_complaints",
                "risk_messages",
                "follow_up_users",
                "operation_suggestions",
                "representative_messages",
            ],
        )
        self.assertNotIn("parse_whatsapp_file", inspect.getsource(report_export))


def _xlsx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        return "\n".join(
            archive.read(name).decode("utf-8", errors="ignore")
            for name in archive.namelist()
            if name.endswith(".xml")
        )


if __name__ == "__main__":
    unittest.main()
