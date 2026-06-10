import csv
import hashlib
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional
from xml.etree import ElementTree


class ChatParseError(ValueError):
    pass


@dataclass
class ParsedMessage:
    timestamp: datetime
    sender: Optional[str]
    content: str
    message_type: str
    has_media: bool
    raw_line: str


@dataclass
class MessageParseStats:
    total_messages: int = 0
    parsed_messages: int = 0
    failed_lines: int = 0
    media_messages: int = 0
    system_messages: int = 0
    deleted_messages: int = 0
    unrecognized_time_messages: int = 0


@dataclass
class NormalizedImport:
    messages: list[dict]
    stats: MessageParseStats


ATTEMPTED_ENCODINGS = ("utf-8", "utf-8-sig", "utf-16", "latin-1")
MAX_ZIP_TEXT_BYTES = 100 * 1024 * 1024
MAX_PARSED_MESSAGES = 200_000

NEW_MESSAGE_RE = re.compile(
    r"""
    ^
    (?:\[)?
    (?P<datetime>
      \d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2}\s*
      (?:凌晨|早上|上午|中午|下午|晚上|夜间)?\s*
      \d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?
      |
      \d{1,2}[\/\-.]\d{1,2}(?:[\/\-.]\d{2,4})?\.?\s*,?\s*
      (?:凌晨|早上|上午|中午|下午|晚上|夜间)?\s*
      \d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?
    )
    (?:
      \]\s*
      |
      \s*[-–—]\s*
    )
    (?P<sender>[^:：]{1,80})
    [:：]\s*
    (?P<content>.*)
    $
    """,
    re.VERBOSE,
)

SYSTEM_MESSAGE_RE = re.compile(
    r"""
    ^
    (?:\[)?
    (?P<datetime>
      \d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2}\s*
      (?:凌晨|早上|上午|中午|下午|晚上|夜间)?\s*
      \d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?
      |
      \d{1,2}[\/\-.]\d{1,2}(?:[\/\-.]\d{2,4})?\.?\s*,?\s*
      (?:凌晨|早上|上午|中午|下午|晚上|夜间)?\s*
      \d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?
    )
    (?:
      \]\s*
      |
      \s*[-–—]\s*
    )
    (?P<content>.*)
    $
    """,
    re.VERBOSE,
)

DATETIME_RE = re.compile(
    r"""
    ^
    (?P<date>
      \d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2}
      |
      \d{1,2}[\/\-.]\d{1,2}(?:[\/\-.]\d{2,4})?\.?
    )
    \s*,?\s*
    (?P<period>凌晨|早上|上午|中午|下午|晚上|夜间)?
    \s*
    (?P<hour>\d{1,2})
    :
    (?P<minute>\d{2})
    (?:
      :
      (?P<second>\d{2})
    )?
    (?:
      \s*
      (?P<ampm>[APap][Mm])
    )?
    $
    """,
    re.VERBOSE,
)

SUPPORTED_FORMATS_DESCRIPTION = (
    "YYYY/M/D 中文时段H:mm - Name: Message；"
    "YYYY/M/D HH:mm - Name: Message；"
    "D/M/YYYY HH:mm - Name: Message；"
    "D/M HH:mm - Name: Message；"
    "[YYYY/M/D 中文时段H:mm] Name: Message；"
    "[D/M/YYYY, HH:mm] Name: Message"
)

MEDIA_MARKERS = (
    "<media omitted>",
    "image omitted",
    "video omitted",
    "audio omitted",
    "sticker omitted",
    "gif omitted",
)

DELETED_MARKERS = (
    "this message was deleted",
    "message deleted",
    "you deleted this message",
    "此消息已删除",
    "你已删除此消息",
)

MESSAGE_TYPES = {"text", "media", "system", "deleted", "unknown"}
MEDIA_TYPES = {"image", "video", "audio", "document", "sticker", "unknown", None}
REQUIRED_SCHEMA_FIELDS = ("message_id", "chat_id", "timestamp", "sender", "text", "message_type")


def decode_chat_file(data: bytes) -> str:
    if not data:
        raise ChatParseError("文件为空")
    for encoding in ATTEMPTED_ENCODINGS:
        try:
            text = data.decode(encoding)
            if text.strip():
                return text
        except UnicodeDecodeError:
            continue
    attempted = "、".join(ATTEMPTED_ENCODINGS)
    raise ChatParseError(f"编码无法识别，已尝试 {attempted}")


