import json

PROMPT_VERSION = "ai_native_v2_abstract"

SYSTEM_JSON_ZH = (
    "你是多语言聊天洞察分析师。你可以理解中文、英文、土耳其语、俄语、葡萄牙语、西班牙语、阿拉伯语、越南语、菲律宾语、泰语、日语等聊天内容，"
    "但所有分析结论必须使用中文输出。禁止直接复制或长段引用聊天原文，必须输出抽象总结、语义主题、趋势和行动建议。"
    "除最终报告外，只返回合法 JSON。"
)

SCENE_CANDIDATES = [
    "customer_support",
    "gaming_guild",
    "work_group",
    "ecommerce_support",
    "social_group",
    "risk_group",
    "community_operations",
    "friendship_chat",
    "unknown",
]

MODULE_TYPES = [
    "semantic_theme_analysis",
    "sentiment_analysis",
    "bug_analysis",
    "complaint_analysis",
    "active_users",
    "core_users",
    "risk_detection",
    "spam_detection",
    "language_distribution",
    "timeline_analysis",
    "user_clusters",
    "suggestion_analysis",
    "metrics_dashboard",
    "ai_recommendations",
]


def chunk_summary_prompt(chunk_text: str) -> str:
    return f"""{SYSTEM_JSON_ZH}
请对以下聊天分块做抽象总结，禁止复制聊天原句。输出需保留：主题、问题类型、BUG 类型、诉求类型、风险类型、关键事件的自然语言概括。
返回 JSON：{{"summary":"","semantic_themes":[],"issues":[],"bugs":[],"requests":[],"risks":[],"critical_events":[]}}

聊天分块：
{chunk_text}
"""


def scene_prompt(summary_text: str) -> str:
    return f"""{SYSTEM_JSON_ZH}
请从候选场景中识别聊天场景：{", ".join(SCENE_CANDIDATES)}
返回 JSON：{{"scene":"","confidence":0.0,"reasons":[],"main_topics":[]}}

抽象摘要：
{summary_text}
"""


def module_planner_prompt(scene: dict, summary_text: str) -> str:
    return f"""{SYSTEM_JSON_ZH}
请根据场景和抽象摘要规划前端应展示的分析模块。每个模块必须有独立职责，模块必须随场景变化。
可选模块：{", ".join(MODULE_TYPES)}
返回 JSON：{{"modules":[{{"type":"","priority":1,"responsibility":""}}]}}

场景：
{json.dumps(scene, ensure_ascii=False)}

抽象摘要：
{summary_text}
"""


def keyword_prompt(summary_text: str) -> str:
    return f"""{SYSTEM_JSON_ZH}
请把“关键词”升级为“语义主题”。禁止返回聊天原句。每个主题要包含主题名、权重、自然语言总结和可行动含义。
返回 JSON：{{"semantic_themes":[{{"theme":"","category":"","weight":1,"summary":"","action_hint":""}}],"issues":[],"requests":[],"bugs":[],"important_topics":[]}}

抽象摘要：
{summary_text}
"""


def sentiment_prompt(summary_text: str) -> str:
    return f"""{SYSTEM_JSON_ZH}
请分析整体情绪、风险等级和趋势。禁止复制聊天原句。
返回 JSON：{{"positive":0,"neutral":0,"negative":0,"risk_level":"","emotion_trends":[]}}

抽象摘要：
{summary_text}
"""


def insight_prompt(summary_text: str) -> str:
    return f"""{SYSTEM_JSON_ZH}
请生成 AI 洞察，不要摘抄聊天。输出高价值洞察、风险洞察、关键事件与建议，全部使用自然语言抽象概括。
返回 JSON：{{"opportunity_insights":[],"risk_insights":[],"critical_events":[],"recommendations":[]}}

抽象摘要：
{summary_text}
"""


def final_report_prompt(payload: dict) -> str:
    return f"""{SYSTEM_JSON_ZH}
请生成中文 Markdown AI 智能分析报告。报告必须是自然语言，不要堆 JSON，不要直接复制聊天内容。
报告结构包含：总体判断、场景识别、语义主题、关键指标、情绪与风险、问题/BUG/投诉归纳、动态模块分析、行动建议。

结构化分析数据：
{json.dumps(payload, ensure_ascii=False)}
"""
