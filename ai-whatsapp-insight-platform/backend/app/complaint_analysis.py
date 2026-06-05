import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any


CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"

AI_INSIGHT_PROMPT_TEMPLATE = """
你是一个海外用户运营分析专家，正在分析 WhatsApp 客诉群组聊天记录。

请基于给出的消息片段，提取：
1. 问题类型
2. 问题摘要
3. 影响用户
4. 出现频率
5. 严重程度
6. 可能原因
7. 是否需要人工跟进
8. 建议处理动作
9. 可引用的原始消息 ID

要求：
- 不要编造聊天记录中没有出现的信息
- 每个结论必须绑定 source_message_ids
- 优先识别设备、支付、网络、VPN、游戏登录、克隆、价格、群管理相关问题
- 输出 JSON 格式
""".strip()

SEVERITY_LABELS = {
    1: "low",
    2: "low",
    3: "medium",
    4: "high",
    5: "critical",
}

PRODUCT_FEEDBACK_MAP = {
    "device_issues": {"device_cannot_open", "black_screen_or_crash", "fps_or_lag", "clone_apk_issue"},
    "payment_issues": {"payment_failed", "price_promotion"},
    "network_issues": {"vpn_network_ip"},
    "game_login_issues": {"game_login_issue"},
    "feature_requests": {"feature_request"},
}

RESOLUTION_TERMS = (
    "resolved",
    "fixed",
    "done",
    "works now",
    "thank you",
    "solved",
    "已解决",
    "好了",
    "修复",
    "谢谢",
    "cozuldu",
    "duzeldi",
    "tamam",
    "tesekkur",
)


def load_complaint_categories() -> list[dict]:
    return _load_json_config("complaint_categories.json")


def load_risk_keywords() -> list[dict]:
    return _load_json_config("risk_keywords.json")


def extract_complaints(messages: list[dict]) -> list[dict]:
    categories = load_complaint_categories()
    buckets: dict[str, list[tuple[dict, list[str]]]] = defaultdict(list)

    for message in messages:
        if not _has_source_message_id(message) or not _is_user_text(message):
            continue
        matches = _matched_complaint_categories(message["text"], categories)
        for category, keywords in matches:
            buckets[category["category_id"]].append((message, keywords))

    complaints = []
    category_by_id = {category["category_id"]: category for category in categories}
    for category_id, pairs in buckets.items():
        category = category_by_id[category_id]
        grouped_messages = [message for message, _keywords in pairs]
        keyword_counter = Counter(keyword for _message, keywords in pairs for keyword in keywords)
        source_ids = _source_message_ids(grouped_messages)
        if not source_ids:
            continue
        users = sorted({message["sender"] for message in grouped_messages if _valid_sender(message["sender"])})
        severity_score = _complaint_severity_score(category, grouped_messages, len(users))
        first_seen, last_seen = _time_range(grouped_messages)
        complaints.append(
            {
                "complaint_id": f"complaint_{category_id}_{_compact_date(first_seen)}",
                "category": category_id,
                "category_name_cn": category["name_cn"],
                "severity": SEVERITY_LABELS[severity_score],
                "severity_score": severity_score,
                "message_count": len(grouped_messages),
                "affected_users": users,
                "first_seen": first_seen,
                "last_seen": last_seen,
                "summary": _complaint_summary(category, grouped_messages, keyword_counter),
                "source_message_ids": source_ids,
                "representative_messages": _representative_messages(grouped_messages, reason=category_id),
                "top_keywords": [{"keyword": keyword, "count": count} for keyword, count in keyword_counter.most_common(8)],
            }
        )
    return sorted(complaints, key=lambda item: (item["severity_score"], item["message_count"]), reverse=True)


def extract_product_feedback(messages: list[dict], complaints: list[dict] | None = None) -> dict:
    complaint_items = complaints if complaints is not None else extract_complaints(messages)
    feedback = {key: [] for key in PRODUCT_FEEDBACK_MAP}
    for complaint in complaint_items:
        for bucket, category_ids in PRODUCT_FEEDBACK_MAP.items():
            if complaint["category"] in category_ids:
                feedback[bucket].append(_feedback_item(complaint))
    return feedback


