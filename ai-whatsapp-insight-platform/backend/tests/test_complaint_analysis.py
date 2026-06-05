import unittest
from datetime import datetime, timedelta

from app.analysis_result import generate_analysis_result
from app.complaint_analysis import detect_risk_messages, extract_complaints, generate_ai_insights


class ComplaintAnalysisTests(unittest.TestCase):
    def test_extracts_complaints_and_fills_analysis_result(self):
        messages = [
            _message("msg_1", "+90 111", "My UgPhone device cannot open, stuck loading"),
            _message("msg_2", "+90 222", "Payment failed, I paid but package not received", minutes=1),
            _message("msg_3", "+90 111", "refund please, this is terrible", minutes=2),
            _message("msg_4", "Support", "Please DM order id", minutes=3),
        ]

        complaints = extract_complaints(messages)
        result = generate_analysis_result(messages, chat_name="sample_chat")

        self.assertGreaterEqual(len(complaints), 1)
        self.assertGreaterEqual(result["complaint_analysis"]["total_complaints"], 0)
        self.assertTrue(result["complaint_analysis"]["items"])
        for complaint in result["complaint_analysis"]["items"]:
            self.assertTrue(complaint["source_message_ids"])
        for insight in result["ai_insights"]["items"]:
            self.assertTrue(insight["source_message_ids"])
        self.assertTrue(result["chart_data"]["complaint_category_distribution"])
        self.assertTrue(result["follow_up_users"])

    def test_risk_message_without_source_message_id_is_dropped(self):
        messages = [
            _message("", "+90 333", "refund now this is scam"),
            _message("msg_ok", "+90 444", "refund now", minutes=1),
        ]

        risk_analysis = detect_risk_messages(messages)
        risk_ids = {
            item["message_id"]
            for group in ("high_risk_messages", "conflict_messages", "advertising_messages", "abusive_messages")
            for item in risk_analysis[group]
        }

        self.assertIn("msg_ok", risk_ids)
        self.assertNotIn("", risk_ids)

    def test_ai_insights_without_source_ids_do_not_enter_report(self):
        ai = generate_ai_insights(
            {
                "complaints": [
                    {
                        "complaint_id": "complaint_empty",
                        "category": "payment_failed",
                        "category_name_cn": "支付失败 / 充值未到账 / 退款",
                        "severity": "high",
                        "severity_score": 4,
                        "affected_users": ["A"],
                        "message_count": 1,
                        "first_seen": "2025-07-01T10:00:00",
                        "last_seen": "2025-07-01T10:00:00",
                        "summary": "missing ids",
                        "source_message_ids": [],
                    }
                ],
                "risk_analysis": {"all_risk_messages": []},
            }
        )

        self.assertEqual(ai["items"], [])
        self.assertEqual(ai["key_findings"], [])


def _message(message_id: str, sender: str, text: str, minutes: int = 0) -> dict:
    timestamp = datetime(2025, 7, 12, 20, 0) + timedelta(minutes=minutes)
    return {
        "message_id": message_id,
        "chat_id": "chat_complaint_test",
        "timestamp": timestamp,
        "sender": sender,
        "text": text,
        "message_type": "text",
        "has_media": False,
        "media_type": None,
        "reply_to": None,
        "language": "en",
        "source_file": "sample_chat.txt",
        "raw_line": text,
        "created_at": timestamp,
    }


if __name__ == "__main__":
    unittest.main()
