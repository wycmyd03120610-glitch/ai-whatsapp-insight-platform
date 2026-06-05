import unittest
from datetime import datetime, timedelta

from app.analytics_service import build_ai_summary, build_overview
from app.issue_classifier import classify_issue
from app.models import Message
from app.nlp_service import extract_top_words


class AnalyticsServiceTests(unittest.TestCase):
    def test_stopwords_are_filtered_from_top_words(self):
        messages = [
            _message(1, "Ayşe", "de da bir bu ödeme başarısız"),
            _message(2, "Ayşe", "ödeme başarısız"),
        ]

        words = [item["word"] for item in extract_top_words(messages)]

        self.assertNotIn("de", words)
        self.assertNotIn("bir", words)
        self.assertIn("ödeme", words)

    def test_overview_aggregates_long_ranges_by_week(self):
        start = datetime(2025, 1, 1, 10, 0)
        messages = [
            _message(index, "A", "hello", timestamp=start + timedelta(days=index * 30))
            for index in range(8)
        ]

        overview = build_overview(messages)

        self.assertEqual(overview["trend_granularity"], "week")
        self.assertLessEqual(len(overview["daily_trend"]), len(messages))
        self.assertEqual(len(overview["hourly_activity"]), 24)

    def test_summary_contains_operational_sections(self):
        messages = [
            _message(1, "+90 111", "ödeme başarısız, refund please"),
            _message(2, "+90 222", "VPN çalışmıyor"),
            _message(3, "Support", "dm me, kontrol ediyorum"),
            _message(4, "+90 111", "ödeme problem, acil"),
        ]

        summary = build_ai_summary(
            messages,
            analysis_target="与sample.txt的 WhatsApp 聊天",
            analysis_time_range="2025-07-01 至 2025-07-31",
        )

        self.assertIn("overall_analysis", summary)
        self.assertIn("user_portraits", summary)
        self.assertIn("issue_analysis", summary)
        self.assertIn("risk_analysis", summary)
        self.assertIn("key_users", summary)
        self.assertEqual(summary["analysis_time_range"], "2025-07-01 至 2025-07-31")
        self.assertTrue(summary["issue_analysis"]["clusters"])

    def test_summary_contains_structured_json_sections(self):
        summary = build_ai_summary(
            [
                _message(1, "A", "refund please"),
                _message(2, "Support", "we will check"),
            ],
            analysis_target="sample",
            analysis_time_range="all",
        )

        expected_sections = {
            "executive_summary": list,
            "conversation_dynamics": str,
            "behavior_patterns": list,
            "emotion_timeline": list,
            "key_moments": list,
            "risk_signals": list,
            "actionable_insights": list,
            "engagement_score": float,
            "emotion_variance": float,
            "risk_score": float,
            "activity_score": float,
        }
        for key, expected_type in expected_sections.items():
            self.assertIn(key, summary)
            self.assertIsInstance(summary[key], expected_type)

    def test_structured_summary_detects_context_patterns_and_anomalies(self):
        start = datetime(2025, 7, 12, 9, 0)
        messages = [
            _message(1, "Spammer", "promo http://example.com", start),
            _message(2, "Spammer", "promo http://example.com", start + timedelta(minutes=1)),
            _message(3, "Spammer", "promo http://example.com", start + timedelta(minutes=2)),
            _message(4, "A", "urgent problem refund", start + timedelta(hours=8)),
            _message(5, "A", "burst 1", start + timedelta(hours=8, minutes=1)),
            _message(6, "B", "burst 2", start + timedelta(hours=8, minutes=2)),
            _message(7, "C", "burst 3", start + timedelta(hours=8, minutes=3)),
            _message(8, "D", "burst 4", start + timedelta(hours=8, minutes=4)),
            _message(9, "E", "thanks fixed", start + timedelta(hours=8, minutes=5)),
        ]

        summary = build_ai_summary(messages, analysis_target="sample", analysis_time_range="all")
        anomaly_pattern = next(item for item in summary["behavior_patterns"] if item["pattern"] == "anomaly_detection")

        self.assertTrue(anomaly_pattern["spam"])
        self.assertTrue(anomaly_pattern["silence"])
        self.assertTrue(anomaly_pattern["bursts"])
        self.assertTrue(summary["emotion_timeline"])
        self.assertTrue(any(item["risk_type"].startswith("anomaly_") for item in summary["risk_signals"]))
        self.assertGreaterEqual(summary["engagement_score"], 0)
        self.assertGreaterEqual(summary["emotion_variance"], 0)
        self.assertGreaterEqual(summary["risk_score"], 0)
        self.assertGreaterEqual(summary["activity_score"], 0)

    def test_risk_logic_depends_on_group_type(self):
        trade_summary = build_ai_summary(
            [
                _message(1, "A", "sell account price 100 gb"),
                _message(2, "B", "this is scam fake account"),
                _message(3, "C", "payment refund dispute"),
                _message(4, "D", "buy ring +8"),
                _message(5, "E", "escrow guarantee available"),
            ],
            analysis_target="trade",
            analysis_time_range="all",
            chat_type="group",
            scenario_override="game_trade_group",
        )
        trade_risks = {item["风险类型"] for item in trade_summary["risk_analysis"]["items"]}
        self.assertIn("诈骗风险", trade_risks)
        self.assertIn("交易纠纷", trade_risks)
        self.assertIn("虚假交易", trade_risks)
        self.assertIn("可担保", trade_risks)
        trade_topics = {item["category"] for item in trade_summary["issue_analysis"]["clusters"]}
        self.assertIn("求购数量", trade_topics)
        self.assertIn("出售数量", trade_topics)
        self.assertIn("交易讨论数", trade_topics)
        self.assertIn("游戏账号", trade_topics)
        self.assertIn("装备", trade_topics)
        self.assertIn("道具", trade_topics)
        trade_sentiments = set(trade_summary["sentiment_analysis"]["distribution"])
        self.assertIn("求购意向", trade_sentiments)
        self.assertIn("出售信号", trade_sentiments)
        self.assertIn("信任担忧", trade_sentiments)
        self.assertIn("纠纷不满", trade_sentiments)
        self.assertIn("交易群情绪", trade_summary["sentiment_analysis"]["summary"])
        self.assertIn("交易", trade_summary["action_suggestions"][0]["action"])

        direct_trade_like_summary = build_ai_summary(
            [
                _message(1, "Customer", "I want to buy package and ask price"),
                _message(2, "Support", "we will check your payment issue"),
                _message(3, "Customer", "refund please"),
            ],
            analysis_target="direct",
            analysis_time_range="all",
            chat_type="direct",
            scenario_override="customer_private_chat",
        )
        direct_topics = {item["category"] for item in direct_trade_like_summary["issue_analysis"]["clusters"]}
        self.assertNotIn("求购数量", direct_topics)
        self.assertNotIn("交易讨论数", direct_topics)
        self.assertNotIn("交易群情绪", direct_trade_like_summary["sentiment_analysis"]["summary"])
        self.assertNotIn("交易", direct_trade_like_summary["action_suggestions"][0]["action"])

        support_summary = build_ai_summary(
            [
                _message(1, "User", "refund please, urgent problem"),
                _message(2, "User", "I will leave and cancel"),
                _message(3, "Support", "we will check"),
            ],
            analysis_target="support",
            analysis_time_range="all",
            chat_type="direct",
        )
        support_risks = {item["风险类型"] for item in support_summary["risk_analysis"]["items"]}
        self.assertIn("退款投诉", support_risks)
        self.assertIn("情绪升级", support_risks)
        self.assertIn("用户流失风险", support_risks)

        social_summary = build_ai_summary(
            [
                _message(1, "A", "hello everyone"),
                _message(2, "B", "you are stupid idiot"),
                _message(3, "C", "stop fight"),
            ],
            analysis_target="social",
            analysis_time_range="all",
            chat_type="group",
        )
        social_risks = {item["风险类型"] for item in social_summary["risk_analysis"]["items"]}
        self.assertIn("攻击性语言", social_risks)
        self.assertIn("争吵", social_risks)

        for item in trade_summary["risk_analysis"]["items"][:3]:
            self.assertIn("风险等级", item)
            self.assertIn("趋势", item)
            self.assertIn("置信度", item)

    def test_topic_concentration_uses_dynamic_topics_except_fixed_group_types(self):
        dynamic_summary = build_ai_summary(
            [
                _message(1, "A", "garden raid tonight with clan"),
                _message(2, "B", "garden raid needs healer"),
                _message(3, "C", "garden raid rewards are good"),
                _message(4, "D", "market taxes changed"),
            ],
            analysis_target="community",
            analysis_time_range="all",
            chat_type="group",
            scenario_override="game_community_group",
        )
        dynamic_clusters = dynamic_summary["issue_analysis"]["clusters"]
        self.assertTrue(any(item["category"] == "garden raid" for item in dynamic_clusters))
        self.assertTrue(any("generated from the chat content" in item["summary"] for item in dynamic_clusters))

        kol_summary = build_ai_summary(
            [
                _message(1, "A", "Merhaba YouTube video payment link"),
                _message(2, "B", "Merhaba YouTube video payment system closed"),
                _message(3, "C", "Merhaba YouTube video can upload after payment"),
                _message(4, "D", "refund note is only about campaign payment timing"),
            ],
            analysis_target="kol",
            analysis_time_range="all",
            chat_type="group",
            scenario_override="kol_cooperation",
        )
        fixed_support_categories = set()
        for text in ("payment failed refund", "device lag vpn support"):
            fixed_support_categories.update(classify_issue(text))
        kol_clusters = kol_summary["issue_analysis"]["clusters"]
        self.assertTrue(kol_clusters)
        self.assertTrue(any("generated from the chat content" in item["summary"] for item in kol_clusters))
        self.assertFalse(any(item["category"] in fixed_support_categories for item in kol_clusters))

        support_summary = build_ai_summary(
            [
                _message(1, "User A", "payment failed refund please"),
                _message(2, "User B", "payment problem with card"),
                _message(3, "Support", "support will check payment"),
            ],
            analysis_target="support",
            analysis_time_range="all",
            chat_type="group",
            scenario_override="official_support_group",
        )
        self.assertTrue(support_summary["issue_analysis"]["clusters"])
        self.assertFalse(
            any("generated from the chat content" in item["summary"] for item in support_summary["issue_analysis"]["clusters"])
        )

        trade_summary = build_ai_summary(
            [
                _message(1, "Seller", "sell account price 100 gb"),
                _message(2, "Buyer", "buy ring +8"),
            ],
            analysis_target="trade",
            analysis_time_range="all",
            chat_type="group",
            scenario_override="game_trade_group",
        )
        self.assertTrue(trade_summary["issue_analysis"]["clusters"])
        self.assertFalse(
            any("generated from the chat content" in item["summary"] for item in trade_summary["issue_analysis"]["clusters"])
        )


def _message(index: int, sender: str, content: str, timestamp: datetime | None = None) -> Message:
    return Message(
        id=index,
        import_id=1,
        timestamp=timestamp or datetime(2025, 7, 12, 20, index),
        sender=sender,
        content=content,
        message_type="text",
        has_media=False,
        raw_line=content,
    )


if __name__ == "__main__":
    unittest.main()
