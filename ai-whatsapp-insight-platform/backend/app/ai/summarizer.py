from typing import Any

from sqlalchemy.orm import Session

from .abstraction import abstract_items, abstract_message, semantic_themes_from_text
from .ai_cache import get_cache, set_cache
from .chunking import MessageChunk, chunk_messages
from .openrouter_client import OpenRouterClient
from .prompts import chunk_summary_prompt


async def summarize_messages(messages: list[Any], db: Session, import_id: int, client: OpenRouterClient | None = None) -> dict[str, Any]:
    chunks = chunk_messages(messages)
    summaries = []
    for chunk in chunks:
        summaries.append(await summarize_chunk(chunk, db, import_id, client))
    global_summary = "\n".join(_summary_text(item) for item in summaries)
    return {
        "chunks": [
            {"index": chunk.index, "message_count": len(chunk.messages), "token_estimate": chunk.token_estimate, "cache_key": chunk.cache_key}
            for chunk in chunks
        ],
        "chunk_summaries": summaries,
        "summary_text": global_summary,
    }


async def summarize_chunk(chunk: MessageChunk, db: Session, import_id: int, client: OpenRouterClient | None = None) -> dict[str, Any]:
    cache_key = f"ai_chunk_summary_v2_abstract:{chunk.cache_key}"
    cached = get_cache(db, import_id, cache_key)
    if cached:
        return cached
    if client and client.enabled:
        try:
            result = _normalize_summary(await client.generate_json(chunk_summary_prompt(chunk.text)))
            set_cache(db, import_id, cache_key, result)
            return result
        except Exception:
            pass
    result = _fallback_summary(chunk)
    set_cache(db, import_id, cache_key, result)
    return result


def _fallback_summary(chunk: MessageChunk) -> dict[str, Any]:
    notable = [m for m in chunk.messages if any(term in m.content.lower() for term in ("?", "problem", "issue", "bug", "error", "refund", "sorun", "hata", "投诉", "退款", "报错"))]
    abstracted = [abstract_message(m.content, sender=m.sender, timestamp=m.timestamp.isoformat(sep=" ") if m.timestamp else "") for m in notable[:20]]
    joined = "\n".join(m.content for m in chunk.messages[:300])
    return {
        "summary": f"该分块包含 {len(chunk.messages)} 条有效消息，识别到 {len(notable)} 条疑似问题、诉求或风险表达；以下结论均为抽象概括。",
        "semantic_themes": semantic_themes_from_text(joined),
        "issues": abstracted[:12],
        "bugs": [abstract_message(m.content, sender=m.sender) for m in notable if any(term in m.content.lower() for term in ("bug", "error", "hata", "报错", "错误"))][:10],
        "requests": [abstract_message(m.content, sender=m.sender) for m in notable if "?" in m.content or "please" in m.content.lower() or "请" in m.content][:10],
        "risks": [abstract_message(m.content, sender=m.sender) for m in notable if any(term in m.content.lower() for term in ("refund", "angry", "scam", "退款", "欺诈", "生气"))][:10],
        "critical_events": abstracted[:10],
    }


def _summary_text(item: dict[str, Any]) -> str:
    parts = [str(item.get("summary") or "")]
    for key in ("semantic_themes", "issues", "bugs", "requests", "risks", "critical_events"):
        values = item.get(key) or []
        if not values:
            continue
        if key == "semantic_themes":
            parts.append(f"{key}: " + " | ".join(str(value.get("summary") if isinstance(value, dict) else value) for value in values[:12]))
        else:
            parts.append(f"{key}: " + " | ".join(map(str, values[:12])))
    return "\n".join(parts)


def _normalize_summary(data: dict[str, Any]) -> dict[str, Any]:
    summary = str(data.get("summary") or "")
    themes = data.get("semantic_themes") if isinstance(data.get("semantic_themes"), list) else []
    if not themes:
        themes = semantic_themes_from_text(summary)
    return {
        "summary": summary,
        "semantic_themes": themes[:12],
        "issues": abstract_items(data.get("issues") or []),
        "bugs": abstract_items(data.get("bugs") or []),
        "requests": abstract_items(data.get("requests") or []),
        "risks": abstract_items(data.get("risks") or []),
        "critical_events": abstract_items(data.get("critical_events") or []),
    }