def detect_risk_messages(messages: list[dict]) -> dict:
    risk_rules = load_risk_keywords()
    risk_messages = []
    for message in messages:
        if not _has_source_message_id(message) or not _is_user_text(message):
            continue
        lowered = _normalize_text(message["text"])
        for rule in risk_rules:
            matched = [keyword for keyword in rule.get("keywords", []) if _keyword_matches(lowered, keyword)]
            if not matched:
                continue
            severity_score = _risk_severity_score(rule, message["text"], len(matched))
            risk_messages.append(
                {
                    "risk_id": f"risk_{rule['risk_type']}_{message['message_id']}",
                    "risk_type": rule["risk_type"],
                    "severity": SEVERITY_LABELS[severity_score],
                    "severity_score": severity_score,
                    "message_id": message["message_id"],
                    "timestamp": message["timestamp"].isoformat(),
                    "sender": message["sender"],
                    "text": message["text"],
                    "reason": f"命中风险关键词：{', '.join(matched[:4])}",
                    "suggested_action": rule.get("suggested_action") or "请运营人员人工复核并跟进。",
                    "source_message_ids": [message["message_id"]],
                }
            )

    risk_messages = _dedupe_risk_messages(risk_messages)
    high_risk = [item for item in risk_messages if item["severity_score"] >= 4]
    conflict = [item for item in risk_messages if item["risk_type"] == "conflict"]
    ads = [item for item in risk_messages if item["risk_type"] == "spam_ads"]
    abusive = [item for item in risk_messages if item["risk_type"] == "abuse"]
    negative_users = _negative_sentiment_users(high_risk + conflict + abusive)
    return {
        "high_risk_messages": high_risk,
        "conflict_messages": conflict,
        "advertising_messages": ads,
        "abusive_messages": abusive,
        "negative_sentiment_users": negative_users,
        "all_risk_messages": risk_messages,
    }


def topic_cluster(messages: list[dict]) -> list[dict]:
    complaints = extract_complaints(messages)
    return [
        {
            "topic_id": f"topic_{complaint['category']}",
            "category": complaint["category"],
            "title": complaint["category_name_cn"],
            "message_count": complaint["message_count"],
            "affected_users": complaint["affected_users"],
            "source_message_ids": complaint["source_message_ids"],
            "top_keywords": complaint.get("top_keywords", []),
        }
        for complaint in complaints
        if complaint.get("source_message_ids")
    ]


def generate_ai_insights(analysis_context: dict) -> dict:
    complaints = [item for item in analysis_context.get("complaints", []) if item.get("source_message_ids")]
    risks = analysis_context.get("risk_analysis", {}).get("all_risk_messages", [])
    insights = [_insight_from_complaint(complaint) for complaint in complaints]
    insights = [item for item in insights if item.get("source_message_ids")]

    high_priority_risks = [risk for risk in risks if risk.get("severity_score", 0) >= 5 and risk.get("source_message_ids")]
    for risk in high_priority_risks[:3]:
        insights.append(_insight_from_risk(risk))

    insights = [item for item in insights if item.get("source_message_ids")]
    insights.sort(key=lambda item: (item["severity_score"], item["message_count"]), reverse=True)
    total_complaints = len(complaints)
    affected_users = sorted({user for complaint in complaints for user in complaint.get("affected_users", [])})

    return {
        "prompt_template": AI_INSIGHT_PROMPT_TEMPLATE,
        "executive_summary": _executive_summary(total_complaints, affected_users, risks),
        "key_findings": insights[:8],
        "root_causes": _root_causes(insights),
        "operation_suggestions": _operation_suggestions(insights, risks),
        "priority_actions": _priority_actions(insights),
        "items": insights,
    }


