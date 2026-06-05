import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from .complaint_analysis import build_complaint_analysis

ANALYSIS_RESULT_SCHEMA_VERSION = "analysis_result_v1"
SOURCE_MESSAGE_SCHEMA_VERSION = "messages_v1"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
ANALYSIS_RESULTS_DIR = DATA_DIR / "analysis_results"
ANALYSIS_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

HELP_KEYWORDS = (
    "?",
    "？",
    "help",
    "support",
    "issue",
    "problem",
    "error",
    "failed",
    "refund",
    "can't",
    "cannot",
    "yardim",
    "yardım",
    "sorun",
    "destek",
    "acil",
    "帮助",
    "求助",
    "问题",
    "失败",
    "退款",
)


def generate_analysis_result(
    messages: Iterable[Any],
    *,
    chat_name: Optional[str] = None,
    generated_at: Optional[datetime] = None,
) -> dict:
    normalized_messages = [_message_to_schema_dict(message) for message in messages]
    normalized_messages.sort(key=lambda item: (item["timestamp"], item["message_id"]))

    now = generated_at or datetime.utcnow()
    chat_id = _first_value(normalized_messages, "chat_id") or "unknown"
    source_file = _first_value(normalized_messages, "source_file") or "unknown"
    senders = [message["sender"] for message in normalized_messages if message["sender"] not in {"", "system", "unknown"}]
    sender_counts = Counter(senders)
    dates = [message["timestamp"].date() for message in normalized_messages]
    active_days = len(set(dates)) or 1
    start_timestamp = normalized_messages[0]["timestamp"] if normalized_messages else None
    end_timestamp = normalized_messages[-1]["timestamp"] if normalized_messages else None

    complaint_bundle = build_complaint_analysis(normalized_messages)
    daily_message_trend = _daily_message_trend(
        normalized_messages,
        complaint_message_ids=set(complaint_bundle["chart_data"].get("complaint_message_ids", [])),
        risk_message_ids=set(complaint_bundle["chart_data"].get("risk_message_ids", [])),
    )
    hourly_activity_distribution = _hourly_activity_distribution(normalized_messages)
    top_senders = [
        {"sender": sender, "message_count": count}
        for sender, count in sender_counts.most_common(20)
    ]
    high_frequency_threshold = max(5, int((len(normalized_messages) or 1) * 0.05))
    high_frequency_users = [
        {"sender": sender, "message_count": count}
        for sender, count in sender_counts.most_common()
        if count >= high_frequency_threshold
    ]

    result = {
        "metadata": {
            "chat_id": chat_id,
            "chat_name": chat_name or chat_id,
            "source_file": source_file,
            "generated_at": now.isoformat(),
            "message_count": len(normalized_messages),
            "participant_count": len(sender_counts),
            "date_range": {
                "start": start_timestamp.isoformat() if start_timestamp else None,
                "end": end_timestamp.isoformat() if end_timestamp else None,
            },
        },
        "basic_stats": {
            "total_messages": len(normalized_messages),
            "total_users": len(sender_counts),
            "active_users": len(sender_counts),
            "media_messages": _count_type(normalized_messages, "media"),
            "deleted_messages": _count_type(normalized_messages, "deleted"),
            "system_messages": _count_type(normalized_messages, "system"),
            "text_messages": _count_type(normalized_messages, "text"),
            "average_messages_per_day": round(len(normalized_messages) / active_days, 2),
        },
        "user_activity": {
            "top_senders": top_senders,
            "active_users": [{"sender": sender, "message_count": count} for sender, count in sender_counts.items()],
            "high_frequency_users": high_frequency_users,
            "first_time_senders": _first_time_senders(normalized_messages),
            "user_message_counts": dict(sender_counts),
        },
        "daily_message_trend": daily_message_trend,
        "hourly_activity_distribution": hourly_activity_distribution,
        "complaint_analysis": complaint_bundle["complaint_analysis"],
        "risk_analysis": complaint_bundle["risk_analysis"],
        "product_feedback": complaint_bundle["product_feedback"],
        "ai_insights": complaint_bundle["ai_insights"],
        "chart_data": {
            "daily_message_trend": daily_message_trend,
            "hourly_activity_distribution": hourly_activity_distribution,
            "top_senders": top_senders,
            "complaint_category_distribution": complaint_bundle["chart_data"]["complaint_category_distribution"],
            "top_complaint_keywords": complaint_bundle["chart_data"]["top_complaint_keywords"],
            "sentiment_trend": complaint_bundle["chart_data"]["sentiment_trend"],
            "risk_message_trend": complaint_bundle["chart_data"]["risk_message_trend"],
        },
        "follow_up_users": complaint_bundle["follow_up_users"],
        "representative_messages": _representative_messages(normalized_messages, sender_counts),
        "export_metadata": {
            "schema_version": ANALYSIS_RESULT_SCHEMA_VERSION,
            "generated_by": "ai-whatsapp-insight-platform",
            "source_message_schema_version": SOURCE_MESSAGE_SCHEMA_VERSION,
            "export_ready": True,
            "warnings": [],
        },
    }
    return result