def parse_datetime(raw_datetime: str, default_year: Optional[int] = None) -> datetime:
    normalized = _normalize_datetime(raw_datetime)
    match = DATETIME_RE.match(normalized)
    if not match:
        raise ChatParseError(f"无法解析日期时间：{raw_datetime}")

    year, month, day = _parse_date_parts(match.group("date"), default_year)
    hour = _normalize_hour(
        int(match.group("hour")),
        period=match.group("period"),
        ampm=match.group("ampm"),
    )
    minute = int(match.group("minute"))
    second = int(match.group("second") or 0)

    try:
        return datetime(year, month, day, hour, minute, second)
    except ValueError as exc:
        raise ChatParseError(f"无法解析日期时间：{raw_datetime}") from exc


def parse_chat_text(
    text: str,
    default_year: Optional[int] = None,
    *,
    source_filename: Optional[str] = None,
    attempted_encodings: Iterable[str] = ATTEMPTED_ENCODINGS,
) -> List[ParsedMessage]:
    messages: List[ParsedMessage] = []
    for line in text.splitlines():
        message_match = NEW_MESSAGE_RE.match(line)
        if message_match:
            raw_datetime = message_match.group("datetime")
            timestamp = _parse_line_datetime(raw_datetime, line, default_year)
            sender = message_match.group("sender").strip()
            content = message_match.group("content").strip()
            has_media = _has_media(content)
            messages.append(
                ParsedMessage(
                    timestamp=timestamp,
                    sender=sender,
                    content=content,
                    message_type="media" if has_media else "text",
                    has_media=has_media,
                    raw_line=line,
                )
            )
            continue

        system_match = SYSTEM_MESSAGE_RE.match(line)
        if system_match:
            raw_datetime = system_match.group("datetime")
            timestamp = _parse_line_datetime(raw_datetime, line, default_year)
            content = system_match.group("content").strip()
            has_media = _has_media(content)
            messages.append(
                ParsedMessage(
                    timestamp=timestamp,
                    sender=None,
                    content=content,
                    message_type="media" if has_media else "system",
                    has_media=has_media,
                    raw_line=line,
                )
            )
            continue

        if line.strip() and messages:
            previous = messages[-1]
            previous.content = f"{previous.content}\n{line}"
            previous.raw_line = f"{previous.raw_line}\n{line}"

    if not messages:
        first_lines = "\n".join(text.splitlines()[:5]) or "<文件为空>"
        filename = source_filename or "<unknown>"
        encodings = "、".join(attempted_encodings)
        raise ChatParseError(
            "没有成功解析任何消息；"
            f"文件名：{filename}；"
            f"尝试的编码：{encodings}；"
            f"前 5 行原始文本：\n{first_lines}\n"
            f"当前支持的新消息格式：{SUPPORTED_FORMATS_DESCRIPTION}"
        )
    return messages


def parse_whatsapp_file(
    raw_data: bytes,
    filename: str,
    *,
    chat_id: str,
    default_year: Optional[int] = None,
    created_at: Optional[datetime] = None,
) -> NormalizedImport:
    suffix = f".{filename.rsplit('.', 1)[-1].lower()}" if "." in filename else ""
    source_file = filename or "unknown"
    parsed_messages: list[ParsedMessage] = []
    table_rows: list[dict] = []
    stats = MessageParseStats()

    if suffix == ".txt":
        parsed_messages = parse_chat_text(
            decode_chat_file(raw_data),
            default_year=default_year,
            source_filename=source_file,
        )
    elif suffix == ".zip":
        parsed_messages, source_file = _parse_zip_chat(raw_data, source_file, default_year)
    elif suffix == ".csv":
        table_rows = _read_csv_rows(raw_data)
    elif suffix == ".xlsx":
        table_rows = _read_xlsx_rows(raw_data)
    else:
        raise ChatParseError("Unsupported file format. Supported formats: .txt, .zip, .csv, .xlsx")

    if table_rows:
        _ensure_row_limit(len(table_rows))
        normalized = [
            validate_message_schema(
                _normalize_table_row(row, chat_id, source_file, index, default_year, created_at),
                fallback_index=index,
                chat_id=chat_id,
                source_file=source_file,
                created_at=created_at,
            )
            for index, row in enumerate(table_rows, start=1)
        ]
    else:
        _ensure_row_limit(len(parsed_messages))
        normalized = normalize_messages(
            parsed_messages,
            chat_id=chat_id,
            source_file=source_file,
            created_at=created_at,
        )

    _ensure_unique_message_ids(normalized, chat_id)
    _update_stats(stats, normalized)
    stats.total_messages = len(parsed_messages) if parsed_messages else len(table_rows)
    stats.parsed_messages = len(normalized)
    return NormalizedImport(messages=normalized, stats=stats)