def build_complaint_analysis(messages: list[dict]) -> dict:
    complaints = extract_complaints(messages)
    risk_analysis = detect_risk_messages(messages)
    product_feedback = extract_product_feedback(messages, complaints)
    ai_insights = generate_ai_insights(
        {
            "messages": messages,
            "complaints": complaints,
            "risk_analysis": risk_analysis,
            "topics": topic_cluster(messages),
        }
    )
    follow_up_users = _follow_up_users(complaints, risk_analysis)
    return {
        "complaints": complaints,
        "complaint_analysis": _complaint_analysis_summary(messages, complaints),
        "risk_analysis": {key: value for key, value in risk_analysis.items() if key != "all_risk_messages"},
        "product_feedback": product_feedback,
        "ai_insights": ai_insights,
        "chart_data": _complaint_chart_data(messages, complaints, risk_analysis),
        "follow_up_users": follow_up_users,
    }


def _load_json_config(filename: str) -> list[dict]:
    path = CONFIG_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


def _matched_complaint_categories(text: str, categories: list[dict]) -> list[tuple[dict, list[str]]]:
    lowered = _normalize_text(text)
    matches = []
    for category in categories:
        keywords = [keyword for keyword in category.get("keywords", []) if _keyword_matches(lowered, keyword)]
        if keywords:
            matches.append((category, keywords))
    return matches


def _complaint_analysis_summary(messages: list[dict], complaints: list[dict]) -> dict:
    total = sum(item["message_count"] for item in complaints)
    message_count = max(1, len([message for message in messages if _is_user_text(message)]))
    categories = [
        {
            "category": item["category"],
            "category_name_cn": item["category_name_cn"],
            "count": item["message_count"],
            "rate": round(item["message_count"] / message_count, 4),
            "severity_max": item["severity_score"],
            "affected_user_count": len(item["affected_users"]),
        }
        for item in complaints
    ]
    top_complaints = [
        {
            "category": item["category"],
            "keyword": (item.get("top_keywords") or [{"keyword": item["category_name_cn"]}])[0]["keyword"],
            "count": item["message_count"],
            "summary": item["summary"],
            "source_message_ids": item["source_message_ids"],
        }
        for item in complaints[:10]
    ]
    unresolved = [item for item in complaints if not _is_resolved(item)]
    return {
        "total_complaints": total,
        "complaint_rate": round(total / message_count, 4),
        "categories": categories,
        "top_complaints": top_complaints,
        "unresolved_issues": unresolved[:10],
        "items": complaints,
    }


def _complaint_chart_data(messages: list[dict], complaints: list[dict], risk_analysis: dict) -> dict:
    complaint_message_ids = {message_id for item in complaints for message_id in item.get("source_message_ids", [])}
    risk_messages = risk_analysis.get("all_risk_messages", [])
    risk_message_ids = {item["message_id"] for item in risk_messages if item.get("message_id")}
    by_date: dict[date, dict] = defaultdict(lambda: {"complaint_count": 0, "risk_count": 0, "negative_count": 0, "message_count": 0})
    message_by_id = {message["message_id"]: message for message in messages if message.get("message_id")}
    for message in messages:
        day = message["timestamp"].date()
        by_date[day]["message_count"] += 1
        if message.get("message_id") in complaint_message_ids:
            by_date[day]["complaint_count"] += 1
            by_date[day]["negative_count"] += 1
        if message.get("message_id") in risk_message_ids:
            by_date[day]["risk_count"] += 1
            by_date[day]["negative_count"] += 1

    keyword_counter = Counter()
    for complaint in complaints:
        for keyword in complaint.get("top_keywords", []):
            keyword_counter[keyword["keyword"]] += keyword["count"]

    return {
        "complaint_category_distribution": [
            {"category": item["category"], "name_cn": item["category_name_cn"], "count": item["message_count"]}
            for item in complaints
        ],
        "top_complaint_keywords": [
            {"keyword": keyword, "count": count}
            for keyword, count in keyword_counter.most_common(20)
        ],
        "sentiment_trend": [
            {
                "date": day.isoformat(),
                "negative_count": values["negative_count"],
                "message_count": values["message_count"],
                "negative_rate": round(values["negative_count"] / max(1, values["message_count"]), 4),
            }
            for day, values in sorted(by_date.items())
        ],
        "risk_message_trend": [
            {"date": day.isoformat(), "risk_count": values["risk_count"]}
            for day, values in sorted(by_date.items())
        ],
        "complaint_message_ids": sorted(message_id for message_id in complaint_message_ids if message_id in message_by_id),
        "risk_message_ids": sorted(message_id for message_id in risk_message_ids if message_id in message_by_id),
    }


