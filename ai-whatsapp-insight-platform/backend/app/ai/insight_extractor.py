from typing import Any

from .abstraction import abstract_items, semantic_themes_from_text
from .openrouter_client import OpenRouterClient
from .prompts import insight_prompt


async def extract_insights(summary_text: str, client: OpenRouterClient | None = None) -> dict[str, Any]:
    if client and client.enabled:
        try:
            return _normalize(await client.generate_json(insight_prompt(summary_text)), summary_text)
        except Exception:
            pass
    themes = semantic_themes_from_text(summary_text)
    risk_themes = [theme for theme in themes if theme["category"] in {"risk", "payment", "access", "bug"}]
    opportunity_themes = [theme for theme in themes if theme["category"] in {"support", "trade", "general"}]
    return {
        "opportunity_insights": [theme["summary"] for theme in opportunity_themes[:8]],
        "risk_insights": [theme["summary"] for theme in risk_themes[:8]],
        "critical_events": [theme["summary"] for theme in themes[:8]],
        "recommendations": _recommendations(themes),
        "valuable_messages": [theme["summary"] for theme in opportunity_themes[:8]],
        "risk_messages": [theme["summary"] for theme in risk_themes[:8]],
    }


def _normalize(data: dict[str, Any], summary_text: str) -> dict[str, Any]:
    themes = semantic_themes_from_text(summary_text)
    opportunity = abstract_items(data.get("opportunity_insights") or data.get("valuable_messages") or [])
    risk = abstract_items(data.get("risk_insights") or data.get("risk_messages") or [])
    events = abstract_items(data.get("critical_events") or [])
    recommendations = [str(item) for item in (data.get("recommendations") or []) if str(item).strip()]
    if not opportunity:
        opportunity = [theme["summary"] for theme in themes if theme["category"] in {"support", "trade", "general"}][:8]
    if not risk:
        risk = [theme["summary"] for theme in themes if theme["category"] in {"risk", "payment", "access", "bug"}][:8]
    if not events:
        events = [theme["summary"] for theme in themes[:8]]
    if not recommendations:
        recommendations = _recommendations(themes)
    return {
        "opportunity_insights": opportunity,
        "risk_insights": risk,
        "critical_events": events,
        "recommendations": recommendations,
        "valuable_messages": opportunity,
        "risk_messages": risk,
    }


def _recommendations(themes: list[dict[str, Any]]) -> list[str]:
    actions = []
    categories = {theme["category"] for theme in themes}
    if "bug" in categories:
        actions.append("将稳定性与报错类反馈拆成可追踪工单，并按影响人数排序处理。")
    if "payment" in categories:
        actions.append("为支付、退款和续费问题建立单独闭环，优先确认状态、责任方和截止时间。")
    if "risk" in categories:
        actions.append("对风险、欺诈或秩序问题做人工复核，并保留可审计处理记录。")
    if "support" in categories:
        actions.append("优化客服响应节奏，标记长时间未闭环的问题并二次跟进。")
    if not actions:
        actions.append("继续观察高频主题变化，把重复出现的诉求沉淀为运营或产品待办。")
    return actions
