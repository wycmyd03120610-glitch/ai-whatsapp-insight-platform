import csv
import hashlib
import io
import json
import os
import re
import uuid
import zipfile
from collections import Counter
from datetime import date, datetime, timezone as datetime_timezone, timedelta
from pathlib import Path
from typing import Optional
from urllib.parse import quote
from xml.sax.saxutils import escape

from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, inspect, or_, text
from sqlalchemy.orm import Session

from .analysis_result import (
    analysis_result_path,
    delete_analysis_result,
    generate_analysis_result,
    load_analysis_result,
    save_analysis_result,
)
from .report_export import export_excel, export_markdown, export_pdf, render_excel, render_json, render_markdown, render_pdf
from .analytics import build_ai_summary, build_overview, build_time_trend, summary_from_json, summary_to_json
from .analytics_service import EMOJI_RE
from .database import Base, SessionLocal, engine, get_db
from .message_queries import get_messages_by_import_and_date_range
from .ai.embeddings import build_local_index, index_from_json
from .ai.pipeline import ai_result_to_dict, run_ai_analysis
from .ai.qa_chat import answer_question
from .models import AIAnalysisResult, AnalysisCache, AnalysisJob, AnalysisResult, ChatEmbedding, ImportRecord, Message
from .nlp_service import extract_top_words_from_texts
from .parser import ChatParseError, decode_chat_file
from .upload_service import process_upload_file
from .schemas import (
    AiSummaryJobResponse,
    AiSummaryResponse,
    BatchUploadResponse,
    CreateAiSummaryRequest,
    ImportOut,
    MessageLocateResponse,
    OverviewResponse,
    PaginatedMessages,
    RenameImportRequest,
    UpdateChatTypeRequest,
    UploadResponse,
)


API_PREFIX = "/api/ai-whatsapp-insight/v1"
LEGACY_API_PREFIX = "/api/ai-whatsapp-insight"
OVERVIEW_CACHE_TYPE = "overview_v3"
AI_SUMMARY_CACHE_TYPE = "rule_based_summary_v8_dynamic_topics"
BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads_ai_whatsapp_insight"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORT_EXPORT_DIR = BASE_DIR / "data" / "exports"
REPORT_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
Base.metadata.create_all(bind=engine)


def _allowed_cors_origins() -> list[str]:
    default_origins = [
        "http://localhost:5179",
        "http://127.0.0.1:5179",
        "http://localhost:5180",
        "http://127.0.0.1:5180",
    ]
    configured = os.getenv("AI_WHATSAPP_CORS_ORIGINS", "")
    extra_origins = [origin.strip().rstrip("/") for origin in configured.split(",") if origin.strip()]
    return list(dict.fromkeys(default_origins + extra_origins))


app = FastAPI(title="AI WhatsApp Insight Platform")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Import-Id", "X-Chat-Name", "X-Report-Warnings"],
)


@app.on_event("startup")
async def print_registered_routes():
    _mark_interrupted_analysis_jobs()
    for route in app.routes:
        print(route.path, getattr(route, "methods", None))


@app.post(f"{API_PREFIX}/uploads", response_model=UploadResponse)
async def upload_chat(file: UploadFile = File(...), db: Session = Depends(get_db)):
    import_record = await process_upload_file(
        file,
        db,
        UPLOAD_DIR,
        analysis_result_generator=generate_analysis_result,
        analysis_result_saver=save_analysis_result,
    )
    return UploadResponse(import_record=import_record)



@app.post(f"{API_PREFIX}/uploads/batch", response_model=BatchUploadResponse)
async def upload_chats_batch(files: list[UploadFile] = File(...), db: Session = Depends(get_db)):
    results = []
    for file in files:
        record = await process_upload_file(
            file,
            db,
            UPLOAD_DIR,
            analysis_result_generator=generate_analysis_result,
            analysis_result_saver=save_analysis_result,
        )
        results.append(
            {
                "filename": record.original_filename,
                "status": "success" if record.status == "success" else "failed",
                "import_id": record.id if record.status == "success" else None,
                "message_count": record.message_count,
                "participant_count": record.participant_count,
                "error_message": record.error_message,
            }
        )
    success = sum(1 for result in results if result["status"] == "success")
    return {"total": len(results), "success": success, "failed": len(results) - success, "results": results}


@app.get(f"{API_PREFIX}/imports", response_model=list[ImportOut])
def list_imports(db: Session = Depends(get_db)):
    records = db.query(ImportRecord).order_by(ImportRecord.created_at.desc()).all()
    return records


@app.get(f"{API_PREFIX}/imports/{{import_id}}", response_model=ImportOut)
def get_import(import_id: int, db: Session = Depends(get_db)):
    return _get_import_or_404(import_id, db)


@app.patch(f"{API_PREFIX}/imports/{{import_id}}", response_model=ImportOut)
def rename_import(import_id: int, payload: RenameImportRequest, db: Session = Depends(get_db)):
    record = _get_import_or_404(import_id, db)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Import name cannot be empty")
    record.original_filename = name
    db.commit()
    db.refresh(record)
    return record


@app.patch(f"{API_PREFIX}/imports/{{import_id}}/chat-type", response_model=ImportOut)
def update_import_chat_type(import_id: int, payload: UpdateChatTypeRequest, db: Session = Depends(get_db)):
    record = _get_import_or_404(import_id, db)
    record.chat_type = payload.chat_type
    db.commit()
    db.refresh(record)
    return record


@app.get(f"{API_PREFIX}/imports/{{import_id}}/senders", response_model=list[str])
def list_import_senders(import_id: int, db: Session = Depends(get_db)):
    _get_import_or_404(import_id, db)
    rows = (
        db.query(Message.sender)
        .filter(
            Message.import_id == import_id,
            Message.sender.is_not(None),
            Message.sender.notin_(["", "system", "unknown"]),
        )
        .group_by(Message.sender)
        .order_by(func.count(Message.id).desc(), Message.sender.asc())
        .all()
    )
    return [sender for (sender,) in rows if _is_selectable_sender(sender)]


@app.delete(f"{API_PREFIX}/imports/{{import_id}}")
def delete_import(import_id: int, db: Session = Depends(get_db)):
    record = _get_import_or_404(import_id, db)
    saved_path = Path(record.saved_path)
    chat_id = _chat_id(record.id)
    db.query(Message).filter(Message.import_id == import_id).delete(synchronize_session=False)
    db.query(AnalysisResult).filter(AnalysisResult.import_id == import_id).delete(synchronize_session=False)
    db.query(AnalysisCache).filter(AnalysisCache.import_id == import_id).delete(synchronize_session=False)
    db.query(AnalysisJob).filter(AnalysisJob.import_id == import_id).delete(synchronize_session=False)
    db.query(AIAnalysisResult).filter(AIAnalysisResult.upload_id == import_id).delete(synchronize_session=False)
    db.query(ChatEmbedding).filter(ChatEmbedding.upload_id == import_id).delete(synchronize_session=False)
    db.delete(record)
    db.commit()
    _delete_upload_file(saved_path)
    delete_analysis_result(chat_id)
    return {"ok": True}


