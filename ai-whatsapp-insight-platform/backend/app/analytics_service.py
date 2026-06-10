import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone as datetime_timezone, timedelta
from statistics import mean
from typing import Iterable

from .issue_classifier import classify_issue
from .ai.language_detector import detect_language
from .models import Message
from .nlp_service import extract_phrases, extract_top_words, filter_analyzable_messages, top_keywords_for_texts
from .sentiment_analyzer import build_sentiment_analysis, classify_sentiment


EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF]")
URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
REFUND_TERMS = ("refund", "chargeback", "退款", "iade")
CHURN_TERMS = ("leave", "quit", "退群", "卸载", "won't use", "bırakıyorum")
INSULT_TERMS = ("idiot", "stupid", "fuck", "傻", "垃圾", "aptal", "salak")
SUPPORT_TERMS = ("已处理", "请私聊", "联系客服", "resolved", "dm me", "support", "kontrol ediyorum", "yardım")
ADMIN_TERMS = ("公告", "置顶", "请遵守", "mute", "ban", "群规", "duyuru")
HIGH_VALUE_TERMS = ("充值", "vip", "premium", "订阅", "purchase", "ödeme", "paket")
AD_TERMS = ("promo", "discount", "sale", "优惠", "加群", "推广")
FEATURE_TERMS = ("希望", "想要", "能不能", "feature", "request", "please add", "ekleyin")
DEMAND_TERMS = FEATURE_TERMS + ("keşke", "keske", "olsa", "neden yok", "wish", "add", "support", "建议", "请求")
PAYING_INTENT_TERMS = (
    "paket", "package", "plan", "price", "fiyat", "ücret", "ucret", "renew", "yenile",
    "ödeme", "odeme", "payment", "discount", "indirim", "vip", "premium", "cihaz fark",
    "device difference", "套餐", "价格", "续费", "支付", "折扣", "会员", "设备区别",
)
COMPLAINT_SCENARIO_TERMS = (
    "ugphone", "device", "cihaz", "payment", "ödeme", "odeme", "dpcloud", "ios", "server",
    "bakım", "bakim", "fps", "crash", "refund", "iade", "yetkili", "srom", "clone",
    "google play", "bakım sonrası", "maintenance",
)
TRADING_SCENARIO_TERMS = (
    "sell", "buy", "selling", "buying", "satılık", "satilik", "satılır", "satilir",
    "satıyorum", "satiyorum", "alırım", "alirim", "alınır", "alinir", "fiyat",
    "kaç para", "kac para", "price", "gb", "item", "set", "pendant", "ring",
    "blade", "rogue", "warrior", "mage", "priest", "+7", "+8", "+9", "lvl",
    "level", "teklif", "wts", "wtb",
)
UGPHONE_EVIDENCE_TERMS = (
    "ugphone", "ug phone", "device", "cloud phone", "gvip", "svip", "uvip",
    "cihaz id", "dpcloud", "vm010", "vm0", "srom",
)
PAYMENT_SUPPORT_TERMS = ("ödeme", "odeme", "payment", "pay", "refund", "iade", "renew", "yenile", "vip", "premium")
SUPPORT_SCENARIOS = {"official_support_group", "payment_support"}
SUPPORT_FAILURE_TERMS = (
    "tekrar", "hala", "olmuyor", "açılmıyor", "acilmiyor", "giremiyorum", "çalışmıyor", "calismiyor",
    "bekliyorum", "cevap", "kimse", "yok mu", "yokmu", "still", "again", "not working", "can't open",
)
SUPPORT_RESOLUTION_TERMS = ("teşekkür", "tesekkur", "düzeldi", "duzeldi", "tamam", "oldu", "çözüldü", "cozuldu", "fixed", "解决")
SUPPORT_SOLUTION_TERMS = (
    "restart", "yeniden", "temizle", "clear", "check", "kontrol", "device id", "cihaz id", "dm", "özelden",
    "güncelle", "update", "vpn", "network", "wait", "bekle", "link", "paket", "refund", "iade",
)
SUPPORT_ISSUE_CATEGORIES = {
    "设备无法打开 / 无法进入": ("açılmıyor", "acilmiyor", "açılm", "acilm", "giremiyorum", "çalışmıyor", "calismiyor", "ekran", "dondu", "loading", "cihaz", "device", "open"),
    "Google / Gmail 登录问题": ("gmail", "google", "giriş", "giris", "login", "hesap", "arka planda", "bu ekranı geçemiyor", "bu ekrani gecemiyor"),
    "支付 / 续费问题": ("ödeme", "odeme", "para", "fiyat", "vip", "süre", "sure", "yenileme", "yenile", "paket", "satın alma", "satin alma", "payment", "renew"),
    "网络 / VPN / 延迟问题": ("vpn", "internet", "ping", "lag", "bağlantı", "baglanti", "network", "disconnect"),
    "游戏兼容 / 游戏运行问题": ("oyun", "sro", "rise", "pubg", "roblox", "hata", "game", "crash"),
    "账号 / 安全问题": ("hesap", "şifre", "sifre", "çalındı", "calindi", "güvenlik", "guvenlik", "ban"),
    "客服响应慢 / 无人回复": ("yardımcı olacak yönetici yok mu", "yardimci olacak yonetici yok mu", "cevap", "bekliyorum", "kimse bakmıyor", "kimse bakmiyor", "admin nerede", "yetkili"),
    "退款 / 补偿 / 投诉": ("iade", "şikayet", "sikayet", "mağdur", "magdur", "para iadesi", "telafi", "refund", "compensation"),
}
SUPPORT_RISK_RULES = {
    "高流失风险": ("bırak", "birak", "quit", "leave", "iptal", "kullanmam", "won't use", "refund", "iade"),
    "舆情扩散风险": ("yardımcı olacak yönetici yok", "admin nerede", "kimse bakmıyor", "cevap yok", "şikayet", "sikayet", "scam"),
    "支付投诉风险": ("ödeme", "odeme", "payment", "para", "kart", "refund", "iade", "chargeback"),
    "产品稳定性风险": ("açılmıyor", "acilmiyor", "çalışmıyor", "calismiyor", "crash", "server", "bakım", "bakim", "lag"),
    "客服响应风险": ("cevap", "bekliyorum", "yetkili", "admin", "kimse", "yok mu", "yokmu"),
    "群秩序风险": ("spam", "reklam", "kavga", "aptal", "salak", "fuck", "dolandır", "scam"),
}
SUPPORT_OPPORTUNITY_RULES = {
    "明确询价用户": ("vip fiyat", "fiyat", "kaç para", "kac para", "ne kadar", "price", "ücret", "ucret"),
    "续费意向用户": ("süre uzatma", "sure uzatma", "yenileme", "renew", "kaç gün kaldı", "kac gun kaldi", "uzat"),
    "批量购买用户": ("10 cihaz", "çoklu cihaz", "coklu cihaz", "bayilik", "kod", "multi device", "toplu"),
    "高价值游戏用户": ("multi account", "çok hesap", "cok hesap", "farm", "挂机", "oyun", "sro", "rise"),
    "支付受阻但有购买意向": ("ödeme yapamıyorum", "odeme yapamiyorum", "kart kabul etmiyor", "google pay çalışmıyor", "payment failed", "pay error"),
}
KOL_TERMS = ("kol", "influencer", "youtube", "tiktok", "sponsor", "合作", "商务", "promotion", "tanıtım", "reklam")
GAME_COMMUNITY_TERMS = ("clan", "guild", "party", "raid", "slot", "farm", "dungeon", "boss", "oyun", "game")
TRADE_CLASSIFIER_TERMS = {
    "sell_message": ("sell", "selling", "satılık", "satilik", "satılır", "satilir", "satıyorum", "satiyorum", "satarım", "satarim", "wts"),
    "buy_message": ("buy", "buying", "alırım", "alirim", "alınır", "alinir", "wtb", "arıyorum", "ariyorum"),
    "price_query": ("fiyat", "kaç para", "kac para", "price", "ne kadar", "kaç gb", "kac gb"),
    "currency_trade": ("gb", "m", "cash", "gold", "coin", "para"),
    "item_trade": ("set", "ring", "pendant", "blade", "warrior", "rogue", "mage", "priest", "dex", "str", "+7", "+8", "+9", "lvl", "level"),
    "risk_dispute": ("dolandırıcı", "dolandirici", "scam", "şikayet", "sikayet", "iade", "refund", "ban", "çalındı", "calindi", "sahte", "güvenilir mi", "guvenilir mi"),
}
OFFICIAL_SENDERS = ("İmge", "Imge", "damla", "Olivia", "+86", "Caner")
KNOWN_GAMES = ("pubg", "free fire", "mobile legends", "roblox", "valorant", "lol", "王者荣耀", "和平精英")
REGION_PREFIXES = {
    "+90": "土耳其",
    "+86": "中国",
    "+1": "北美",
    "+44": "英国",
    "+49": "德国",
}


def build_overview(messages: list[Message], timezone: str = "Europe/Istanbul") -> dict:
    sender_counter = Counter(message.sender for message in messages if message.sender)
    hourly_counter = Counter(_local_hour(message.timestamp, timezone) for message in messages)
    hourly_users = _hourly_active_users(messages, timezone)
    word_counter = extract_top_words(messages, limit=10)
    emoji_count = sum(len(EMOJI_RE.findall(message.content)) for message in messages)
    media_count = sum(1 for message in messages if message.has_media)
    trend, trend_granularity = build_time_trend(_local_datetime(message.timestamp, timezone) for message in messages)
    return {
        "total_messages": len(messages),
        "participant_count": len(sender_counter),
        "sender_counts": dict(sender_counter),
        "daily_trend": trend,
        "trend_granularity": trend_granularity,
        "hourly_activity": [{"hour": hour, "count": hourly_counter.get(hour, 0)} for hour in range(24)],
        "hourly_active_users": [{"hour": hour, "count": len(hourly_users.get(hour, set()))} for hour in range(24)],
        "top_words": word_counter,
        "emoji_count": emoji_count,
        "media_message_count": media_count,
    }


def build_ai_summary(
    messages: list[Message],
    *,
    analysis_target: str,
    analysis_time_range: str,
    chat_type: str = "unknown",
    analysis_mode: str = "auto",
    scenario_override: str = "auto",
    operator_sender: str | None = None,
    timezone: str = "Europe/Istanbul",
) -> dict:
    overview = build_overview(messages, timezone)
    sender_counter = Counter(message.sender for message in messages if message.sender)
    effective_mode = _effective_analysis_mode(chat_type, analysis_mode, sender_counter)
    detected_scenario, detected_confidence = _detect_chat_scenario(messages, sender_counter)
    if scenario_override and scenario_override != "auto":
        scenario, scenario_confidence = scenario_override, 1.0
    else:
        scenario, scenario_confidence = detected_scenario, detected_confidence
    if scenario == "customer_private_chat":
        effective_mode = "direct"
    elif scenario_override and scenario_override != "auto":
        effective_mode = "group"
    resolved_operator = operator_sender
    if effective_mode == "direct" and not resolved_operator:
        resolved_operator = infer_operator_sender(messages, sender_counter)
    content_messages = filter_analyzable_messages(messages)
    content_sender_counter = Counter(message.sender for message in content_messages if message.sender)
    is_trade_context = scenario == "game_trade_group"
    issue_analysis = _build_topic_concentration_analysis(content_messages, timezone, scenario)
    user_portraits = _build_user_portraits(content_messages, content_sender_counter)
    sentiment_analysis = _build_trade_sentiment_analysis(content_messages, timezone) if is_trade_context else build_sentiment_analysis(content_messages)
    time_patterns = _build_time_patterns(messages, timezone)
    keyword_analysis = {
        "top_words": extract_top_words(content_messages, limit=10),
        "top_phrases": extract_phrases(content_messages, limit=12),
    }
    opportunities = _build_operational_opportunities(content_messages, content_sender_counter)
    risk_analysis = _build_risk_analysis(content_messages, user_portraits, scenario)
    overall_analysis = _build_overall_analysis(messages, overview, timezone)
    key_users = _build_key_users(content_messages)

    summary = {
        "generated_at": datetime.utcnow().isoformat(),
        "analysis_target": analysis_target,
        "analysis_time_range": analysis_time_range,
        "chat_type": chat_type,
        "analysis_mode": analysis_mode,
        "effective_analysis_mode": effective_mode,
        "chat_scenario": scenario,
        "scenario_confidence": scenario_confidence,
        "detected_chat_scenario": detected_scenario,
        "scenario_override": scenario_override,
        "confidence_report": _build_confidence_report(scenario_confidence, content_messages),
        "report_generation_limits": {
            "source_scope": "只根据聊天记录内容分析",
            "no_forced_customer_template": "不得把游戏交易内容强行解释为客服问题",
            "ugphone_evidence_required": "不得把游戏内 VIP、price、para、fiyat、iade 自动解释为 UgPhone 续费、支付、退款",
            "evidence_required": "所有结论必须附带原文证据；没有证据时输出“暂无明确证据”",
            "no_fabricated_statistics": "不允许编造数据；统计字段必须由后端程序计算",
        },
        "operator_sender": resolved_operator,
        "timezone": timezone,
        "covered_messages": overview["total_messages"],
        "covered_users": overview["participant_count"],
        "overall_analysis": overall_analysis,
        "user_portraits": user_portraits,
        "issue_analysis": issue_analysis,
        "sentiment_analysis": sentiment_analysis,
        "risk_analysis": risk_analysis,
        "operational_opportunities": opportunities,
        "time_patterns": time_patterns,
        "keyword_analysis": keyword_analysis,
        "key_users": key_users,
        "raw_statistics": {
            "total_messages": overview["total_messages"],
            "participant_count": overview["participant_count"],
            "sender_counts": overview["sender_counts"],
            "top_words": overview["top_words"],
            "top_phrases": keyword_analysis["top_phrases"],
            "emoji_count": overview["emoji_count"],
            "media_message_count": overview["media_message_count"],
        },
    }
    summary["scenario_report"] = _build_scenario_report(scenario, messages, content_messages, timezone, resolved_operator)
    if effective_mode == "direct":
        summary["direct_report"] = build_direct_report(messages, resolved_operator)
        summary["group_report"] = None
    else:
        summary["group_report"] = build_group_report(messages, overview, user_portraits, issue_analysis, risk_analysis, opportunities, timezone)
        summary["direct_report"] = None
    summary.update(_build_structured_summary(summary, messages, timezone))
    return summary


def _build_structured_summary(summary: dict, messages: list[Message], timezone: str) -> dict:
    ordered_messages = sorted(messages, key=lambda item: item.timestamp)
    overall = summary.get("overall_analysis") or {}
    sentiment = summary.get("sentiment_analysis") or {}
    issues = (summary.get("issue_analysis") or {}).get("clusters") or []
    risks = (summary.get("risk_analysis") or {}).get("items") or []
    opportunities = summary.get("operational_opportunities") or {}
    time_patterns = summary.get("time_patterns") or {}
    scenario_report = summary.get("scenario_report") or {}
    raw_statistics = summary.get("raw_statistics") or {}
    anomalies = _detect_conversation_anomalies(ordered_messages, timezone)
    behavior_patterns = _detect_behavior_patterns(summary, ordered_messages, anomalies)
    emotion_timeline = _build_emotion_timeline(ordered_messages, timezone, sentiment)
    group_overview = _structured_group_overview(summary)
    group_purpose_analysis = _group_purpose_analysis(summary, ordered_messages)
    topic_analysis = _topic_analysis(summary, ordered_messages)
    structured_risk_analysis = _structured_risk_analysis(ordered_messages, risks, anomalies)
    action_suggestions = _action_suggestions(group_purpose_analysis, topic_analysis, structured_risk_analysis, opportunities)
    chinese_summary = _chinese_summary(group_overview, group_purpose_analysis, topic_analysis, structured_risk_analysis, action_suggestions)
    scores = _structured_scores(summary, ordered_messages, behavior_patterns, emotion_timeline, risks, anomalies)

    executive_summary = [
        _compact_item("summary", chinese_summary),
        _compact_item("purpose", group_purpose_analysis.get("purpose")),
        _compact_item("sentiment", sentiment.get("summary")),
        _compact_item(
            "coverage",
            f"{summary.get('covered_messages', 0)} messages across {summary.get('covered_users', 0)} participants",
        ),
    ]

    conversation_dynamics = (
        chinese_summary
    ).strip()

    key_moments = _structured_key_moments(scenario_report, issues, risks, anomalies)

    risk_signals = [
        {
            "risk_type": item.get("risk_type", ""),
            "severity": item.get("severity", ""),
            "risk_score": item.get("risk_score"),
            "risk_level": item.get("risk_level"),
            "trend": item.get("trend") or item.get("趋势") or "稳定",
            "confidence": item.get("confidence") or item.get("置信度") or 0,
            "summary": item.get("summary", ""),
            "evidence": item.get("evidence", []),
        }
        for item in risks
    ]
    risk_signals.extend(_anomaly_risk_signals(anomalies))

    actionable_insights = _structured_actions(issues, risks, opportunities, scenario_report, anomalies)

    return {
        "group_overview": group_overview,
        "group_purpose_analysis": group_purpose_analysis,
        "topic_analysis": topic_analysis,
        "structured_risk_analysis": structured_risk_analysis,
        "action_suggestions": action_suggestions,
        "executive_summary": [item for item in executive_summary if item["value"]],
        "conversation_dynamics": conversation_dynamics,
        "behavior_patterns": behavior_patterns,
        "emotion_timeline": emotion_timeline,
        "key_moments": key_moments,
        "risk_signals": risk_signals,
        "actionable_insights": actionable_insights,
        "engagement_score": scores["engagement_score"],
        "emotion_variance": scores["emotion_variance"],
        "risk_score": scores["risk_score"],
        "activity_score": scores["activity_score"],
    }


def _compact_item(label: str, value) -> dict:
    return {"label": label, "value": value or ""}


def _structured_group_overview(summary: dict) -> dict:
    overall = summary.get("overall_analysis") or {}
    return {
        "total_messages": summary.get("covered_messages", overall.get("total_messages", 0)),
        "active_days": overall.get("active_days", 0),
        "peak_active_hours": overall.get("peak_active_period", ""),
        "system_message_ratio": overall.get("system_message_ratio", 0),
    }


def _group_purpose_analysis(summary: dict, messages: list[Message]) -> dict:
    text = " ".join((message.content or "").lower() for message in messages[:2000])
    scenario = summary.get("chat_scenario") or "unknown"
    if scenario == "customer_private_chat" or len({message.sender for message in messages if message.sender}) <= 2:
        purpose = "1v1 support chat"
        reason = "参与者较少，内容更像一对一问题处理。"
    elif scenario == "game_trade_group" or _contains_any(text, TRADING_SCENARIO_TERMS):
        purpose = "gaming trade group"
        reason = "出现买卖、价格、物品、账号或游戏交易表达。"
    elif scenario in SUPPORT_SCENARIOS or _contains_any(text, COMPLAINT_SCENARIO_TERMS + SUPPORT_TERMS):
        purpose = "support group"
        reason = "出现支付、登录、设备、退款、客服响应等支持场景。"
    elif _contains_any(text, GAME_COMMUNITY_TERMS):
        purpose = "guild/community group"
        reason = "讨论包含公会、组队、游戏活动或社区协作信号。"
    else:
        purpose = "social group"
        reason = "未检测到强交易或客服结构，主要是一般互动。"
    return {"purpose": purpose, "confidence": summary.get("scenario_confidence", 0), "reason": reason}


