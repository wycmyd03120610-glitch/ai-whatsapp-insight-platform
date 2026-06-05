from typing import Any

from .openrouter_client import OpenRouterClient
from .prompts import MODULE_TYPES, module_planner_prompt

RESPONSIBILITIES = {
    "semantic_theme_analysis": "把高频词升级为语义主题，说明主题含义、强度和行动价值。",
    "metrics_dashboard": "提供消息量、主题量、风险量、情绪占比等可比较指标。",
    "sentiment_analysis": "分析整体情绪结构、负面集中度和风险等级。",
    "bug_analysis": "归纳故障、报错、失败等产品稳定性问题。",
    "complaint_analysis": "归纳投诉、退款、等待、未解决等服务问题。",
    "risk_detection": "识别欺诈、滥用、秩序、封禁、舆情等风险。",
    "spam_detection": "识别重复刷屏、广告和低价值噪音。",
    "language_distribution": "展示多语言占比和主要沟通语言。",
    "timeline_analysis": "说明问题、情绪和活跃度随时间的变化。",
    "user_clusters": "按行为类型概括用户群，不输出隐私化画像细节。",
    "suggestion_analysis": "沉淀用户建议、需求和产品机会。",
    "ai_recommendations": "给出可执行的优先级、处理路径和复盘建议。",
    "active_users": "识别活跃成员结构和贡献集中度。",
    "core_users": "概括核心用户角色和运营价值。",
}


async def plan_modules(scene: dict[str, Any], summary_text: str, client: OpenRouterClient | None = None) -> dict[str, Any]:
    if client and client.enabled:
        try:
            return _normalize(await client.generate_json(module_planner_prompt(scene, summary_text)))
        except Exception:
            pass
    scene_name = scene.get("scene")
    modules = [
        {"type": "metrics_dashboard", "priority": 1},
        {"type": "semantic_theme_analysis", "priority": 2},
        {"type": "sentiment_analysis", "priority": 6},
        {"type": "ai_recommendations", "priority": 10},
    ]
    if scene_name in {"customer_support", "ecommerce_support"}:
        modules += [{"type": "complaint_analysis", "priority": 3}, {"type": "bug_analysis", "priority": 4}, {"type": "timeline_analysis", "priority": 7}]
    elif scene_name in {"risk_group", "community_operations"}:
        modules += [{"type": "risk_detection", "priority": 3}, {"type": "spam_detection", "priority": 4}, {"type": "user_clusters", "priority": 7}]
    elif scene_name in {"gaming_guild", "social_group", "work_group"}:
        modules += [{"type": "active_users", "priority": 3}, {"type": "core_users", "priority": 4}, {"type": "suggestion_analysis", "priority": 7}]
    else:
        modules += [{"type": "language_distribution", "priority": 5}, {"type": "timeline_analysis", "priority": 7}]
    if any(term in summary_text for term in ("风险", "退款", "欺诈", "risk", "refund", "scam")):
        modules.append({"type": "risk_detection", "priority": 5})
    return _normalize({"modules": modules})


def _normalize(data: dict[str, Any]) -> dict[str, Any]:
    seen = set()
    modules = []
    for item in data.get("modules") or []:
        module_type = item.get("type") if isinstance(item, dict) else str(item)
        if module_type not in MODULE_TYPES or module_type in seen:
            continue
        seen.add(module_type)
        priority = int(item.get("priority") or len(modules) + 1) if isinstance(item, dict) else len(modules) + 1
        modules.append({"type": module_type, "priority": priority, "responsibility": RESPONSIBILITIES.get(module_type, "展示该场景下的专项分析。")})
    modules.sort(key=lambda item: item["priority"])
    return {"modules": modules}
