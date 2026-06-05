from typing import Any

from .embeddings import LocalEmbeddingIndex
from .openrouter_client import OpenRouterClient


async def answer_question(question: str, report: dict[str, Any], index: LocalEmbeddingIndex, client: OpenRouterClient | None = None) -> dict[str, Any]:
    evidence = index.search(question, limit=8)
    prompt = (
        "你是聊天报告问答助手。请基于报告和检索来源摘要回答用户问题。"
        "禁止直接复制聊天原文，只能输出抽象解释、判断依据和下一步建议。统一使用中文。"
        f"\n问题：{question}"
        f"\n报告：{report.get('report_markdown','')[:8000]}"
        f"\n检索来源摘要：{evidence}"
    )
    if client and client.enabled:
        try:
            answer = await client.generate_text(prompt)
            return {"answer": answer, "citations": evidence, "retrieval_backend": index.backend}
        except Exception:
            pass
    return {"answer": _fallback_answer(question, evidence), "citations": evidence, "retrieval_backend": index.backend}


def _fallback_answer(question: str, evidence: list[dict[str, Any]]) -> str:
    if evidence:
        themes = "；".join(item.get("content", "") for item in evidence[:3])
        return f"根据当前报告和检索摘要，这个问题主要关联到：{themes} 建议结合报告中的语义主题、风险等级和行动建议一起判断。"
    return "当前没有找到足够相关的检索来源。可以先运行 AI 分析，或把问题描述得更具体一些。"