def save_analysis_result(analysis_result: dict, *, output_dir: Path = ANALYSIS_RESULTS_DIR) -> Path:
    chat_id = analysis_result.get("metadata", {}).get("chat_id") or "unknown"
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{_safe_chat_id(chat_id)}.json"
    path.write_text(json.dumps(analysis_result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_analysis_result(chat_id: str, *, output_dir: Path = ANALYSIS_RESULTS_DIR) -> dict:
    path = analysis_result_path(chat_id, output_dir=output_dir)
    if not path.exists():
        raise FileNotFoundError(path)
    return json.loads(path.read_text(encoding="utf-8"))


def analysis_result_path(chat_id: str, *, output_dir: Path = ANALYSIS_RESULTS_DIR) -> Path:
    return output_dir / f"{_safe_chat_id(chat_id)}.json"


def delete_analysis_result(chat_id: str, *, output_dir: Path = ANALYSIS_RESULTS_DIR) -> None:
    path = analysis_result_path(chat_id, output_dir=output_dir)
    if path.exists():
        path.unlink()


def _message_to_schema_dict(message: Any) -> dict:
    timestamp = _field(message, "timestamp")
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp)
    if not isinstance(timestamp, datetime):
        timestamp = datetime.utcnow()
    text = _field(message, "text")
    if text is None:
        text = _field(message, "content") or ""
    message_type = _field(message, "message_type") or "unknown"
    return {
        "message_id": str(_field(message, "message_id") or _field(message, "id") or ""),
        "chat_id": str(_field(message, "chat_id") or _field(message, "import_id") or "unknown"),
        "timestamp": timestamp,
        "sender": str(_field(message, "sender") or "unknown"),
        "text": str(text),
        "message_type": str(message_type),
        "has_media": bool(_field(message, "has_media")),
        "media_type": _field(message, "media_type"),
        "reply_to": _field(message, "reply_to"),
        "language": _field(message, "language") or "unknown",
        "source_file": _field(message, "source_file") or "unknown",
        "raw_line": _field(message, "raw_line") or str(text),
        "created_at": _field(message, "created_at"),
    }


def _field(message: Any, key: str) -> Any:
    if isinstance(message, dict):
        return message.get(key)
    return getattr(message, key, None)


def _first_value(messages: list[dict], key: str) -> str:
    for message in messages:
        value = message.get(key)
        if value:
            return str(value)
    return ""


def _count_type(messages: list[dict], message_type: str) -> int:
    return sum(1 for message in messages if message["message_type"] == message_type)


def _daily_message_trend(
    messages: list[dict],
    *,
    complaint_message_ids: set[str] | None = None,
    risk_message_ids: set[str] | None = None,
) -> list[dict]:
    complaint_ids = complaint_message_ids or set()
    risk_ids = risk_message_ids or set()
    grouped: dict[date, dict] = {}
    for message in messages:
        day = message["timestamp"].date()
        grouped.setdefault(day, {"message_count": 0, "users": set(), "complaint_count": 0, "risk_count": 0})
        grouped[day]["message_count"] += 1
        if message["message_id"] in complaint_ids:
            grouped[day]["complaint_count"] += 1
        if message["message_id"] in risk_ids:
            grouped[day]["risk_count"] += 1
        if message["sender"] not in {"system", "unknown", ""}:
            grouped[day]["users"].add(message["sender"])
    return [
        {
            "date": day.isoformat(),
            "message_count": values["message_count"],
            "user_count": len(values["users"]),
            "complaint_count": values["complaint_count"],
            "risk_count": values["risk_count"],
        }
        for day, values in sorted(grouped.items())
    ]


def _hourly_activity_distribution(messages: list[dict]) -> list[dict]:
    counts = Counter(message["timestamp"].hour for message in messages)
    return [{"hour": hour, "message_count": counts.get(hour, 0)} for hour in range(24)]


def _first_time_senders(messages: list[dict]) -> list[dict]:
    first_seen = {}
    for message in messages:
        sender = message["sender"]
        if sender in {"system", "unknown", ""} or sender in first_seen:
            continue
        first_seen[sender] = message["timestamp"].isoformat()
    return [{"sender": sender, "first_message_at": timestamp} for sender, timestamp in first_seen.items()]


def _representative_messages(messages: list[dict], sender_counts: Counter) -> list[dict]:
    selected: dict[str, dict] = {}

    daily_messages: dict[date, list[dict]] = defaultdict(list)
    for message in messages:
        daily_messages[message["timestamp"].date()].append(message)
    for day_messages in daily_messages.values():
        for message in day_messages[:3]:
            _add_representative(selected, message, "daily_peak_message")

    high_frequency_senders = {sender for sender, _count in sender_counts.most_common(5)}
    for message in messages:
        if message["sender"] in high_frequency_senders:
            _add_representative(selected, message, "high_frequency_user_message")
        if len(selected) >= 50:
            break

    for message in messages:
        lowered = message["text"].lower()
        if any(keyword in lowered for keyword in HELP_KEYWORDS):
            _add_representative(selected, message, "help_or_question_message")
        if len(selected) >= 50:
            break

    return list(selected.values())[:50]


def _add_representative(selected: dict[str, dict], message: dict, reason: str) -> None:
    if len(selected) >= 50:
        return
    message_id = message["message_id"]
    if not message_id or message_id in selected:
        return
    selected[message_id] = {
        "message_id": message_id,
        "timestamp": message["timestamp"].isoformat(),
        "sender": message["sender"],
        "text": message["text"],
        "reason": reason,
    }


def _safe_chat_id(chat_id: str) -> str:
    safe = "".join(char if char.isalnum() or char in {"_", "-"} else "_" for char in str(chat_id))
    return safe or "unknown"
