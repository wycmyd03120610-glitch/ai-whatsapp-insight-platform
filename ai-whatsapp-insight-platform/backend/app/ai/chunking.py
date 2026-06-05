import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable

EMOJI_SPAM_RE = re.compile(r"^[\W_]{4,}$", re.UNICODE)
LAUGH_RE = re.compile(r"(ha|haha|哈哈|kkkk|jeje|xd|lol){3,}", re.IGNORECASE)
SYSTEM_SENDERS = {"system", "unknown", ""}


@dataclass
class CleanMessage:
    id: int
    timestamp: datetime
    sender: str
    content: str


@dataclass
class MessageChunk:
    index: int
    messages: list[CleanMessage]
    token_estimate: int
    cache_key: str

    @property
    def text(self) -> str:
        return "\n".join(f"[{m.timestamp.isoformat(sep=' ')}] {m.sender}: {m.content}" for m in self.messages)


def clean_messages(messages: Iterable[Any]) -> list[CleanMessage]:
    cleaned: list[CleanMessage] = []
    for message in messages:
        message_type = str(_field(message, "message_type") or "")
        sender = str(_field(message, "sender") or "")
        content = str(_field(message, "content") or _field(message, "text") or "").strip()
        if message_type == "system" or sender.lower() in SYSTEM_SENDERS or not content:
            continue
        compact = re.sub(r"\s+", "", content)
        if EMOJI_SPAM_RE.match(compact) or LAUGH_RE.fullmatch(compact):
            continue
        cleaned.append(
            CleanMessage(
                id=int(_field(message, "id") or 0),
                timestamp=_field(message, "timestamp") or datetime.utcnow(),
                sender=sender,
                content=content,
            )
        )
    return cleaned


def chunk_messages(messages: Iterable[Any], *, min_tokens: int = 3000, max_tokens: int = 5000) -> list[MessageChunk]:
    chunks: list[MessageChunk] = []
    current: list[CleanMessage] = []
    current_tokens = 0
    for message in clean_messages(messages):
        estimate = estimate_tokens(message.content) + estimate_tokens(message.sender) + 8
        if current and current_tokens + estimate > max_tokens and current_tokens >= min_tokens:
            chunks.append(_make_chunk(len(chunks), current, current_tokens))
            current = []
            current_tokens = 0
        current.append(message)
        current_tokens += estimate
    if current:
        chunks.append(_make_chunk(len(chunks), current, current_tokens))
    return chunks


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _make_chunk(index: int, messages: list[CleanMessage], token_estimate: int) -> MessageChunk:
    digest = hashlib.sha256("\n".join(f"{m.id}:{m.content}" for m in messages).encode("utf-8")).hexdigest()
    return MessageChunk(index=index, messages=messages, token_estimate=token_estimate, cache_key=digest)


def _field(message: Any, key: str) -> Any:
    return message.get(key) if isinstance(message, dict) else getattr(message, key, None)