def normalize_messages(
    messages: Iterable[ParsedMessage | dict],
    *,
    chat_id: str,
    source_file: str,
    created_at: Optional[datetime] = None,
) -> list[dict]:
    normalized: list[dict] = []
    for index, message in enumerate(messages, start=1):
        if isinstance(message, dict):
            candidate = dict(message)
        else:
            text = _clean_message_text(message.content)
            message_type = _message_type(text, message.message_type)
            candidate = {
                "chat_id": chat_id,
                "timestamp": message.timestamp,
                "sender": message.sender or "system",
                "text": text,
                "message_type": message_type,
                "has_media": message.has_media or message_type == "media",
                "media_type": _detect_media_type(text) if message.has_media or message_type == "media" else None,
                "reply_to": None,
                "language": _detect_language(text),
                "source_file": source_file,
                "raw_line": message.raw_line,
                "created_at": created_at or datetime.utcnow(),
            }
        normalized.append(
            validate_message_schema(
                candidate,
                fallback_index=index,
                chat_id=chat_id,
                source_file=source_file,
                created_at=created_at,
            )
        )
    return normalized


def validate_message_schema(
    message: dict,
    *,
    fallback_index: int = 1,
    chat_id: str = "unknown",
    source_file: str = "unknown",
    created_at: Optional[datetime] = None,
) -> dict:
    now = created_at or datetime.utcnow()
    normalized = dict(message)
    normalized["chat_id"] = str(normalized.get("chat_id") or chat_id or "unknown")
    normalized["timestamp"] = _coerce_timestamp(normalized.get("timestamp"), now)
    normalized["sender"] = str(normalized.get("sender") or "unknown").strip() or "unknown"
    normalized["text"] = _clean_message_text(str(normalized.get("text") or normalized.get("content") or ""))
    normalized["message_type"] = _message_type(normalized["text"], normalized.get("message_type"))
    normalized["has_media"] = bool(normalized.get("has_media")) or normalized["message_type"] == "media"
    normalized["media_type"] = _safe_media_type(normalized.get("media_type"), normalized["text"], normalized["has_media"])
    normalized["reply_to"] = normalized.get("reply_to") or None
    normalized["language"] = normalized.get("language") or _detect_language(normalized["text"])
    normalized["source_file"] = str(normalized.get("source_file") or source_file or "unknown")
    normalized["raw_line"] = str(normalized.get("raw_line") or normalized["text"])
    normalized["created_at"] = _coerce_timestamp(normalized.get("created_at"), now)
    normalized["message_id"] = str(normalized.get("message_id") or _build_message_id(normalized, fallback_index))
    return normalized


def _parse_zip_chat(raw_data: bytes, filename: str, default_year: Optional[int]) -> tuple[list[ParsedMessage], str]:
    with zipfile.ZipFile(io.BytesIO(raw_data)) as archive:
        txt_names = [name for name in archive.namelist() if name.lower().endswith(".txt")]
        if not txt_names:
            raise ChatParseError("zip archive does not contain a .txt WhatsApp chat export")
        txt_names.sort(key=lambda name: archive.getinfo(name).file_size, reverse=True)
        if archive.getinfo(txt_names[0]).file_size > MAX_ZIP_TEXT_BYTES:
            raise ChatParseError("Zip chat text is too large. Maximum extracted text size is 100 MB")
        source_file = f"{filename}:{txt_names[0]}"
        with archive.open(txt_names[0]) as txt_file:
            text = decode_chat_file(txt_file.read())
    return (
        parse_chat_text(text, default_year=default_year, source_filename=source_file),
        source_file,
    )


def _read_csv_rows(raw_data: bytes) -> list[dict]:
    text = decode_chat_file(raw_data)
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample)
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if reader.fieldnames:
        rows = [dict(row) for row in reader]
        _ensure_row_limit(len(rows))
        return rows
    return []


