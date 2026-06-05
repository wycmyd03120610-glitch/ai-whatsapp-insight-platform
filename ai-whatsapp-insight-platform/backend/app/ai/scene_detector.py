from typing import Any

from .openrouter_client import OpenRouterClient
from .prompts import scene_prompt

SCENE_KEYWORDS = {
    "customer_support": ("support", "help", "issue", "problem", "refund", "ticket", "destek", "sorun"),
    "gaming_guild": ("guild", "raid", "game", "server", "level", "boss", "clan", "gb", "gold"),
    "work_group": ("meeting", "deadline", "project", "task", "client", "report"),
    "ecommerce_support": ("order", "shipping", "delivery", "payment", "refund", "price"),
    "risk_group": ("scam", "fraud", "abuse", "threat", "spam", "ban"),
    "community_operations": ("event", "announcement", "admin", "moderator", "community"),
    "friendship_chat": ("birthday", "family", "friend", "coffee", "weekend"),
}


async def detect_scene(summary_text: str, client: OpenRouterClient | None = None) -> dict[str, Any]:
    if client and client.enabled:
        try:
            return _normalize(await client.generate_json(scene_prompt(summary_text)))
        except Exception:
            pass
    lowered = summary_text.lower()
    scores = {scene: sum(lowered.count(word) for word in words) for scene, words in SCENE_KEYWORDS.items()}
    scene, score = max(scores.items(), key=lambda item: item[1]) if scores else ("unknown", 0)
    if score <= 0:
        scene = "social_group" if len(summary_text) > 200 else "unknown"
    return {
        "scene": scene,
        "confidence": min(0.85, 0.35 + score * 0.08) if score else 0.35,
        "reasons": ["基于关键词和聊天结构的本地降级识别"],
        "main_topics": [],
    }


def _normalize(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "scene": str(data.get("scene") or "unknown"),
        "confidence": float(data.get("confidence") or 0),
        "reasons": data.get("reasons") if isinstance(data.get("reasons"), list) else [],
        "main_topics": data.get("main_topics") if isinstance(data.get("main_topics"), list) else [],
    }

