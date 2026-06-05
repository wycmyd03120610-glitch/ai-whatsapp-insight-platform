import tempfile
import unittest
from pathlib import Path

from app.analysis_result import generate_analysis_result, load_analysis_result, save_analysis_result
from app.parser import parse_whatsapp_file


class AnalysisResultTests(unittest.TestCase):
    def test_parsed_upload_messages_generate_analysis_result_json(self):
        sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sample_whatsapp_chat.txt"
        parsed = parse_whatsapp_file(
            sample_path.read_bytes(),
            sample_path.name,
            chat_id="chat_test_analysis",
            default_year=2024,
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            result = generate_analysis_result(parsed.messages, chat_name=sample_path.name)
            output_path = save_analysis_result(result, output_dir=Path(temp_dir))
            self.assertTrue(output_path.exists())
            loaded = load_analysis_result("chat_test_analysis", output_dir=Path(temp_dir))

        expected_top_level_fields = {
            "metadata",
            "basic_stats",
            "user_activity",
            "daily_message_trend",
            "hourly_activity_distribution",
            "complaint_analysis",
            "risk_analysis",
            "product_feedback",
            "ai_insights",
            "chart_data",
            "representative_messages",
            "export_metadata",
        }
        self.assertTrue(expected_top_level_fields.issubset(loaded.keys()))
        self.assertEqual(loaded["metadata"]["message_count"], len(parsed.messages))
        self.assertIn("chart_data", loaded)
        source_message_ids = {message["message_id"] for message in parsed.messages}
        representative_ids = {message["message_id"] for message in loaded["representative_messages"]}
        self.assertTrue(representative_ids)
        self.assertTrue(representative_ids.issubset(source_message_ids))


if __name__ == "__main__":
    unittest.main()
