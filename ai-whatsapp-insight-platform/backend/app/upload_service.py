import zipfile
from datetime import datetime
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .analysis_result import generate_analysis_result, save_analysis_result
from .models import ImportRecord, Message
from .parser import ChatParseError, parse_whatsapp_file


SUPPORTED_UPLOAD_SUFFIXES = {".txt", ".zip", ".csv", ".xlsx"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
UPLOAD_READ_CHUNK_BYTES = 1024 * 1024


async def process_upload_file(
    file: UploadFile,
    db: Session,
    upload_dir: Path,
    *,
    analysis_result_generator=generate_analysis_result,
    analysis_result_saver=save_analysis_result,
) -> ImportRecord:
    filename = file.filename or "unknown"
    suffix = Path(filename).suffix.lower()
    saved_path = upload_dir / f"{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_{Path(filename).name}"
    import_record = ImportRecord(
        original_filename=filename,
        saved_path=str(saved_path),
        source_type=suffix.lstrip(".") or "unknown",
        status="pending",
    )
    db.add(import_record)
    db.commit()
    db.refresh(import_record)

    try:
        if suffix not in SUPPORTED_UPLOAD_SUFFIXES:
            raise ChatParseError("Unsupported file format. Supported formats: .txt, .zip, .csv, .xlsx")

        raw_data = await _read_upload_bytes(file)
        if not raw_data:
            raise ChatParseError("File is empty")

        await run_in_threadpool(saved_path.write_bytes, raw_data)
        normalized_import = await run_in_threadpool(
            parse_whatsapp_file,
            raw_data,
            filename,
            chat_id=_chat_id(import_record.id),
            default_year=import_record.created_at.year,
            created_at=import_record.created_at,
        )
        parsed_messages = normalized_import.messages
        _log_import_stats(import_record.id, normalized_import.stats)

        participants = {
            message["sender"]
            for message in parsed_messages
            if message["sender"] not in {"system", "unknown"}
        }
        db.add_all([_message_from_schema(import_record.id, message) for message in parsed_messages])
        import_record.status = "success"
        import_record.message_count = len(parsed_messages)
        import_record.participant_count = len(participants)
        import_record.chat_type = _detect_chat_type(parsed_messages)
        db.commit()

        analysis_result = await run_in_threadpool(
            analysis_result_generator,
            parsed_messages,
            chat_name=import_record.original_filename,
        )
        await run_in_threadpool(analysis_result_saver, analysis_result)
        db.refresh(import_record)
    except (ChatParseError, zipfile.BadZipFile) as exc:
        db.rollback()
        import_record = db.get(ImportRecord, import_record.id)
        import_record.status = "failed"
        import_record.error_message = str(exc)
        db.commit()
        db.refresh(import_record)
    except SQLAlchemyError:
        db.rollback()
        import_record = db.get(ImportRecord, import_record.id)
        import_record.status = "failed"
        import_record.error_message = "Database write failed"
        db.commit()
        db.refresh(import_record)
    except Exception:
        db.rollback()
        import_record = db.get(ImportRecord, import_record.id)
        import_record.status = "failed"
        import_record.error_message = "Unexpected upload processing error"
        db.commit()
        db.refresh(import_record)
    return import_record


async def _read_upload_bytes(file: UploadFile) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(UPLOAD_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise ChatParseError("File is too large. Maximum upload size is 50 MB")
        chunks.append(chunk)
    return b"".join(chunks)


def _chat_id(import_id: int) -> str:
    return f"chat_{import_id:06d}"


def _message_from_schema(import_id: int, message: dict) -> Message:
    return Message(
        import_id=import_id,
        message_id=message["message_id"],
        chat_id=message["chat_id"],
        timestamp=message["timestamp"],
        sender=message["sender"],
        text=message["text"],
        content=message["text"],
        message_type=message["message_type"],
        has_media=message["has_media"],
        media_type=message["media_type"],
        reply_to=message["reply_to"],
        language=message["language"],
        source_file=message["source_file"],
        raw_line=message["raw_line"],
        created_at=message["created_at"],
    )


def _log_import_stats(import_id: int, stats) -> None:
    print(
        f"[messages-schema] import_id={import_id} "
        f"total={stats.total_messages} parsed={stats.parsed_messages} "
        f"failed_lines={stats.failed_lines} media={stats.media_messages} "
        f"system={stats.system_messages} deleted={stats.deleted_messages} "
        f"unrecognized_time={stats.unrecognized_time_messages}"
    )


def _detect_chat_type(parsed_messages) -> str:
    system_terms = ("created group", "added", "joined", "left", "removed", "group", "grup", "群", "加入", "移除")

    def value(message, key):
        return message.get(key) if isinstance(message, dict) else getattr(message, key, None)

    for message in parsed_messages:
        message_type = value(message, "message_type")
        content = (value(message, "text") or value(message, "content") or "").lower()
        if message_type == "system" and any(term in content for term in system_terms):
            return "group"

    participant_count = len({
        value(message, "sender")
        for message in parsed_messages
        if value(message, "sender") not in {None, "system", "unknown"}
    })
    if participant_count >= 3:
        return "group"
    if participant_count <= 2:
        return "direct"
    return "unknown"