def _topic_analysis(summary: dict, messages: list[Message]) -> list[dict]:
    topics = []
    for item in (summary.get("keyword_analysis") or {}).get("top_words") or []:
        word = item.get("word", "")
        examples = [_quote(message) for message in messages if word and word.lower() in (message.content or "").lower()][:3]
        topics.append({"topic": word, "count": item.get("count", 0), "summary": _topic_summary(word, examples), "evidence": examples})
    if not topics:
        for issue in ((summary.get("issue_analysis") or {}).get("clusters") or [])[:5]:
            topics.append({"topic": issue.get("category", ""), "count": issue.get("count", 0), "summary": issue.get("summary") or issue.get("category", ""), "evidence": issue.get("examples", [])[:3]})
    return topics[:6]


def _topic_summary(topic: str, examples: list[str]) -> str:
    if not topic:
        return ""
    if examples:
        return f"围绕“{topic}”的讨论较集中，代表消息显示该主题与用户需求或问题反馈相关。"
    return f"“{topic}”是当前聊天中的高频主题。"


def _structured_risk_analysis(messages: list[Message], risks: list[dict], anomalies: dict) -> dict:
    return {
        "refund_complaints": _risk_bucket(messages, ("refund", "iade", "chargeback", "退款", "退钱")),
        "login_issues": _risk_bucket(messages, ("login", "gmail", "google", "giriş", "giris", "account", "password", "登录", "账号")),
        "spam": anomalies.get("spam", []),
        "churn_signals": _risk_bucket(messages, CHURN_TERMS + ("unsubscribe", "cancel", "不用了")),
        "toxic_behavior": _risk_bucket(messages, INSULT_TERMS + ("scam", "骗子", "垃圾")),
        "existing_risks": risks[:8],
    }


def _risk_bucket(messages: list[Message], terms: tuple[str, ...]) -> list[dict]:
    hits = []
    for message in messages:
        text = (message.content or "").lower()
        if any(term.lower() in text for term in terms):
            hits.append({"timestamp": message.timestamp.isoformat(), "sender": message.sender, "excerpt": _quote(message)})
    return hits[:8]


def _action_suggestions(purpose: dict, topics: list[dict], risks: dict, opportunities: dict) -> list[dict]:
    suggestions = []
    if purpose.get("purpose") == "gaming trade group":
        topic_names = [item.get("topic") for item in topics if item.get("topic")]
        existing_risks = risks.get("existing_risks") or []
        if any(item.get("risk_type") in {"诈骗风险", "虚假交易", "可担保"} for item in existing_risks):
            suggestions.append({"priority": "high", "action": "完善担保、中介和举报规则，要求高风险交易保留聊天截图、付款凭证和交付记录。"})
        if any(item.get("risk_type") == "交易纠纷" for item in existing_risks):
            suggestions.append({"priority": "high", "action": "建立交易纠纷处理清单，按付款、交付、账号找回和价格争议逐条核验证据。"})
        if any(name in topic_names for name in ("求购数量", "出售数量", "交易讨论数")):
            suggestions.append({"priority": "medium", "action": "按求购、出售和询价拆分置顶模板，统一发布格式、价格口径和联系方式规则。"})
        if any(name in topic_names for name in ("游戏账号", "装备", "代练", "道具")):
            suggestions.append({"priority": "medium", "action": "按账号、装备、代练和道具沉淀常见价格与交易注意事项，减少重复询问和误导交易。"})
        if risks.get("spam"):
            suggestions.append({"priority": "medium", "action": "限制重复刷屏和外部引流，要求高频卖家合并商品信息后再发布。"})
        if not suggestions:
            suggestions.append({"priority": "medium", "action": "持续观察供需热度、热门物品和信任风险，优先维护交易秩序而非客服工单。"})
        return suggestions[:8]
    if risks.get("refund_complaints"):
        suggestions.append({"priority": "high", "action": "建立退款与补偿工单，优先核对支付状态、处理承诺和用户后续反馈。"})
    if risks.get("login_issues"):
        suggestions.append({"priority": "high", "action": "整理登录/Gmail/账号问题的标准排障流程，并在高峰时段安排客服快速响应。"})
    if risks.get("spam"):
        suggestions.append({"priority": "medium", "action": "复核重复消息和推广链接发送者，必要时禁言或清理广告内容。"})
    if risks.get("churn_signals"):
        suggestions.append({"priority": "high", "action": "对表达离开、取消、退款倾向的用户做一对一挽留和问题闭环。"})
    if risks.get("toxic_behavior"):
        suggestions.append({"priority": "medium", "action": "设置冲突降温规则，对辱骂、诈骗指控等内容及时介入。"})
    if purpose.get("purpose") == "gaming trade group":
        suggestions.append({"priority": "medium", "action": "为交易群补充价格、担保、举报和交易安全规则，降低纠纷风险。"})
    elif purpose.get("purpose") == "support group":
        suggestions.append({"priority": "medium", "action": "按主题建立FAQ和客服排班，围绕高频问题持续复盘响应质量。"})
    if topics:
        suggestions.append({"priority": "low", "action": f"围绕“{topics[0].get('topic')}”沉淀置顶说明或运营话术。"})
    for demand in (opportunities.get("high_frequency_demands") or [])[:2]:
        suggestions.append({"priority": "low", "action": f"跟进高频需求：{demand}"})
    return suggestions[:8]


def _chinese_summary(overview: dict, purpose: dict, topics: list[dict], risks: dict, actions: list[dict]) -> str:
    topic_text = "、".join(item.get("topic", "") for item in topics[:3] if item.get("topic")) or "日常交流"
    risk_names = []
    for key, label in (
        ("refund_complaints", "退款投诉"),
        ("login_issues", "登录问题"),
        ("spam", "垃圾广告"),
        ("churn_signals", "流失信号"),
        ("toxic_behavior", "冲突辱骂"),
    ):
        if risks.get(key):
            risk_names.append(label)
    risk_text = "、".join(risk_names) if risk_names else "未发现明显高危集中风险"
    action_text = actions[0]["action"] if actions else "建议持续观察高频主题和用户反馈。"
    text = (
        f"本次聊天共{overview.get('total_messages', 0)}条消息，覆盖{overview.get('active_days', 0)}个活跃日，"
        f"高峰时段为{overview.get('peak_active_hours') or '未知'}，系统消息占比{float(overview.get('system_message_ratio') or 0):.1%}。"
        f"群用途判断为{purpose.get('purpose')}，依据是{purpose.get('reason')}主要话题集中在{topic_text}。"
        f"风险侧重点为{risk_text}。{action_text}"
    )
    return _fit_chinese_summary(text)


def _fit_chinese_summary(text: str) -> str:
    compact = re.sub(r"\s+", "", text)
    if len(compact) > 500:
        return compact[:497] + "..."
    if len(compact) < 100:
        compact += "建议结合原始证据继续复核关键用户、重复问题和处理闭环，避免只看单条消息下结论。"
    return compact[:500]


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term.lower() in text for term in terms)


def _conversation_span(messages: list[Message], timezone: str) -> str:
    if not messages:
        return "no messages"
    first = _local_datetime(messages[0].timestamp, timezone).isoformat()
    last = _local_datetime(messages[-1].timestamp, timezone).isoformat()
    return f"{first} to {last}"


def _detect_behavior_patterns(summary: dict, messages: list[Message], anomalies: dict) -> list[dict]:
    overall = summary.get("overall_analysis") or {}
    time_patterns = summary.get("time_patterns") or {}
    raw_statistics = summary.get("raw_statistics") or {}
    sender_counts = raw_statistics.get("sender_counts", {})
    total = max(1, len(messages))
    top_sender, top_count = next(iter(Counter(sender_counts).most_common(1)), (None, 0))
    media_count = raw_statistics.get("media_message_count", 0)
    url_count = sum(1 for message in messages if URL_RE.search(message.content or ""))

    return [
        {
            "pattern": "activity_timing",
            "peak_period": time_patterns.get("peak_period") or overall.get("peak_active_period"),
            "active_hours": time_patterns.get("active_hours", []),
            "weekday_message_count": time_patterns.get("weekday_message_count", 0),
            "weekend_message_count": time_patterns.get("weekend_message_count", 0),
            "late_night_user_ratio": time_patterns.get("late_night_user_ratio", overall.get("late_night_activity_ratio", 0)),
        },
        {
            "pattern": "participation",
            "top_sender": top_sender,
            "top_sender_share": round(top_count / total, 4),
            "sender_counts": sender_counts,
            "conversation_structure": overall.get("conversation_structure", {}),
        },
        {
            "pattern": "content_behavior",
            "question_ratio": (time_patterns.get("behavior_analysis") or {}).get("question_ratio", 0),
            "media_ratio": round(media_count / total, 4),
            "url_ratio": round(url_count / total, 4),
            "average_response_gap_minutes": (time_patterns.get("behavior_analysis") or {}).get("average_response_gap_minutes", 0),
        },
        {
            "pattern": "anomaly_detection",
            "spam": anomalies.get("spam", []),
            "silence": anomalies.get("silence", []),
            "bursts": anomalies.get("bursts", []),
        },
    ]


def _build_emotion_timeline(messages: list[Message], timezone: str, sentiment: dict) -> list[dict]:
    if not messages:
        return []
    buckets: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        buckets[_local_datetime(message.timestamp, timezone).date().isoformat()].append(message)

    timeline = []
    previous_score = None
    for day, day_messages in sorted(buckets.items()):
        label_counter: Counter[str] = Counter()
        issue_counter: Counter[str] = Counter()
        for message in day_messages:
            label_counter.update(classify_sentiment(message.content))
            issue_counter.update(classify_issue(message.content))
        score = sum(_message_emotion_score(message) for message in day_messages)
        trend = "stable"
        if previous_score is not None and score > previous_score:
            trend = "improving"
        elif previous_score is not None and score < previous_score:
            trend = "deteriorating"
        previous_score = score
        timeline.append(
            {
                "date": day,
                "message_count": len(day_messages),
                "sentiment_labels": dict(label_counter),
                "dominant_emotion": label_counter.most_common(1)[0][0] if label_counter else "neutral",
                "change": trend,
                "main_issue": issue_counter.most_common(1)[0][0] if issue_counter else "",
                "evidence": [_quote(message) for message in day_messages if classify_sentiment(message.content)][:3],
            }
        )

    if not timeline:
        return [
            {
                "date": "",
                "message_count": 0,
                "sentiment_labels": sentiment.get("distribution", {}),
                "dominant_emotion": "neutral",
                "change": "stable",
                "main_issue": "",
                "evidence": [],
            }
        ]
    return timeline


def _message_emotion_score(message: Message) -> int:
    text = (message.content or "").lower()
    positive_terms = ("thanks", "thank you", "great", "good", "fixed", "resolved", "ok", "done", "harika", "tesekkur", "te艧ekk")
    negative_terms = ("angry", "mad", "bad", "failed", "problem", "refund", "urgent", "asap", "scam", "not working", "crash", "iade", "acil")
    score = 0
    if any(term in text for term in positive_terms):
        score += 1
    if any(term in text for term in negative_terms) or classify_issue(message.content):
        score -= 1
    return score


def _structured_scores(
    summary: dict,
    messages: list[Message],
    behavior_patterns: list[dict],
    emotion_timeline: list[dict],
    risks: list[dict],
    anomalies: dict,
) -> dict:
    total = max(1, len(messages))
    covered_users = summary.get("covered_users") or 0
    overall = summary.get("overall_analysis") or {}
    time_patterns = summary.get("time_patterns") or {}
    behavior = time_patterns.get("behavior_analysis") or {}
    participant_factor = min(35, covered_users * 4)
    volume_factor = min(25, total / 4)
    question_factor = min(15, behavior.get("question_ratio", 0) * 100)
    balance_factor = 0
    for pattern in behavior_patterns:
        if pattern.get("pattern") == "participation":
            balance_factor = max(0, 25 * (1 - float(pattern.get("top_sender_share") or 0)))
            break
    engagement_score = _clamp_score(participant_factor + volume_factor + question_factor + balance_factor)

    daily_scores = []
    for item in emotion_timeline:
        labels = item.get("sentiment_labels") or {}
        negative = sum(labels.values())
        daily_scores.append(int(item.get("message_count") or 0) - negative * 2)
    emotion_variance = _normalized_variance(daily_scores)

    explicit_risk = max([float(item.get("risk_score") or 0) for item in risks] or [0])
    anomaly_risk = min(100, len(anomalies.get("spam", [])) * 18 + len(anomalies.get("bursts", [])) * 15 + len(anomalies.get("silence", [])) * 8)
    risk_score = _clamp_score(max(explicit_risk, anomaly_risk))

    active_days = max(1, overall.get("active_days") or 1)
    avg_daily = overall.get("average_daily_messages") or (total / active_days)
    burst_bonus = min(20, len(anomalies.get("bursts", [])) * 5)
    activity_score = _clamp_score(min(60, avg_daily * 4) + min(20, active_days * 2) + burst_bonus)

    return {
        "engagement_score": engagement_score,
        "emotion_variance": emotion_variance,
        "risk_score": risk_score,
        "activity_score": activity_score,
    }


def _clamp_score(value: float) -> float:
    return round(max(0, min(100, float(value or 0))), 2)


def _normalized_variance(values: list[int]) -> float:
    if len(values) <= 1:
        return 0.0
    avg = sum(values) / len(values)
    variance = sum((value - avg) ** 2 for value in values) / len(values)
    return _clamp_score(variance * 5)


def _detect_conversation_anomalies(messages: list[Message], timezone: str) -> dict:
    return {
        "spam": _detect_spam_anomalies(messages, timezone),
        "silence": _detect_silence_anomalies(messages, timezone),
        "bursts": _detect_burst_anomalies(messages, timezone),
    }


def _detect_spam_anomalies(messages: list[Message], timezone: str) -> list[dict]:
    by_sender_content: dict[tuple[str, str], list[Message]] = defaultdict(list)
    by_sender_url: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        sender = message.sender or "unknown"
        normalized = " ".join((message.content or "").lower().split())
        if normalized:
            by_sender_content[(sender, normalized[:160])].append(message)
        if URL_RE.search(message.content or "") or any(term in normalized for term in AD_TERMS):
            by_sender_url[sender].append(message)

    results = []
    for (sender, text), items in by_sender_content.items():
        if len(items) >= 3:
            results.append(
                {
                    "type": "repeated_message",
                    "sender": sender,
                    "count": len(items),
                    "start_time": _local_datetime(items[0].timestamp, timezone).isoformat(),
                    "end_time": _local_datetime(items[-1].timestamp, timezone).isoformat(),
                    "summary": "Repeated identical or near-identical message pattern detected.",
                    "evidence": [_quote(message) for message in items[:3]],
                }
            )
    for sender, items in by_sender_url.items():
        if len(items) >= 3:
            results.append(
                {
                    "type": "link_or_promo_spam",
                    "sender": sender,
                    "count": len(items),
                    "start_time": _local_datetime(items[0].timestamp, timezone).isoformat(),
                    "end_time": _local_datetime(items[-1].timestamp, timezone).isoformat(),
                    "summary": "High-frequency link or promotional content detected.",
                    "evidence": [_quote(message) for message in items[:3]],
                }
            )
    return results[:8]


def _detect_silence_anomalies(messages: list[Message], timezone: str) -> list[dict]:
    results = []
    for left, right in zip(messages, messages[1:]):
        gap_minutes = (right.timestamp - left.timestamp).total_seconds() / 60
        if gap_minutes >= 360:
            results.append(
                {
                    "type": "silence_gap",
                    "duration_minutes": round(gap_minutes, 1),
                    "start_time": _local_datetime(left.timestamp, timezone).isoformat(),
                    "end_time": _local_datetime(right.timestamp, timezone).isoformat(),
                    "summary": "Extended silence detected between consecutive messages.",
                    "before": _quote(left),
                    "after": _quote(right),
                }
            )
    return sorted(results, key=lambda item: item["duration_minutes"], reverse=True)[:8]


def _detect_burst_anomalies(messages: list[Message], timezone: str) -> list[dict]:
    results = []
    window_minutes = 10
    minimum_messages = 6
    index = 0
    while index < len(messages):
        window_start = messages[index].timestamp
        window_end = window_start + timedelta(minutes=window_minutes)
        window = [message for message in messages[index:] if message.timestamp <= window_end]
        if len(window) >= minimum_messages:
            sender_counter = Counter(message.sender or "unknown" for message in window)
            results.append(
                {
                    "type": "message_burst",
                    "count": len(window),
                    "start_time": _local_datetime(window[0].timestamp, timezone).isoformat(),
                    "end_time": _local_datetime(window[-1].timestamp, timezone).isoformat(),
                    "top_senders": [{"sender": sender, "count": count} for sender, count in sender_counter.most_common(3)],
                    "summary": "Unusually dense message burst detected.",
                    "evidence": [_quote(message) for message in window[:3]],
                }
            )
            index += len(window)
        else:
            index += 1
    return results[:8]


def _structured_key_moments(scenario_report: dict, issues: list[dict], risks: list[dict], anomalies: dict) -> list[dict]:
    moments: list[dict] = []
    for event in scenario_report.get("timeline") or []:
        moments.append(
            {
                "type": "timeline_event",
                "time": event.get("time"),
                "summary": event.get("event") or event.get("summary") or "",
                "evidence": event.get("evidence"),
            }
        )
    for issue in issues[:5]:
        examples = issue.get("examples") or []
        moments.append(
            {
                "type": "issue_cluster",
                "time": issue.get("peak_hour"),
                "summary": issue.get("summary") or issue.get("category") or "",
                "evidence": examples[:3],
            }
        )
    for risk in risks[:5]:
        evidence = risk.get("evidence") or []
        moments.append(
            {
                "type": "risk_signal",
                "time": evidence[0].get("timestamp") if evidence and isinstance(evidence[0], dict) else None,
                "summary": risk.get("summary", ""),
                "evidence": evidence[:3],
            }
        )
    for anomaly_type, items in anomalies.items():
        for item in items[:4]:
            moments.append(
                {
                    "type": f"anomaly_{anomaly_type}",
                    "time": item.get("start_time"),
                    "summary": item.get("summary", ""),
                    "evidence": item.get("evidence") or [value for value in (item.get("before"), item.get("after")) if value],
                }
            )
    return moments[:12]


def _anomaly_risk_signals(anomalies: dict) -> list[dict]:
    signals = []
    severity_by_type = {"spam": "medium", "silence": "low", "bursts": "medium"}
    for anomaly_type, items in anomalies.items():
        for item in items:
            signals.append(
                {
                    "risk_type": f"anomaly_{anomaly_type}",
                    "severity": severity_by_type.get(anomaly_type, "low"),
                    "risk_score": 55 if anomaly_type in {"spam", "bursts"} else 35,
                    "risk_level": "medium" if anomaly_type in {"spam", "bursts"} else "low",
                    "summary": item.get("summary", ""),
                    "evidence": item.get("evidence") or [value for value in (item.get("before"), item.get("after")) if value],
                }
            )
    return signals[:12]