def _read_xlsx_rows(raw_data: bytes) -> list[dict]:
    try:
        with zipfile.ZipFile(io.BytesIO(raw_data)) as archive:
            shared_strings = _xlsx_shared_strings(archive)
            sheet_name = _first_xlsx_sheet_name(archive)
            rows = _xlsx_sheet_rows(archive.read(sheet_name), shared_strings)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, IndexError, ValueError) as exc:
        raise ChatParseError("Invalid xlsx file") from exc
    if not rows:
        return []
    _ensure_row_limit(max(0, len(rows) - 1))
    headers = [str(cell).strip() for cell in rows[0]]
    return [
        {headers[index] if index < len(headers) and headers[index] else f"column_{index + 1}": value for index, value in enumerate(row)}
        for row in rows[1:]
        if any(str(value).strip() for value in row)
    ]


def _xlsx_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
    namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    strings = []
    for item in root.findall("x:si", namespace):
        texts = [node.text or "" for node in item.findall(".//x:t", namespace)]
        strings.append("".join(texts))
    return strings


def _first_xlsx_sheet_name(archive: zipfile.ZipFile) -> str:
    names = sorted(
        name
        for name in archive.namelist()
        if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")
    )
    if not names:
        raise ChatParseError("xlsx file does not contain any worksheet")
    return names[0]


def _xlsx_sheet_rows(sheet_xml: bytes, shared_strings: list[str]) -> list[list[str]]:
    root = ElementTree.fromstring(sheet_xml)
    namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rows: list[list[str]] = []
    for row in root.findall(".//x:row", namespace):
        values: list[str] = []
        for cell in row.findall("x:c", namespace):
            col_index = _xlsx_column_index(cell.attrib.get("r", ""))
            while col_index is not None and len(values) < col_index:
                values.append("")
            cell_type = cell.attrib.get("t")
            value_node = cell.find("x:v", namespace)
            inline_node = cell.find(".//x:t", namespace)
            raw_value = value_node.text if value_node is not None else inline_node.text if inline_node is not None else ""
            if cell_type == "s" and raw_value:
                raw_value = shared_strings[int(raw_value)]
            values.append(raw_value or "")
        rows.append(values)
    return rows


def _xlsx_column_index(cell_ref: str) -> Optional[int]:
    match = re.match(r"([A-Z]+)", cell_ref.upper())
    if not match:
        return None
    index = 0
    for char in match.group(1):
        index = index * 26 + (ord(char) - ord("A") + 1)
    return index - 1


def _ensure_row_limit(count: int) -> None:
    if count > MAX_PARSED_MESSAGES:
        raise ChatParseError("Too many messages. Maximum supported rows is 200000")


def _normalize_table_row(
    row: dict,
    chat_id: str,
    source_file: str,
    index: int,
    default_year: Optional[int],
    created_at: Optional[datetime],
) -> dict:
    lowered = {_normalize_key(key): value for key, value in row.items()}
    raw_line = ", ".join(f"{key}={value}" for key, value in row.items())
    timestamp_raw = _first_value(lowered, "timestamp", "time", "datetime", "date", "created_at")
    text = _first_value(lowered, "text", "content", "message", "body", "message_text")
    sender = _first_value(lowered, "sender", "from", "author", "name", "user")
    timestamp, unrecognized_time = _parse_table_timestamp(timestamp_raw, default_year, created_at or datetime.utcnow())
    has_media = _truthy(_first_value(lowered, "has_media", "media", "is_media")) or _has_media(text)
    message_type = _first_value(lowered, "message_type", "type") or ("media" if has_media else "text")
    return {
        "message_id": _first_value(lowered, "message_id", "id"),
        "chat_id": _first_value(lowered, "chat_id", "import_id") or chat_id,
        "timestamp": timestamp,
        "sender": sender,
        "text": text,
        "message_type": message_type,
        "has_media": has_media,
        "media_type": _first_value(lowered, "media_type"),
        "reply_to": _first_value(lowered, "reply_to", "reply_to_message_id"),
        "language": _first_value(lowered, "language", "lang"),
        "source_file": _first_value(lowered, "source_file") or source_file,
        "raw_line": _first_value(lowered, "raw_line") or raw_line,
        "created_at": created_at or datetime.utcnow(),
        "_unrecognized_time": unrecognized_time,
        "_fallback_index": index,
    }


def _normalize_key(value: object) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", str(value or "").strip().lower()).strip("_")


