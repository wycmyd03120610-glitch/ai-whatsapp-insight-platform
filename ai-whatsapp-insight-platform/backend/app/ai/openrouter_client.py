import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

from .settings import openrouter_api_key, openrouter_base_url, openrouter_models


@dataclass
class AIUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class OpenRouterClient:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        models: list[str] | None = None,
        timeout: float = 45,
        retries: int = 2,
        min_interval_seconds: float = 1.2,
    ) -> None:
        self.api_key = api_key if api_key is not None else openrouter_api_key()
        self.base_url = (base_url or openrouter_base_url()).rstrip("/")
        self.models = models or openrouter_models()
        self.timeout = timeout
        self.retries = retries
        self.min_interval_seconds = min_interval_seconds
        self._last_request_at = 0.0
        self.usage = AIUsage()

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    async def generate_json(self, prompt: str, *, schema_hint: dict | None = None) -> dict[str, Any]:
        if not self.enabled:
            raise RuntimeError("OPENROUTER_API_KEY is not configured")
        content = await self.generate_text(prompt, json_mode=True, schema_hint=schema_hint)
        return _extract_json_object(content)

    async def generate_text(self, prompt: str, *, json_mode: bool = False, schema_hint: dict | None = None) -> str:
        if not self.enabled:
            raise RuntimeError("OPENROUTER_API_KEY is not configured")
        last_error: Exception | None = None
        for model in self.models:
            for attempt in range(self.retries + 1):
                try:
                    await self._respect_rate_limit()
                    payload: dict[str, Any] = {
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    }
                    if json_mode:
                        payload["response_format"] = {"type": "json_object"}
                    if schema_hint:
                        payload["extra_body"] = {"schema_hint": schema_hint}
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        response = await client.post(
                            f"{self.base_url}/chat/completions",
                            headers={
                                "Authorization": f"Bearer {self.api_key}",
                                "Content-Type": "application/json",
                                "HTTP-Referer": "http://localhost:5179",
                                "X-Title": "AI WhatsApp Insight Platform",
                            },
                            json=payload,
                        )
                    response.raise_for_status()
                    data = response.json()
                    usage = data.get("usage") or {}
                    self.usage.prompt_tokens += int(usage.get("prompt_tokens") or 0)
                    self.usage.completion_tokens += int(usage.get("completion_tokens") or 0)
                    self.usage.total_tokens += int(usage.get("total_tokens") or 0)
                    return data["choices"][0]["message"]["content"]
                except Exception as exc:
                    last_error = exc
                    if attempt < self.retries:
                        await asyncio.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"OpenRouter generation failed: {last_error}") from last_error

    async def stream_text(self, prompt: str):
        raise NotImplementedError("streaming response reserved for a future release")

    async def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.min_interval_seconds:
            await asyncio.sleep(self.min_interval_seconds - elapsed)
        self._last_request_at = time.monotonic()


def _extract_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"data": parsed}
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise
