from typing import Any

from .abstraction import abstract_items, semantic_themes_from_text, topic_keywords
from .openrouter_client import OpenRouterClient
from .prompts import keyword_prompt


async def extract_keywords(summary_text: str, client: OpenRouterClient | None = None) -> dict[str, Any]:
    if client and client.enabled:
        try:
            return _normalize(await client.generate_json(keyword_prompt(summary_text)), summary_text)
        except Exception:
            pass
    themes = semantic_themes_from_text(summary_text)
    return {
        "keywords": [theme["theme"] for theme in themes],
        "semantic_themes": themes,
        "issues": [theme["summary"] for theme in themes if theme["category"] in {"bug", "payment", "access", "support"}],
        "requests": [theme["summary"] for theme in themes if theme["category"] in {"support", "trade"}],
        "bugs": [theme["summary"] for theme in themes if theme["category"] == "bug"],
        "important_topics": [theme["theme"] for theme in themes[:10]],
        "raw_terms": topic_keywords(summary_text),
    }


def _normalize(data: dict[str, Any], summary_text: str) -> dict[str, Any]:
    themes = data.get("semantic_themes") if isinstance(data.get("semantic_themes"), list) else []
    if not themes:
        themes = semantic_themes_from_text(summary_text)
    normalized_themes = []
    for index, item in enumerate(themes[:12], start=1):
        if isinstance(item, dict):
            normalized_themes.append(
                {
                    "theme": str(item.get("theme") or item.get("name") or f"语义主题 {index}"),
                    "category": str(item.get("category") or "general"),
                    "weight": int(item.get("weight") or item.get("count") or 1),
                    "summary": str(item.get("summary") or item.get("action_hint") or "该主题需要进一步跟进。"),
                    "action_hint": str(item.get("action_hint") or "根据该主题建立后续处理清单。"),
                }
            )
        else:
            normalized_themes.append({"theme": str(item), "category": "general", "weight": 1, "summary": str(item), "action_hint": "根据该主题建立后续处理清单。"})
    return {
        "keywords": [theme["theme"] for theme in normalized_themes],
        "semantic_themes": normalized_themes,
        "issues": abstract_items(data.get("issues") or []),
        "requests": abstract_items(data.get("requests") or []),
        "bugs": abstract_items(data.get("bugs") or []),
        "important_topics": [str(item) for item in (data.get("important_topics") or [theme["theme"] for theme in normalized_themes])[:10]],
        "raw_terms": topic_keywords(summary_text),
    }
