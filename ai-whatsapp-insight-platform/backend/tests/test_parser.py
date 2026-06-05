import unittest
from datetime import datetime
from pathlib import Path

from app.parser import ChatParseError, parse_chat_text, parse_datetime, parse_whatsapp_file


class ParserTests(unittest.TestCase):
    def test_parse_datetime_supports_short_dates(self):
        for raw_datetime in ("28/7 22:11", "28/07, 22:11", "28.7 22:11", "28.07, 22:11", "28.7. 22:11"):
            with self.subTest(raw_datetime=raw_datetime):
                self.assertEqual(parse_datetime(raw_datetime, default_year=2026), datetime(2026, 7, 28, 22, 11))

    def test_parse_datetime_supports_existing_full_dates(self):
        expectations = {
            "28/7/26, 22:11": datetime(2026, 7, 28, 22, 11),
            "28/7/2026, 22:11": datetime(2026, 7, 28, 22, 11),
            "28.7.2026 22:11": datetime(2026, 7, 28, 22, 11),
            "2025/7/29 03:49": datetime(2025, 7, 29, 3, 49),
            "2025/07/29 22:11": datetime(2025, 7, 29, 22, 11),
        }
        for raw_datetime, expected in expectations.items():
            with self.subTest(raw_datetime=raw_datetime):
                self.assertEqual(parse_datetime(raw_datetime), expected)

    def test_parse_datetime_supports_chinese_day_periods(self):
        expectations = {
            "2025/7/29 凌晨3:49": datetime(2025, 7, 29, 3, 49),
            "2025/7/29 早上9:12": datetime(2025, 7, 29, 9, 12),
            "2025/7/29 上午9:12": datetime(2025, 7, 29, 9, 12),
            "2025/7/29 中午12:01": datetime(2025, 7, 29, 12, 1),
            "2025/7/29 下午3:49": datetime(2025, 7, 29, 15, 49),
            "2025/7/29 晚上10:01": datetime(2025, 7, 29, 22, 1),
            "2025/7/29 夜间10:01": datetime(2025, 7, 29, 22, 1),
        }
        for raw_datetime, expected in expectations.items():
            with self.subTest(raw_datetime=raw_datetime):
                self.assertEqual(parse_datetime(raw_datetime), expected)

    def test_short_date_sample_parses_three_messages(self):
        sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sample_whatsapp_chat_tr_short_date.txt"
        messages = parse_chat_text(sample_path.read_text(encoding="utf-8"), default_year=2026)

        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[0].timestamp, datetime(2026, 7, 28, 22, 11))
        self.assertEqual(messages[2].sender, "Ayşe")
        self.assertEqual(messages[2].content, "Günaydın")

    def test_mixed_cn_time_sample_parses_independent_senders(self):
        sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sample_whatsapp_chat_mixed_cn_time.txt"
        messages = parse_chat_text(sample_path.read_text(encoding="utf-8"), default_year=2025)

        self.assertEqual(len(messages), 5)
        self.assertGreaterEqual(len({message.sender for message in messages if message.sender}), 5)
        self.assertEqual(messages[0].sender, "+90 551 484 45 61")
        self.assertEqual(messages[1].sender, "+90 542 570 80 61")
        self.assertNotEqual(messages[0].sender, messages[1].sender)
        self.assertEqual(messages[2].sender, "Burak 🤯")
        self.assertEqual(
            messages[4].content,
            "Bende de aynı sorun var\nBu ikinci satır aynı mesajın devamıdır.",
        )

    def test_bracketed_messages_parse_sender_and_content(self):
        messages = parse_chat_text(
            "[2025/7/29 凌晨3:49] Burak 🤯: Merhaba\n[28/7/2025, 22:11] Ayşe: Selam",
            default_year=2025,
        )

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].sender, "Burak 🤯")
        self.assertEqual(messages[1].sender, "Ayşe")

    def test_sample_file_normalizes_to_messages_schema(self):
        sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sample_whatsapp_chat.txt"
        result = parse_whatsapp_file(
            sample_path.read_bytes(),
            sample_path.name,
            chat_id="chat_test",
            default_year=2024,
        )

        self.assertGreater(len(result.messages), 0)
        self.assertEqual(result.stats.parsed_messages, len(result.messages))
        self.assertEqual(len({message["message_id"] for message in result.messages}), len(result.messages))
        required_fields = {
            "message_id",
            "chat_id",
            "timestamp",
            "sender",
            "text",
            "message_type",
            "has_media",
            "media_type",
            "reply_to",
            "language",
            "source_file",
            "raw_line",
            "created_at",
        }
        self.assertTrue(required_fields.issubset(result.messages[0].keys()))
        self.assertEqual(result.messages[0]["chat_id"], "chat_test")

    def test_parse_error_includes_debug_context(self):
        with self.assertRaises(ChatParseError) as context:
            parse_chat_text("31/13 22:11 - Türkiye: Merhaba", default_year=2026)

        error_message = str(context.exception)
        self.assertIn("原始行：31/13 22:11 - Türkiye: Merhaba", error_message)
        self.assertIn("提取到的 raw_datetime：31/13 22:11", error_message)
        self.assertIn("当前支持的新消息格式", error_message)

    def test_zero_message_error_includes_file_context(self):
        with self.assertRaises(ChatParseError) as context:
            parse_chat_text(
                "not a whatsapp export\nstill not a message",
                source_filename="chat.txt",
            )

        error_message = str(context.exception)
        self.assertIn("文件名：chat.txt", error_message)
        self.assertIn("尝试的编码：utf-8、utf-8-sig、utf-16、latin-1", error_message)
        self.assertIn("not a whatsapp export", error_message)
        self.assertIn("not a whatsapp export", error_message)
        self.assertIn("当前支持的新消息格式", error_message)


if __name__ == "__main__":
    unittest.main()
