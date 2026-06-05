from collections import Counter
from datetime import timedelta
from typing import Iterable

from .issue_classifier import classify_issue
from .models import Message


SENTIMENT_PATTERNS: dict[str, tuple[str, ...]] = {
    "愤怒": ("angry", "mad", "furious", "生气", "气死", "lanet", "rezalet", "saçma"),
    "焦虑": ("worried", "anxious", "panic", "担心", "怕", "恐慌", "endişe", "korku"),
    "满意": ("great", "good", "thanks", "满意", "很好", "解决了", "teşekkür", "harika"),
    "催促": ("urgent", "asap", "hurry", "快点", "尽快", "什么时候", "hemen", "acil"),
    "投诉": ("complaint", "problem", "failed", "投诉", "失败", "不能用", "sorun", "çalışmıyor"),
}


def classify_sentiment(text: str) -> list[str]:
    lowered = text.lower()
    return [
        label
        for label, patterns in SENTIMENT_PATTERNS.items()
        if any(pattern in lowered for pattern in patterns)
    ]


def build_sentiment_analysis(messages: list[Message]) -> dict:
    distribution: Counter[str] = Counter()
    complaint_messages: list[Message] = []
    for message in messages:
        labels = classify_sentiment(message.content)
        distribution.update(labels)
        if "投诉" in labels or "愤怒" in labels:
            complaint_messages.append(message)

    concentrated_periods = _find_complaint_windows(complaint_messages)
    if concentrated_periods:
        main = concentrated_periods[0]
        summary = (
            f"{main['start_date']} 到 {main['end_date']} 出现集中投诉，"
            f"主要与{main['main_issue']}有关。"
        )
    elif complaint_messages:
        summary = "存在零散投诉，需要结合问题分类持续跟进。"
    else:
        summary = "未发现明显集中投诉。"

    return {
        "distribution": dict(distribution),
        "concentrated_complaint_periods": concentrated_periods,
        "summary": summary,
    }


def _find_complaint_windows(messages: Iterable[Message]) -> list[dict]:
    ordered = sorted(messages, key=lambda message: message.timestamp)
    if not ordered:
        return []

    windows: list[dict] = []
    for index, message in enumerate(ordered):
        end_time = message.timestamp + timedelta(days=2)
        window = [item for item in ordered[index:] if item.timestamp <= end_time]
        if len(window) < 2:
            continue
        issue_counter: Counter[str] = Counter()
        for item in window:
            issue_counter.update(classify_issue(item.content))
        windows.append(
            {
                "start_date": window[0].timestamp.strftime("%Y/%m/%d"),
                "end_date": window[-1].timestamp.strftime("%Y/%m/%d"),
                "count": len(window),
                "main_issue": issue_counter.most_common(1)[0][0] if issue_counter else "综合体验问题",
            }
        )

    deduped: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for item in sorted(windows, key=lambda value: value["count"], reverse=True):
        key = (item["start_date"], item["end_date"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped[:3]
