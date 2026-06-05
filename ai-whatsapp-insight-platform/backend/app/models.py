from datetime import datetime

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base


class ImportRecord(Base):
    __tablename__ = "imports"

    id = Column(Integer, primary_key=True, index=True)
    original_filename = Column(String, nullable=False)
    saved_path = Column(String, nullable=False)
    source_type = Column(String, nullable=False)
    status = Column(String, nullable=False, default="pending")
    chat_type = Column(String, nullable=False, default="unknown")
    message_count = Column(Integer, nullable=False, default=0)
    participant_count = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    messages = relationship("Message", back_populates="import_record", cascade="all, delete-orphan")
    analysis_results = relationship("AnalysisResult", back_populates="import_record", cascade="all, delete-orphan")
    analysis_cache_entries = relationship("AnalysisCache", back_populates="import_record", cascade="all, delete-orphan")
    ai_analysis_results = relationship("AIAnalysisResult", back_populates="import_record", cascade="all, delete-orphan")
    chat_embeddings = relationship("ChatEmbedding", back_populates="import_record", cascade="all, delete-orphan")
    analysis_jobs = relationship("AnalysisJob", back_populates="import_record", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    import_id = Column(Integer, ForeignKey("imports.id"), nullable=False, index=True)
    message_id = Column(String, nullable=True, index=True)
    chat_id = Column(String, nullable=True, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    sender = Column(String, nullable=True, index=True)
    text = Column(Text, nullable=True)
    content = Column(Text, nullable=False)
    message_type = Column(String, nullable=False)
    has_media = Column(Boolean, nullable=False, default=False)
    media_type = Column(String, nullable=True)
    reply_to = Column(String, nullable=True)
    language = Column(String, nullable=True, default="unknown")
    source_file = Column(String, nullable=True)
    raw_line = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    import_record = relationship("ImportRecord", back_populates="messages")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id = Column(Integer, primary_key=True, index=True)
    import_id = Column(Integer, ForeignKey("imports.id"), nullable=False, index=True)
    start_date = Column(Date, nullable=True, index=True)
    end_date = Column(Date, nullable=True, index=True)
    analysis_mode = Column(String, nullable=False, default="auto", index=True)
    result_type = Column(String, nullable=False)
    result_json = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    import_record = relationship("ImportRecord", back_populates="analysis_results")


class AnalysisCache(Base):
    __tablename__ = "analysis_cache"

    id = Column(Integer, primary_key=True, index=True)
    import_id = Column(Integer, ForeignKey("imports.id"), nullable=False, index=True)
    start_date = Column(Date, nullable=True, index=True)
    end_date = Column(Date, nullable=True, index=True)
    analysis_mode = Column(String, nullable=False, default="auto", index=True)
    result_type = Column(String, nullable=False, index=True)
    cache_json = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    import_record = relationship("ImportRecord", back_populates="analysis_cache_entries")


class AIAnalysisResult(Base):
    __tablename__ = "ai_analysis_results"

    id = Column(Integer, primary_key=True, index=True)
    upload_id = Column(Integer, ForeignKey("imports.id"), nullable=False, index=True)
    scene = Column(String, nullable=False, default="unknown", index=True)
    modules_json = Column(Text, nullable=False, default="{}")
    keywords_json = Column(Text, nullable=False, default="{}")
    sentiment_json = Column(Text, nullable=False, default="{}")
    insights_json = Column(Text, nullable=False, default="{}")
    report_markdown = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    import_record = relationship("ImportRecord", back_populates="ai_analysis_results")


class ChatEmbedding(Base):
    __tablename__ = "chat_embeddings"

    id = Column(Integer, primary_key=True, index=True)
    upload_id = Column(Integer, ForeignKey("imports.id"), nullable=False, index=True)
    index_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    import_record = relationship("ImportRecord", back_populates="chat_embeddings")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String, nullable=False, unique=True, index=True)
    import_id = Column(Integer, ForeignKey("imports.id"), nullable=False, index=True)
    status = Column(String, nullable=False, default="queued", index=True)
    progress = Column(String, nullable=False, default="queued")
    error = Column(Text, nullable=True)
    payload_hash = Column(String, nullable=False, index=True)
    payload_json = Column(Text, nullable=False)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    import_record = relationship("ImportRecord", back_populates="analysis_jobs")