def _feedback_item(complaint: dict) -> dict:
    return {
        "category": complaint["category"],
        "category_name_cn": complaint["category_name_cn"],
        "message_count": complaint["message_count"],
        "affected_users": complaint["affected_users"],
        "severity": complaint["severity"],
        "severity_score": complaint["severity_score"],
        "summary": complaint["summary"],
        "source_message_ids": complaint["source_message_ids"],
    }


def _insight_from_complaint(complaint: dict) -> dict:
    source_ids = complaint.get("source_message_ids") or []
    users = complaint.get("affected_users") or []
    severity_score = complaint.get("severity_score", 3)
    return {
        "insight_id": f"insight_{complaint['complaint_id']}",
        "title": f"{complaint['category_name_cn']}影响 {len(users)} 个用户",
        "category": complaint["category"],
        "severity": complaint["severity"],
        "severity_score": severity_score,
        "affected_users": users,
        "message_count": complaint["message_count"],
        "first_seen": complaint["first_seen"],
        "last_seen": complaint["last_seen"],
        "summary": complaint["summary"],
        "possible_root_causes": _possible_root_causes(complaint["category"]),
        "recommended_actions": _recommended_actions(complaint["category"], severity_score),
        "source_message_ids": source_ids,
    }


def _insight_from_risk(risk: dict) -> dict:
    return {
        "insight_id": f"insight_{risk['risk_id']}",
        "title": f"高风险消息：{risk['risk_type']}",
        "category": risk["risk_type"],
        "severity": risk["severity"],
        "severity_score": risk["severity_score"],
        "affected_users": [risk["sender"]] if risk.get("sender") else [],
        "message_count": 1,
        "first_seen": risk["timestamp"],
        "last_seen": risk["timestamp"],
        "summary": risk["reason"],
        "possible_root_causes": ["用户情绪或群秩序已经出现升级信号，需要结合上下文人工复核。"],
        "recommended_actions": [risk["suggested_action"]],
        "source_message_ids": risk.get("source_message_ids") or [risk["message_id"]],
    }


def _possible_root_causes(category: str) -> list[str]:
    mapping = {
        "device_cannot_open": ["云手机实例启动失败、维护后状态异常、用户网络到实例链路不稳定。"],
        "black_screen_or_crash": ["镜像兼容性、应用崩溃、实例资源不足或远程画面渲染异常。"],
        "fps_or_lag": ["实例负载过高、网络延迟、游戏画质设置或服务器资源拥塞。"],
        "payment_failed": ["支付通道失败、订单回调延迟、用户支付凭证和账号未匹配。"],
        "vpn_network_ip": ["VPN 节点不可用、IP 被目标应用限制、网络代理配置不正确。"],
        "game_login_issue": ["游戏服务器限制、账号风控、VPN/IP 环境不匹配或游戏版本异常。"],
        "clone_apk_issue": ["APK 包不兼容、克隆环境权限不足或安装包损坏。"],
        "price_promotion": ["活动规则不清晰、优惠券使用门槛或价格页信息不一致。"],
        "group_management": ["广告、争吵或无关内容影响群内问题处理效率。"],
        "feature_request": ["现有产品能力未覆盖用户当前使用场景。"],
    }
    return mapping.get(category, ["需要结合原始消息和后台日志进一步确认。"])


def _recommended_actions(category: str, severity_score: int) -> list[str]:
    mapping = {
        "payment_failed": ["私聊收集订单号、支付截图和账号信息。", "核对支付回调和充值记录，给出明确处理时限。"],
        "device_cannot_open": ["收集设备 ID、套餐类型和错误截图。", "检查实例状态并尝试重启或迁移。"],
        "vpn_network_ip": ["确认用户所在地区、VPN 节点和目标应用。", "提供可用节点或 IP 切换指引。"],
        "group_management": ["管理员公开提醒群规。", "删除广告或争吵内容，必要时禁言。"],
    }
    actions = mapping.get(category, ["整理 FAQ 或公告，并持续监控同类消息是否增加。"])
    if severity_score >= 4:
        actions = ["标记为优先跟进。"] + actions
    return actions


