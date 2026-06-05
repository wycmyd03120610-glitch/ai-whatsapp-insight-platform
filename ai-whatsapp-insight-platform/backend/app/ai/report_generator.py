from typing import Any

from .openrouter_client import OpenRouterClient
from .prompts import final_report_prompt


async def generate_report(payload: dict[str, Any], client: OpenRouterClient | None = None) -> str:
    if client and client.enabled:
        try:
            return await client.generate_text(final_report_prompt(payload))
        except Exception:
            pass
    scene = payload.get("scene", {})
    themes = payload.get("keywords", {}).get("semantic_themes") or []
    sentiment = payload.get("sentiment", {})
    insights = payload.get("insights", {})
    modules = payload.get("modules", {}).get("modules", [])
    metrics = payload.get("metrics", {})
    lines = [
        "# AI 智能聊天分析报告",
        "",
        "## 总体判断",
        _paragraph(insights.get("critical_events"), "当前聊天已经完成抽象分析，未发现足够明确的关键事件。"),
        "",
        "## 场景识别",
        f"系统判断该聊天更接近「{scene.get('scene', 'unknown')}」场景，置信度为 {scene.get('confidence', 0)}。"
        f"{_sentence_list(scene.get('reasons'))}",
        "",
        "## 语义主题",
        _theme_lines(themes),
        "",
        "## 关键指标",
        _metric_lines(metrics),
        "",
        "## 情绪与风险",
        f"情绪结构为：正向 {sentiment.get('positive', 0)}，中性 {sentiment.get('neutral', 0)}，负向 {sentiment.get('negative', 0)}。"
        f" 当前风险等级为「{sentiment.get('risk_level', 'unknown')}」。",
        _paragraph(insights.get("risk_insights") or insights.get("risk_messages"), "暂未识别到需要单独升级的风险主题。"),
        "",
        "## 问题、BUG 与投诉归纳",
        _paragraph(payload.get("keywords", {}).get("issues"), "暂未识别到稳定的高频问题簇。"),
        _paragraph(payload.get("keywords", {}).get("bugs"), "暂未识别到稳定的 BUG 主题。"),
        "",
        "## 动态模块分析",
        _module_lines(modules),
        "",
        "## 行动建议",
        _bullet(insights.get("recommendations") or ["持续监控语义主题变化，并把重复出现的问题沉淀为可追踪待办。"]),
    ]
    return "\n".join(lines)


def _paragraph(items: Any, empty: str) -> str:
    values = [str(item) for item in (items or []) if str(item).strip()]
    if not values:
        return empty
    return " ".join(values[:5])


def _bullet(items: Any) -> str:
    values = [str(item) for item in (items or []) if str(item).strip()]
    return "\n".join(f"- {item}" for item in values[:8]) if values else "- 暂无明确建议"


def _theme_lines(themes: list[dict[str, Any]]) -> str:
    if not themes:
        return "暂未形成稳定语义主题。"
    return "\n".join(f"- {item.get('theme')}: {item.get('summary')} 权重 {item.get('weight', 1)}。" for item in themes[:10])


def _metric_lines(metrics: dict[str, Any]) -> str:
    if not metrics:
        return "暂无可展示指标。"
    labels = {
        "theme_count": "语义主题数",
        "risk_count": "风险洞察数",
        "bug_count": "BUG 主题数",
        "request_count": "诉求主题数",
        "module_count": "动态模块数",
        "language_count": "语言数量",
    }
    return "\n".join(f"- {labels.get(key, key)}：{value}" for key, value in metrics.items())


def _module_lines(modules: list[dict[str, Any]]) -> str:
    if not modules:
        return "当前场景未规划动态模块。"
    return "\n".join(f"- {module.get('type')}: {module.get('responsibility', '展示专项分析。')}" for module in modules)


def _sentence_list(items: Any) -> str:
    values = [str(item) for item in (items or []) if str(item).strip()]
    return " 判断依据包括：" + "；".join(values[:3]) + "。" if values else ""
