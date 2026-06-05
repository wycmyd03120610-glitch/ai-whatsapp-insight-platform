from typing import Any

from .openrouter_client import OpenRouterClient
from .prompts import sentiment_prompt

NEGATIVE = ("angry", "bad", "problem", "issue", "refund", "complaint", "not working", "sorun", "hata", "kötü", "ошибка", "problema")
POSITIVE = ("thanks", "thank", "great", "good", "solved", "perfect", "teşekkür", "danke", "obrigado", "спасибо")


async def analyze_sentiment(summary_text: str, client: OpenRouterClient | None = None) -> dict[str, Any]:
    if client and client.enabled:
        try:
            return _normalize(await client.generate_json(sentiment_prompt(summary_text)))
        except Exception:
            pass
    lowered = summary_text.lower()
    negative = sum(lowered.count(term) for term in NEGATIVE)
    positive = sum(lowered.count(term) for term in POSITIVE)
    neutral = max(1, len(summary_text.splitlines()) - positive - negative)
    risk_level = "high" if negative >= 10 else "medium" if negative >= 3 else "low"
    return {"positive": positive, "neutral": neutral, "negative": negative, "risk_level": risk_level, "emotion_trends": []}


def _normalize(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "positive": int(data.get("positive") or 0),
        "neutral": int(data.get("neutral") or 0),
        "negative": int(data.get("negative") or 0),
        "risk_level": str(data.get("risk_level") or "unknown"),
        "emotion_trends": data.get("emotion_trends") if isinstance(data.get("emotion_trends"), list) else [],
    }