def _root_causes(insights: list[dict]) -> list[dict]:
    return [
        {
            "category": insight["category"],
            "root_causes": insight["possible_root_causes"],
            "source_message_ids": insight["source_message_ids"],
        }
        for insight in insights[:8]
    ]


def _operation_suggestions(insights: list[dict], risks: list[dict]) -> list[dict]:
    suggestions = []
    for insight in insights[:8]:
        suggestions.append(
            {
                "priority": insight["severity"],
                "suggestion": "；".join(insight["recommended_actions"]),
                "category": insight["category"],
                "source_message_ids": insight["source_message_ids"],
            }
        )
    if risks:
        suggestions.append(
            {
                "priority": "high",
                "suggestion": "对高风险、辱骂、广告和退款消息建立人工复核队列。",
                "category": "risk_management",
                "source_message_ids": [risk["message_id"] for risk in risks[:10] if risk.get("message_id")],
            }
        )
    return [item for item in suggestions if item.get("source_message_ids")]


def _priority_actions(insights: list[dict]) -> list[dict]:
    return [
        {
            "priority": index + 1,
            "action": insight["recommended_actions"][0] if insight.get("recommended_actions") else "人工复核。",
            "category": insight["category"],
            "severity_score": insight["severity_score"],
            "source_message_ids": insight["source_message_ids"],
        }
        for index, insight in enumerate(insights[:5])
        if insight.get("source_message_ids")
    ]


def _follow_up_users(complaints: list[dict], risk_analysis: dict) -> list[dict]:
    users: dict[str, dict] = {}
    for complaint in complaints:
        for sender in complaint.get("affected_users", []):
            item = users.setdefault(
                sender,
                {
                    "sender": sender,
                    "issue_count": 0,
                    "categories": set(),
                    "severity_max": 1,
                    "last_message_time": complaint["last_seen"],
                    "reason": "",
                    "source_message_ids": [],
                },
            )
            item["issue_count"] += complaint["message_count"]
            item["categories"].add(complaint["category"])
            item["severity_max"] = max(item["severity_max"], complaint["severity_score"])
            item["last_message_time"] = max(item["last_message_time"], complaint["last_seen"])
            item["source_message_ids"].extend(complaint["source_message_ids"])
    for risk in risk_analysis.get("all_risk_messages", []):
        sender = risk.get("sender")
        if not sender:
            continue
        item = users.setdefault(
            sender,
            {
                "sender": sender,
                "issue_count": 0,
                "categories": set(),
                "severity_max": 1,
                "last_message_time": risk["timestamp"],
                "reason": "",
                "source_message_ids": [],
            },
        )
        item["issue_count"] += 1
        item["categories"].add(risk["risk_type"])
        item["severity_max"] = max(item["severity_max"], risk["severity_score"])
        item["last_message_time"] = max(item["last_message_time"], risk["timestamp"])
        item["source_message_ids"].append(risk["message_id"])

    results = []
    for item in users.values():
        source_ids = sorted(set(item["source_message_ids"]))
        if not source_ids:
            continue
        categories = sorted(item["categories"])
        results.append(
            {
                "sender": item["sender"],
                "issue_count": item["issue_count"],
                "categories": categories,
                "severity_max": item["severity_max"],
                "last_message_time": item["last_message_time"],
                "reason": f"出现 {item['issue_count']} 条需跟进消息，涉及 {', '.join(categories)}。",
                "source_message_ids": source_ids,
            }
        )
    return sorted(results, key=lambda item: (item["severity_max"], item["issue_count"]), reverse=True)