def _structured_actions(issues: list[dict], risks: list[dict], opportunities: dict, scenario_report: dict, anomalies: dict) -> list[dict]:
    actions: list[dict] = []
    for issue in issues[:6]:
        action = issue.get("suggested_action")
        if action:
            actions.append({"source": "issue_analysis", "action": action, "basis": issue.get("summary") or issue.get("category")})
    for risk in risks[:6]:
        if risk.get("summary"):
            actions.append({"source": "risk_analysis", "action": "Review and follow up on this risk signal.", "basis": risk.get("summary")})
    for demand in opportunities.get("high_frequency_demands") or []:
        actions.append({"source": "operational_opportunities", "action": "Prioritize recurring demand in follow-up planning.", "basis": demand})
    for follow_up in scenario_report.get("follow_up") or []:
        actions.append({"source": "scenario_report", "action": follow_up, "basis": "scenario follow-up"})
    if anomalies.get("spam"):
        actions.append({"source": "anomaly_detection", "action": "Review repeated or promotional senders and consider moderation.", "basis": "spam anomaly"})
    if anomalies.get("silence"):
        actions.append({"source": "anomaly_detection", "action": "Inspect long silence gaps for missed support handoffs or inactive periods.", "basis": "silence anomaly"})
    if anomalies.get("bursts"):
        actions.append({"source": "anomaly_detection", "action": "Review burst windows to identify incidents, escalations, or coordinated activity.", "basis": "burst anomaly"})
    return actions[:12]


def summary_to_json(summary: dict) -> str:
    return json.dumps(summary, ensure_ascii=False)


def summary_from_json(payload: str) -> dict:
    return json.loads(payload)


def _detect_chat_scenario(messages: list[Message], sender_counter: Counter[str]) -> tuple[str, float]:
    if len(sender_counter) <= 2:
        return "customer_private_chat", 0.9
    texts = [message.content.lower() for message in filter_analyzable_messages(messages)]
    ugphone_hits = sum(any(term in text for term in UGPHONE_EVIDENCE_TERMS) for text in texts)
    support_hits = sum(any(term in text for term in COMPLAINT_SCENARIO_TERMS) for text in texts)
    payment_hits = sum(any(term in text for term in PAYMENT_SUPPORT_TERMS) for text in texts)
    trading_hits = sum(_trade_signal_score(text) for text in texts)
    trading_messages = sum(_is_trade_related_text(text) for text in texts)
    kol_hits = sum(any(term in text for term in KOL_TERMS) for text in texts)
    community_hits = sum(any(term in text for term in GAME_COMMUNITY_TERMS) for text in texts)
    total = max(1, len(texts))
    if trading_messages >= 5 and trading_hits >= max(8, (support_hits + payment_hits) * 1.2):
        return "game_trade_group", round(min(0.96, 0.55 + trading_messages / total), 2)
    if ugphone_hits >= 2 and payment_hits >= 2:
        return "payment_support", round(min(0.92, 0.55 + (ugphone_hits + payment_hits) / (total * 2)), 2)
    if ugphone_hits >= 2 and support_hits >= 3:
        return "official_support_group", round(min(0.9, 0.5 + support_hits / total), 2)
    if kol_hits >= 2:
        return "kol_cooperation", round(min(0.85, 0.45 + kol_hits / total), 2)
    if community_hits >= 4 and trading_messages < 5:
        return "game_community_group", round(min(0.8, 0.45 + community_hits / total), 2)
    return "unknown", 0.35


def _trade_signal_score(text: str) -> int:
    flags = _classify_trade_text(text)
    return sum(1 for value in flags.values() if value)


def _is_trade_related_text(text: str) -> bool:
    flags = _classify_trade_text(text)
    return flags["sell_message"] or flags["buy_message"] or flags["price_query"] or (
        flags["currency_trade"] and flags["item_trade"]
    )


def _build_scenario_report(
    scenario: str,
    messages: list[Message],
    content_messages: list[Message],
    timezone: str,
    operator_sender: str | None,
) -> dict:
    if scenario == "customer_private_chat":
        return _build_direct_scenario_report(messages, timezone, operator_sender)
    if scenario == "game_trade_group":
        return _build_trading_report(content_messages, timezone)
    if scenario in SUPPORT_SCENARIOS:
        return _build_complaint_report(content_messages, timezone)
    if scenario in {"game_community_group", "kol_cooperation"}:
        return {
            "overview": _scenario_overview(content_messages, timezone),
            "summary": "当前场景不适用客服客诉模板，仅展示可由聊天内容支撑的基础概览。",
            "evidence": [_evidence(message) for message in content_messages[:3]],
        }
    return {
        "overview": _scenario_overview(content_messages, timezone),
        "summary": "暂无明确证据支持该聊天进入客服、支付、交易、社群或商务合作模板。",
        "evidence": [],
    }


def build_time_trend(timestamps: Iterable[datetime]) -> tuple[list[dict[str, int | str]], str]:
    return _build_time_trend(timestamps)


def _build_overall_analysis(messages: list[Message], overview: dict, timezone: str) -> dict:
    active_dates = {_local_datetime(message.timestamp, timezone).date() for message in messages}
    hourly_counter = Counter(_local_hour(message.timestamp, timezone) for message in messages)
    first_seen = {}
    for message in messages:
        if message.sender and message.sender not in first_seen:
            first_seen[message.sender] = _local_datetime(message.timestamp, timezone)
    newcomer_trend, _ = build_time_trend(first_seen.values())
    peak_period = _peak_window(hourly_counter)
    silent_periods = _silent_periods(hourly_counter)
    system_count = sum(1 for message in messages if message.message_type == "system")
    late_night_count = sum(1 for message in messages if message.timestamp.hour in {0, 1, 2, 3, 4, 5})
    top_sender_count = max(overview["sender_counts"].values(), default=0)
    top_user_share = round(top_sender_count / len(messages), 4) if messages else 0
    active_core_count = sum(1 for count in overview["sender_counts"].values() if count >= max(2, len(messages) * 0.05))
    active_core_ratio = round(active_core_count / max(1, overview["participant_count"]), 4)
    summary = (
        f"该群共有 {len(messages)} 条消息，覆盖 {len(active_dates)} 个活跃日；"
        f"{peak_period} 活跃度最高，系统消息占比 {system_count / max(1, len(messages)):.1%}。"
    )
    return {
        "total_messages": len(messages),
        "active_days": len(active_dates),
        "average_daily_messages": round(len(messages) / max(1, len(active_dates)), 2),
        "peak_active_period": peak_period,
        "silent_periods": silent_periods,
        "newcomer_trend": newcomer_trend,
        "system_message_ratio": round(system_count / max(1, len(messages)), 4),
        "late_night_activity_ratio": round(late_night_count / max(1, len(messages)), 4),
        "summary": summary,
        "conversation_structure": {
            "top_user_message_share": top_user_share,
            "active_core_ratio": active_core_ratio,
            "active_core_user_count": active_core_count,
        },
    }


def _build_complaint_report(messages: list[Message], timezone: str) -> dict:
    clusters = [_support_issue_cluster(name, terms, messages, timezone) for name, terms in SUPPORT_ISSUE_CATEGORIES.items()]
    clusters = [cluster for cluster in clusters if cluster["问题数量"] > 0]
    clusters = sorted(clusters, key=lambda item: item["问题数量"], reverse=True)
    support_cases = _support_service_cases(messages, timezone)
    unresolved = _unresolved_support_issues(messages, timezone)
    user_segments = _support_user_segments(messages, clusters, unresolved, timezone)
    opportunities = _support_commercial_opportunities(messages)
    risks = _support_risk_alerts(messages, clusters, unresolved)
    follow_up = _support_follow_up(unresolved, risks, opportunities, user_segments)
    overview = _support_overview(messages, clusters, support_cases, unresolved, risks, user_segments, timezone)
    raw_evidence = {
        "高频问题证据": _take_evidence_from_items(clusters),
        "客诉处理证据": _take_evidence_from_items(support_cases),
        "未解决问题证据": _take_evidence_from_items(unresolved),
        "风险预警证据": _take_evidence_from_items(risks),
        "成交机会证据": _take_evidence_from_items(opportunities),
        "跟进建议证据": _take_evidence_from_items(follow_up),
    }
    return {
        "template": "customer_support_group",
        "overview": overview,
        "high_frequency_issues": clusters[:10],
        "complaints": clusters[:10],
        "user_segments": user_segments[:12],
        "support_cases": support_cases[:10],
        "support_efficiency": _support_efficiency(messages),
        "unresolved_issues": unresolved[:10],
        "commercial_opportunities": opportunities[:10],
        "risk_alerts": risks[:10],
        "risks": risks[:10],
        "follow_up": follow_up[:10],
        "raw_evidence": raw_evidence,
        "prompt_constraints": [
            "不允许只输出字段，必须输出可读的运营分析结论。",
            "所有判断必须有原文证据；没有证据时输出“暂无明确证据”。",
            "不要把所有高发言用户都当成高价值用户，需区分高频发言、高频求助、重复投诉、高风险流失、高价值购买和群内协助者。",
            "客服处理质量需同时看及时性、明确方案、用户后续反馈、用户确认解决和闭环状态。",
            "大群需基于聚类输出 Top 高频问题、Top 用户、Top 风险；支付/续费群重点分析询价、续费、支付受阻、批量购买。",
            "输出字段必须中文化，不展示 first response minutes、has owner、resolved、thanks or confirmed 等英文 key。",
        ],
    }


def _support_overview(
    messages: list[Message],
    clusters: list[dict],
    support_cases: list[dict],
    unresolved: list[dict],
    risks: list[dict],
    user_segments: list[dict],
    timezone: str,
) -> dict:
    base = _scenario_overview(messages, timezone)
    issue_messages = _support_issue_messages(messages)
    officials = [message for message in messages if _is_support_message(message)]
    first_response_gaps = [
        case["首次响应耗时"]
        for case in support_cases
        if isinstance(case.get("首次响应耗时"), (int, float))
    ]
    avg_gap = round(mean(first_response_gaps), 1) if first_response_gaps else None
    resolved_count = sum(case.get("问题关闭状态") == "已闭环" for case in support_cases)
    recurring_count = sum(cluster.get("是否反复出现") == "是" for cluster in clusters)
    high_risk_user_count = sum("高风险" in str(item.get("风险等级", "")) for item in user_segments)
    top_names = [cluster["问题类型"] for cluster in clusters[:4]]
    conclusions = [
        f"高频问题集中在{'、'.join(top_names)}。" if top_names else "暂无明确证据显示稳定的高频问题聚类。",
        f"共识别 {len(issue_messages)} 条有效问题消息，涉及 {len({message.sender for message in issue_messages if message.sender})} 位问题用户。",
        f"客服 / 管理员回复 {len(officials)} 条，平均首次响应时间为 {avg_gap} 分钟。" if avg_gap is not None else "暂无明确证据计算平均首次响应时间。",
        f"未解决或待确认问题 {len(unresolved)} 个，需要进入问题池跟进。" if unresolved else "暂无明确证据显示仍未解决的问题池。",
        f"存在 {len(risks)} 类风险预警，需优先关注高风险和支付相关事项。" if risks else "暂无明确证据支持风险预警。",
    ]
    high_risk = any(item.get("风险等级") == "高" for item in risks) or any(item.get("跟进优先级") == "高" for item in unresolved)
    medium_risk = high_risk or len(unresolved) >= 3 or recurring_count >= 2
    risk_level = "高" if high_risk else "中" if medium_risk else "低"
    risk_reason = (
        "群内存在高优先级未解决问题、支付/退款或公开抱怨证据。"
        if high_risk
        else "群内存在重复反馈或待确认问题，需要持续跟进。"
        if medium_risk
        else "当前证据中未出现明显集中投诉或长时间未闭环问题。"
    )
    return {
        **base,
        "群组定位": "该群主要用于 UgPhone 用户的支付、续费、设备使用、登录、网络、应用异常等问题反馈和客服支持。",
        "核心结论": conclusions,
        "关键指标": {
            "消息总数": len(messages),
            "参与人数": len({message.sender for message in messages if message.sender}),
            "有效问题消息数": len(issue_messages),
            "涉及问题用户数": len({message.sender for message in issue_messages if message.sender}),
            "客服 / 管理员回复数": len(officials),
            "平均首次响应时间": f"{avg_gap} 分钟" if avg_gap is not None else "暂无明确证据",
            "已解决问题数": resolved_count,
            "未解决问题数": len(unresolved),
            "重复反馈问题数": recurring_count,
            "高风险用户数": high_risk_user_count,
        },
        "风险等级": risk_level,
        "风险原因": risk_reason,
        "summary": " ".join(conclusions),
    }


def _support_issue_cluster(name: str, terms: tuple[str, ...], messages: list[Message], timezone: str) -> dict:
    hits = [message for message in messages if any(term in message.content.lower() for term in terms)]
    users = Counter(message.sender for message in hits if message.sender)
    hours = Counter(_local_hour(message.timestamp, timezone) for message in hits)
    local_times = [_local_datetime(message.timestamp, timezone) for message in hits]
    recurring = len({_local_datetime(message.timestamp, timezone).date() for message in hits}) >= 2 or any(count >= 2 for count in users.values())
    resolved = _has_later_resolution(messages, hits) if hits else False
    if resolved:
        status = "已解决"
    elif recurring:
        status = "部分解决 / 待确认"
    else:
        status = "未见明确解决"
    examples = [_evidence(message) for message in hits[:3]]
    typical_users = [sender for sender, _count in users.most_common(5)]
    return {
        "问题类型": name,
        "问题数量": len(hits),
        "涉及用户数": len(users),
        "首次出现时间": min(local_times).isoformat(timespec="minutes") if local_times else "暂无明确证据",
        "高峰时段": _peak_window(hours) if hours else "暂无明确证据",
        "是否反复出现": "是" if recurring else "否",
        "是否已解决": status,
        "典型用户": typical_users or ["暂无明确证据"],
        "问题摘要": _support_cluster_summary(name, hits, users, hours),
        "代表消息": examples,
        "建议处理方式": _support_issue_action(name),
        "标签": _support_issue_tags(name, recurring, resolved),
        "evidence": examples,
    }


def _support_cluster_summary(name: str, hits: list[Message], users: Counter[str], hours: Counter[int]) -> str:
    if not hits:
        return "暂无明确证据支持该问题分类。"
    peak = _peak_window(hours) if hours else "未知时段"
    recurring = "反复出现" if len({message.sender for message in hits if message.sender}) > 1 or len(hits) >= 3 else "零散出现"
    return f"{name}共 {len(hits)} 条相关消息，涉及 {len(users)} 位用户，在 {peak} 较集中，当前表现为{recurring}。"


def _support_issue_action(name: str) -> str:
    if "Google" in name:
        return "整理 Google 登录标准排查流程：重启设备、清理后台、检查 Google 服务，仍失败则收集设备 ID 人工修复。"
    if "支付" in name or "续费" in name:
        return "私聊发送套餐价格、购买链接和支付方式说明；支付失败需收集订单号、扣款截图和设备 ID。"
    if "设备" in name:
        return "收集设备 ID、异常截图、网络环境和复现时间，合并为技术排查单并二次回访。"
    if "网络" in name:
        return "发送网络 / VPN 排查步骤，记录地区、运营商、延迟截图，必要时切换节点。"
    if "退款" in name or "投诉" in name:
        return "优先私聊确认诉求，公开回复已接手，按退款 / 补偿流程记录闭环。"
    if "客服响应" in name:
        return "群内公开确认已收到，并指定客服私聊处理，避免无人回复引发舆情。"
    return "沉淀 FAQ 标准回复，并对重复反馈用户逐一确认是否解决。"


def _support_issue_tags(name: str, recurring: bool, resolved: bool) -> list[str]:
    tags = []
    if "支付" in name or "续费" in name or "退款" in name:
        tags.append("支付相关")
    if recurring:
        tags.append("重复反馈")
    if not resolved:
        tags.append("未闭环")
    return tags


def _support_service_cases(messages: list[Message], timezone: str) -> list[dict]:
    issue_messages = _support_issue_messages(messages)
    cases = []
    seen: set[tuple[str | None, str]] = set()
    for issue in issue_messages:
        issue_type = _support_issue_type(issue.content)
        key = (issue.sender, issue_type)
        if key in seen:
            continue
        seen.add(key)
        sender_messages = [message for message in messages if message.sender == issue.sender and message.timestamp >= issue.timestamp]
        support_reply = _first_support_reply_after(messages, issue.timestamp)
        follow_messages = [
            message for message in sender_messages
            if message.timestamp > issue.timestamp and message.timestamp <= issue.timestamp + timedelta(hours=24)
        ][:3]
        gap = round((support_reply.timestamp - issue.timestamp).total_seconds() / 60, 1) if support_reply else None
        has_solution = bool(support_reply and _has_any([support_reply], SUPPORT_SOLUTION_TERMS))
        confirmed = _has_any(follow_messages, SUPPORT_RESOLUTION_TERMS)
        still_failing = _has_any(follow_messages, SUPPORT_FAILURE_TERMS)
        closed = confirmed and not still_failing
        quality = "高" if gap is not None and gap <= 30 and has_solution and closed else "中" if support_reply and has_solution else "低"
        evidence = [_evidence(item) for item in [issue, support_reply, *follow_messages] if item]
        cases.append({
            "客诉案例": issue_type,
            "用户": issue.sender or "未知用户",
            "用户问题": _quote(issue),
            "用户首次反馈时间": _local_datetime(issue.timestamp, timezone).isoformat(timespec="minutes"),
            "客服首次响应时间": _local_datetime(support_reply.timestamp, timezone).isoformat(timespec="minutes") if support_reply else "暂无明确证据",
            "首次响应耗时": gap if gap is not None else "暂无明确证据",
            "是否有客服接手": "是" if support_reply else "否",
            "是否给出明确方案": "是" if has_solution else "否",
            "客服处理方案": _quote(support_reply) if support_reply and has_solution else "暂无明确证据",
            "用户后续反馈": "；".join(_quote(message) for message in follow_messages) if follow_messages else "暂无明确证据",
            "用户是否确认解决": "是" if confirmed else "否",
            "是否仍有遗留问题": "是" if still_failing or not closed else "否",
            "是否涉及补偿 / 退款": "是" if _has_any([issue, *follow_messages], ("refund", "iade", "telafi", "compensation")) else "否",
            "当前状态": "已闭环" if closed else "未闭环",
            "是否需要继续跟进": "否" if closed else "是",
            "处理质量评分": quality,
            "问题关闭状态": "已闭环" if closed else "未闭环",
            "建议": "需要客服二次回访并记录处理结果。" if not closed else "可沉淀为 FAQ 案例。",
            "标签": ["未闭环"] if not closed else [],
            "证据消息": evidence,
            "evidence": evidence,
        })
    return sorted(cases, key=lambda item: (item["问题关闭状态"] != "未闭环", item["用户首次反馈时间"]))[:12]


