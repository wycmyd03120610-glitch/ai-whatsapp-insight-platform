import re
from collections import Counter
from typing import Any


ISSUE_HINTS = {
    "bug": ("bug", "error", "failed", "crash", "hata", "sorun", "报错", "错误", "失败", "崩溃"),
    "payment": ("pay", "payment", "refund", "renew", "price", "fiyat", "退款", "支付", "续费", "价格"),
    "access": ("login", "account", "ban", "password", "device", "登录", "账号", "封禁", "设备"),
    "support": ("please", "help", "support", "客服", "帮助", "处理", "回复"),
    "risk": ("scam", "fraud", "spam", "threat", "abuse", "angry", "诈骗", "欺诈", "威胁", "辱骂", "垃圾"),
    "trade": ("sell", "buy", "wtb", "wts", "gold", "gb", "出售", "购买", "交易", "金币"),
}

TOPIC_LABELS = {
    "bug": "产品故障与稳定性",
    "payment": "支付、退款与续费",
    "access": "账号、登录与设备访问",
    "support": "客服响应与处理进度",
    "risk": "风险、秩序与信任问题",
    "trade": "交易供需与价格讨论",
    "general": "一般讨论与协作",
}


def abstract_message(text: str, *, sender: str | None = None, timestamp: str | None = None) -> str:
    """Return a non-verbatim natural-language abstraction of one chat message."""
    content = str(text or "").strip()
    topic = classify_topic(content)
    intent = _intent(content)
    prefix = TOPIC_LABELS.get(topic, TOPIC_LABELS["general"])
    actor = "某位成员" if not sender else "相关成员"
    time_part = f"{timestamp} 左右，" if timestamp else ""
    return f"{time_part}{actor}表达了{intent}，主题集中在{prefix}。"


def abstract_items(items: list[Any], limit: int = 12) -> list[str]:
    results: list[str] = []
    for item in items[:limit]:
        if isinstance(item, dict):
            results.append(
                abstract_message(
                    str(item.get("content") or item.get("excerpt") or item.get("raw_line") or item.get("summary") or ""),
                    sender=item.get("sender") or item.get("user"),
                    timestamp=str(item.get("timestamp") or item.get("time") or ""),
                )
            )
        else:
            results.append(abstract_message(str(item)))
    return dedupe_preserve_order(results)


def semantic_themes_from_text(text: str, limit: int = 10) -> list[dict[str, Any]]:
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    buckets: dict[str, list[str]] = {}
    for line in lines:
        buckets.setdefault(classify_topic(line), []).append(line)
    if not buckets and text:
        buckets["general"] = [str(text)]

    themes = []
    for key, values in sorted(buckets.items(), key=lambda item: len(item[1]), reverse=True):
        themes.append(
            {
                "theme": TOPIC_LABELS.get(key, TOPIC_LABELS["general"]),
                "category": key,
                "weight": len(values),
                "summary": summarize_cluster(values, key),
            }
        )
    return themes[:limit]


def summarize_cluster(lines: list[str], topic: str | None = None) -> str:
    label = TOPIC_LABELS.get(topic or "", TOPIC_LABELS["general"])
    count = len(lines)
    intents = Counter(_intent(line) for line in lines)
    main_intent = intents.most_common(1)[0][0] if intents else "讨论或反馈"
    return f"共有 {count} 条相关表达，主要是在{main_intent}，集中于{label}。"


def classify_topic(text: str) -> str:
    lowered = str(text or "").lower()
    scores = {
        key: sum(1 for hint in hints if hint.lower() in lowered)
        for key, hints in ISSUE_HINTS.items()
    }
    best, score = max(scores.items(), key=lambda item: item[1])
    return best if score > 0 else "general"


def topic_keywords(text: str, limit: int = 20) -> list[str]:
    words = [
        token.lower()
        for token in re.findall(r"[\w\u0400-\u04ff\u4e00-\u9fff]{3,}", str(text or ""))
        if not token.isdigit()
    ]
    raw = [word for word, _count in Counter(words).most_common(limit * 2)]
    return dedupe_preserve_order(raw)[:limit]


def dedupe_preserve_order(values: list[str]) -> list[str]:
    seen = set()
    output = []
    for value in values:
        clean = re.sub(r"\s+", " ", str(value or "")).strip()
        if clean and clean not in seen:
            output.append(clean)
            seen.add(clean)
    return output


def _intent(text: str) -> str:
    lowered = str(text or "").lower()
    if "?" in lowered or "吗" in lowered or "么" in lowered:
        return "询问信息或确认状态"
    if any(word in lowered for word in ("refund", "angry", "complaint", "投诉", "退款", "生气", "不满")):
        return "投诉、不满或要求补偿"
    if any(word in lowered for word in ("bug", "error", "failed", "hata", "报错", "错误", "失败")):
        return "反馈故障或异常现象"
    if any(word in lowered for word in ("suggest", "hope", "please", "建议", "希望", "请")):
        return "提出建议、请求或后续动作"
    if any(word in lowered for word in ("buy", "sell", "price", "fiyat", "购买", "出售", "价格")):
        return "表达交易、价格或供需意向"
    return "讨论、反馈或补充上下文"
