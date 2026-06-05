import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from ..models import AIAnalysisResult, ChatEmbedding
from .embeddings import build_local_index
from .insight_extractor import extract_insights
from .keyword_extractor import extract_keywords
from .language_detector import language_distribution
from .module_planner import plan_modules
from .openrouter_client import OpenRouterClient
from .report_generator import generate_report
from .scene_detector import detect_scene
from .sentiment_analyzer import analyze_sentiment
from .summarizer import summarize_messages

AI_PIPELINE_VERSION = "ai_native_v2_abstract"


async def run_ai_analysis(import_id: int, messages: list[Any], db: Session, *, force: bool = False) -> AIAnalysisResult:
    existing = (
        db.query(AIAnalysisResult)
        .filter(AIAnalysisResult.upload_id == import_id)
        .order_by(AIAnalysisResult.created_at.desc())
        .first()
    )
    if existing and not force:
        return existing
    db.rollback()

    client = OpenRouterClient()
    summary = await summarize_messages(messages, db, import_id, client)
    summary_text = summary["summary_text"]
    scene = await detect_scene(summary_text, client)
    modules = await plan_modules(scene, summary_text, client)
    keywords = await extract_keywords(summary_text, client)
    sentiment = await analyze_sentiment(summary_text, client)
    insights = await extract_insights(summary_text, client)
    languages = language_distribution([getattr(message, "content", "") for message in messages[:5000]])
    metrics = {
        "theme_count": len(keywords.get("semantic_themes") or keywords.get("important_topics") or []),
        "risk_count": len(insights.get("risk_insights") or insights.get("risk_messages") or []),
        "bug_count": len(keywords.get("bugs") or []),
        "request_count": len(keywords.get("requests") or []),
        "module_count": len(modules.get("modules") or []),
        "language_count": len([value for value in languages.values() if value]),
    }
    payload = {
        "version": AI_PIPELINE_VERSION,
        "generated_at": datetime.utcnow().isoformat(),
        "ai_enabled": client.enabled,
        "summary": summary,
        "scene": scene,
        "modules": modules,
        "keywords": keywords,
        "sentiment": sentiment,
        "insights": insights,
        "metrics": metrics,
        "language_distribution": languages,
        "token_usage": client.usage.__dict__,
    }
    report_markdown = await generate_report(payload, client)
    result = AIAnalysisResult(
        upload_id=import_id,
        scene=scene.get("scene", "unknown"),
        modules_json=json.dumps(modules, ensure_ascii=False),
        keywords_json=json.dumps(keywords, ensure_ascii=False),
        sentiment_json=json.dumps(sentiment, ensure_ascii=False),
        insights_json=json.dumps({**insights, "language_distribution": languages, "summary": summary, "metrics": metrics}, ensure_ascii=False),
        report_markdown=report_markdown,
    )
    db.add(result)
    db.query(ChatEmbedding).filter(ChatEmbedding.upload_id == import_id).delete(synchronize_session=False)
    db.add(ChatEmbedding(upload_id=import_id, index_json=build_local_index(messages).to_json()))
    db.commit()
    db.refresh(result)
    return result


def ai_result_to_dict(result: AIAnalysisResult | None) -> dict[str, Any] | None:
    if not result:
        return None
    return {
        "id": result.id,
        "upload_id": result.upload_id,
        "scene": result.scene,
        "modules": json.loads(result.modules_json or "{}"),
        "keywords": json.loads(result.keywords_json or "{}"),
        "sentiment": json.loads(result.sentiment_json or "{}"),
        "insights": json.loads(result.insights_json or "{}"),
        "report_markdown": result.report_markdown,
        "created_at": result.created_at.isoformat() if result.created_at else None,
    }