def _unresolved_support_issues(messages: list[Message], timezone: str) -> list[dict]:
    issue_messages = _support_issue_messages(messages)
    if not issue_messages:
        return []
    latest = max(message.timestamp for message in messages)
    unresolved = []
    seen: set[tuple[str | None, str]] = set()
    for issue in issue_messages:
        issue_type = _support_issue_type(issue.content)
        key = (issue.sender, issue_type)
        if key in seen:
            continue
        seen.add(key)
        sender_after = [message for message in messages if message.sender == issue.sender and message.timestamp >= issue.timestamp]
        support_reply = _first_support_reply_after(messages, issue.timestamp)
        confirmed = _has_any(sender_after[1:], SUPPORT_RESOLUTION_TERMS)
        still_failing = _has_any(sender_after[1:], SUPPORT_FAILURE_TERMS)
        no_reply = support_reply is None
        if confirmed and not still_failing:
            continue
        if not (no_reply or still_failing or len(sender_after) >= 2 or _negative_signal_count(issue.content)):
            continue
        last_feedback = max((message.timestamp for message in sender_after), default=issue.timestamp)
        waited_hours = round((latest - last_feedback).total_seconds() / 3600, 1)
        priority = _support_priority(issue_type, waited_hours, issue.content, still_failing)
        evidence = [_evidence(message) for message in sender_after[:3]]
        unresolved.append({
            "用户": issue.sender or "未知用户",
            "问题类型": issue_type,
            "问题摘要": f"用户反馈“{_quote(issue)}”，当前未看到用户确认解决。",
            "最后反馈时间": _local_datetime(last_feedback, timezone).isoformat(timespec="minutes"),
            "已等待时长": f"{waited_hours} 小时",
            "当前状态": "无客服回复" if no_reply else "客服已回复但未确认解决",
            "跟进优先级": priority,
            "建议动作": _unresolved_action(issue_type, priority),
            "标签": [priority + "优先级", "待跟进", "未闭环"] + (["支付相关"] if _has_any([issue], ("payment", "ödeme", "odeme", "refund", "iade", "vip")) else []),
            "证据消息": evidence,
            "evidence": evidence,
        })
    priority_order = {"高": 0, "中": 1, "低": 2}
    return sorted(unresolved, key=lambda item: priority_order.get(item["跟进优先级"], 3))[:12]


def _support_user_segments(messages: list[Message], clusters: list[dict], unresolved: list[dict], timezone: str) -> list[dict]:
    by_sender: dict[str, list[Message]] = defaultdict(list)
    unresolved_users = {item["用户"] for item in unresolved}
    for message in messages:
        if message.sender:
            by_sender[message.sender].append(message)
    results = []
    average = mean([len(items) for items in by_sender.values()]) if by_sender else 0
    for sender, sender_messages in by_sender.items():
        issue_count = sum(1 for message in sender_messages if _support_issue_type(message.content) != "一般问题")
        negative_count = sum(_negative_signal_count(message.content) for message in sender_messages)
        opportunity_count = sum(_has_any([message], tuple(term for terms in SUPPORT_OPPORTUNITY_RULES.values() for term in terms)) for message in sender_messages)
        answer_count = sum(_looks_like_answer(message.content) for message in sender_messages)
        if issue_count >= 2 and negative_count:
            user_type = "重复投诉用户 / 潜在风险用户"
        elif sender in unresolved_users or negative_count >= 2:
            user_type = "高风险流失用户"
        elif issue_count >= 2:
            user_type = "高频求助用户"
        elif opportunity_count >= 2:
            user_type = "高价值用户"
        elif answer_count >= 2 and len(sender_messages) >= average:
            user_type = "潜在推广 / 社群核心用户"
        elif len(sender_messages) >= max(6, average * 2) and issue_count == 0:
            user_type = "噪音 / 无效信息用户"
        else:
            continue
        risk = "高" if "高风险" in user_type or negative_count >= 2 or sender in unresolved_users else "中" if "重复投诉" in user_type or issue_count >= 2 else "低"
        evidence_messages = sender_messages[-3:]
        results.append({
            "用户": sender,
            "用户类型": user_type,
            "消息数": len(sender_messages),
            "问题数": issue_count,
            "主要问题类型": _dominant_issue_types(sender_messages),
            "情绪倾向": "不满" if negative_count else "中性 / 求助",
            "风险等级": risk,
            "是否需要人工跟进": "是" if risk in {"高", "中"} else "否",
            "最近一次反馈时间": _local_datetime(max(message.timestamp for message in sender_messages), timezone).isoformat(timespec="minutes"),
            "代表消息": [_evidence(message) for message in evidence_messages],
            "建议动作": "优先私聊确认问题是否解决，并记录处理结果。" if risk == "高" else "按用户类型沉淀 FAQ 或销售跟进。",
            "标签": [risk + "风险"] if risk == "高" else [],
            "evidence": [_evidence(message) for message in evidence_messages],
        })
    risk_order = {"高": 0, "中": 1, "低": 2}
    return sorted(results, key=lambda item: (risk_order.get(item["风险等级"], 3), -item["消息数"]))[:12]


def _support_commercial_opportunities(messages: list[Message]) -> list[dict]:
    opportunities = []
    for message in messages:
        lowered = message.content.lower()
        for opportunity_type, terms in SUPPORT_OPPORTUNITY_RULES.items():
            if not any(term in lowered for term in terms):
                continue
            intensity = "高" if "支付受阻" in opportunity_type or "批量" in opportunity_type else "中"
            opportunities.append({
                "用户": message.sender or "未知用户",
                "机会类型": opportunity_type,
                "意向强度": intensity,
                "相关产品 / 套餐": _matched_terms(lowered, PAYING_INTENT_TERMS)[:5] or ["暂无明确证据"],
                "触发原因": f"用户消息命中 {opportunity_type} 相关表达。",
                "建议跟进方式": _opportunity_action(opportunity_type),
                "代表消息": [_evidence(message)],
                "标签": ["支付相关"] if "支付" in opportunity_type else [],
                "evidence": [_evidence(message)],
            })
            break
    dedup = {}
    for item in opportunities:
        dedup.setdefault((item["用户"], item["机会类型"]), item)
    return list(dedup.values())[:12]


def _support_risk_alerts(messages: list[Message], clusters: list[dict], unresolved: list[dict]) -> list[dict]:
    items = []
    for risk_type, terms in SUPPORT_RISK_RULES.items():
        hits = [message for message in messages if any(term in message.content.lower() for term in terms)]
        if not hits:
            continue
        users = {message.sender for message in hits if message.sender}
        high_unresolved = [item for item in unresolved if item["跟进优先级"] == "高" and item["用户"] in users]
        score = len(hits) * 12 + len(users) * 10 + len(high_unresolved) * 25
        level = "高" if score >= 70 else "中" if score >= 35 else "低"
        evidence = [_evidence(message) for message in hits[:3]]
        items.append({
            "风险类型": risk_type,
            "风险等级": level,
            "涉及用户数": len(users),
            "触发原因": _risk_reason(risk_type, len(hits), len(users)),
            "代表消息": evidence,
            "建议动作": _risk_action(risk_type),
            "是否需要人工复核": "是" if level in {"高", "中"} else "否",
            "标签": [level + "风险"] + (["支付相关"] if "支付" in risk_type else []),
            "evidence": evidence,
        })
    product_clusters = [cluster for cluster in clusters if cluster["问题数量"] >= 5 and cluster["涉及用户数"] >= 3]
    for cluster in product_clusters[:3]:
        items.append({
            "风险类型": "产品稳定性风险",
            "风险等级": "高" if cluster["问题数量"] >= 10 else "中",
            "涉及用户数": cluster["涉及用户数"],
            "触发原因": f"{cluster['问题类型']}集中出现 {cluster['问题数量']} 条，涉及 {cluster['涉及用户数']} 位用户。",
            "代表消息": cluster["代表消息"],
            "建议动作": "汇总为技术排查单，群内同步已接手，并对典型用户回访验证。",
            "是否需要人工复核": "是",
            "标签": ["高风险", "重复反馈"],
            "evidence": cluster["代表消息"],
        })
    level_order = {"高": 0, "中": 1, "低": 2}
    return sorted(items, key=lambda item: (level_order.get(item["风险等级"], 3), -item["涉及用户数"]))[:12]


def _support_follow_up(unresolved: list[dict], risks: list[dict], opportunities: list[dict], user_segments: list[dict]) -> list[dict]:
    actions = []
    for item in unresolved[:5]:
        speech = "Merhaba, sorununuzu gördük. Size özelden yardımcı olacağız. Lütfen cihaz ID’nizi gönderir misiniz?"
        actions.append({
            "优先级": item["跟进优先级"],
            "对象": item["用户"],
            "原因": f"{item['问题类型']}未闭环：{item['当前状态']}。",
            "建议动作": item["建议动作"],
            "建议话术方向": speech,
            "截止时间": "高优先级 2 小时内；中优先级 12 小时内；低优先级 24 小时内。",
            "证据消息": item["证据消息"],
            "标签": item.get("标签", []),
            "evidence": item["证据消息"],
        })
    for item in risks[:3]:
        actions.append({
            "优先级": "高" if item["风险等级"] == "高" else "中",
            "对象": item["风险类型"],
            "原因": item["触发原因"],
            "建议动作": item["建议动作"],
            "建议话术方向": "群内公开确认已收到并说明会私下协助，内部记录责任人和闭环结果。",
            "截止时间": "高风险当班内处理；中风险当日处理。",
            "证据消息": item["代表消息"],
            "标签": item.get("标签", []),
            "evidence": item["代表消息"],
        })
    for item in opportunities[:3]:
        actions.append({
            "优先级": "中" if item["意向强度"] == "中" else "高",
            "对象": item["用户"],
            "原因": item["触发原因"],
            "建议动作": item["建议跟进方式"],
            "建议话术方向": "私聊发送价格、套餐周期、支付方式和购买链接；支付失败时主动收集截图。",
            "截止时间": "24 小时内跟进。",
            "证据消息": item["代表消息"],
            "标签": item.get("标签", []),
            "evidence": item["代表消息"],
        })
    if not actions:
        return []
    priority_order = {"高": 0, "中": 1, "低": 2}
    return sorted(actions, key=lambda item: priority_order.get(item["优先级"], 3))[:12]


def _complaint_cluster(name: str, terms: tuple[str, ...], messages: list[Message], timezone: str) -> dict:
    hits = [message for message in messages if any(term in message.content.lower() for term in terms)]
    users = Counter(message.sender for message in hits if message.sender)
    hours = Counter(_local_hour(message.timestamp, timezone) for message in hits)
    resolved = _has_later_resolution(messages, hits) if hits else False
    recurring = len({_local_datetime(message.timestamp, timezone).date() for message in hits}) >= 2
    status = "resolved" if resolved else "recurring" if recurring else "unresolved"
    return {
        "name": name,
        "affected_users": len(users),
        "message_count": len(hits),
        "peak_time": f"{hours.most_common(1)[0][0]:02d}:00" if hours else "-",
        "evidence": [_quote(message) for message in hits[:3]],
        "users": [sender for sender, _count in users.most_common(5)],
        "status": status,
        "suggested_action": _complaint_action(name),
    }


def _complaint_action(name: str) -> str:
    if "支付" in name or "退款" in name:
        return "私聊收集订单/支付截图，公开同步处理进度，避免群内扩散。"
    if "设备" in name or "FPS" in name or "维护" in name:
        return "收集 device id、系统版本和复现时间，合并为技术排查单。"
    if "SROM" in name or "DPCloud" in name or "iOS" in name:
        return "沉淀教程 FAQ，置顶操作步骤并安排客服点对点确认。"
    return "管理员公开回应规则和处理人，降低信任风险。"


def _complaint_risks(messages: list[Message], timezone: str) -> list[dict]:
    rules = {
        "refund_risk": ("refund", "iade", "para iade", "compensation"),
        "churn_risk": ("leave", "quit", "bırak", "birak", "won't use", "iptal"),
        "public_conflict": ("aptal", "salak", "fuck", "scam", "dolandır", "kavga"),
        "trust_risk": ("yetkili", "güven", "guven", "fake", "taklit", "admin nerede"),
        "competitor_mention": ("competitor", "başka", "baska", "alternatif"),
        "mass_outage": ("server", "bakım", "bakim", "crash", "açılm", "acilm", "çalışm", "calism"),
    }
    items = []
    for risk_type, terms in rules.items():
        hits = [message for message in messages if any(term in message.content.lower() for term in terms)]
        if not hits:
            continue
        users = {message.sender for message in hits if message.sender}
        days = {_local_datetime(message.timestamp, timezone).date() for message in hits}
        negative_words = sum(_negative_signal_count(message.content) for message in hits) or 1
        score = min(100, max(5, len(users) * len(hits) * negative_words * max(1, len(days))))
        items.append({
            "risk_type": risk_type,
            "score": score,
            "level": "high" if score >= 70 else "medium" if score >= 30 else "low",
            "is_recurring": len(days) >= 2,
            "affected_users": len(users),
            "evidence": [_quote(message) for message in hits[:3]],
        })
    return sorted(items, key=lambda item: item["score"], reverse=True)


def _support_efficiency(messages: list[Message]) -> dict:
    officials = [message for message in messages if message.sender and any(name.lower() in message.sender.lower() for name in OFFICIAL_SENDERS)]
    issue_messages = [message for message in messages if classify_issue(message.content) or _negative_signal_count(message.content)]
    first_gap = None
    if officials and issue_messages:
        first_issue = min(issue_messages, key=lambda item: item.timestamp)
        first_reply = next((message for message in sorted(officials, key=lambda item: item.timestamp) if message.timestamp > first_issue.timestamp), None)
        if first_reply:
            first_gap = round((first_reply.timestamp - first_issue.timestamp).total_seconds() / 60, 1)
    return {
        "客服 / 管理员": sorted({message.sender for message in officials if message.sender}),
        "首次响应耗时": f"{first_gap} 分钟" if first_gap is not None else "暂无明确证据",
        "是否有客服接手": "是" if bool(officials) else "否",
        "是否已解决": "是" if _has_later_resolution(messages, issue_messages) else "否",
        "用户是否确认解决": "是" if any(term in message.content.lower() for message in messages for term in ("teşekkür", "tesekkur", "düzeldi", "duzeldi", "tamam", "oldu")) else "否",
        "evidence": [_quote(message) for message in officials[:3]],
    }


def _faq_from_complaints(clusters: list[dict]) -> list[dict]:
    templates = {
        "iOS/DPCloud 使用问题": ("DPCloud 怎么用", "整理 iOS/DPCloud 登录、授权、常见报错和截图步骤。"),
        "支付失败/订单待处理": ("付款卡住怎么办", "说明订单号、支付截图、到账等待时间和人工处理入口。"),
        "设备无法访问/打开失败": ("设备打不开怎么办", "引导用户提交 device id、系统、网络和错误截图。"),
        "SROM/克隆/Google Play 问题": ("SROM/克隆/Google Play 如何处理", "提供更新 SROM、克隆教学和关闭 Google Play 的步骤。"),
        "退款/补偿诉求": ("设备更换/补偿规则", "明确补偿条件、处理时限和私聊资料要求。"),
    }
    faqs = []
    for cluster in clusters:
        if cluster["name"] in templates:
            question, answer = templates[cluster["name"]]
            faqs.append({"question": question, "answer": answer, "evidence": cluster["evidence"][:2]})
    return faqs


def _build_trading_report(messages: list[Message], timezone: str) -> dict:
    parsed = [_parse_trade_message(message, timezone) for message in messages]
    trade_rows = [row for row in parsed if row["is_trade"]]
    sell_rows = [row for row in trade_rows if row["categories"]["sell_message"]]
    buy_rows = [row for row in trade_rows if row["categories"]["buy_message"]]
    price_rows = [row for row in parsed if row["categories"]["price_query"]]
    currency_rows = [row for row in parsed if row["categories"]["currency_trade"]]
    item_rows = [row for row in parsed if row["categories"]["item_trade"]]
    risk_rows = [row for row in parsed if row["categories"]["risk_dispute"]]
    user_counter = Counter(row["sender"] for row in trade_rows if row["sender"])
    item_counter = Counter(keyword for row in trade_rows for keyword in row["keywords"])
    supply = Counter(keyword for row in sell_rows for keyword in row["keywords"])
    demand = Counter(keyword for row in buy_rows for keyword in row["keywords"])
    price_items = Counter(keyword for row in price_rows for keyword in row["keywords"])
    hourly_all = Counter(_local_hour(message.timestamp, timezone) for message in messages)
    hourly_trade = Counter(row["hour"] for row in trade_rows)
    hourly_buy = Counter(row["hour"] for row in buy_rows)
    hourly_sell = Counter(row["hour"] for row in sell_rows)
    hourly_risk = Counter(row["hour"] for row in risk_rows)
    grouped_evidence = _group_trade_evidence(trade_rows, risk_rows)
    top_active = user_counter.most_common(5)
    has_spam = any(item["risk_type"] == "重复广告 / 刷屏" for item in _trading_risks_from_rows(trade_rows))
    return {
        "template": "game_trade_group",
        "overview": {
            **_scenario_overview(messages, timezone),
            "purpose": "该群主要用于游戏资产买卖信息发布与询价。",
            "main_content": _main_trade_content(item_counter),
            "activity_level": _activity_level(len(messages), len(user_counter)),
            "risk_summary": "存在重复广告 / 刷屏迹象。" if has_spam else "暂无明确诈骗、退款争议或严重刷屏证据。",
            "summary": _trade_overview_summary(messages, trade_rows, item_counter, risk_rows),
            "evidence": grouped_evidence.get("总览", [])[:3],
        },
        "trade_overview": {
            "total_messages": len(messages),
            "valid_trade_message_count": len(trade_rows),
            "sell_message_count": len(sell_rows),
            "buy_message_count": len(buy_rows),
            "price_query_count": len(price_rows),
            "currency_gb_message_count": len(currency_rows),
            "item_trade_message_count": len(item_rows),
            "active_trade_user_count": len(user_counter),
            "peak_hours": {
                "overall_message_peak": _single_peak_hour(hourly_all),
                "trade_message_peak": _single_peak_hour(hourly_trade),
                "buy_demand_peak": _single_peak_hour(hourly_buy),
                "sell_message_peak": _single_peak_hour(hourly_sell),
                "risk_message_peak": _single_peak_hour(hourly_risk),
            },
            "hourly_methodology": "按消息本地时间小时聚合；交易消息由后端规则分类器命中 sell/buy/price/currency/item 信号后计数。",
        },
        "hot_items": _hot_trade_items(item_counter, trade_rows),
        "active_traders": _active_trade_users(trade_rows, user_counter, timezone),
        "supply_demand": {
            "high_buy_demand_items": _counter_items(demand, buy_rows),
            "high_sell_supply_items": _counter_items(supply, sell_rows),
            "high_price_query_items": _counter_items(price_items, price_rows),
            "imbalance": _supply_demand_imbalance(supply, demand),
            "transaction_caveat": "不能判断实际成交，除非聊天中出现明确成交证据。",
        },
        "risk_governance": _trading_risks_from_rows(trade_rows) + _trading_disputes_from_rows(risk_rows),
        "ugphone_opportunities": _trade_ugphone_opportunities(messages, trade_rows, user_counter),
        "raw_evidence": grouped_evidence,
        "confidence": {
            "scene_identification": _evidence_confidence(len(trade_rows)),
            "statistics": "高",
            "ai_conclusions": _evidence_confidence(len(grouped_evidence.get("总览", []))),
        },
        "active_time": _active_time_report(messages, timezone),
    }


