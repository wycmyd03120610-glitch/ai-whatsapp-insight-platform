from collections import Counter
import re
from typing import Iterable


LANG_MARKERS = {
    "tr": ("bir", "ve", "icin", "için", "degil", "değil", "sorun", "yardim", "yardım", "merhaba"),
    "en": ("the", "and", "is", "not", "can", "help", "issue", "problem", "thanks"),
    "ru": ("и", "не", "что", "это", "как", "проблема", "спасибо"),
    "de": ("und", "nicht", "ist", "ich", "das", "problem", "bitte", "danke"),
    "pt": ("que", "não", "nao", "para", "com", "problema", "obrigado", "ajuda", "você"),
    "es": ("que", "no", "para", "con", "problema", "gracias", "ayuda", "hola", "usted"),
    "vi": ("không", "khong", "cảm", "cam", "ơn", "ban", "bạn", "vấn", "van", "đề", "de", "giúp", "giup", "xin"),
    "fil": ("hindi", "salamat", "problema", "tulong", "kumusta", "po", "opo", "kailangan"),
}

SCRIPT_RANGES = (
    ("ja", "\u3040", "\u30ff"),
    ("zh", "\u4e00", "\u9fff"),
    ("ar", "\u0600", "\u06ff"),
    ("th", "\u0e00", "\u0e7f"),
    ("ru", "\u0400", "\u04ff"),
)

DIACRITIC_HINTS = {
    "tr": "çğıöşü",
    "pt": "ãõ",
    "es": "áéíñóú¿¡",
    "vi": "ăâđêôơư",
}


def detect_language(text: str) -> str:
    if not text:
        return "unknown"
    scores = {lang: 0 for lang in LANG_MARKERS}
    lowered = text.lower()
    for lang, start, end in SCRIPT_RANGES:
        count = sum(start <= char <= end for char in text)
        if count:
            scores[lang] = scores.get(lang, 0) + count * 3
    words = set(re.findall(r"[\w\u00c0-\u024f]+", lowered, flags=re.UNICODE))
    for lang, markers in LANG_MARKERS.items():
        scores[lang] += sum(1 for marker in markers if marker in words)
    for lang, chars in DIACRITIC_HINTS.items():
        scores[lang] += sum(char in lowered for char in chars)
    best, score = max(scores.items(), key=lambda item: item[1])
    return best if score > 0 else "unknown"


def language_distribution(texts: Iterable[str]) -> dict[str, int]:
    return dict(Counter(detect_language(text) for text in texts))