def _first_value(row: dict, *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _parse_optional_timestamp(value: str, default_year: Optional[int]) -> datetime:
    try:
        return parse_datetime(value, default_year=default_year)
    except ChatParseError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
    return datetime.utcnow()


def _parse_table_timestamp(value: str, default_year: Optional[int], fallback: datetime) -> tuple[datetime, bool]:
    if not value:
        return fallback, True
    try:
        return parse_datetime(value, default_year=default_year), False
    except ChatParseError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
            try:
                return datetime.strptime(value, fmt), False
            except ValueError:
                continue
    return fallback, True


def _coerce_timestamp(value: object, fallback: datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    if value:
        return _parse_optional_timestamp(str(value), fallback.year)
    return fallback


def _clean_message_text(value: str) -> str:
    return re.sub(r"[ \t]+", " ", value or "").strip()


def _message_type(text: str, raw_type: object) -> str:
    raw = str(raw_type or "").strip().lower()
    if raw in MESSAGE_TYPES:
        return raw
    lowered = text.lower()
    if any(marker in lowered for marker in DELETED_MARKERS):
        return "deleted"
    if _has_media(text):
        return "media"
    if raw:
        return "system"
    return "text" if text else "unknown"
    words = set(re.findall(r"[\w\u00c0-\u024f]+", lowered, flags=re.UNICODE))
    language_markers = {
        "tr": {"bir", "ve", "icin", "için", "degil", "değil", "sorun", "yardim", "yardım", "merhaba"},
        "pt": {"que", "não", "nao", "para", "com", "problema", "obrigado", "ajuda", "você"},
        "es": {"que", "no", "para", "con", "problema", "gracias", "ayuda", "hola", "usted"},
        "vi": {"không", "khong", "cảm", "cam", "ơn", "ban", "bạn", "vấn", "van", "đề", "de", "giúp", "giup", "xin"},
        "fil": {"hindi", "salamat", "problema", "tulong", "kumusta", "po", "opo", "kailangan"},
        "en": {"the", "and", "is", "not", "can", "help", "issue", "problem", "thanks"},
    }
    scores = {language: sum(1 for marker in markers if marker in words) for language, markers in language_markers.items()}
    for language, chars in {
        "tr": "çğıöşü莽臒谋枚艧眉",
        "pt": "ãõ",
        "es": "áéíñóú¿¡",
        "vi": "ăâđêôơư",
    }.items():
        scores[language] += sum(char in lowered for char in chars)
    best, score = max(scores.items(), key=lambda item: item[1])
    if score > 0:
        return best
    if any(marker in lowered for marker in DELETED_MARKERS):
        return "deleted"
    if _has_media(text):
        return "media"
    return "text" if text else "unknown"


def _safe_media_type(raw_media_type: object, text: str, has_media: bool) -> Optional[str]:
    if not has_media:
        return None
    media_type = str(raw_media_type or "").strip().lower() or _detect_media_type(text) or "unknown"
    return media_type if media_type in MEDIA_TYPES else "unknown"


def _detect_media_type(text: str) -> Optional[str]:
    lowered = text.lower()
    for media_type in ("image", "video", "audio", "sticker"):
        if media_type in lowered:
            return media_type
    if "document" in lowered or "file" in lowered or ".pdf" in lowered:
        return "document"
    return "unknown" if _has_media(text) else None


def _detect_language(text: str) -> str:
    if not text:
        return "unknown"
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u0600-\u06ff]", text):
        return "ar"
    if re.search(r"[\u0e00-\u0e7f]", text):
        return "th"
    if re.search(r"[\u0400-\u04ff]", text):
        return "ru"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    lowered = text.lower()
    words = set(re.findall(r"[\w\u00c0-\u024f]+", lowered, flags=re.UNICODE))
    language_markers = {
        "tr": {"bir", "ve", "icin", "için", "degil", "değil", "sorun", "yardim", "yardım", "merhaba"},
        "pt": {"que", "não", "nao", "para", "com", "problema", "obrigado", "ajuda", "você"},
        "es": {"que", "no", "para", "con", "problema", "gracias", "ayuda", "hola", "usted"},
        "vi": {"không", "khong", "cảm", "cam", "ơn", "ban", "bạn", "vấn", "van", "đề", "de", "giúp", "giup", "xin"},
        "fil": {"hindi", "salamat", "problema", "tulong", "kumusta", "po", "opo", "kailangan"},
        "en": {"the", "and", "is", "not", "can", "help", "issue", "problem", "thanks"},
    }
    scores = {language: sum(1 for marker in markers if marker in words) for language, markers in language_markers.items()}
    for language, chars in {
        "tr": "çğıöşü莽臒谋枚艧眉",
        "pt": "ãõ",
        "es": "áéíñóú¿¡",
        "vi": "ăâđêôơư",
    }.items():
        scores[language] += sum(char in lowered for char in chars)
    best, score = max(scores.items(), key=lambda item: item[1])
    if score > 0:
        return best
    if re.search(r"[çğıöşü]", lowered):
        return "tr"
    if re.search(r"[a-z]", lowered):
        return "en"
    return "unknown"


def _build_message_id(message: dict, fallback_index: int) -> str:
    stable_key = "|".join(
        [
            str(message.get("chat_id") or ""),
            message["timestamp"].isoformat() if isinstance(message.get("timestamp"), datetime) else str(message.get("timestamp") or ""),
            str(message.get("sender") or ""),
            str(message.get("text") or ""),
            str(message.get("source_file") or ""),
            str(fallback_index),
        ]
    )
    digest = hashlib.sha1(stable_key.encode("utf-8")).hexdigest()[:12]
    return f"msg_{digest}"


def _ensure_unique_message_ids(messages: list[dict], chat_id: str) -> None:
    seen: dict[str, int] = {}
    for message in messages:
        message_id = message["message_id"]
        seen[message_id] = seen.get(message_id, 0) + 1
        if seen[message_id] > 1:
            suffix_key = f"{chat_id}|{message_id}|{seen[message_id]}"
            message["message_id"] = f"msg_{hashlib.sha1(suffix_key.encode('utf-8')).hexdigest()[:12]}"


def _update_stats(stats: MessageParseStats, messages: list[dict]) -> None:
    stats.media_messages = sum(1 for message in messages if message.get("has_media"))
    stats.system_messages = sum(1 for message in messages if message.get("message_type") == "system")
    stats.deleted_messages = sum(1 for message in messages if message.get("message_type") == "deleted")
    stats.unrecognized_time_messages = sum(1 for message in messages if message.get("_unrecognized_time"))
    for message in messages:
        message.pop("_unrecognized_time", None)
        message.pop("_fallback_index", None)


def _truthy(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y", "是"}


def _parse_line_datetime(raw_datetime: str, line: str, default_year: Optional[int]) -> datetime:
    try:
        return parse_datetime(raw_datetime, default_year=default_year)
    except ChatParseError as exc:
        raise ChatParseError(
            f"{exc}；原始行：{line}；提取到的 raw_datetime：{raw_datetime}；"
            f"当前支持的新消息格式：{SUPPORTED_FORMATS_DESCRIPTION}"
        ) from exc


def _normalize_datetime(value: str) -> str:
    normalized = re.sub(r"\s+", " ", value.strip())
    normalized = re.sub(r"(?<=\d)\.(?=\s+\d{1,2}:\d{2})", "", normalized)
    return normalized


def _parse_date_parts(raw_date: str, default_year: Optional[int]) -> tuple[int, int, int]:
    parts = [part for part in re.split(r"[\/\-.]", raw_date.rstrip(".")) if part]
    if len(parts) == 3 and len(parts[0]) == 4:
        year, month, day = map(int, parts)
    elif len(parts) == 3:
        first, second, year = map(int, parts)
        if second > 12 and first <= 12:
            month, day = first, second
        else:
            day, month = first, second
        if year < 100:
            year += 2000
    elif len(parts) == 2:
        day, month = map(int, parts)
        year = default_year or datetime.now().year
    else:
        raise ChatParseError(f"无法解析日期：{raw_date}")
    return year, month, day


def _normalize_hour(hour: int, *, period: Optional[str], ampm: Optional[str]) -> int:
    if not 0 <= hour <= 23:
        raise ChatParseError(f"无法解析小时：{hour}")

    if period in {"凌晨", "早上", "上午"}:
        return 0 if hour == 12 else hour
    if period == "中午":
        return hour if hour >= 12 else hour + 12
    if period in {"下午", "晚上", "夜间"}:
        return hour if hour >= 12 else hour + 12

    if ampm:
        upper = ampm.upper()
        if upper == "AM":
            return 0 if hour == 12 else hour
        if upper == "PM":
            return hour if hour == 12 else hour + 12
    return hour


def _has_media(content: str) -> bool:
    lowered = content.lower()
    return any(marker in lowered for marker in MEDIA_MARKERS)