def _parse_trade_message(message: Message, timezone: str = "Europe/Istanbul") -> dict:
    text = message.content.lower()
    categories = _classify_trade_text(text)
    keyword_terms = (
        "gb", "gold", "coin", "cash", "set", "ring", "pendant", "blade", "rogue", "priest",
        "warrior", "mage", "dex", "str", "+7", "+8", "+9", "lvl", "level", "hatred",
        "stormbringer", "arch sword", "war scythe", "lunas fire", "char", "account",
    )
    keywords = [term for term in keyword_terms if _trade_item_match(text, term)]
    prices = _extract_trade_prices(text)
    is_trade = categories["sell_message"] or categories["buy_message"] or categories["price_query"] or (
        categories["currency_trade"] and categories["item_trade"]
    )
    return {
        "message_id": message.id,
        "sender": message.sender,
        "timestamp": message.timestamp,
        "hour": _local_hour(message.timestamp, timezone),
        "categories": categories,
        "is_trade": is_trade,
        "keywords": keywords or _fallback_trade_keywords(text),
        "prices": prices,
        "evidence": _evidence(message),
        "content": message.content,
    }


def _classify_trade_text(text: str) -> dict[str, bool]:
    return {
        category: any(_term_match(text, term, category) for term in terms)
        for category, terms in TRADE_CLASSIFIER_TERMS.items()
    }


def _term_match(text: str, term: str, category: str) -> bool:
    if category == "currency_trade" and term == "m":
        return re.search(r"\b\d+\s*m\b", text, re.IGNORECASE) is not None
    if term == "gb":
        return re.search(r"\bgb\b", text, re.IGNORECASE) is not None
    return term in text


def _fallback_trade_keywords(text: str) -> list[str]:
    return [term for term in TRADING_SCENARIO_TERMS if term in text][:4]


def _trade_item_match(text: str, term: str) -> bool:
    if term == "m":
        return re.search(r"\b\d+\s*m\b", text) is not None
    return term in text


def _extract_trade_prices(text: str) -> list[dict]:
    patterns = [
        (r"\b\d+(?:[.,]\d+)?\s*(?:tl|₺)\b", "TRY"),
        (r"(?:\$|usd\s*)\d+(?:[.,]\d+)?|\b\d+(?:[.,]\d+)?\s*(?:usd|\$)\b", "USD"),
        (r"\b\d+(?:[.,]\d+)?\s*(?:gb|m|bp|knp)\b", "GAME_ASSET"),
    ]
    prices = []
    for pattern, unit_type in patterns:
        for match in re.findall(pattern, text, re.IGNORECASE):
            prices.append({"raw": match if isinstance(match, str) else " ".join(match), "unit_type": unit_type})
    return prices


def _hot_trade_items(item_counter: Counter[str], rows: list[dict]) -> list[dict]:
    return [
        {
            "keyword": keyword,
            "keyword_count": count,
            "type": _trade_keyword_type(keyword),
            "representative_message": next((row["evidence"] for row in rows if keyword in row["keywords"]), None),
        }
        for keyword, count in item_counter.most_common(12)
    ]


def _trade_keyword_type(keyword: str) -> str:
    if keyword in {"gb", "gold", "coin", "cash"}:
        return "游戏货币"
    if keyword in {"rogue", "warrior", "mage", "priest", "set", "ring", "pendant", "blade", "dex", "str", "+7", "+8", "+9", "hatred", "stormbringer", "arch sword", "war scythe", "lunas fire"}:
        return "装备 / 道具"
    if keyword in {"char", "account", "lvl", "level"}:
        return "账号"
    return "未知"


def _active_trade_users(rows: list[dict], user_counter: Counter[str], timezone: str) -> list[dict]:
    by_sender: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row["sender"]:
            by_sender[row["sender"]].append(row)
    users = []
    for sender, count in user_counter.most_common(12):
        sender_rows = by_sender[sender]
        sell_count = sum(row["categories"]["sell_message"] for row in sender_rows)
        buy_count = sum(row["categories"]["buy_message"] for row in sender_rows)
        repeated_ratio = _repeat_ratio([row["content"] for row in sender_rows])
        role = "买卖双向" if sell_count and buy_count else "卖家" if sell_count else "买家" if buy_count else "未知"
        if repeated_ratio >= 0.5 and count >= 3:
            role = "刷屏者"
        risks = []
        if repeated_ratio >= 0.5 and count >= 3:
            risks.append("重复广告 / 刷屏")
        if any(row["categories"]["risk_dispute"] for row in sender_rows):
            risks.append("交易纠纷 / 信任风险")
        users.append({
            "user": sender,
            "message_count": count,
            "role": role,
            "main_trade_content": ", ".join(top_keywords_for_texts([row["content"] for row in sender_rows], limit=5)) or "暂无数据",
            "active_period": _peak_window(Counter(row["hour"] for row in sender_rows)),
            "repeat_ratio": round(repeated_ratio, 4),
            "risk_flags": risks,
            "representative_message": sender_rows[0]["evidence"],
        })
    return users


def _counter_items(counter: Counter[str], rows: list[dict]) -> list[dict]:
    return [
        {
            "keyword": keyword,
            "count": count,
            "evidence": next((row["evidence"] for row in rows if keyword in row["keywords"]), None),
        }
        for keyword, count in counter.most_common(8)
    ]


def _supply_demand_imbalance(supply: Counter[str], demand: Counter[str]) -> list[dict]:
    keywords = set(supply) | set(demand)
    results = []
    for keyword in sorted(keywords):
        sell_count = supply.get(keyword, 0)
        buy_count = demand.get(keyword, 0)
        if max(sell_count, buy_count) < 2:
            continue
        if sell_count >= buy_count * 2 and sell_count >= 2:
            status = "供应明显更多"
        elif buy_count >= sell_count * 2 and buy_count >= 2:
            status = "买入需求明显更多"
        else:
            status = "供需接近"
        results.append({"keyword": keyword, "sell_count": sell_count, "buy_count": buy_count, "status": status})
    return results[:8]


def _trading_risks_from_rows(rows: list[dict]) -> list[dict]:
    by_sender: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row["sender"]:
            by_sender[row["sender"]].append(row)
    risks = []
    spam_rows = []
    for sender_rows in by_sender.values():
        if len(sender_rows) >= 3 and _repeat_ratio([row["content"] for row in sender_rows]) >= 0.5:
            spam_rows.extend(sender_rows[:3])
    if spam_rows:
        risks.append({
            "risk_type": "重复广告 / 刷屏",
            "count": len(spam_rows),
            "suggested_action": "限制重复广告发布频率，要求高频卖家合并商品信息。",
            "evidence": [row["evidence"] for row in spam_rows[:3]],
        })
    external_rows = [row for row in rows if URL_RE.search(row["content"])]
    if external_rows:
        risks.append({
            "risk_type": "外部引流",
            "count": len(external_rows),
            "suggested_action": "检查外部链接来源，必要时要求交易留在群规则允许范围内。",
            "evidence": [row["evidence"] for row in external_rows[:3]],
        })
    return risks