def _negative_sentiment_users(risks: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for risk in risks:
        if risk.get("sender"):
            grouped[risk["sender"]].append(risk)
    return [
        {
            "sender": sender,
            "reason": f"出现 {len(items)} 条高风险或负面消息。",
            "message_count": len(items),
            "severity_max": max(item["severity_score"] for item in items),
            "source_message_ids": [item["message_id"] for item in items if item.get("message_id")],
        }
        for sender, items in sorted(grouped.items(), key=lambda item: len(item[1]), reverse=True)
    ]


def _representative_messages(messages: list[dict], reason: str) -> list[dict]:
    return [
        {
            "message_id": message["message_id"],
            "timestamp": message["timestamp"].isoformat(),
            "sender": message["sender"],
            "text": message["text"],
            "reason": reason,
        }
        for message in sorted(messages, key=lambda item: item["timestamp"])[:5]
        if message.get("message_id")
    ]


def _source_message_ids(messages: list[dict]) -> list[str]:
    return sorted({message["message_id"] for message in messages if _has_source_message_id(message)})


def _time_range(messages: list[dict]) -> tuple[str, str]:
    ordered = sorted(messages, key=lambda item: item["timestamp"])
    return ordered[0]["timestamp"].isoformat(), ordered[-1]["timestamp"].isoformat()


def _complaint_severity_score(category: dict, messages: list[dict], affected_user_count: int) -> int:
    score = int(category.get("severity_default") or 3)
    texts = " ".join(message["text"].lower() for message in messages)
    if any(term in texts for term in ("refund", "chargeback", "退款", "iade", "scam", "骗子")):
        score = max(score, 5)
    if affected_user_count >= 3 or len(messages) >= 5:
        score = max(score, 5)
    elif len(messages) >= 2:
        score = max(score, 4 if score >= 3 else 3)
    return min(5, max(1, score))


def _risk_severity_score(rule: dict, text: str, matched_count: int) -> int:
    score = int(rule.get("severity_default") or 3)
    lowered = text.lower()
    if matched_count >= 2:
        score += 1
    if any(term in lowered for term in ("everyone", "all devices", "很多人", "全部", "herkes")):
        score = 5
    return min(5, max(1, score))


def _complaint_summary(category: dict, messages: list[dict], keyword_counter: Counter[str]) -> str:
    users = sorted({message["sender"] for message in messages if _valid_sender(message["sender"])})
    keywords = ", ".join(keyword for keyword, _count in keyword_counter.most_common(3)) or category["name_cn"]
    return f"{category['name_cn']}相关消息 {len(messages)} 条，影响 {len(users)} 个用户，主要命中：{keywords}。"


def _executive_summary(total_complaints: int, users: list[str], risks: list[dict]) -> str:
    if total_complaints == 0 and not risks:
        return "当前聊天记录中未发现明确客诉或高风险消息。"
    return f"识别到 {total_complaints} 类客诉聚合，涉及 {len(users)} 个用户；同时发现 {len(risks)} 条风险消息，需要优先处理高严重度问题。"


def _is_resolved(complaint: dict) -> bool:
    text = " ".join(message.get("text", "") for message in complaint.get("representative_messages", [])).lower()
    return any(term in text for term in RESOLUTION_TERMS)


def _dedupe_risk_messages(items: list[dict]) -> list[dict]:
    seen = set()
    results = []
    for item in sorted(items, key=lambda value: (value["message_id"], -value["severity_score"])):
        key = (item["message_id"], item["risk_type"])
        if key in seen:
            continue
        seen.add(key)
        results.append(item)
    return sorted(results, key=lambda value: (value["severity_score"], value["timestamp"]), reverse=True)


def _is_user_text(message: dict) -> bool:
    return message.get("message_type") == "text" and bool(str(message.get("text") or "").strip())


def _has_source_message_id(message: dict) -> bool:
    return bool(str(message.get("message_id") or "").strip())


def _valid_sender(sender: str) -> bool:
    return sender not in {"", "system", "unknown"}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").lower())


def _keyword_matches(lowered_text: str, keyword: str) -> bool:
    normalized_keyword = _normalize_text(keyword)
    if not normalized_keyword:
        return False
    if re.fullmatch(r"[a-z0-9_+-]+", normalized_keyword):
        return re.search(rf"(?<![a-z0-9_+-]){re.escape(normalized_keyword)}(?![a-z0-9_+-])", lowered_text) is not None
    return normalized_keyword in lowered_text


def _compact_date(value: str) -> str:
    return value[:10].replace("-", "") if value else "unknown"