@app.get(f"{API_PREFIX}/imports/{{import_id}}/messages", response_model=PaginatedMessages)
def list_messages(
    import_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    sender: Optional[str] = None,
    keyword: Optional[str] = None,
    message_type: Optional[str] = Query(None, pattern="^(text|media|system)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    record = _get_import_or_404(import_id, db)
    query = _filtered_messages_query(import_id, db, start_date, end_date, sender, keyword, message_type)
    has_filters = any((sender, keyword, message_type, start_date, end_date))
    total = query.count() if has_filters else record.message_count
    items = (
        query.order_by(Message.timestamp.asc(), Message.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@app.get(f"{API_PREFIX}/imports/{{import_id}}/messages/export/filtered/excel")
def export_filtered_messages_excel(
    import_id: int,
    sender: Optional[str] = None,
    keyword: Optional[str] = None,
    message_type: Optional[str] = Query(None, pattern="^(text|media|system)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    record = _get_import_or_404(import_id, db)
    messages = (
        _filtered_messages_query(import_id, db, start_date, end_date, sender, keyword, message_type)
        .order_by(Message.timestamp.asc(), Message.id.asc())
        .all()
    )
    rows = [["message_id", "timestamp", "sender", "message_type", "has_media", "content"]]
    rows += [
        [
            message.id,
            message.timestamp.isoformat(sep=" "),
            message.sender or "",
            _message_type_label(message.message_type),
            "yes" if message.has_media else "no",
            message.content,
        ]
        for message in messages
    ]
    workbook = _build_xlsx({"Filtered messages": rows})
    return Response(
        content=workbook,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=_filtered_export_headers(record, import_id, "xlsx", sender, keyword, message_type, start_date, end_date),
    )


@app.post(f"{API_PREFIX}/imports/{{import_id}}/messages/filtered-analysis")
def analyze_filtered_messages(
    import_id: int,
    sender: Optional[str] = None,
    keyword: Optional[str] = None,
    message_type: Optional[str] = Query(None, pattern="^(text|media|system)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    timezone: str = Query("Europe/Istanbul", pattern="^(Europe/Istanbul|Asia/Shanghai|UTC)$"),
    db: Session = Depends(get_db),
):
    record = _get_import_or_404(import_id, db)
    messages = (
        _filtered_messages_query(import_id, db, start_date, end_date, sender, keyword, message_type)
        .order_by(Message.timestamp.asc(), Message.id.asc())
        .all()
    )
    if not messages:
        raise HTTPException(status_code=400, detail="No messages matched the selected filter")
    summary = build_ai_summary(
        messages,
        analysis_target=_filtered_analysis_target(record, sender, keyword),
        analysis_time_range=_format_analysis_range(start_date, end_date),
        chat_type=record.chat_type,
        timezone=timezone,
    )
    overview = summary.get("raw_statistics") or build_overview(messages, timezone)
    return {
        "filter": {
            "sender": sender,
            "keyword": keyword,
            "message_type": message_type,
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total": len(messages),
        "summary": (summary.get("overall_analysis") or {}).get("summary") or summary.get("conversation_dynamics") or "",
        "top_words": (summary.get("keyword_analysis") or {}).get("top_words") or overview.get("top_words", []),
        "top_phrases": (summary.get("keyword_analysis") or {}).get("top_phrases") or [],
        "topics": (summary.get("issue_analysis") or {}).get("clusters") or [],
        "sentiment_summary": (summary.get("sentiment_analysis") or {}).get("summary") or "",
        "active_senders": overview.get("sender_counts", {}),
        "sample_messages": [_export_message_dict(message) for message in messages[:20]],
    }


@app.get(f"{API_PREFIX}/analysis-results/{{chat_id}}")
def get_analysis_result(chat_id: str):
    try:
        return load_analysis_result(chat_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="analysis_result.json not found")


@app.get(f"{LEGACY_API_PREFIX}/imports/{{import_id}}/analysis-status")
@app.get(f"{API_PREFIX}/imports/{{import_id}}/analysis-status")
def get_import_analysis_status(import_id: int, db: Session = Depends(get_db)):
    return _analysis_status(import_id, db)


@app.get(f"{API_PREFIX}/imports/{{import_id}}/messages/{{message_id}}/locate", response_model=MessageLocateResponse)
def locate_message(
    import_id: int,
    message_id: int,
    page_size: int = Query(50, ge=1, le=200),
    sender: Optional[str] = None,
    keyword: Optional[str] = None,
    message_type: Optional[str] = Query(None, pattern="^(text|media|system)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    _get_import_or_404(import_id, db)
    target = db.query(Message).filter(Message.import_id == import_id, Message.id == message_id).first()
    if not target:
        return {"exists": False, "message_id": message_id, "page_size": page_size, "in_current_filter": False}

    filtered_query = _filtered_messages_query(import_id, db, start_date, end_date, sender, keyword, message_type)
    target_in_filter = filtered_query.filter(Message.id == message_id).first()
    if not target_in_filter:
        return {"exists": True, "message_id": message_id, "page_size": page_size, "in_current_filter": False}

    before_count = (
        filtered_query.filter(
            or_(
                Message.timestamp < target.timestamp,
                (Message.timestamp == target.timestamp) & (Message.id <= target.id),
            )
        ).count()
    )
    page = max(1, ((before_count - 1) // page_size) + 1)
    index_in_page = (before_count - 1) % page_size
    return {
        "exists": True,
        "message_id": message_id,
        "global_index": before_count,
        "page": page,
        "page_size": page_size,
        "index_in_page": index_in_page,
        "in_current_filter": True,
    }


@app.get(f"{API_PREFIX}/imports/{{import_id}}/analytics/overview", response_model=OverviewResponse)
def analytics_overview(
    import_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    timezone: str = Query("Europe/Istanbul", pattern="^(Europe/Istanbul|Asia/Shanghai|UTC)$"),
    db: Session = Depends(get_db),
):
    _get_import_or_404(import_id, db)
    get_messages_by_import_and_date_range(import_id, db, start_date, end_date)
    cache_entry = (
        db.query(AnalysisCache)
        .filter(
            AnalysisCache.import_id == import_id,
            _date_filter(AnalysisCache.start_date, start_date),
            _date_filter(AnalysisCache.end_date, end_date),
            AnalysisCache.result_type == _overview_result_type(timezone),
        )
        .order_by(AnalysisCache.updated_at.desc())
        .first()
    )
    if cache_entry:
        return summary_from_json(cache_entry.cache_json)
    overview = _build_overview_from_db(import_id, db, start_date, end_date, timezone)
    db.add(
            AnalysisCache(
                import_id=import_id,
                start_date=start_date,
                end_date=end_date,
                result_type=_overview_result_type(timezone),
            cache_json=summary_to_json(overview),
        )
    )
    db.commit()
    return overview


@app.post(f"{API_PREFIX}/imports/{{import_id}}/ai-summary", response_model=AiSummaryResponse)
def create_ai_summary(
    import_id: int,
    payload: CreateAiSummaryRequest,
    db: Session = Depends(get_db),
):
    record = _get_import_or_404(import_id, db)
    cache_entry = _ai_summary_cache_entry(import_id, payload, db)
    if cache_entry and not payload.force_refresh:
        return summary_from_json(cache_entry.cache_json)
    return _build_and_store_ai_summary(record, payload, db, cache_entry=cache_entry)


@app.post(f"{API_PREFIX}/imports/{{import_id}}/ai-summary/jobs", response_model=AiSummaryJobResponse)
def start_ai_summary_job(
    import_id: int,
    payload: CreateAiSummaryRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    record = _get_import_or_404(import_id, db)
    if record.status != "success":
        raise HTTPException(status_code=400, detail="Current import is not ready for analysis")
    payload_hash = _ai_summary_payload_hash(payload)
    cache_entry = _ai_summary_cache_entry(import_id, payload, db)
    if cache_entry and not payload.force_refresh:
        now = datetime.utcnow()
        return {
            "job_id": f"cached-{payload_hash[:12]}",
            "import_id": import_id,
            "status": "succeeded",
            "progress": "cached",
            "error": None,
            "created_at": now,
            "started_at": now,
            "finished_at": now,
        }
    existing_job = (
        db.query(AnalysisJob)
        .filter(
            AnalysisJob.import_id == import_id,
            AnalysisJob.payload_hash == payload_hash,
            AnalysisJob.status.in_(("queued", "running")),
        )
        .order_by(AnalysisJob.created_at.desc())
        .first()
    )
    if existing_job:
        return existing_job
    job = _create_ai_summary_job(import_id, payload, payload_hash, db)
    background_tasks.add_task(_run_ai_summary_job, job.job_id)
    return job


@app.get(f"{API_PREFIX}/imports/{{import_id}}/ai-summary/jobs/{{job_id}}", response_model=AiSummaryJobResponse)
def get_ai_summary_job(import_id: int, job_id: str, db: Session = Depends(get_db)):
    _get_import_or_404(import_id, db)
    job = db.query(AnalysisJob).filter(AnalysisJob.import_id == import_id, AnalysisJob.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return job


@app.get(f"{API_PREFIX}/imports/{{import_id}}/ai-summary/latest", response_model=AiSummaryResponse)
def get_latest_ai_summary(
    import_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    analysis_mode: str = Query("auto", pattern="^(auto|group|direct)$"),
    scenario_override: str = Query("auto", pattern="^(auto|customer_private_chat|official_support_group|game_trade_group|game_community_group|kol_cooperation|unknown)$"),
    operator_sender: Optional[str] = None,
    timezone: str = Query("Europe/Istanbul", pattern="^(Europe/Istanbul|Asia/Shanghai|UTC)$"),
    db: Session = Depends(get_db),
):
    _get_import_or_404(import_id, db)
    payload = CreateAiSummaryRequest(
        start_date=start_date,
        end_date=end_date,
        analysis_mode=analysis_mode,
        scenario_override=scenario_override,
        operator_sender=operator_sender,
        timezone=timezone,
    )
    summary = _cached_ai_summary(import_id, payload, db)
    if not summary:
        raise HTTPException(status_code=404, detail="AI summary is not ready")
    return summary


@app.post("/api/ai/analyze/{upload_id}")
async def analyze_ai_native(upload_id: int, force: bool = False, db: Session = Depends(get_db)):
    record = _get_import_or_404(upload_id, db)
    if record.status != "success":
        raise HTTPException(status_code=400, detail="当前导入尚未成功解析，无法启动 AI 分析")
    messages = _messages_for_import(upload_id, db)
    if not messages:
        raise HTTPException(status_code=400, detail="当前导入没有可分析消息")
    try:
        result = await run_ai_analysis(upload_id, messages, db, force=force)
        _attach_ai_native_to_analysis_result(upload_id, db, result)
        return {"status": "completed", "ai_enabled": bool(result.report_markdown), "result": ai_result_to_dict(result)}
    except Exception as exc:
        return {"status": "failed", "detail": str(exc), "fallback": "基础分析不受影响，请检查 OpenRouter 配置后重试"}


@app.get("/api/ai/report/{upload_id}")
def get_ai_native_report(upload_id: int, db: Session = Depends(get_db)):
    _get_import_or_404(upload_id, db)
    result = _latest_ai_result(upload_id, db)
    if not result:
        raise HTTPException(status_code=404, detail="AI 分析报告尚未生成")
    return ai_result_to_dict(result)


@app.get("/api/ai/modules/{upload_id}")
def get_ai_native_modules(upload_id: int, db: Session = Depends(get_db)):
    _get_import_or_404(upload_id, db)
    result = _latest_ai_result(upload_id, db)
    if not result:
        return {"modules": []}
    return json.loads(result.modules_json or '{"modules":[]}')


@app.get("/api/ai/summary/{upload_id}")
def get_ai_native_summary(upload_id: int, db: Session = Depends(get_db)):
    _get_import_or_404(upload_id, db)
    result = _latest_ai_result(upload_id, db)
    if not result:
        raise HTTPException(status_code=404, detail="AI 总结尚未生成")
    insights = json.loads(result.insights_json or "{}")
    return {"scene": result.scene, "summary": insights.get("summary", {}), "report_markdown": result.report_markdown}


@app.post("/api/ai/chat/{upload_id}")
async def chat_with_ai_report(upload_id: int, payload: dict, db: Session = Depends(get_db)):
    _get_import_or_404(upload_id, db)
    question = str(payload.get("question") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="question 不能为空")
    result = _latest_ai_result(upload_id, db)
    if not result:
        raise HTTPException(status_code=404, detail="请先运行 AI 分析后再问答")
    embedding = (
        db.query(ChatEmbedding)
        .filter(ChatEmbedding.upload_id == upload_id)
        .order_by(ChatEmbedding.created_at.desc())
        .first()
    )
    if embedding:
        try:
            index = index_from_json(embedding.index_json or "{}")
        except Exception:
            index = build_local_index(_messages_for_import(upload_id, db))
    else:
        index = build_local_index(_messages_for_import(upload_id, db))
    answer = await answer_question(question, ai_result_to_dict(result) or {}, index)
    return answer


@app.get(f"{API_PREFIX}/imports/{{import_id}}/export/json")
def export_import_json(import_id: int, db: Session = Depends(get_db)):
    analysis_result = _analysis_result_for_import(import_id, db)
    return Response(
        content=render_json(analysis_result),
        media_type="application/json",
        headers=_analysis_export_headers(analysis_result, import_id, "json"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/export/csv")
def export_import_csv(import_id: int, db: Session = Depends(get_db)):
    report_data = _build_report_data(import_id, db)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["message_id", "timestamp", "sender", "message_type", "has_media", "content"])
    for message in report_data["messages"]:
        writer.writerow(
            [
                message["message_id"],
                message["timestamp"],
                message["sender"],
                message["message_type"],
                message["has_media"],
                message["content"],
            ]
        )
    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers=_export_headers(report_data, "csv"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/export/excel")
def export_import_excel(import_id: int, db: Session = Depends(get_db)):
    analysis_result = _analysis_result_for_import(import_id, db)
    return Response(
        content=render_excel(analysis_result),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=_analysis_export_headers(analysis_result, import_id, "xlsx"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/export/markdown")
def export_import_markdown(import_id: int, db: Session = Depends(get_db)):
    analysis_result = _analysis_result_for_import(import_id, db)
    return Response(
        content=render_markdown(analysis_result),
        media_type="text/markdown; charset=utf-8",
        headers=_analysis_export_headers(analysis_result, import_id, "md"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/ai-summary/export/json")
def export_ai_summary_json(import_id: int, db: Session = Depends(get_db)):
    summary = _latest_summary_or_404(import_id, db)
    return Response(
        content=json.dumps(summary, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8",
        headers=_ai_summary_export_headers(import_id, "json"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/ai-summary/export/csv")
def export_ai_summary_metrics_csv(import_id: int, db: Session = Depends(get_db)):
    summary = _latest_summary_or_404(import_id, db)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["metric", "value"])
    for metric in ("engagement_score", "emotion_variance", "risk_score", "activity_score"):
        writer.writerow([metric, summary.get(metric, 0)])
    writer.writerow(["covered_messages", summary.get("covered_messages", 0)])
    writer.writerow(["covered_users", summary.get("covered_users", 0)])
    writer.writerow(["chat_scenario", summary.get("chat_scenario", "unknown")])
    writer.writerow(["analysis_time_range", summary.get("analysis_time_range", "")])
    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers=_ai_summary_export_headers(import_id, "csv"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/ai-summary/export/markdown")
def export_ai_summary_markdown(import_id: int, db: Session = Depends(get_db)):
    summary = _latest_summary_or_404(import_id, db)
    return Response(
        content=_render_ai_summary_markdown(summary),
        media_type="text/markdown; charset=utf-8",
        headers=_ai_summary_export_headers(import_id, "md"),
    )


@app.get(f"{API_PREFIX}/imports/{{import_id}}/export/pdf")
def export_import_pdf(import_id: int, db: Session = Depends(get_db)):
    analysis_result = _analysis_result_for_import(import_id, db)
    output_path = _legacy_export_output_path(import_id, "pdf")
    export_pdf(analysis_result, output_path)
    _log_pdf_export(output_path, "application/pdf", f"whatsapp_insight_report_{import_id}.pdf")
    headers = _analysis_export_headers(analysis_result, import_id, "pdf")
    headers.pop("Content-Disposition", None)
    return FileResponse(
        path=output_path,
        media_type="application/pdf",
        filename=f"whatsapp_insight_report_{import_id}.pdf",
        headers=headers,
    )


@app.get(f"{LEGACY_API_PREFIX}/imports/{{import_id}}/export/{{export_type}}")
async def export_ai_whatsapp_insight_report(import_id: int, export_type: str, db: Session = Depends(get_db)):
    print("[export] import_id=", import_id)
    print("[export] export_type=", export_type)
    if export_type not in {"excel", "pdf", "markdown"}:
        raise HTTPException(status_code=400, detail="Unsupported export type")

    analysis_result = _analysis_result_for_import(import_id, db, missing_status_code=409)
    output_path = _legacy_export_output_path(import_id, export_type)
    if export_type == "excel":
        export_excel(analysis_result, output_path)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"whatsapp_insight_report_{import_id}.xlsx"
    elif export_type == "pdf":
        export_pdf(analysis_result, output_path)
        media_type = "application/pdf"
        filename = f"whatsapp_insight_report_{import_id}.pdf"
    else:
        export_markdown(analysis_result, output_path)
        media_type = "text/markdown"
        filename = f"whatsapp_insight_report_{import_id}.md"

    if export_type == "pdf":
        _log_pdf_export(output_path, media_type, filename)
    headers = _analysis_export_headers(analysis_result, import_id, Path(filename).suffix.lstrip("."))
    headers.pop("Content-Disposition", None)
    return FileResponse(path=output_path, media_type=media_type, filename=filename, headers=headers)


def _extract_text(raw_data: bytes, suffix: str) -> str:
    if suffix == ".txt":
        return decode_chat_file(raw_data)
    with zipfile.ZipFile(io.BytesIO(raw_data)) as archive:
        txt_names = [name for name in archive.namelist() if name.lower().endswith(".txt")]
        if not txt_names:
            raise ChatParseError("zip archive does not contain a .txt chat export")
        txt_names.sort(key=lambda name: archive.getinfo(name).file_size, reverse=True)
        with archive.open(txt_names[0]) as txt_file:
            return decode_chat_file(txt_file.read())


def _chat_id(import_id: int) -> str:
    return f"chat_{import_id:06d}"


def _overview_result_type(timezone: str) -> str:
    return f"{OVERVIEW_CACHE_TYPE}:{timezone}"


def _ai_summary_result_type(operator_sender: Optional[str], timezone: str = "Europe/Istanbul", scenario_override: str = "auto") -> str:
    operator_key = operator_sender.strip() if operator_sender else "auto-operator"
    scenario_key = scenario_override or "auto"
    return f"{AI_SUMMARY_CACHE_TYPE}:{operator_key}:{timezone}:{scenario_key}"


def _get_import_or_404(import_id: int, db: Session) -> ImportRecord:
    record = db.get(ImportRecord, import_id)
    if not record:
        raise HTTPException(status_code=404, detail="Import record not found")
    return record


def _delete_upload_file(saved_path: Path) -> None:
    try:
        resolved = saved_path.resolve()
        upload_root = UPLOAD_DIR.resolve()
        if upload_root in resolved.parents and resolved.exists():
            resolved.unlink()
    except OSError:
        pass


def _filtered_messages_query(
    import_id: int,
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    sender: Optional[str] = None,
    keyword: Optional[str] = None,
    message_type: Optional[str] = None,
):
    query = get_messages_by_import_and_date_range(import_id, db, start_date, end_date)
    if sender:
        query = query.filter(Message.sender == sender)
    if keyword:
        query = query.filter(or_(Message.content.contains(keyword), Message.sender.contains(keyword)))
    if message_type:
        query = query.filter(Message.message_type == message_type)
    return query


def _message_to_dict(message: Message) -> dict:
    return {
        "id": message.id,
        "timestamp": message.timestamp.isoformat(),
        "sender": message.sender,
        "content": message.content,
        "message_type": message.message_type,
        "has_media": message.has_media,
    }


def _latest_summary(import_id: int, db: Session):
    cache_entry = (
        db.query(AnalysisCache)
        .filter(AnalysisCache.import_id == import_id, AnalysisCache.result_type.like(f"{AI_SUMMARY_CACHE_TYPE}%"))
        .order_by(AnalysisCache.updated_at.desc())
        .first()
    )
    return summary_from_json(cache_entry.cache_json) if cache_entry else None


def _ai_summary_cache_entry(import_id: int, payload: CreateAiSummaryRequest, db: Session):
    return (
        db.query(AnalysisCache)
        .filter(
            AnalysisCache.import_id == import_id,
            _date_filter(AnalysisCache.start_date, payload.start_date),
            _date_filter(AnalysisCache.end_date, payload.end_date),
            AnalysisCache.analysis_mode == payload.analysis_mode,
            AnalysisCache.result_type == _ai_summary_result_type(payload.operator_sender, payload.timezone, payload.scenario_override),
        )
        .order_by(AnalysisCache.updated_at.desc())
        .first()
    )


def _cached_ai_summary(import_id: int, payload: CreateAiSummaryRequest, db: Session):
    cache_entry = _ai_summary_cache_entry(import_id, payload, db)
    return summary_from_json(cache_entry.cache_json) if cache_entry else None


def _build_and_store_ai_summary(
    record: ImportRecord,
    payload: CreateAiSummaryRequest,
    db: Session,
    *,
    cache_entry: AnalysisCache | None = None,
    before_save=None,
) -> dict:
    query = get_messages_by_import_and_date_range(record.id, db, payload.start_date, payload.end_date)
    messages = query.order_by(Message.timestamp.asc(), Message.id.asc()).all()
    if not messages:
        raise HTTPException(status_code=400, detail="Current import has no messages available for analysis")
    summary = build_ai_summary(
        messages,
        analysis_target=f"WhatsApp chat: {record.original_filename}",
        analysis_time_range=_format_analysis_range(payload.start_date, payload.end_date),
        chat_type=record.chat_type,
        analysis_mode=payload.analysis_mode,
        scenario_override=payload.scenario_override,
        operator_sender=payload.operator_sender,
        timezone=payload.timezone,
    )
    result_json = summary_to_json(summary)
    result_type = _ai_summary_result_type(payload.operator_sender, payload.timezone, payload.scenario_override)
    if before_save:
        before_save()
    if cache_entry:
        cache_entry.cache_json = result_json
    else:
        db.add(
            AnalysisCache(
                import_id=record.id,
                start_date=payload.start_date,
                end_date=payload.end_date,
                analysis_mode=payload.analysis_mode,
                result_type=result_type,
                cache_json=result_json,
            )
        )
    db.add(
        AnalysisResult(
            import_id=record.id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            analysis_mode=payload.analysis_mode,
            result_type=result_type,
            result_json=result_json,
        )
    )
    db.commit()
    return summary


def _create_ai_summary_job(
    import_id: int,
    payload: CreateAiSummaryRequest,
    payload_hash: str,
    db: Session,
    *,
    status: str = "queued",
    progress: str = "queued",
) -> AnalysisJob:
    now = datetime.utcnow()
    job = AnalysisJob(
        job_id=str(uuid.uuid4()),
        import_id=import_id,
        status=status,
        progress=progress,
        payload_hash=payload_hash,
        payload_json=json.dumps(_ai_summary_payload_dict(payload), ensure_ascii=False),
        started_at=now if status in {"running", "succeeded", "failed"} else None,
        finished_at=now if status in {"succeeded", "failed"} else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _run_ai_summary_job(job_id: str) -> None:
    db = SessionLocal()
    try:
        job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
        if not job or job.status not in {"queued", "running"}:
            return
        _update_ai_summary_job(db, job, status="running", progress="loading messages", started_at=job.started_at or datetime.utcnow())
        payload = CreateAiSummaryRequest(**json.loads(job.payload_json))
        record = _get_import_or_404(job.import_id, db)
        cache_entry = _ai_summary_cache_entry(job.import_id, payload, db)
        if cache_entry and not payload.force_refresh:
            _update_ai_summary_job(db, job, status="succeeded", progress="cached", finished_at=datetime.utcnow())
            return
        _update_ai_summary_job(db, job, status="running", progress="analyzing")
        _build_and_store_ai_summary(
            record,
            payload,
            db,
            cache_entry=cache_entry,
            before_save=lambda: _update_ai_summary_job(db, job, status="running", progress="saving"),
        )
        job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
        if job:
            _update_ai_summary_job(db, job, status="succeeded", progress="succeeded", finished_at=datetime.utcnow())
    except Exception as exc:
        db.rollback()
        job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
        if job:
            _update_ai_summary_job(db, job, status="failed", progress="failed", error=str(exc), finished_at=datetime.utcnow())
    finally:
        db.close()


def _update_ai_summary_job(
    db: Session,
    job: AnalysisJob,
    *,
    status: str | None = None,
    progress: str | None = None,
    error: str | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> None:
    if status is not None:
        job.status = status
    if progress is not None:
        job.progress = progress
    if error is not None:
        job.error = error
    if started_at is not None:
        job.started_at = started_at
    if finished_at is not None:
        job.finished_at = finished_at
    job.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(job)


def _ai_summary_payload_dict(payload: CreateAiSummaryRequest) -> dict:
    return {
        "start_date": payload.start_date.isoformat() if payload.start_date else None,
        "end_date": payload.end_date.isoformat() if payload.end_date else None,
        "analysis_mode": payload.analysis_mode,
        "scenario_override": payload.scenario_override,
        "operator_sender": payload.operator_sender,
        "force_refresh": payload.force_refresh,
        "timezone": payload.timezone,
    }


def _ai_summary_payload_hash(payload: CreateAiSummaryRequest) -> str:
    stable_payload = _ai_summary_payload_dict(payload)
    stable_payload["force_refresh"] = False
    encoded = json.dumps(stable_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _mark_interrupted_analysis_jobs() -> None:
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        jobs = db.query(AnalysisJob).filter(AnalysisJob.status.in_(("queued", "running"))).all()
        for job in jobs:
            job.status = "failed"
            job.progress = "interrupted"
            job.error = "Analysis was interrupted by an application restart. Please retry."
            job.finished_at = now
            job.updated_at = now
        if jobs:
            db.commit()
    finally:
        db.close()


def _latest_summary_or_404(import_id: int, db: Session) -> dict:
    _get_import_or_404(import_id, db)
    summary = _latest_summary(import_id, db)
    if not summary:
        raise HTTPException(status_code=404, detail="AI summary not found. Generate /ai-summary first.")
    return summary


def _messages_for_import(import_id: int, db: Session) -> list[Message]:
    return (
        db.query(Message)
        .filter(Message.import_id == import_id)
        .order_by(Message.timestamp.asc(), Message.id.asc())
        .all()
    )


def _latest_ai_result(import_id: int, db: Session) -> Optional[AIAnalysisResult]:
    return (
        db.query(AIAnalysisResult)
        .filter(AIAnalysisResult.upload_id == import_id)
        .order_by(AIAnalysisResult.created_at.desc())
        .first()
    )


def _attach_ai_native_to_analysis_result(import_id: int, db: Session, ai_result: Optional[AIAnalysisResult] = None) -> Optional[dict]:
    result = ai_result or _latest_ai_result(import_id, db)
    if not result:
        return None
    record = _get_import_or_404(import_id, db)
    analysis_result = _analysis_result_for_import(import_id, db, auto_generate=True)
    analysis_result["ai_native"] = ai_result_to_dict(result)
    metadata = analysis_result.setdefault("export_metadata", {})
    warnings = metadata.setdefault("warnings", [])
    if "ai_native_attached" not in warnings:
        warnings.append("ai_native_attached")
    save_analysis_result(analysis_result)
    return analysis_result


def _safe_export_name(record: ImportRecord) -> str:
    stem = Path(record.original_filename or f"import-{record.id}").stem
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", stem).strip("_")
    return cleaned or f"import_{record.id}"


def _analysis_result_for_import(import_id: int, db: Session, *, missing_status_code: int = 409, auto_generate: bool = True) -> dict:
    record = _get_import_or_404(import_id, db)
    chat_id = _chat_id(import_id)
    expected_path = analysis_result_path(chat_id)
    print("[export] import_id=", import_id)
    print("[export] resolved chat_id=", chat_id)
    print("[export] analysis_result_path=", expected_path)
    print("[export] analysis_result_exists=", expected_path.exists())
    try:
        analysis_result = load_analysis_result(chat_id)
        ai_result = _latest_ai_result(import_id, db)
        if ai_result and not analysis_result.get("ai_native"):
            analysis_result["ai_native"] = ai_result_to_dict(ai_result)
        return analysis_result
    except FileNotFoundError:
        if auto_generate:
            generated = _generate_analysis_result_for_import(record, db)
            if generated:
                print("[export] analysis_result_auto_generated=", expected_path.exists())
                return generated
        raise HTTPException(
            status_code=missing_status_code,
            detail={
                "message": "analysis_result.json not found",
                "import_id": import_id,
                "chat_id": chat_id,
                "expected_path": str(expected_path),
            },
        )


def _generate_analysis_result_for_import(record: ImportRecord, db: Session) -> Optional[dict]:
    messages = (
        db.query(Message)
        .filter(Message.import_id == record.id)
        .order_by(Message.timestamp.asc(), Message.id.asc())
        .all()
    )
    if not messages:
        return None
    schema_messages = [_message_schema_for_analysis(message, record) for message in messages]
    analysis_result = generate_analysis_result(schema_messages, chat_name=record.original_filename)
    save_analysis_result(analysis_result)
    return analysis_result


def _message_schema_for_analysis(message: Message, record: ImportRecord) -> dict:
    chat_id = _chat_id(record.id)
    return {
        "message_id": message.message_id or f"msg_{message.id:06d}",
        "chat_id": message.chat_id or chat_id,
        "timestamp": message.timestamp,
        "sender": message.sender or "system",
        "text": message.text or message.content or "",
        "message_type": message.message_type or "unknown",
        "has_media": bool(message.has_media),
        "media_type": message.media_type,
        "reply_to": message.reply_to,
        "language": message.language or "unknown",
        "source_file": message.source_file or record.original_filename,
        "raw_line": message.raw_line or message.content or "",
        "created_at": message.created_at or record.created_at,
    }


def _analysis_status(import_id: int, db: Session) -> dict:
    record = _get_import_or_404(import_id, db)
    chat_id = _chat_id(import_id)
    expected_path = analysis_result_path(chat_id)
    generated_at = None
    export_ready = False
    if expected_path.exists():
        try:
            analysis_result = load_analysis_result(chat_id)
            generated_at = analysis_result.get("metadata", {}).get("generated_at")
            export_ready = bool(analysis_result.get("export_metadata", {}).get("export_ready", True))
        except Exception:
            export_ready = False
    return {
        "import_id": import_id,
        "chat_id": chat_id,
        "parsed": record.status == "success" and record.message_count > 0,
        "analysis_result_exists": expected_path.exists(),
        "analysis_result_path": str(expected_path),
        "export_ready": export_ready,
        "message_count": record.message_count,
        "analysis_generated_at": generated_at,
    }


def _legacy_export_output_path(import_id: int, export_type: str) -> Path:
    extension = {"excel": "xlsx", "pdf": "pdf", "markdown": "md"}[export_type]
    return REPORT_EXPORT_DIR / f"whatsapp_insight_report_{import_id}.{extension}"


def _log_pdf_export(output_path: Path, media_type: str, filename: str) -> None:
    exists = output_path.exists()
    size = output_path.stat().st_size if exists else 0
    header = b""
    if exists:
        with output_path.open("rb") as file:
            header = file.read(4)
    print("[pdf export] output_path=", output_path)
    print("[pdf export] exists=", exists)
    print("[pdf export] size=", size)
    print("[pdf export] media_type=", media_type)
    print("[pdf export] filename=", filename)
    print("[pdf export] header=", header)


def _attachment_header(filename: str) -> str:
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)
    return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}'


def _analysis_export_headers(analysis_result: dict, import_id: int, ext: str) -> dict[str, str]:
    metadata = analysis_result.get("metadata", {})
    chat_name = metadata.get("chat_name") or metadata.get("chat_id") or f"import-{import_id}"
    safe_chat_name = re.sub(r'[\\/:*?"<>|\s]+', "_", Path(chat_name).stem).strip("_") or f"import_{import_id}"
    export_date = datetime.utcnow().strftime("%Y%m%d")
    filename = f"{safe_chat_name}_analysis_result_report_{export_date}.{ext}"
    warnings = analysis_result.get("export_metadata", {}).get("warnings") or []
    return {
        "Content-Disposition": _attachment_header(filename),
        "X-Import-Id": str(import_id),
        "X-Chat-Name": quote(chat_name),
        "X-Report-Warnings": quote(",".join(warnings)),
    }


def _filtered_export_headers(
    record: ImportRecord,
    import_id: int,
    ext: str,
    sender: Optional[str],
    keyword: Optional[str],
    message_type: Optional[str],
    start_date: Optional[date],
    end_date: Optional[date],
) -> dict[str, str]:
    export_date = datetime.utcnow().strftime("%Y%m%d")
    suffix = _filtered_export_suffix(sender, keyword, message_type, start_date, end_date)
    filename = f"{_safe_export_name(record)}_filtered_messages_{suffix}_{export_date}.{ext}"
    return {
        "Content-Disposition": _attachment_header(filename),
        "X-Import-Id": str(import_id),
        "X-Chat-Name": quote(record.original_filename or f"import-{import_id}"),
    }


def _filtered_export_suffix(
    sender: Optional[str],
    keyword: Optional[str],
    message_type: Optional[str],
    start_date: Optional[date],
    end_date: Optional[date],
) -> str:
    parts = []
    if sender:
        parts.append(f"sender_{sender}")
    if keyword:
        parts.append(f"keyword_{keyword}")
    if message_type:
        parts.append(f"type_{message_type}")
    if start_date or end_date:
        parts.append(f"{start_date.isoformat() if start_date else 'start'}_{end_date.isoformat() if end_date else 'end'}")
    text = "_".join(parts) or "all"
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", text).strip("_")
    return cleaned[:90] or "all"


def _filtered_analysis_target(record: ImportRecord, sender: Optional[str], keyword: Optional[str]) -> str:
    if sender and keyword:
        return f"Filtered WhatsApp messages from {sender} containing keyword {keyword}: {record.original_filename}"
    if sender:
        return f"Filtered WhatsApp messages from {sender}: {record.original_filename}"
    if keyword:
        return f"Filtered WhatsApp messages containing keyword {keyword}: {record.original_filename}"
    return f"Filtered WhatsApp messages: {record.original_filename}"


def _ai_summary_export_headers(import_id: int, ext: str) -> dict[str, str]:
    export_date = datetime.utcnow().strftime("%Y%m%d")
    filename = f"ai_summary_report_{import_id}_{export_date}.{ext}"
    return {
        "Content-Disposition": _attachment_header(filename),
        "X-Import-Id": str(import_id),
    }


def _render_ai_summary_markdown(summary: dict) -> str:
    lines = [
        "# AI Summary",
        "",
        f"- Scenario: {summary.get('chat_scenario', 'unknown')}",
        f"- Time range: {summary.get('analysis_time_range', '')}",
        f"- Covered messages: {summary.get('covered_messages', 0)}",
        f"- Covered users: {summary.get('covered_users', 0)}",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
    ]
    for metric in ("engagement_score", "emotion_variance", "risk_score", "activity_score"):
        lines.append(f"| {metric} | {summary.get(metric, 0)} |")

    lines.extend(["", "## Executive Summary", ""])
    for item in summary.get("executive_summary") or []:
        if isinstance(item, dict):
            lines.append(f"- {item.get('label', 'item')}: {item.get('value', '')}")
        else:
            lines.append(f"- {item}")

    lines.extend(["", "## Conversation Dynamics", "", str(summary.get("conversation_dynamics") or "No data")])
    lines.extend(["", "## Actionable Insights", ""])
    for item in summary.get("actionable_insights") or []:
        if isinstance(item, dict):
            lines.append(f"- {item.get('action', item.get('basis', 'No data'))}")
        else:
            lines.append(f"- {item}")
    return "\n".join(lines).strip() + "\n"


def _message_type_label(message_type: str) -> str:
    return {"text": "text", "media": "media", "system": "system"}.get(message_type, message_type)


def _is_selectable_sender(sender: Optional[str]) -> bool:
    normalized = (sender or "").strip().lower()
    return normalized not in {"", "system", "unknown"}


def _export_headers(report_data: dict, ext: str) -> dict[str, str]:
    filename = f"{report_data['safe_chat_name']}_chat_analysis_report_{report_data['export_date']}.{ext}"
    return {
        "Content-Disposition": _attachment_header(filename),
        "X-Import-Id": str(report_data["import_id"]),
        "X-Chat-Name": quote(report_data["chat_name"]),
        "X-Report-Warnings": quote(",".join(report_data.get("validation_warnings") or [])),
    }


def _export_message_dict(message: Message) -> dict:
    return {
        "message_id": message.id,
        "timestamp": message.timestamp.isoformat(sep=" "),
        "sender": message.sender or "",
        "message_type": _message_type_label(message.message_type),
        "has_media": "yes" if message.has_media else "no",
        "content": message.content,
    }


def _usage_notes() -> list[dict[str, str]]:
    return [
        {"title": "Report source", "content": "The report is generated from the selected WhatsApp import and shared reportData."},
        {"title": "How to read", "content": "Start with basic information and overview, then review detail sections."},
        {"title": "Verify evidence", "content": "Use message IDs to locate original messages in message details."},
        {"title": "Module notes", "content": "Keyword, sender, risk, and opportunity sections summarize the same message set."},
        {"title": "Message details", "content": "Excel contains full message details; PDF and Markdown keep analysis sections concise."},
    ]


def _confidence_label(confidence: float) -> str:
    if confidence >= 0.8:
        return "high"
    if confidence >= 0.55:
        return "medium"
    if confidence > 0:
        return "low"
    return "unknown"


def _confidence_evidence(summary: dict) -> str:
    text = json.dumps(summary.get("confidence_report") or summary.get("scenario_report", {}).get("confidence") or {}, ensure_ascii=False)
    hits = [word for word in ("SELL", "BUY", "GB", "fiyat", "+7", "+8") if word.lower() in text.lower()]
    return f"{' / '.join(hits)} appears frequently" if hits else "No clear evidence"


def _message_time_range(messages: list[Message]) -> str:
    if not messages:
        return "No messages"
    return f"{messages[0].timestamp.isoformat(sep=' ')} - {messages[-1].timestamp.isoformat(sep=' ')}"




def _visual_summary(daily_stats: list[dict], hourly_message_stats: list[dict], hourly_user_stats: list[dict]) -> list[dict]:
    daily_peak = max(daily_stats, key=lambda item: item.get("message_count", 0), default={})
    hourly_peak = max(hourly_message_stats, key=lambda item: item.get("message_count", 0), default={})
    user_peak = max(hourly_user_stats, key=lambda item: item.get("user_count", 0), default={})
    return [
        {"name": "daily_peak", "value": f"{daily_peak.get('date', 'n/a')} / {daily_peak.get('message_count', 0)}", "methodology": "messages grouped by day"},
        {"name": "hourly_message_peak", "value": f"{hourly_peak.get('hour', 'n/a')}:00 / {hourly_peak.get('message_count', 0)}", "methodology": "messages grouped by hour"},
        {"name": "hourly_user_peak", "value": f"{user_peak.get('hour', 'n/a')}:00 / {user_peak.get('user_count', 0)}", "methodology": "unique senders grouped by hour"},
    ]


def _build_hot_keywords(items, fallback_words: list[dict]) -> list[dict]:
    source_items = items if items else [{"keyword": item.get("word"), "count": item.get("count")} for item in fallback_words]
    rows = []
    for index, item in enumerate((source_items or [])[:50], start=1):
        evidence = _normalize_evidence(item.get("representative_message") or (item.get("evidence") or [None])[0], "hot_keywords", item.get("keyword") or item.get("word"))
        rows.append({
            "rank": index,
            "keyword": item.get("keyword") or item.get("word") or "No data",
            "type": _trade_term_type_label(item.get("type") or item.get("category") or item.get("keyword") or item.get("word")),
            "count": item.get("count") or item.get("keyword_count") or item.get("occurrence_count") or 0,
            "representative_message_id": evidence["message_id"],
            "representative_timestamp": evidence["timestamp"],
            "representative_sender": evidence["sender"],
            "representative_content": evidence["content"],
        })
    return rows


def _build_active_traders(items, sender_counts: dict) -> list[dict]:
    source_items = items if items else [{"user": sender, "message_count": count} for sender, count in sorted(sender_counts.items(), key=lambda pair: pair[1], reverse=True)]
    rows = []
    for index, item in enumerate((source_items or [])[:50], start=1):
        evidence = _normalize_evidence(item.get("representative_message") or (item.get("evidence") or [None])[0], "active_senders", item.get("user") or item.get("sender"))
        rows.append({
            "rank": index,
            "sender": item.get("user") or item.get("sender") or item.get("username") or "No data",
            "message_count": item.get("message_count") or item.get("count") or 0,
            "role": item.get("role") or item.get("role_judgement") or item.get("type") or "No data",
            "main_content": item.get("main_content") or item.get("main_trade_content") or item.get("reason") or "No data",
            "active_period": item.get("active_period") or item.get("peak_time") or "No data",
            "representative_message_id": evidence["message_id"],
            "representative_content": evidence["content"],
        })
    return rows


def _normalize_evidence(item, source_module: str, supports: Optional[str] = None) -> dict:
    missing_id = "missing_message_id"
    if isinstance(item, Message):
        return {"message_id": item.id, "timestamp": item.timestamp.isoformat(sep=" "), "sender": item.sender or "", "content": item.content, "source_module": source_module, "supports": supports or source_module}
    if isinstance(item, dict):
        return {
            "message_id": item.get("message_id") or item.get("id") or missing_id,
            "timestamp": item.get("timestamp") or item.get("time") or "",
            "sender": item.get("sender") or item.get("user") or "",
            "content": item.get("content") or item.get("excerpt") or item.get("raw_line") or "",
            "source_module": source_module,
            "supports": supports or item.get("supports") or source_module,
        }
    if isinstance(item, str):
        match = re.search(r"#?(\d+)\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*(.+)", item)
        if match:
            return {"message_id": match.group(1), "timestamp": match.group(2).strip(), "sender": match.group(3).strip(), "content": match.group(4).strip(), "source_module": source_module, "supports": supports or source_module}
        return {"message_id": missing_id, "timestamp": "", "sender": "", "content": item, "source_module": source_module, "supports": supports or source_module}
    return {"message_id": missing_id, "timestamp": "", "sender": "", "content": "", "source_module": source_module, "supports": supports or source_module}


def _collect_report_evidence(summary: dict) -> list[dict]:
    evidence_rows = []
    def walk(value, source_module: str):
        if isinstance(value, dict):
            if any(key in value for key in ("message_id", "content", "excerpt", "raw_line")):
                evidence_rows.append(_normalize_evidence(value, source_module))
            for key, child in value.items():
                walk(child, str(key))
        elif isinstance(value, list):
            for child in value:
                walk(child, source_module)
    walk(summary, "summary")
    unique = []
    seen = set()
    for row in evidence_rows:
        key = (str(row["message_id"]), row["source_module"], row["content"][:80])
        if key not in seen:
            unique.append(row)
            seen.add(key)
    return unique[:100]


def _validate_report_modules(data: dict) -> list[str]:
    required = ["import_id", "chat_name", "message_count", "participant_count", "daily_stats", "hourly_message_stats", "hourly_user_stats", "top_keywords", "top_senders", "evidence"]
    return [key for key in required if key not in data]


def _stringify_module(value) -> str:
    if value is None:
        return "No data"
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def _trade_term_type_label(value) -> str:
    text_value = str(value or "").lower()
    if any(term in text_value for term in ("sell", "sat", "wts")):
        return "sell"
    if any(term in text_value for term in ("buy", "al", "wtb")):
        return "buy"
    if any(term in text_value for term in ("gb", "gold", "coin")):
        return "currency"
    if any(term in text_value for term in ("price", "fiyat", "$", "tl")):
        return "price"
    return "other"


def _table_or_empty(header: list[object], rows: list[list[object]]) -> list[list[object]]:
    return [header] + (rows if rows else [["No data"] + [""] * (len(header) - 1)])


def _dict_rows(value) -> list[list[object]]:
    if not value:
        return [["note", "No data"]]
    if isinstance(value, list):
        return [[f"item {index}", _stringify_module(item)] for index, item in enumerate(value, start=1)] or [["note", "No data"]]
    if isinstance(value, dict):
        return [[str(key), _stringify_module(item)] for key, item in value.items()] or [["note", "No data"]]
    return [["value", _stringify_module(value)]]


def _risk_rows(risks) -> list[list[object]]:
    rows = []
    for item in risks or []:
        evidence = _normalize_evidence((item.get("evidence") or [None])[0] if isinstance(item, dict) else None, "risk")
        rows.append([
            item.get("risk_type") or item.get("type") or "unknown",
            item.get("severity") or item.get("risk_level") or "No data",
            item.get("affected_user_count") or item.get("user_count") or 0,
            item.get("summary") or item.get("risk_summary") or "No data",
            item.get("suggested_action") or "No data",
            evidence["message_id"],
            evidence["content"],
        ])
    return rows


def _warning_rows(report_data: dict) -> list[list[object]]:
    warnings = report_data.get("validation_warnings") or []
    return [["validation_warning", ", ".join(warnings)]] if warnings else []


def _build_report_data(import_id: int, db: Session) -> dict:
    record = _get_import_or_404(import_id, db)
    messages = db.query(Message).filter(Message.import_id == import_id).order_by(Message.timestamp.asc(), Message.id.asc()).all()
    overview = build_overview(messages) if messages else {"total_messages": 0, "participant_count": 0, "sender_counts": {}, "daily_trend": [], "hourly_activity": [], "top_words": [], "emoji_count": 0, "media_message_count": 0}
    summary = _latest_summary(import_id, db) or {}
    report = summary.get("scenario_report") or {}
    report_overview = report.get("overview") or {}
    trade_overview = report.get("trade_overview") or {}
    daily_stats = [{"date": item.get("date"), "message_count": item.get("count", 0)} for item in overview.get("daily_trend", [])]
    hourly_message_stats = [{"hour": item.get("hour"), "message_count": item.get("count", 0)} for item in overview.get("hourly_activity", [])]
    hourly_user_stats = [{"hour": item.get("hour"), "user_count": item.get("count", 0)} for item in overview.get("hourly_active_users", [])]
    sender_counts = overview.get("sender_counts", {})
    data = {
        "report_title": "WhatsApp Chat Analysis Report",
        "chat_name": record.original_filename,
        "safe_chat_name": _safe_export_name(record),
        "chat_scenario": _scenario_label(summary.get("chat_scenario")) if summary else "No AI report",
        "generated_at": datetime.utcnow().isoformat(sep=" "),
        "import_id": record.id,
        "message_count": overview.get("total_messages", record.message_count),
        "participant_count": overview.get("participant_count", record.participant_count),
        "time_range": report_overview.get("time_range", _message_time_range(messages)),
        "daily_stats": daily_stats,
        "hourly_message_stats": hourly_message_stats,
        "hourly_user_stats": hourly_user_stats,
        "top_keywords": _build_hot_keywords(report.get("hot_keywords") or report.get("top_keywords") or [], overview.get("top_words", [])),
        "top_senders": _build_active_traders(report.get("active_traders") or report.get("top_senders") or [], sender_counts),
        "risk_governance": summary.get("risk_analysis", {}).get("items", []),
        "evidence": _collect_report_evidence(summary),
        "messages": [_export_message_dict(message) for message in messages],
        "usage_notes": _usage_notes(),
        "overview": {
            "ai_summary": summary.get("overall_analysis", {}).get("summary") or report_overview.get("summary") or "No data",
            "core_conclusion": report_overview.get("summary") or "No data",
            "key_risks": _stringify_module(summary.get("risk_analysis", {}).get("items", [])[:3]),
            "operation_suggestions": _stringify_module(summary.get("operational_opportunities", {})),
        },
    }
    data["visual_summary"] = _visual_summary(daily_stats, hourly_message_stats, hourly_user_stats)
    data["validation_warnings"] = _validate_report_modules(data)
    return data


def _build_excel_sheets(report_data: dict) -> dict[str, list[list[object]]]:
    return {
        "Overview": [["Metric", "Value"], ["Chat", report_data["chat_name"]], ["Messages", report_data["message_count"]], ["Participants", report_data["participant_count"]]],
        "Daily": _table_or_empty(["Date", "Messages"], [[item["date"], item["message_count"]] for item in report_data["daily_stats"]]),
        "Hourly": _table_or_empty(["Hour", "Messages"], [[item["hour"], item["message_count"]] for item in report_data["hourly_message_stats"]]),
        "Messages": [["message_id", "timestamp", "sender", "message_type", "has_media", "content"]] + [[message["message_id"], message["timestamp"], message["sender"], message["message_type"], message["has_media"], message["content"]] for message in report_data["messages"]],
    }


def _build_xlsx(sheets: dict[str, list[list[object]]]) -> bytes:
    shared_strings: list[str] = []
    with io.BytesIO() as buffer:
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", _xlsx_content_types(len(sheets)))
            archive.writestr("_rels/.rels", "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"xl/workbook.xml\"/></Relationships>")
            archive.writestr("xl/_rels/workbook.xml.rels", _xlsx_workbook_rels(len(sheets)))
            archive.writestr("xl/workbook.xml", _xlsx_workbook(list(sheets.keys())))
            archive.writestr("xl/styles.xml", "<?xml version=\"1.0\" encoding=\"UTF-8\"?><styleSheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"><fonts count=\"1\"><font><sz val=\"11\"/><name val=\"Calibri\"/></font></fonts><fills count=\"1\"><fill><patternFill patternType=\"none\"/></fill></fills><borders count=\"1\"><border/></borders><cellStyleXfs count=\"1\"><xf/></cellStyleXfs><cellXfs count=\"1\"><xf/></cellXfs></styleSheet>")
            for index, rows in enumerate(sheets.values(), start=1):
                archive.writestr(f"xl/worksheets/sheet{index}.xml", _xlsx_sheet(rows))
        return buffer.getvalue()


def _xlsx_content_types(sheet_count: int) -> str:
    sheets = "".join(f'<Override PartName="/xl/worksheets/sheet{index}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for index in range(1, sheet_count + 1))
    return f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>{sheets}</Types>'


def _xlsx_workbook_rels(sheet_count: int) -> str:
    rels = "".join(f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{index}.xml"/>' for index in range(1, sheet_count + 1))
    rels += f'<Relationship Id="rId{sheet_count + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    return f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>'


def _xlsx_workbook(sheet_names: list[str]) -> str:
    sheets = "".join(f'<sheet name="{escape(name[:31])}" sheetId="{index}" r:id="rId{index}"/>' for index, name in enumerate(sheet_names, start=1))
    return f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>{sheets}</sheets></workbook>'


def _xlsx_sheet(rows: list[list[object]]) -> str:
    row_xml = []
    for row_index, row in enumerate(rows, start=1):
        cells = []
        for col_index, value in enumerate(row, start=1):
            ref = f"{_excel_col(col_index)}{row_index}"
            text_value = escape(str(value if value is not None else ""))
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text_value}</t></is></c>')
        row_xml.append(f'<row r="{row_index}">{"".join(cells)}</row>')
    return f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(row_xml)}</sheetData></worksheet>'


def _excel_col(index: int) -> str:
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _build_markdown_report(report_data: dict) -> str:
    lines = ["# WhatsApp Chat Analysis Report", "", f"- Chat: {report_data['chat_name']}", f"- Messages: {report_data['message_count']}", f"- Participants: {report_data['participant_count']}", ""]
    lines += _markdown_table("Daily Messages", ["Date", "Messages"], [[item["date"], item["message_count"]] for item in report_data["daily_stats"]])
    lines += _markdown_table("Top Senders", ["Rank", "Sender", "Messages"], [[item["rank"], item["sender"], item["message_count"]] for item in report_data["top_senders"][:20]])
    return "\n".join(lines)


def _build_pdf_report(report_data: dict) -> bytes:
    return _build_markdown_report(report_data).encode("utf-8")


def _pdf_text(value) -> str:
    return str(value or "")


def _replace_pdf_emoji(text: str) -> str:
    return text


def _pdf_key_value_table(title: str, data, heading_style, text_style) -> list:
    return []


def _pdf_table(title: str, headers: list, rows: list[list[object]], heading_style, text_style) -> list:
    return []


def _markdown_warnings(report_data: dict) -> list[str]:
    warnings = report_data.get("validation_warnings") or []
    return ["", f"> Missing modules: {', '.join(warnings)}"] if warnings else []


def _markdown_section(title: str, rows: list[list[object]]) -> list[str]:
    return _markdown_table(title, ["Key", "Value"], rows)


def _markdown_table(title: str, headers: list[str], rows: list[list[object]]) -> list[str]:
    safe_rows = rows if rows else [["No data"] + [""] * (len(headers) - 1)]
    lines = ["", f"## {title}", "", "| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    lines += ["| " + " | ".join(_md_cell(cell) for cell in row) + " |" for row in safe_rows]
    return lines


def _md_cell(value) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def _scenario_label(scenario: Optional[str]) -> str:
    labels = {
        "customer_private_chat": "customer_private_chat",
        "official_support_group": "official_support_group",
        "game_trade_group": "game_trade_group",
        "game_community_group": "game_community_group",
        "kol_cooperation": "kol_cooperation",
        "payment_support": "payment_support",
        "unknown": "unknown",
    }
    return labels.get(scenario or "unknown", "unknown")

def _build_overview_from_db(
    import_id: int,
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    timezone: str = "Europe/Istanbul",
) -> dict:
    base_query = get_messages_by_import_and_date_range(import_id, db, start_date, end_date)
    total_messages = base_query.with_entities(func.count(Message.id)).scalar() or 0
    sender_rows = (
        base_query.with_entities(Message.sender, func.count(Message.id))
        .filter(Message.sender.is_not(None))
        .group_by(Message.sender)
        .all()
    )
    sender_counts = {sender: count for sender, count in sender_rows}
    timestamps = [
        timestamp
        for (timestamp,) in base_query.with_entities(Message.timestamp).all()
    ]
    content_rows = (
        base_query.with_entities(Message.content, Message.has_media)
        .all()
    )
    local_timestamps = [_local_datetime(timestamp, timezone) for timestamp in timestamps]
    trend, trend_granularity = build_time_trend(local_timestamps)
    hourly_counter = Counter(timestamp.hour for timestamp in local_timestamps)
    hourly_users: dict[int, set[str]] = {}
    for timestamp, sender in base_query.with_entities(Message.timestamp, Message.sender).filter(Message.sender.is_not(None)).all():
        hourly_users.setdefault(_local_datetime(timestamp, timezone).hour, set()).add(sender)
    contents = [content for content, _has_media in content_rows]
    emoji_count = sum(len(EMOJI_RE.findall(content)) for content in contents)
    media_count = sum(bool(has_media) for _content, has_media in content_rows)
    return {
        "total_messages": total_messages,
        "participant_count": len(sender_counts),
        "sender_counts": sender_counts,
        "daily_trend": trend,
        "trend_granularity": trend_granularity,
        "hourly_activity": [{"hour": hour, "count": hourly_counter.get(hour, 0)} for hour in range(24)],
        "hourly_active_users": [{"hour": hour, "count": len(hourly_users.get(hour, set()))} for hour in range(24)],
        "top_words": extract_top_words_from_texts(contents, limit=10),
        "emoji_count": emoji_count,
        "media_message_count": media_count,
    }


def _local_datetime(timestamp: datetime, timezone: str) -> datetime:
    offsets = {"Europe/Istanbul": 3, "Asia/Shanghai": 8, "UTC": 0}
    tz = datetime_timezone(timedelta(hours=offsets.get(timezone, 3)))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=datetime_timezone.utc)
    return timestamp.astimezone(tz)


def _date_filter(column, value: Optional[date]):
    return column.is_(None) if value is None else column == value


def _format_analysis_range(start_date: Optional[date], end_date: Optional[date]) -> str:
    if not start_date and not end_date:
        return "all messages"
    if start_date and end_date:
        return f"{start_date.isoformat()} to {end_date.isoformat()}"
    if start_date:
        return f"from {start_date.isoformat()}"
    return f"until {end_date.isoformat()}"


def _ensure_analysis_range_columns() -> None:
    inspector = inspect(engine)
    with engine.begin() as connection:
        import_columns = {column["name"] for column in inspector.get_columns("imports")}
        if "chat_type" not in import_columns:
            connection.execute(text("ALTER TABLE imports ADD COLUMN chat_type TEXT DEFAULT 'unknown'"))
        message_columns = {column["name"] for column in inspector.get_columns("messages")}
        message_column_defs = {
            "message_id": "TEXT",
            "chat_id": "TEXT",
            "text": "TEXT",
            "media_type": "TEXT",
            "reply_to": "TEXT",
            "language": "TEXT DEFAULT 'unknown'",
            "source_file": "TEXT",
            "created_at": "DATETIME",
        }
        for column_name, column_def in message_column_defs.items():
            if column_name not in message_columns:
                connection.execute(text(f"ALTER TABLE messages ADD COLUMN {column_name} {column_def}"))
        for table_name in ("analysis_cache", "analysis_results"):
            columns = {column["name"] for column in inspector.get_columns(table_name)}
            if "start_date" not in columns:
                connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN start_date DATE"))
            if "end_date" not in columns:
                connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN end_date DATE"))
            if "analysis_mode" not in columns:
                connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN analysis_mode TEXT DEFAULT 'auto'"))


_ensure_analysis_range_columns()