def _trading_disputes_from_rows(rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    return [{
        "risk_type": "疑似诈骗 / 退款 / 价格争议",
        "count": len(rows),
        "suggested_action": "仅按游戏交易纠纷处理，不自动解释为 UgPhone 客诉；管理员应要求双方提供交易截图和担保记录。",
        "evidence": [row["evidence"] for row in rows[:3]],
    }]


def _trade_ugphone_opportunities(messages: list[Message], trade_rows: list[dict], user_counter: Counter[str]) -> dict:
    opportunity_terms = ("farm", "slot", "afk", "multi", "çoklu", "coklu", "long", "online", "drop", "dungeon")
    opportunity_hits = [message for message in messages if any(term in message.content.lower() for term in opportunity_terms)]
    return {
        "cloud_phone_fit": "可能适合观察" if len(opportunity_hits) >= 2 else "暂无明确证据",
        "potential_signals": "检测到挂机、长期在线、资源获取或多开相关表达。" if opportunity_hits else "暂无明确证据支持该模块。",
        "active_users_to_watch": [{"user": sender, "message_count": count} for sender, count in user_counter.most_common(5)],
        "caveat": "不能把游戏交易直接等同于 UgPhone 购买意向。",
        "evidence": [_evidence(message) for message in opportunity_hits[:3]],
    }


def _group_trade_evidence(trade_rows: list[dict], risk_rows: list[dict]) -> dict[str, list[dict]]:
    return {
        "总览": [row["evidence"] for row in trade_rows[:5]],
        "卖出交易": [row["evidence"] for row in trade_rows if row["categories"]["sell_message"]][:5],
        "买入需求": [row["evidence"] for row in trade_rows if row["categories"]["buy_message"]][:5],
        "价格询问": [row["evidence"] for row in trade_rows if row["categories"]["price_query"]][:5],
        "风险治理": [row["evidence"] for row in risk_rows[:5]],
    }


def _main_trade_content(item_counter: Counter[str]) -> str:
    if not item_counter:
        return "暂无明确证据"
    return "、".join(keyword for keyword, _count in item_counter.most_common(5))


def _activity_level(message_count: int, user_count: int) -> str:
    if message_count >= 300 or user_count >= 50:
        return "高"
    if message_count >= 50 or user_count >= 10:
        return "中"
    return "低"


def _trade_overview_summary(messages: list[Message], trade_rows: list[dict], item_counter: Counter[str], risk_rows: list[dict]) -> str:
    if not trade_rows:
        return "暂无明确证据支持该模块。"
    top_item = item_counter.most_common(1)[0][0] if item_counter else "游戏资产"
    risk_text = "存在交易纠纷或信任风险表达" if risk_rows else "暂无明确诈骗、退款争议证据"
    return f"该群主要发布游戏交易信息，代表内容包括 {top_item}；有效交易消息 {len(trade_rows)} 条，{risk_text}。"


def _repeat_ratio(texts: list[str]) -> float:
    if not texts:
        return 0
    normalized = [" ".join(text.lower().split()) for text in texts]
    repeated = sum(count for count in Counter(normalized).values() if count > 1)
    return repeated / len(normalized)


def _build_user_portraits(messages: list[Message], sender_counter: Counter[str]) -> dict:
    by_sender: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        if message.sender:
            by_sender[message.sender].append(message)

    average_count = mean(sender_counter.values()) if sender_counter else 0
    super_active_threshold = max(10, average_count * 1.8)
    problem_scores = Counter()
    emotion_scores = Counter()
    support_scores = Counter()
    admin_scores = Counter()
    high_value_scores = Counter()
    ad_scores = Counter()

    for sender, sender_messages in by_sender.items():
        for message in sender_messages:
            lowered = message.content.lower()
            issues = classify_issue(message.content)
            if issues:
                problem_scores[sender] += len(issues)
            labels = classify_sentiment(message.content)
            emotion_scores[sender] += int("愤怒" in labels or "焦虑" in labels or "投诉" in labels)
            support_scores[sender] += int(any(term in lowered for term in SUPPORT_TERMS))
            admin_scores[sender] += int(any(term in lowered for term in ADMIN_TERMS))
            high_value_scores[sender] += int(any(term in lowered for term in HIGH_VALUE_TERMS))
            ad_scores[sender] += int(URL_RE.search(message.content) is not None or any(term in lowered for term in AD_TERMS))

    role_profiles = _build_role_profiles(by_sender, sender_counter, support_scores, emotion_scores, ad_scores)
    return {
        "role_profiles": role_profiles,
        "super_active_users": _rank_users(
            by_sender,
            sender_counter,
            lambda sender: sender_counter[sender] >= super_active_threshold,
            "过去周期内发言量显著高于群平均",
        ),
        "lurkers": _rank_users(
            by_sender,
            sender_counter,
            lambda sender: sender_counter[sender] <= 2,
            "发言极少，属于低参与用户",
            reverse=False,
        ),
        "problem_users": _rank_problem_users(
            by_sender,
            sender_counter,
            problem_scores,
            "经常提及故障或使用问题",
        ),
        "emotional_users": _rank_users_by_score(
            by_sender,
            sender_counter,
            emotion_scores,
            "负向或投诉表达较多",
        ),
        "admins": _rank_users_by_score(
            by_sender,
            sender_counter,
            admin_scores,
            "常发布管理、公告或规范类表达",
        ),
        "suspected_support": _rank_users_by_score(
            by_sender,
            sender_counter,
            support_scores,
            "常出现处理、私聊或客服式回复",
        ),
        "suspected_high_value_users": _rank_users_by_score(
            by_sender,
            sender_counter,
            high_value_scores,
            "多次提及充值、套餐或订阅",
        ),
        "suspected_ad_users": _rank_users_by_score(
            by_sender,
            sender_counter,
            ad_scores,
            "多次发送链接或推广类内容",
        ),
    }


def _build_issue_analysis(messages: list[Message], timezone: str) -> dict:
    buckets: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        for issue in classify_issue(message.content):
            buckets[issue].append(message)

    clusters = []
    for issue, issue_messages in buckets.items():
        users = Counter(message.sender for message in issue_messages if message.sender)
        hours = Counter(_local_hour(message.timestamp, timezone) for message in issue_messages)
        clusters.append(
            {
                "category": issue,
                "count": len(issue_messages),
                "summary": _issue_summary(issue, issue_messages, users, hours),
                "affected_user_count": len(users),
                "top_users": [
                    {"sender": sender, "count": count}
                    for sender, count in users.most_common(3)
                ],
                "peak_hour": f"{hours.most_common(1)[0][0]:02d}:00" if hours else None,
                "is_recurring": len({_local_datetime(message.timestamp, timezone).date() for message in issue_messages}) >= 2,
                "resolved": _has_later_resolution(messages, issue_messages),
                "examples": [_quote(message) for message in issue_messages[:3]],
                "suggested_action": _issue_action(issue),
            }
        )
    return {"clusters": sorted(clusters, key=lambda item: item["count"], reverse=True)}


def _build_topic_concentration_analysis(messages: list[Message], timezone: str, scenario: str) -> dict:
    if scenario == "game_trade_group":
        return _build_trade_issue_analysis(messages, timezone)
    if scenario in SUPPORT_SCENARIOS:
        return _build_issue_analysis(messages, timezone)
    return _build_dynamic_topic_analysis(messages, timezone)


def _build_dynamic_topic_analysis(messages: list[Message], timezone: str) -> dict:
    candidates: list[str] = []
    candidates.extend(
        str(item.get("phrase") or "").strip()
        for item in extract_phrases(messages, limit=16)
        if int(item.get("count") or 0) >= 2
    )
    candidates.extend(str(item.get("word") or "").strip() for item in extract_top_words(messages, limit=16))

    clusters = []
    covered_message_ids: set[int] = set()
    seen_labels: set[str] = set()
    for label in candidates:
        normalized = _normalize_topic_label(label)
        if not normalized or normalized in seen_labels:
            continue
        topic_messages = _messages_for_topic(messages, normalized)
        topic_messages = [message for message in topic_messages if message.id not in covered_message_ids]
        if not topic_messages:
            continue
        seen_labels.add(normalized)
        covered_message_ids.update(message.id for message in topic_messages)
        clusters.append(_dynamic_topic_cluster(normalized, topic_messages, messages, timezone))
        if len(clusters) >= 8:
            break

    if not clusters and messages:
        clusters.append(_dynamic_topic_cluster("general discussion", messages, messages, timezone))
    return {"clusters": sorted(clusters, key=lambda item: item["count"], reverse=True)}


def _normalize_topic_label(label: str) -> str:
    clean = re.sub(r"\s+", " ", str(label or "")).strip()
    return clean[:32]


def _messages_for_topic(messages: list[Message], topic: str) -> list[Message]:
    topic_terms = [term for term in topic.lower().split() if term]
    if not topic_terms:
        return []
    hits = []
    for message in messages:
        lowered = (message.content or "").lower()
        if len(topic_terms) == 1:
            if topic_terms[0] in lowered:
                hits.append(message)
        elif all(term in lowered for term in topic_terms):
            hits.append(message)
    return hits


def _dynamic_topic_cluster(topic: str, topic_messages: list[Message], all_messages: list[Message], timezone: str) -> dict:
    users = Counter(message.sender for message in topic_messages if message.sender)
    hours = Counter(_local_hour(message.timestamp, timezone) for message in topic_messages)
    return {
        "category": topic,
        "count": len(topic_messages),
        "summary": _dynamic_topic_summary(topic, topic_messages, users),
        "affected_user_count": len(users),
        "top_users": [
            {"sender": sender, "count": count}
            for sender, count in users.most_common(3)
        ],
        "peak_hour": f"{hours.most_common(1)[0][0]:02d}:00" if hours else None,
        "is_recurring": len({_local_datetime(message.timestamp, timezone).date() for message in topic_messages}) >= 2,
        "resolved": _has_later_resolution(all_messages, topic_messages),
        "examples": [_quote(message) for message in topic_messages[:3]],
        "suggested_action": f"Review the recurring discussion around '{topic}' and decide whether it needs a pinned note, follow-up, or moderation.",
    }


def _dynamic_topic_summary(topic: str, topic_messages: list[Message], users: Counter) -> str:
    user_text = f" across {len(users)} participant(s)" if users else ""
    return f"'{topic}' appears in {len(topic_messages)} message(s){user_text}; this topic label was generated from the chat content."


def _build_risk_analysis(messages: list[Message], user_portraits: dict, scenario: str = "unknown") -> dict:
    if scenario == "game_trade_group":
        return _build_trade_risk_analysis(messages)

    risks: list[dict] = []
    outage_groups: dict[tuple[str, datetime.date], list[Message]] = defaultdict(list)
    support_users = {item["username"] for item in user_portraits["suspected_support"]}

    ordered = sorted(messages, key=lambda message: message.timestamp)
    for index, message in enumerate(ordered):
        lowered = message.content.lower()
        issues = classify_issue(message.content)
        labels = classify_sentiment(message.content)
        if any(term in lowered for term in CHURN_TERMS):
            risks.append(_risk("用户流失风险", "高", "出现离开、退群或停止使用表达", [message]))
        if any(term in lowered for term in REFUND_TERMS):
            risks.append(_risk("退款倾向", "高", "出现退款或拒付意图", [message]))
        if "封号问题" in issues:
            risks.append(_risk("封号恐慌", "中", "用户提及封号或账号受限", [message]))
        if any(term in lowered for term in INSULT_TERMS):
            nearby = [
                candidate
                for candidate in ordered[max(0, index - 2) : index + 3]
                if candidate.sender and candidate.sender != message.sender
            ]
            evidence = [message, *nearby[:1]]
            risks.append(_risk("群内争吵/骂人", "高", "检测到辱骂或冲突表达", evidence))
        for issue in issues:
            outage_groups[(issue, message.timestamp.date())].append(message)
        if ("投诉" in labels or issues) and support_users:
            follow_up_deadline = message.timestamp + timedelta(hours=6)
            replied = any(
                candidate.sender in support_users
                and message.timestamp < candidate.timestamp <= follow_up_deadline
                for candidate in ordered[index + 1 :]
            )
            if not replied:
                risks.append(_risk("管理员长时间未回复", "中", "问题消息在 6 小时内未见疑似客服回应", [message]))

    for (issue, _day), issue_messages in outage_groups.items():
        unique_users = {message.sender for message in issue_messages if message.sender}
        if len(unique_users) >= 3:
            risks.append(
                _risk(
                    "大规模故障",
                    "高",
                    f"{len(unique_users)} 位用户在同一天提及{issue}",
                    issue_messages[:3],
                )
            )

    risks.extend(_scenario_specific_risks(ordered, scenario))

    deduped = []
    seen = set()
    for risk in risks:
        key = (risk["risk_type"], risk["summary"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(risk)
    return {"items": deduped[:12]}


def _build_trade_issue_analysis(messages: list[Message], timezone: str) -> dict:
    parsed = [_parse_trade_message(message, timezone) for message in messages]
    buckets: list[tuple[str, list[dict], str]] = [
        ("求购数量", [row for row in parsed if row["categories"]["buy_message"]], "统计明确表达求购、寻找、买入需求的消息。"),
        ("出售数量", [row for row in parsed if row["categories"]["sell_message"]], "统计明确表达出售、转让、卖出意向的消息。"),
        ("交易讨论数", [row for row in parsed if row["is_trade"]], "统计买卖、询价、货币或物品相关的交易讨论。"),
        ("游戏账号", [row for row in parsed if _trade_row_has_terms(row, ("account", "char", "hesap", "账号", "角色", "号"))], "统计账号、角色、等级号等交易内容。"),
        ("装备", [row for row in parsed if _trade_row_has_terms(row, ("set", "ring", "pendant", "blade", "warrior", "rogue", "mage", "priest", "dex", "str", "+7", "+8", "+9", "装备"))], "统计武器、防具、首饰、职业装备等交易内容。"),
        ("代练", [row for row in parsed if _trade_row_has_terms(row, ("boost", "powerlevel", "leveling", "carry", "pilot", "代练", "陪练", "上分"))], "统计代练、陪练、升级或上分服务相关内容。"),
        ("道具", [row for row in parsed if _trade_row_has_terms(row, ("item", "gb", "gold", "coin", "cash", "material", "scroll", "道具", "金币", "材料"))], "统计游戏币、消耗品、材料和其他道具交易内容。"),
    ]
    clusters = []
    for category, rows, summary in buckets:
        if not rows:
            continue
        users = Counter(row["sender"] for row in rows if row["sender"])
        hours = Counter(row["hour"] for row in rows)
        clusters.append(
            {
                "category": category,
                "count": len(rows),
                "summary": summary,
                "affected_user_count": len(users),
                "top_users": [
                    {"sender": sender, "count": count}
                    for sender, count in users.most_common(3)
                ],
                "peak_hour": f"{hours.most_common(1)[0][0]:02d}:00" if hours else None,
                "is_recurring": len({row["timestamp"].date() for row in rows}) >= 2,
                "resolved": False,
                "examples": [_trade_row_quote(row) for row in rows[:3]],
                "suggested_action": _trade_topic_action(category),
            }
        )
    return {"clusters": clusters}


def _build_trade_risk_analysis(messages: list[Message]) -> dict:
    rules = [
        ("诈骗风险", "高", "出现诈骗、骗子、可疑收款或强烈不信任表达。", ("scam", "fraud", "dolandir", "dolandır", "dolandırıcı", "dolandirici", "骗子", "诈骗")),
        ("交易纠纷", "高", "出现付款、退款、拒付、价格、未交付、账号找回或交易后争议。", ("dispute", "refund", "chargeback", "paid", "payment", "pay", "price", "fiyat", "recover", "ban", "iade", "şikayet", "sikayet", "付款", "退款", "价格", "找回", "纠纷")),
        ("虚假交易", "高", "出现虚假账号、假货、冒充卖家或交易真实性存疑。", ("fake", "sahte", "taklit", "false", "虚假", "假", "冒充")),
        ("可担保", "中", "出现担保、中介、管理员担保或交易保障相关讨论。", ("escrow", "middleman", "guarantee", "guarantor", "admin", "güven", "guven", "担保", "中介", "保证")),
    ]
    risks = []
    for risk_type, severity, summary, terms in rules:
        hits = _messages_matching_terms(messages, terms)
        if hits:
            risks.append(_risk(risk_type, severity, summary, hits[:5]))
    return {"items": risks[:12]}


def _build_trade_sentiment_analysis(messages: list[Message], timezone: str) -> dict:
    parsed = [_parse_trade_message(message, timezone) for message in messages]
    buckets: list[tuple[str, list[dict]]] = [
        ("求购意向", [row for row in parsed if row["categories"]["buy_message"]]),
        ("出售信号", [row for row in parsed if row["categories"]["sell_message"]]),
        ("询价观望", [row for row in parsed if row["categories"]["price_query"]]),
        ("交易活跃", [row for row in parsed if row["is_trade"]]),
        ("信任担忧", [row for row in parsed if _trade_row_has_terms(row, ("scam", "fraud", "fake", "sahte", "dolandır", "dolandir", "güvenilir mi", "guvenilir mi", "骗子", "诈骗", "虚假", "担保"))]),
        ("纠纷不满", [row for row in parsed if _trade_row_has_terms(row, ("refund", "iade", "dispute", "chargeback", "paid", "payment", "şikayet", "sikayet", "纠纷", "退款", "付款"))]),
    ]
    distribution = {label: len(rows) for label, rows in buckets if rows}
    focus_rows = [
        row
        for label, rows in buckets
        if label in {"信任担忧", "纠纷不满"}
        for row in rows
    ]
    focus_periods = _trade_focus_periods(focus_rows)
    dominant = max(distribution.items(), key=lambda item: item[1])[0] if distribution else "交易讨论"
    risk_focus = "；需重点观察信任担忧与纠纷不满" if any(label in distribution for label in ("信任担忧", "纠纷不满")) else "；暂未发现明显交易情绪风险"
    return {
        "distribution": distribution,
        "concentrated_complaint_periods": focus_periods,
        "trade_focus_periods": focus_periods,
        "summary": f"交易群情绪以{dominant}为主{risk_focus}。",
    }


def _trade_focus_periods(rows: list[dict]) -> list[dict]:
    by_day: dict[datetime.date, list[dict]] = defaultdict(list)
    for row in rows:
        by_day[row["timestamp"].date()].append(row)
    periods = []
    for day, day_rows in by_day.items():
        issue = "交易信任 / 纠纷关注"
        if any(_trade_row_has_terms(row, ("scam", "fraud", "fake", "sahte", "骗子", "诈骗", "虚假")) for row in day_rows):
            issue = "诈骗 / 虚假交易担忧"
        elif any(_trade_row_has_terms(row, ("refund", "iade", "payment", "paid", "付款", "退款", "纠纷")) for row in day_rows):
            issue = "付款 / 交付纠纷不满"
        periods.append({
            "start_date": day.strftime("%Y/%m/%d"),
            "end_date": day.strftime("%Y/%m/%d"),
            "count": len(day_rows),
            "main_issue": issue,
        })
    return sorted(periods, key=lambda item: item["count"], reverse=True)[:3]


def _trade_row_has_terms(row: dict, terms: tuple[str, ...]) -> bool:
    text = (row.get("content") or "").lower()
    keywords = {str(keyword).lower() for keyword in row.get("keywords") or []}
    return any(term.lower() in text or term.lower() in keywords for term in terms)


def _trade_row_quote(row: dict) -> str:
    evidence = row.get("evidence") or {}
    return evidence.get("excerpt") or row.get("content") or ""


def _trade_topic_action(category: str) -> str:
    actions = {
        "求购数量": "汇总求购品类和预算区间，便于撮合买卖双方。",
        "出售数量": "规范出售信息格式，要求标明物品、价格和交易条件。",
        "交易讨论数": "持续观察交易活跃度，并维护置顶交易规则。",
        "游戏账号": "提醒账号交易需保留截图、绑定信息和找回责任说明。",
        "装备": "沉淀装备价格区间，减少重复询价。",
        "代练": "明确代练服务范围、交付标准和纠纷处理规则。",
        "道具": "整理道具/游戏币交易规则和常见价格说明。",
    }
    return actions.get(category, "按交易群规则跟进该话题。")


def _scenario_specific_risks(messages: list[Message], scenario: str) -> list[dict]:
    if not messages:
        return []
    purpose = _risk_purpose_for_scenario(scenario, messages)
    if purpose == "gaming_trade_group":
        rules = [
            ("诈骗风险", "高", "出现诈骗、骗子、担保不明或可疑交易表达", ("scam", "fraud", "fake", "dolandir", "dolandır", "sahte", "骗子", "诈骗")),
            ("账号交易纠纷", "中", "出现账号、角色、封号、找回或交易后争议表达", ("account", "char", "hesap", "ban", "recover", "账号", "封号", "找回")),
            ("支付争议", "高", "交易中出现付款、退款、拒付或价格争议", ("pay", "payment", "paid", "refund", "chargeback", "price", "fiyat", "付款", "退款", "价格")),
            ("垃圾广告", "中", "出现重复推广、外链或刷屏广告", AD_TERMS + ("http", "www.", "telegram", "whatsapp group")),
        ]
    elif purpose == "support_group":
        rules = [
            ("退款投诉", "高", "用户集中表达退款、补偿或支付失败诉求", REFUND_TERMS + ("compensation", "telafi", "退款", "补偿")),
            ("情绪升级", "高", "出现愤怒、紧急催促、投诉升级或负面情绪", ("angry", "mad", "urgent", "asap", "complaint", "acil", "rezalet", "投诉", "生气")),
            ("用户流失风险", "高", "用户表达离开、取消、停止使用或退群倾向", CHURN_TERMS + ("cancel", "unsubscribe", "不用了", "取消")),
        ]
    else:
        rules = [
            ("攻击性语言", "高", "出现辱骂、攻击或人身冲突表达", INSULT_TERMS + ("idiot", "stupid", "fuck", "傻", "垃圾")),
            ("垃圾信息", "中", "出现重复内容、推广外链或疑似广告刷屏", AD_TERMS + ("http", "www.", "promo", "推广")),
            ("争吵", "中", "多人短时间内出现冲突、指责或负面互动", ("argue", "fight", "scam", "liar", "shut up", "争吵", "骗子", "闭嘴")),
        ]

    risks = []
    for risk_type, severity, summary, terms in rules:
        hits = _messages_matching_terms(messages, terms)
        if hits:
            risks.append(_risk(risk_type, severity, summary, hits[:5]))
    return risks


def _risk_purpose_for_scenario(scenario: str, messages: list[Message]) -> str:
    text = " ".join((message.content or "").lower() for message in messages[:1000])
    if scenario == "game_trade_group" or _contains_any(text, TRADING_SCENARIO_TERMS):
        return "gaming_trade_group"
    if scenario in SUPPORT_SCENARIOS or scenario == "customer_private_chat" or _contains_any(text, COMPLAINT_SCENARIO_TERMS + SUPPORT_TERMS):
        return "support_group"
    return "social_group"


def _messages_matching_terms(messages: list[Message], terms: tuple[str, ...]) -> list[Message]:
    return [
        message
        for message in messages
        if any(str(term).lower() in (message.content or "").lower() for term in terms)
    ]


def _build_operational_opportunities(messages: list[Message], sender_counter: Counter[str]) -> dict:
    demand_messages = [message for message in messages if _is_demand_message(message.content)]
    game_counter = Counter()
    for message in messages:
        lowered = message.content.lower()
        for game in KNOWN_GAMES:
            if game in lowered:
                game_counter[game] += 1

    region_counter = Counter()
    for sender in sender_counter:
        matched_region = next((region for prefix, region in REGION_PREFIXES.items() if sender.startswith(prefix)), None)
        if matched_region:
            region_counter[matched_region] += 1

    potential_payers = []
    kol_users = []
    for sender, count in sender_counter.most_common():
        sender_messages = [message for message in messages if message.sender == sender]
        high_value_hits = sum(
            any(term in message.content.lower() for term in HIGH_VALUE_TERMS)
            for message in sender_messages
        )
        if high_value_hits:
            potential_payers.append(
                {
                    "username": sender,
                    "reason": "多次提及充值、套餐或订阅",
                    "evidence": [f"相关表达 {high_value_hits} 次", f"总发言 {count} 条"],
                }
            )
        if count >= max(5, mean(sender_counter.values()) if sender_counter else 0):
            kol_users.append(
                {
                    "username": sender,
                    "reason": "发言量高且持续参与讨论",
                    "evidence": [f"总发言 {count} 条"],
                }
            )
    potential_payers = _build_potential_payers(messages, sender_counter)
    return {
        "high_frequency_demands": [item["phrase"] for item in extract_phrases(demand_messages, limit=6)],
        "most_requested_features": extract_phrases(demand_messages, limit=6),
        "most_mentioned_games": [
            {"name": game, "count": count}
            for game, count in game_counter.most_common(6)
        ],
        "potential_paying_users": potential_payers[:5],
        "kol_users": kol_users[:5],
        "active_regions": [
            {"region": region, "count": count}
            for region, count in region_counter.most_common()
        ],
    }


def _is_demand_message(text: str) -> bool:
    lowered = text.lower()
    return any(term in lowered for term in DEMAND_TERMS)


def _paying_intent_reasons(text: str) -> list[str]:
    lowered = text.lower()
    rules = [
        ("提问套餐", ("paket", "package", "plan", "套餐")),
        ("问价格", ("price", "fiyat", "ücret", "ucret", "价格")),
        ("问续费", ("renew", "yenile", "续费")),
        ("问支付方式", ("ödeme", "odeme", "payment", "支付")),
        ("问折扣", ("discount", "indirim", "折扣")),
        ("问 VIP", ("vip", "premium", "会员")),
        ("问设备区别", ("cihaz fark", "device difference", "设备区别")),
    ]
    return [label for label, terms in rules if any(term in lowered for term in terms)]


def _build_potential_payers(messages: list[Message], sender_counter: Counter[str]) -> list[dict]:
    results = []
    for sender, count in sender_counter.most_common():
        sender_messages = [message for message in messages if message.sender == sender]
        intent_hits = [message for message in sender_messages if _paying_intent_reasons(message.content)]
        reason_labels = sorted({reason for message in intent_hits for reason in _paying_intent_reasons(message.content)})
        if len(reason_labels) < 2 and len(intent_hits) < 2:
            continue
        results.append(
            {
                "username": sender,
                "reason": "、".join(reason_labels[:4]),
                "evidence": [_quote(message) for message in intent_hits[:3]],
                "active_period": _peak_window(Counter(message.timestamp.hour for message in sender_messages)),
                "message_count": count,
            }
        )
    return results[:5]


def _build_time_patterns(messages: list[Message], timezone: str) -> dict:
    local_times = [_local_datetime(message.timestamp, timezone) for message in messages]
    hourly_counter = Counter(timestamp.hour for timestamp in local_times)
    hourly_users = _hourly_active_users(messages, timezone)
    weekday_count = sum(timestamp.weekday() < 5 for timestamp in local_times)
    weekend_count = len(messages) - weekday_count
    late_night_count = sum(timestamp.hour in {0, 1, 2, 3, 4, 5} for timestamp in local_times)
    gaps = [
        (right.timestamp - left.timestamp).total_seconds() / 60
        for left, right in zip(messages, messages[1:])
        if right.timestamp >= left.timestamp
    ]
    question_count = sum("?" in message.content or "？" in message.content for message in messages)
    return {
        "active_hours": [
            {"hour": hour, "count": count}
            for hour, count in hourly_counter.most_common(6)
        ],
        "hourly_active_users": [{"hour": hour, "count": len(hourly_users.get(hour, set()))} for hour in range(24)],
        "weekday_message_count": weekday_count,
        "weekend_message_count": weekend_count,
        "late_night_user_ratio": round(late_night_count / max(1, len(messages)), 4),
        "peak_period": _peak_window(hourly_counter),
        "behavior_analysis": {
            "average_response_gap_minutes": round(mean(gaps), 2) if gaps else 0,
            "question_ratio": round(question_count / max(1, len(messages)), 4),
            "weekend_vs_weekday_ratio": round(weekend_count / max(1, weekday_count), 4),
        },
    }


def _build_direct_scenario_report(messages: list[Message], timezone: str, operator_sender: str | None) -> dict:
    sender_counter = Counter(message.sender for message in messages if message.sender)
    customer = next((sender for sender in sender_counter if sender != operator_sender), None)
    customer_messages = [message for message in messages if message.sender == customer]
    all_text = " ".join(message.content.lower() for message in customer_messages)
    value_tags = []
    if any(term in all_text for term in ("50 device", "50+ devices", "bulk", "toplu", "reseller", "farmer", "team")):
        value_tags.append("高价值客户")
    if any(term in all_text for term in ("refund", "iade", "crash", "problem", "çalışm", "calism")):
        value_tags.append("风险客户")
    if any(term in all_text for term in ("reseller", "agent", "team", "farmer")):
        value_tags.append("潜在代理")
    if not value_tags:
        value_tags.append("普通客户")
    timeline = _direct_timeline(customer_messages)
    return {
        "profile": {
            "user": customer,
            "tags": value_tags,
            "games": _matched_terms(all_text, ("rise online", "pubg", "free fire", "roblox", "mobile legends")),
            "device_type": _matched_terms(all_text, ("ios", "android", "dpcloud", "ugphone", "srom")),
            "purchase_scale": "批量/团队" if any(term in all_text for term in ("50+", "bulk", "toplu", "team", "farmer")) else "单用户/未知",
            "technical_level": "较强" if any(term in all_text for term in ("clone", "srom", "ip", "server", "dpcloud")) else "普通",
            "sentiment": "偏负面" if _negative_signal_count(all_text) >= 2 else "中性",
            "evidence": [_quote(message) for message in customer_messages[:3]],
        },
        "timeline": timeline,
        "issues": _direct_issues(customer_messages),
        "commercial_opportunities": _direct_opportunities(customer_messages),
        "service_quality": _direct_service_quality(messages, operator_sender),
        "follow_up": _direct_follow_up(value_tags, timeline, customer_messages),
    }


def _direct_timeline(messages: list[Message]) -> list[dict]:
    rules = {
        "设备打不开": ("device", "cihaz", "open", "açılm", "acilm"),
        "补偿": ("compensation", "telafi", "refund", "iade"),
        "升级/转时长": ("upgrade", "svip", "mvip", "renew", "süre", "sure"),
        "克隆教学": ("clone", "cloning", "srom"),
        "IP/网络": ("ip", "vpn", "network", "bağlantı", "baglanti"),
        "批量购买意向": ("50+", "bulk", "toplu", "team", "farmer"),
        "新游戏兼容性": ("game", "rise online", "compat", "uyum"),
        "服务器稳定性担忧": ("server", "crash", "stable", "stability", "bakım", "bakim"),
    }
    events = []
    for message in sorted(messages, key=lambda item: item.timestamp):
        lowered = message.content.lower()
        for label, terms in rules.items():
            if any(term in lowered for term in terms):
                events.append({"time": message.timestamp.isoformat(), "event": label, "evidence": _quote(message)})
                break
    return events[:20]


def _direct_issues(messages: list[Message]) -> list[dict]:
    buckets: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        for issue in classify_issue(message.content):
            buckets[issue].append(message)
    return [{"name": issue, "count": len(items), "evidence": [_quote(message) for message in items[:3]]} for issue, items in buckets.items()]


def _direct_opportunities(messages: list[Message]) -> list[dict]:
    rules = {
        "批量折扣": ("50+", "bulk", "toplu", "discount", "indirim"),
        "代理/团队": ("reseller", "agent", "team", "farmer"),
        "长期用户": ("long term", "renew", "again", "devam"),
        "SVIP/MVIP 推荐": ("svip", "mvip", "vip", "premium"),
    }
    results = []
    for label, terms in rules.items():
        hits = [message for message in messages if any(term in message.content.lower() for term in terms)]
        if hits:
            results.append({"type": label, "evidence": [_quote(message) for message in hits[:3]]})
    return results


def _direct_service_quality(messages: list[Message], operator_sender: str | None) -> dict:
    gaps = _reply_gaps(messages, operator_sender)
    operator_messages = [message for message in messages if message.sender == operator_sender]
    return {
        "timely_reply": bool(gaps) and mean(gaps) <= 120,
        "average_reply_minutes": round(mean(gaps), 1) if gaps else None,
        "clear_solution": _has_any(operator_messages, ("restart", "check", "kontrol", "device id", "srom", "dpcloud", "refund")),
        "resolved": _has_later_resolution(messages, messages),
        "compensation": _has_any(messages, ("compensation", "telafi", "refund", "iade")),
        "remaining_issue": any(classify_issue(message.content) for message in messages[-5:]),
        "evidence": [_quote(message) for message in operator_messages[:3]],
    }


def _direct_follow_up(tags: list[str], timeline: list[dict], messages: list[Message]) -> list[str]:
    actions = ["需要主动回访，确认设备稳定性和遗留问题。"]
    if "高价值客户" in tags:
        actions.append("可提供批量折扣，并推荐 SVIP/MVIP。")
    if any(event["event"] in {"新游戏兼容性", "服务器稳定性担忧"} for event in timeline):
        actions.append("可邀请成为测试用户/核心用户，优先收集兼容性反馈。")
    if _has_any(messages, ("clone", "srom", "dpcloud")):
        actions.append("发送克隆/SROM/DPCloud 教程并确认是否完成。")
    return actions


def _matched_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    return [term for term in terms if term in text]


def _build_key_users(messages: list[Message]) -> list[dict]:
    if not messages:
        return []
    latest_timestamp = max(message.timestamp for message in messages)
    cutoff = latest_timestamp - timedelta(days=7)
    recent_by_sender: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        if message.sender and message.timestamp >= cutoff:
            recent_by_sender[message.sender].append(message)

    results = []
    for sender, sender_messages in recent_by_sender.items():
        complaint_count = 0
        issue_counter: Counter[str] = Counter()
        negative_count = 0
        for message in sender_messages:
            labels = classify_sentiment(message.content)
            complaint_count += int("投诉" in labels)
            negative_count += int("投诉" in labels or "愤怒" in labels or "焦虑" in labels)
            issue_counter.update(classify_issue(message.content))
        if complaint_count == 0 and not issue_counter:
            continue
        results.append(
            {
                "username": sender,
                "recent_7d_complaints": complaint_count,
                "issue_mentions": [
                    {"category": category, "count": count}
                    for category, count in issue_counter.most_common(5)
                ],
                "sentiment": "偏负面" if negative_count >= max(1, len(sender_messages) / 2) else "中性",
                "recommendation": "需要重点跟进" if complaint_count >= 2 or negative_count >= 2 else "建议观察",
            }
        )
    return sorted(results, key=lambda item: item["recent_7d_complaints"], reverse=True)[:8]


def _rank_users(
    by_sender: dict[str, list[Message]],
    sender_counter: Counter[str],
    predicate,
    reason: str,
    reverse: bool = True,
) -> list[dict]:
    users = [
        _user_item(sender, sender_messages, sender_counter[sender], reason)
        for sender, sender_messages in by_sender.items()
        if predicate(sender)
    ]
    return sorted(users, key=lambda item: item["message_count"], reverse=reverse)[:5]


def _rank_users_by_score(
    by_sender: dict[str, list[Message]],
    sender_counter: Counter[str],
    scores: Counter[str],
    reason: str,
) -> list[dict]:
    users = [
        {
            **_user_item(sender, sender_messages, sender_counter[sender], reason, _scored_evidence(sender_messages, scores[sender])),
            "score": score,
        }
        for sender, score in scores.items()
        if score > 0
        for sender_messages in [by_sender[sender]]
    ]
    return sorted(users, key=lambda item: (item["score"], item["message_count"]), reverse=True)[:5]


def _rank_problem_users(
    by_sender: dict[str, list[Message]],
    sender_counter: Counter[str],
    scores: Counter[str],
    reason: str,
) -> list[dict]:
    users = []
    for sender, score in scores.items():
        issue_messages = [message for message in by_sender[sender] if classify_issue(message.content)]
        if not issue_messages:
            continue
        issue_ratio = len(issue_messages) / max(1, sender_counter[sender])
        if score < 2 and issue_ratio < 0.4:
            continue
        issue_counts = Counter(issue for message in issue_messages for issue in classify_issue(message.content))
        dominant_issue = issue_counts.most_common(1)[0][0] if issue_counts else reason
        users.append(
            {
                **_user_item(
                    sender,
                    by_sender[sender],
                    sender_counter[sender],
                    f"{dominant_issue}: {len(issue_messages)} related messages",
                    issue_messages,
                ),
                "evidence": [_evidence(message) for message in issue_messages[:5]],
                "score": score,
                "issue_count": len(issue_messages),
                "issue_ratio": round(issue_ratio, 2),
            }
        )
    return sorted(users, key=lambda item: (item["score"], item["issue_count"], item["message_count"]), reverse=True)[:5]


def _scored_evidence(sender_messages: list[Message], score: int) -> list[Message]:
    if score <= 0:
        return sender_messages[:3]
    return sender_messages[: min(5, max(1, score))]


def _user_item(sender: str, sender_messages: list[Message], count: int, reason: str, evidence_messages: list[Message] | None = None) -> dict:
    return {
        "username": sender,
        "reason": reason,
        "message_count": count,
        "keywords": top_keywords_for_texts([message.content for message in sender_messages], limit=3),
        "evidence": [f"总发言 {count} 条"],
    }


def _build_role_profiles(
    by_sender: dict[str, list[Message]],
    sender_counter: Counter[str],
    support_scores: Counter[str],
    emotion_scores: Counter[str],
    ad_scores: Counter[str],
) -> list[dict]:
    if not sender_counter:
        return []
    average_count = mean(sender_counter.values())
    profiles = []
    for sender, sender_messages in by_sender.items():
        active_days = {message.timestamp.date() for message in sender_messages}
        answer_like = sum(_looks_like_answer(message.content) for message in sender_messages)
        roles = []
        if support_scores[sender] >= 2 or (answer_like >= 3 and sender_counter[sender] >= average_count):
            roles.append("管理员/客服")
        if len(active_days) >= 3 and (answer_like >= 2 or sender_counter[sender] >= max(5, average_count * 1.5)):
            roles.append("核心用户")
        if emotion_scores[sender] >= 2:
            roles.append("风险用户")
        if ad_scores[sender] >= 2:
            roles.append("广告用户")
        if not roles:
            continue
        profiles.append(
            {
                "username": sender,
                "roles": roles,
                "message_count": sender_counter[sender],
                "active_period": _peak_window(Counter(message.timestamp.hour for message in sender_messages)),
                "main_topics": top_keywords_for_texts([message.content for message in sender_messages], limit=4),
                "suggestion": _role_suggestion(roles),
                "evidence": [_quote(message) for message in sender_messages[:2]],
            }
        )
    return sorted(profiles, key=lambda item: (len(item["roles"]), item["message_count"]), reverse=True)[:12]


def _looks_like_answer(text: str) -> bool:
    lowered = text.lower()
    answer_terms = ("destek", "yardım", "yardim", "çözüm", "cozum", "kontrol", "restart", "vpn", "wait", "check", "deneyin", "try")
    return any(term in lowered for term in answer_terms)


def _issue_summary(issue: str, messages: list[Message], users: Counter[str], hours: Counter[int]) -> str:
    peak = f"{hours.most_common(1)[0][0]:02d}:00" if hours else "未知时间"
    examples = "；".join(_quote(message) for message in messages[:2])
    recurring = "持续出现" if len({message.timestamp.date() for message in messages}) >= 2 else "集中出现"
    return f"{issue}有 {len(users)} 位用户反馈，问题在 {peak} 左右高发，当前表现为{recurring}。代表原话：{examples}"


def _has_later_resolution(all_messages: list[Message], issue_messages: list[Message]) -> bool:
    resolution_terms = ("teşekkürler", "tesekkurler", "düzeldi", "duzeldi", "oldu", "tamam", "resolved", "fixed", "好了", "解决了")
    issue_senders = {message.sender for message in issue_messages if message.sender}
    last_issue_at = max((message.timestamp for message in issue_messages), default=None)
    if not last_issue_at:
        return False
    return any(
        message.sender in issue_senders
        and message.timestamp > last_issue_at
        and any(term in message.content.lower() for term in resolution_terms)
        for message in all_messages
    )


def _role_suggestion(roles: list[str]) -> str:
    if "风险用户" in roles:
        return "建议私聊跟进，优先确认退款、支付或设备问题是否已解决。"
    if "广告用户" in roles:
        return "建议限制链接发布频率，必要时人工复核。"
    if "管理员/客服" in roles:
        return "可沉淀为公开 FAQ 回复模板，减少重复答疑。"
    return "建议维护为核心用户，邀请参与反馈或内测。"


def _scenario_overview(messages: list[Message], timezone: str) -> dict:
    senders = {message.sender for message in messages if message.sender}
    local_times = [_local_datetime(message.timestamp, timezone) for message in messages]
    return {
        "messages": len(messages),
        "participants": len(senders),
        "peak_time": _peak_window(Counter(_local_hour(message.timestamp, timezone) for message in messages)),
        "weekday_messages": sum(_local_datetime(message.timestamp, timezone).weekday() < 5 for message in messages),
        "weekend_messages": sum(_local_datetime(message.timestamp, timezone).weekday() >= 5 for message in messages),
        "time_range": f"{min(local_times).isoformat()} - {max(local_times).isoformat()}" if local_times else None,
        "main_language": _detect_main_language(messages),
    }


def _active_time_report(messages: list[Message], timezone: str) -> dict:
    hourly = Counter(_local_hour(message.timestamp, timezone) for message in messages)
    hourly_users = _hourly_active_users(messages, timezone)
    return {
        "peak_period": _peak_window(hourly),
        "silent_periods": _silent_periods(hourly),
        "hourly_messages": [{"hour": hour, "count": hourly.get(hour, 0)} for hour in range(24)],
        "hourly_active_users": [{"hour": hour, "count": len(hourly_users.get(hour, set()))} for hour in range(24)],
    }


def _complaint_user_segments(messages: list[Message], timezone: str) -> list[dict]:
    by_sender: dict[str, list[Message]] = defaultdict(list)
    for message in messages:
        if message.sender:
            by_sender[message.sender].append(message)
    results = []
    for sender, sender_messages in by_sender.items():
        negatives = sum(_negative_signal_count(message.content) for message in sender_messages)
        issues = sum(len(classify_issue(message.content)) for message in sender_messages)
        if negatives or issues or len(sender_messages) >= 5:
            results.append({
                "user": sender,
                "tags": ["risk user"] if negatives >= 2 else ["core user"] if len(sender_messages) >= 5 else ["problem user"],
                "active_time": _peak_window(Counter(_local_hour(message.timestamp, timezone) for message in sender_messages)),
                "main_issues": top_keywords_for_texts([message.content for message in sender_messages], limit=4),
                "evidence": [_quote(message) for message in sender_messages[:3]],
                "action": "私聊跟进并记录处理结果。" if negatives else "可沉淀为 FAQ 反馈样本。",
            })
    return results[:12]


def _negative_signal_count(text: str) -> int:
    lowered = text.lower()
    terms = ("refund", "iade", "scam", "dolandır", "bad", "kötü", "kotu", "crash", "çalışm", "calism", "angry", "problem")
    return sum(term in lowered for term in terms)


def _support_issue_messages(messages: list[Message]) -> list[Message]:
    return [
        message for message in messages
        if _support_issue_type(message.content) != "一般问题"
        or classify_issue(message.content)
        or _negative_signal_count(message.content)
    ]


def _support_issue_type(text: str) -> str:
    lowered = text.lower()
    for name, terms in SUPPORT_ISSUE_CATEGORIES.items():
        if any(term in lowered for term in terms):
            return name
    return "一般问题"


def _is_support_message(message: Message) -> bool:
    if not message.sender:
        return False
    sender = message.sender.lower()
    if any(name.lower() in sender for name in OFFICIAL_SENDERS):
        return True
    lowered = message.content.lower()
    return any(term in lowered for term in SUPPORT_TERMS) or any(term in lowered for term in SUPPORT_SOLUTION_TERMS)


def _first_support_reply_after(messages: list[Message], timestamp: datetime) -> Message | None:
    return next(
        (
            message for message in sorted(messages, key=lambda item: item.timestamp)
            if message.timestamp > timestamp and _is_support_message(message)
        ),
        None,
    )


def _has_any(messages: Iterable[Message], terms: tuple[str, ...]) -> bool:
    return any(term in message.content.lower() for message in messages for term in terms)


def _support_priority(issue_type: str, waited_hours: float, content: str, still_failing: bool) -> str:
    lowered = content.lower()
    if (
        waited_hours >= 12
        or still_failing
        or any(word in issue_type for word in ("支付", "退款", "设备"))
        or any(term in lowered for term in ("refund", "iade", "şikayet", "sikayet", "mağdur", "magdur"))
    ):
        return "高"
    if any(word in issue_type for word in ("Google", "网络", "游戏")):
        return "中"
    return "低"


def _unresolved_action(issue_type: str, priority: str) -> str:
    prefix = "立即" if priority == "高" else "当日内"
    if "支付" in issue_type or "退款" in issue_type:
        return f"{prefix}私聊收集订单号、支付截图和账号信息，明确退款 / 补偿或续费处理进度。"
    if "设备" in issue_type:
        return f"{prefix}收集设备 ID、异常截图和复现时间，转技术排查并回访。"
    if "Google" in issue_type:
        return f"{prefix}发送 Google 登录排查步骤，仍失败则收集设备 ID 人工处理。"
    return f"{prefix}确认问题是否仍存在，给出明确处理步骤并记录闭环结果。"


def _dominant_issue_types(messages: list[Message]) -> list[str]:
    counter = Counter(_support_issue_type(message.content) for message in messages)
    counter.pop("一般问题", None)
    return [name for name, _count in counter.most_common(3)] or ["暂无明确证据"]


def _opportunity_action(opportunity_type: str) -> str:
    if "支付受阻" in opportunity_type:
        return "私聊发送购买链接、套餐价格和备用支付方式，协助完成支付。"
    if "批量" in opportunity_type:
        return "安排销售私聊确认设备数量、使用场景和批量报价。"
    if "续费" in opportunity_type:
        return "发送续费入口、剩余天数查询方式和套餐对比。"
    return "私聊发送套餐价格、购买路径和常见支付问题说明。"


def _risk_reason(risk_type: str, hit_count: int, user_count: int) -> str:
    return f"{risk_type}相关表达出现 {hit_count} 条，涉及 {user_count} 位用户。"


def _risk_action(risk_type: str) -> str:
    if "支付" in risk_type:
        return "建立支付投诉清单，逐条核对扣款、订单和退款状态。"
    if "舆情" in risk_type:
        return "群内公开回应已接手，同时私聊处理重点用户，避免负面情绪扩散。"
    if "稳定性" in risk_type:
        return "汇总设备、登录、网络或游戏兼容问题，转技术排查并同步进展。"
    if "客服响应" in risk_type:
        return "指定当班责任人，超过 SLA 未回复的问题进入二次提醒。"
    return "人工复核风险消息，必要时禁言广告或争吵内容。"


def _take_evidence_from_items(items: list[dict], limit: int = 12) -> list[dict]:
    evidence = []
    for item in items:
        candidates = (
            item.get("evidence")
            or item.get("证据消息")
            or item.get("代表消息")
            or item.get("代表消息")
            or []
        )
        if isinstance(candidates, dict):
            candidates = [candidates]
        for candidate in candidates:
            if isinstance(candidate, dict):
                enriched = {
                    **candidate,
                    "中文解释": _evidence_explanation(candidate.get("content") or candidate.get("excerpt") or ""),
                    "支撑结论": item.get("问题类型") or item.get("风险类型") or item.get("机会类型") or item.get("原因") or item.get("客诉案例") or "运营分析结论",
                }
                evidence.append(enriched)
            elif isinstance(candidate, str):
                evidence.append({"content": candidate, "中文解释": _evidence_explanation(candidate), "支撑结论": item.get("问题类型") or "运营分析结论"})
            if len(evidence) >= limit:
                return evidence
    return evidence


def _evidence_explanation(text: str) -> str:
    issue_type = _support_issue_type(text)
    if issue_type != "一般问题":
        return f"该消息支撑“{issue_type}”判断。"
    if any(term in text.lower() for term in PAYING_INTENT_TERMS):
        return "该消息包含询价、续费或支付意向。"
    if _negative_signal_count(text):
        return "该消息包含投诉、失败或不满信号。"
    return "该消息为相关结论的原文证据。"


def _build_time_trend(timestamps: Iterable[datetime]) -> tuple[list[dict[str, int | str]], str]:
    ordered = sorted(timestamps)
    if not ordered:
        return [], "day"
    span_days = (ordered[-1].date() - ordered[0].date()).days + 1
    if span_days > 730:
        counter = Counter(timestamp.strftime("%Y-%m") for timestamp in ordered)
        return [{"date": key, "count": counter[key]} for key in sorted(counter)], "month"
    if span_days > 180:
        counter = Counter(_week_start(timestamp).isoformat() for timestamp in ordered)
        return [{"date": key, "count": counter[key]} for key in sorted(counter)], "week"
    counter = Counter(timestamp.date().isoformat() for timestamp in ordered)
    return [{"date": key, "count": counter[key]} for key in sorted(counter)], "day"


def _week_start(timestamp: datetime):
    return timestamp.date() - timedelta(days=timestamp.weekday())


def _peak_window(hourly_counter: Counter[int]) -> str:
    if not hourly_counter:
        return "暂无"
    best_start = 0
    best_score = -1
    for start in range(24):
        score = sum(hourly_counter[(start + offset) % 24] for offset in range(6))
        if score > best_score:
            best_start = start
            best_score = score
    return f"{best_start:02d}:00-{(best_start + 6) % 24:02d}:00"


def _single_peak_hour(hourly_counter: Counter[int]) -> str | None:
    if not hourly_counter:
        return None
    return f"{hourly_counter.most_common(1)[0][0]:02d}:00"


def _silent_periods(hourly_counter: Counter[int]) -> list[str]:
    zero_hours = [hour for hour in range(24) if hourly_counter.get(hour, 0) == 0]
    if zero_hours:
        return _compress_hours(zero_hours)[:3]
    quiet_hours = [hour for hour, _count in sorted(hourly_counter.items(), key=lambda item: item[1])[:3]]
    return [f"{hour:02d}:00-{(hour + 1) % 24:02d}:00" for hour in quiet_hours]


def _compress_hours(hours: list[int]) -> list[str]:
    ranges = []
    start = previous = hours[0]
    for hour in hours[1:]:
        if hour == previous + 1:
            previous = hour
            continue
        ranges.append((start, previous + 1))
        start = previous = hour
    ranges.append((start, previous + 1))
    return [f"{start:02d}:00-{end % 24:02d}:00" for start, end in ranges]


def _risk(risk_type: str, severity: str, summary: str, evidence_messages: list[Message]) -> dict:
    unique_days = {message.timestamp.date() for message in evidence_messages}
    frequency = len(evidence_messages)
    severity_text = str(severity).lower()
    severity_bonus = 30 if "high" in severity_text or "高" in severity_text else 10
    score = min(100, max(10, frequency * 18 + len(unique_days) * 12 + severity_bonus))
    level = "high" if score >= 70 else "medium" if score >= 40 else "low"
    trend = _risk_trend(evidence_messages)
    confidence = _risk_confidence(score, frequency, len(unique_days))
    return {
        "risk_type": risk_type,
        "风险类型": risk_type,
        "severity": severity,
        "风险等级": severity,
        "risk_score": score,
        "risk_level": level,
        "trend": trend,
        "趋势": trend,
        "confidence": confidence,
        "置信度": confidence,
        "is_recurring": len(unique_days) >= 2,
        "summary": summary,
        "evidence": [
            {
                "timestamp": message.timestamp.isoformat(),
                "sender": message.sender,
                "excerpt": _quote(message),
            }
            for message in evidence_messages
        ],
    }


def _risk_trend(evidence_messages: list[Message]) -> str:
    if len(evidence_messages) <= 1:
        return "稳定"
    ordered = sorted(evidence_messages, key=lambda message: message.timestamp)
    midpoint = ordered[0].timestamp + (ordered[-1].timestamp - ordered[0].timestamp) / 2
    early = sum(1 for message in ordered if message.timestamp <= midpoint)
    late = len(ordered) - early
    if late > early:
        return "上升"
    if late < early:
        return "下降"
    return "稳定"


def _risk_confidence(score: int, frequency: int, day_count: int) -> float:
    confidence = 0.35 + min(0.35, frequency * 0.08) + min(0.2, day_count * 0.06) + (0.1 if score >= 70 else 0)
    return round(min(0.98, confidence), 2)


def _quote(message: Message) -> str:
    content = " ".join(message.content.split())
    return content[:120] + ("..." if len(content) > 120 else "")


def _evidence(message: Message) -> dict:
    return {
        "message_id": message.id,
        "sender": message.sender,
        "timestamp": message.timestamp.isoformat(),
        "content": message.content,
        "excerpt": _quote(message),
    }


def _detect_main_language(messages: list[Message]) -> str:
    text = " ".join(message.content.lower() for message in messages[:200])
    language_names = {
        "zh": "中文",
        "en": "英语",
        "tr": "土耳其语",
        "ru": "俄语",
        "de": "德语",
        "pt": "葡萄牙语",
        "es": "西班牙语",
        "ar": "阿拉伯语",
        "vi": "越南语",
        "fil": "菲律宾语",
        "th": "泰语",
        "ja": "日语",
    }
    detected = Counter(
        language
        for language in (detect_language(message.content) for message in messages[:200])
        if language != "unknown"
    )
    if detected:
        return language_names.get(detected.most_common(1)[0][0], detected.most_common(1)[0][0])
    turkish_markers = ("ğ", "ü", "ş", "ı", "ö", "ç", "fiyat", "satılır", "alınır", "cihaz", "merhaba")
    chinese_chars = re.findall(r"[\u4e00-\u9fff]", text)
    if sum(marker in text for marker in turkish_markers) >= 2:
        return "土耳其语"
    if len(chinese_chars) >= 10:
        return "中文"
    if re.search(r"[A-Za-z]", text):
        return "英语 / 拉丁字符"
    return "暂无数据"


def _evidence_confidence(evidence_count: int) -> str:
    if evidence_count >= 5:
        return "高"
    if evidence_count >= 2:
        return "中"
    if evidence_count == 1:
        return "低"
    return "无证据"


def _build_confidence_report(scenario_confidence: float, messages: list[Message]) -> dict:
    evidence_count = len(messages)
    return {
        "scene_identification_confidence": _evidence_confidence(round(scenario_confidence * 10)),
        "statistics_confidence": "高" if evidence_count else "无证据",
        "ai_conclusion_confidence": _evidence_confidence(min(evidence_count, 5)),
    }


def _effective_analysis_mode(chat_type: str, analysis_mode: str, sender_counter: Counter[str]) -> str:
    if analysis_mode in {"group", "direct"}:
        return analysis_mode
    if chat_type in {"group", "direct"}:
        return chat_type
    return "group" if len(sender_counter) >= 3 else "direct"


def infer_operator_sender(messages: list[Message], sender_counter: Counter[str]) -> str | None:
    if not sender_counter:
        return None
    support_terms = (
        "support",
        "客服",
        "yardım",
        "yardim",
        "destek",
        "kontrol ediyorum",
        "dm me",
        "resolved",
        "处理",
    )
    scores: Counter[str] = Counter()
    for message in messages:
        if not message.sender:
            continue
        lowered = message.content.lower()
        if any(term in lowered for term in support_terms):
            scores[message.sender] += 3
    for sender, count in sender_counter.items():
        scores[sender] += max(0, 3 - count / max(1, sum(sender_counter.values())) * 10)
    if not scores:
        return sender_counter.most_common()[-1][0] if len(sender_counter) <= 2 else None
    best_sender, best_score = scores.most_common(1)[0]
    return best_sender if best_score > 0 else None


def build_group_report(
    messages: list[Message],
    overview: dict,
    user_portraits: dict,
    issue_analysis: dict,
    risk_analysis: dict,
    opportunities: dict,
    timezone: str = "Europe/Istanbul",
) -> dict:
    sender_counter = Counter(message.sender for message in messages if message.sender)
    active_windows = _active_windows_by_sender(messages, timezone)
    return {
        "overview": {
            "total_messages": overview["total_messages"],
            "active_users": overview["participant_count"],
            "average_daily_messages": overview["total_messages"] / max(1, len({_local_datetime(m.timestamp, timezone).date() for m in messages})),
            "peak_period": _peak_window(Counter(_local_hour(message.timestamp, timezone) for message in messages)),
            "silent_periods": _silent_periods(Counter(_local_hour(message.timestamp, timezone) for message in messages)),
            "hourly_active_users": overview.get("hourly_active_users", []),
            "newcomer_count": len({message.sender for message in messages if message.sender}),
            "system_message_ratio": round(sum(m.message_type == "system" for m in messages) / max(1, len(messages)), 4),
        },
        "active_user_rankings": [
            {
                "username": sender,
                "message_count": count,
                "active_period": active_windows.get(sender, "暂无"),
                "common_topics": top_keywords_for_texts([m.content for m in messages if m.sender == sender], limit=5),
                "sentiment": _sender_sentiment(messages, sender),
                "needs_follow_up": _needs_follow_up(messages, sender),
            }
            for sender, count in sender_counter.most_common(10)
        ],
        "user_segments": {
            "super_active_users": user_portraits.get("super_active_users", []),
            "normal_active_users": [
                {"username": sender, "message_count": count, "reason": "发言量处于群内中等水平"}
                for sender, count in sender_counter.most_common()
                if count >= 3 and sender not in {u["username"] for u in user_portraits.get("super_active_users", [])}
            ][:8],
            "lurkers": user_portraits.get("lurkers", []),
            "problem_users": user_portraits.get("problem_users", []),
            "suspected_ad_users": user_portraits.get("suspected_ad_users", []),
            "suspected_kol": user_portraits.get("suspected_high_value_users", []),
            "suspected_high_value_users": user_portraits.get("suspected_high_value_users", []),
        },
        "issue_clusters": [
            {
                **cluster,
                "involved_users": [item["sender"] for item in cluster.get("top_users", [])],
                "suggested_action": cluster.get("suggested_action") or _issue_action(cluster.get("category", "")),
            }
            for cluster in issue_analysis.get("clusters", [])
        ],
        "risks": risk_analysis.get("items", []),
        "opportunities": opportunities,
    }


def build_direct_report(messages: list[Message], operator_sender: str | None) -> dict:
    sender_counter = Counter(message.sender for message in messages if message.sender)
    user_senders = [sender for sender in sender_counter if sender != operator_sender]
    user_sender = user_senders[0] if user_senders else (sender_counter.most_common(1)[0][0] if sender_counter else None)
    user_messages = [message for message in messages if message.sender == user_sender]
    operator_messages = [message for message in messages if message.sender == operator_sender]
    gaps = _reply_gaps(messages, operator_sender)
    demands = _direct_demands(user_messages)
    personality = _personality_tags(user_messages, sender_counter.get(user_sender or "", 0))
    emotion = _emotion_change(user_messages)
    return {
        "conversation_overview": {
            "total_messages": len(messages),
            "time_span": _time_span(messages),
            "user_sender": user_sender,
            "operator_sender": operator_sender,
            "user_message_count": len(user_messages),
            "operator_message_count": len(operator_messages),
            "user_peak_time": _peak_window(Counter(message.timestamp.hour for message in user_messages)),
            "average_reply_gap_minutes": round(mean(gaps), 2) if gaps else 0,
            "has_long_unreplied_gap": any(gap >= 360 for gap in gaps),
        },
        "user_needs": demands,
        "personality_profile": personality,
        "emotion_change": emotion,
        "complaint_review": {
            "timely": bool(gaps) and mean(gaps) <= 60,
            "solved": _has_resolution(operator_messages),
            "repeated_explanation": _has_repetition(operator_messages),
            "has_comforting": _has_any(operator_messages, ("sorry", "üzgün", "抱歉", "理解", "merak etmeyin")),
            "has_clear_next_step": _has_any(operator_messages, ("next", "sonra", "下一步", "稍后", "kontrol")),
            "needs_compensation": _has_any(user_messages, ("refund", "iade", "compensation", "补偿", "退款")),
            "needs_escalation": _has_any(user_messages, ("payment", "ödeme", "device", "cihaz", "login", "vpn", "技术", "支付")),
        },
        "reply_strategy": {
            "recommended_tone": "先安抚、再给明确动作和预计时间",
            "avoid_phrases": ["请耐心等待", "不是我们的问题", "你再试试"],
            "next_reply": _recommended_reply(demands, operator_sender),
            "private_follow_up": True,
            "compensation_recommended": _has_any(user_messages, ("refund", "iade", "compensation", "补偿", "退款")),
            "high_priority": bool(demands) or any("投诉" in tag["tag"] for tag in personality),
        },
        "operation_tags": _operation_tags(demands, personality, emotion),
    }


def _active_windows_by_sender(messages: list[Message], timezone: str = "Europe/Istanbul") -> dict[str, str]:
    by_sender: dict[str, Counter[int]] = defaultdict(Counter)
    for message in messages:
        if message.sender:
            by_sender[message.sender][_local_hour(message.timestamp, timezone)] += 1
    return {sender: _peak_window(counter) for sender, counter in by_sender.items()}


def _sender_sentiment(messages: list[Message], sender: str) -> str:
    labels = Counter(label for message in messages if message.sender == sender for label in classify_sentiment(message.content))
    if not labels:
        return "中性"
    return labels.most_common(1)[0][0]


def _needs_follow_up(messages: list[Message], sender: str) -> bool:
    sender_messages = [message for message in messages if message.sender == sender]
    return any(classify_issue(message.content) for message in sender_messages) or _has_any(sender_messages, ("refund", "iade", "scam", "投诉"))


def _issue_action(category: str) -> str:
    if "支付" in category or "退款" in category:
        return "交给支付/财务链路核查，并私聊确认订单或付款凭证。"
    if "登录" in category or "VPN" in category or "设备" in category:
        return "收集设备、账号、网络截图，必要时升级技术排查。"
    if "客服" in category or "投诉" in category:
        return "管理员优先公开回应，再私聊跟进处理结果。"
    return "整理为公告或 FAQ，并持续监控相同问题是否升温。"


def _reply_gaps(messages: list[Message], operator_sender: str | None) -> list[float]:
    if not operator_sender:
        return []
    gaps = []
    pending_user_message: Message | None = None
    for message in sorted(messages, key=lambda item: item.timestamp):
        if message.sender != operator_sender and message.sender:
            pending_user_message = message
        elif message.sender == operator_sender and pending_user_message:
            gap = (message.timestamp - pending_user_message.timestamp).total_seconds() / 60
            if gap >= 0:
                gaps.append(gap)
            pending_user_message = None
    return gaps


def _direct_demands(user_messages: list[Message]) -> list[dict]:
    buckets: dict[str, list[Message]] = defaultdict(list)
    for message in user_messages:
        for issue in classify_issue(message.content):
            buckets[issue].append(message)
    return [
        {
            "need_type": issue,
            "count": len(issue_messages),
            "representative_quotes": [_quote(message) for message in issue_messages[:3]],
            "resolved": False,
            "next_action": _issue_action(issue),
        }
        for issue, issue_messages in sorted(buckets.items(), key=lambda item: len(item[1]), reverse=True)
    ]


def _personality_tags(user_messages: list[Message], user_count: int) -> list[dict]:
    rules = [
        ("急躁型", ("acil", "quick", "now", "马上", "快点", "neden", "hala"), "催促、追问或强调立即处理"),
        ("理性型", ("why", "because", "detail", "原因", "截图", "证明"), "提供信息并关注原因"),
        ("价格敏感型", ("price", "discount", "cheap", "fiyat", "indirim", "价格", "优惠"), "频繁提及价格或折扣"),
        ("高价值用户", ("vip", "premium", "renew", "充值", "续费", "package"), "出现购买、续费或高价值套餐线索"),
        ("投诉型", ("scam", "refund", "iade", "投诉", "骗子", "berbat"), "出现投诉、退款或强负面表达"),
        ("观望型", ("maybe", "later", "düşüneyim", "考虑", "再说"), "没有立即决策，倾向观望"),
        ("依赖客服型", ("help", "support", "yardım", "yardim", "客服", "帮我"), "反复请求客服协助"),
    ]
    results = []
    for tag, terms, reason in rules:
        hits = [message for message in user_messages if any(term in message.content.lower() for term in terms)]
        if hits:
            results.append(
                {
                    "tag": tag,
                    "basis": reason,
                    "high_frequency_expressions": list(terms[:4]),
                    "examples": [_quote(message) for message in hits[:3]],
                    "behavior": f"相关表达出现 {len(hits)} 次，用户总发言 {user_count} 条。",
                }
            )
    return results


def _emotion_change(user_messages: list[Message]) -> dict:
    if not user_messages:
        return {"trend": "未知", "negative_signals": [], "improved": False, "deterioration_point": None}
    midpoint = max(1, len(user_messages) // 2)
    first_negative = sum(bool(classify_issue(message.content)) or _has_any([message], ("scam", "refund", "angry", "kötü", "bad", "投诉")) for message in user_messages[:midpoint])
    last_negative = sum(bool(classify_issue(message.content)) or _has_any([message], ("scam", "refund", "angry", "kötü", "bad", "投诉")) for message in user_messages[midpoint:])
    deterioration = next((message for message in user_messages if _has_any([message], ("scam", "refund", "angry", "kötü", "bad", "投诉"))), None)
    return {
        "trend": "变好" if last_negative < first_negative else "恶化" if last_negative > first_negative else "基本稳定",
        "negative_signals": ["愤怒/焦虑/不信任"] if first_negative or last_negative else ["未发现明显负向情绪"],
        "improved": last_negative < first_negative,
        "deterioration_point": _quote(deterioration) if deterioration else None,
    }


def _operation_tags(demands: list[dict], personality: list[dict], emotion: dict) -> list[str]:
    tags = set()
    for demand in demands:
        category = demand["need_type"]
        if "支付" in category:
            tags.add("支付问题用户")
        if "设备" in category:
            tags.add("设备故障用户")
        if "退款" in category or "投诉" in category:
            tags.add("投诉风险")
        tags.add("需要跟进")
    for item in personality:
        if item["tag"] == "高价值用户":
            tags.add("高价值用户")
        if item["tag"] == "价格敏感型":
            tags.add("价格敏感")
    if emotion.get("trend") == "恶化":
        tags.add("流失风险")
    if not tags:
        tags.add("可转化用户")
    return sorted(tags)


def _time_span(messages: list[Message]) -> str:
    if not messages:
        return "暂无"
    ordered = sorted(messages, key=lambda item: item.timestamp)
    return f"{ordered[0].timestamp.isoformat()} 至 {ordered[-1].timestamp.isoformat()}"


def _local_datetime(timestamp: datetime, timezone: str) -> datetime:
    offsets = {"Europe/Istanbul": 3, "Asia/Shanghai": 8, "UTC": 0}
    tz = datetime_timezone(timedelta(hours=offsets.get(timezone, 3)))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=datetime_timezone.utc)
    return timestamp.astimezone(tz)


def _local_hour(timestamp: datetime, timezone: str) -> int:
    return _local_datetime(timestamp, timezone).hour


def _hourly_active_users(messages: list[Message], timezone: str) -> dict[int, set[str]]:
    hourly_users: dict[int, set[str]] = defaultdict(set)
    for message in messages:
        if message.sender:
            hourly_users[_local_hour(message.timestamp, timezone)].add(message.sender)
    return hourly_users


def _has_any(messages: list[Message], terms: tuple[str, ...]) -> bool:
    return any(any(term in message.content.lower() for term in terms) for message in messages)


def _has_resolution(messages: list[Message]) -> bool:
    return _has_any(messages, ("resolved", "done", "fixed", "çözüldü", "cozuldu", "已处理", "解决"))


def _has_repetition(messages: list[Message]) -> bool:
    normalized = [" ".join(message.content.lower().split()) for message in messages]
    return len(normalized) != len(set(normalized))


def _recommended_reply(demands: list[dict], operator_sender: str | None) -> str:
    main_need = demands[0]["need_type"] if demands else "当前问题"
    owner = operator_sender or "我们"
    return f"{owner} 已收到你反馈的{main_need}，我会先核对账号/订单信息，并在确认后给你明确处理结果和预计时间。"
