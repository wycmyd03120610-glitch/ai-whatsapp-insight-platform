import re
from collections import Counter
from typing import Iterable, Sequence

from .models import Message
from .stopwords import load_stopwords


TOKEN_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+|[\u4e00-\u9fff]+")
URL_RE = re.compile(r"https?://|www\.|chat\.whatsapp\.com|t\.me/|telegram\.me/", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\s().-]*){7,}\d(?!\w)")
PURE_NUMBER_RE = re.compile(r"^\d+$")
EMOJI_ONLY_RE = re.compile(r"^[\s\W\U0001F300-\U0001FAFF]+$")
SYSTEM_HINTS = (
    "joined using this group's invite link",
    "joined via an invite link",
    "joined this group",
    "left",
    "was added",
    "was removed",
    "changed the subject",
    "created this group",
    "已通过",
    "加入群组",
    "加入了群组",
    "退出群组",
    "移除了",
    "更改了群",
    "创建了群",
    "davet bağlantısı",
    "gruba katıldı",
    "ayrıldı",
)
STOP_WORDS = load_stopwords()


def clean_text_for_nlp(text: str) -> str:
    without_urls = URL_RE.sub(" ", text)
    without_phones = PHONE_RE.sub(" ", without_urls)
    return " ".join(without_phones.split())


def tokenize_text(text: str) -> list[str]:
    tokens: list[str] = []
    for token in TOKEN_RE.findall(clean_text_for_nlp(text).lower()):
        normalized = token.strip()
        if not normalized or normalized in STOP_WORDS:
            continue
        if PURE_NUMBER_RE.match(normalized):
            continue
        if _is_latin_token(normalized) and len(normalized) <= 1:
            continue
        tokens.append(normalized)
    return tokens


def extract_top_words(messages: Iterable[Message], limit: int = 10) -> list[dict[str, int | str]]:
    counter = Counter(token for message in filter_analyzable_messages(messages) for token in tokenize_text(message.content))
    return [{"word": word, "count": count} for word, count in counter.most_common(limit)]


def extract_top_words_from_texts(texts: Iterable[str], limit: int = 10) -> list[dict[str, int | str]]:
    counter = Counter(token for text in texts for token in tokenize_text(text))
    return [{"word": word, "count": count} for word, count in counter.most_common(limit)]


def extract_phrases(messages: Iterable[Message], limit: int = 12) -> list[dict[str, int | str]]:
    counter: Counter[str] = Counter()
    for message in filter_analyzable_messages(messages):
        tokens = tokenize_text(message.content)
        for size in (2, 3):
            if len(tokens) < size:
                continue
            for index in range(len(tokens) - size + 1):
                phrase_tokens = tokens[index : index + size]
                if len(set(phrase_tokens)) == 1:
                    continue
                counter[" ".join(phrase_tokens)] += 1
    return [{"phrase": phrase, "count": count} for phrase, count in counter.most_common(limit)]


def keyword_counter(messages: Iterable[Message]) -> Counter[str]:
    return Counter(token for message in filter_analyzable_messages(messages) for token in tokenize_text(message.content))


def top_keywords_for_texts(texts: Sequence[str], limit: int = 5) -> list[str]:
    counter = Counter(token for text in texts for token in tokenize_text(text))
    return [token for token, _ in counter.most_common(limit)]


def is_analyzable_message(message: Message) -> bool:
    if message.message_type == "system":
        return False
    content = clean_text_for_nlp(message.content)
    lowered = content.lower()
    if not content or URL_RE.search(message.content):
        return False
    if any(hint in lowered for hint in SYSTEM_HINTS):
        return False
    if EMOJI_ONLY_RE.match(content) and not TOKEN_RE.search(content):
        return False
    if not TOKEN_RE.search(content):
        return False
    return True


def filter_analyzable_messages(messages: Iterable[Message]) -> list[Message]:
    return [message for message in messages if is_analyzable_message(message)]


def _is_latin_token(token: str) -> bool:
    return token.encode("ascii", "ignore").decode("ascii") == token
