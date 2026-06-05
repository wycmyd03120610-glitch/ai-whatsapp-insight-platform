from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ImportOut(BaseModel):
    id: int
    original_filename: str
    saved_path: str
    source_type: str
    status: str
    chat_type: Literal["group", "direct", "unknown"]
    message_count: int
    participant_count: int
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class RenameImportRequest(BaseModel):
    name: str


class UpdateChatTypeRequest(BaseModel):
    chat_type: Literal["group", "direct", "unknown"]


class CreateAiSummaryRequest(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    analysis_mode: Literal["auto", "group", "direct"] = "auto"
    scenario_override: Literal[
        "auto",
        "customer_private_chat",
        "official_support_group",
        "game_trade_group",
        "game_community_group",
        "kol_cooperation",
        "unknown",
    ] = "auto"
    operator_sender: Optional[str] = None
    force_refresh: bool = False
    timezone: Literal["Europe/Istanbul", "Asia/Shanghai", "UTC"] = "Europe/Istanbul"


class AiSummaryJobResponse(BaseModel):
    job_id: str
    import_id: int
    status: Literal["queued", "running", "succeeded", "failed"]
    progress: str
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MessageOut(BaseModel):
    id: int
    import_id: int
    message_id: Optional[str] = None
    chat_id: Optional[str] = None
    timestamp: datetime
    sender: Optional[str]
    text: Optional[str] = None
    content: str
    message_type: str
    has_media: bool
    media_type: Optional[str] = None
    reply_to: Optional[str] = None
    language: Optional[str] = "unknown"
    source_file: Optional[str] = None
    raw_line: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PaginatedMessages(BaseModel):
    items: List[MessageOut]
    total: int
    page: int
    page_size: int


class MessageLocateResponse(BaseModel):
    exists: bool
    message_id: int
    global_index: Optional[int] = None
    page: Optional[int] = None
    page_size: int
    index_in_page: Optional[int] = None
    in_current_filter: bool = True


class UploadResponse(BaseModel):
    import_record: ImportOut


class BatchUploadResult(BaseModel):
    filename: str
    status: Literal["success", "failed"]
    import_id: Optional[int]
    message_count: int
    participant_count: int
    error_message: Optional[str]


class BatchUploadResponse(BaseModel):
    total: int
    success: int
    failed: int
    results: List[BatchUploadResult]


class TrendItem(BaseModel):
    date: str
    count: int


class TopWordItem(BaseModel):
    word: str
    count: int


class TopPhraseItem(BaseModel):
    phrase: str
    count: int


class ActiveUserItem(BaseModel):
    sender: str
    count: int


class OverviewResponse(BaseModel):
    total_messages: int
    participant_count: int
    sender_counts: Dict[str, int]
    daily_trend: List[TrendItem]
    trend_granularity: str
    hourly_activity: List[Dict[str, int]]
    hourly_active_users: List[Dict[str, int]] = []
    top_words: List[TopWordItem]
    emoji_count: int
    media_message_count: int


class ConversationStructure(BaseModel):
    top_user_message_share: float
    active_core_ratio: float
    active_core_user_count: int


class OverallAnalysis(BaseModel):
    total_messages: int
    active_days: int
    average_daily_messages: float
    peak_active_period: str
    silent_periods: List[str]
    newcomer_trend: List[TrendItem]
    system_message_ratio: float
    late_night_activity_ratio: float
    summary: str
    conversation_structure: ConversationStructure


class UserPortraitItem(BaseModel):
    username: str
    reason: str
    message_count: int
    keywords: List[str]
    evidence: List[str]
    score: Optional[int] = None


class UserPortraits(BaseModel):
    role_profiles: List[Dict[str, Any]] = []
    super_active_users: List[UserPortraitItem]
    lurkers: List[UserPortraitItem]
    problem_users: List[UserPortraitItem]
    emotional_users: List[UserPortraitItem]
    admins: List[UserPortraitItem]
    suspected_support: List[UserPortraitItem]
    suspected_high_value_users: List[UserPortraitItem]
    suspected_ad_users: List[UserPortraitItem]


class IssueCluster(BaseModel):
    category: str
    count: int
    top_users: List[ActiveUserItem]
    peak_hour: Optional[str]
    summary: Optional[str] = None
    affected_user_count: Optional[int] = None
    is_recurring: Optional[bool] = None
    resolved: Optional[bool] = None
    suggested_action: Optional[str] = None
    examples: List[str]


class IssueAnalysis(BaseModel):
    clusters: List[IssueCluster]


class SentimentPeriod(BaseModel):
    start_date: str
    end_date: str
    count: int
    main_issue: str


class SentimentAnalysis(BaseModel):
    distribution: Dict[str, int]
    concentrated_complaint_periods: List[SentimentPeriod]
    summary: str


class RiskEvidence(BaseModel):
    timestamp: datetime
    sender: Optional[str]
    excerpt: str


class RiskItem(BaseModel):
    risk_type: str
    severity: str
    risk_score: Optional[int] = None
    risk_level: Optional[str] = None
    is_recurring: Optional[bool] = None
    summary: str
    evidence: List[RiskEvidence]


class RiskAnalysis(BaseModel):
    items: List[RiskItem]


class NamedCountItem(BaseModel):
    name: str
    count: int


class OpportunityUserItem(BaseModel):
    username: str
    reason: str
    evidence: List[str]
    active_period: Optional[str] = None
    message_count: Optional[int] = None


class RegionCountItem(BaseModel):
    region: str
    count: int


class OperationalOpportunities(BaseModel):
    high_frequency_demands: List[str]
    most_requested_features: List[TopPhraseItem]
    most_mentioned_games: List[NamedCountItem]
    potential_paying_users: List[OpportunityUserItem]
    kol_users: List[OpportunityUserItem]
    active_regions: List[RegionCountItem]


class HourCountItem(BaseModel):
    hour: int
    count: int


class BehaviorAnalysis(BaseModel):
    average_response_gap_minutes: float
    question_ratio: float
    weekend_vs_weekday_ratio: float


class TimePatterns(BaseModel):
    active_hours: List[HourCountItem]
    hourly_active_users: List[HourCountItem] = []
    weekday_message_count: int
    weekend_message_count: int
    late_night_user_ratio: float
    peak_period: str
    behavior_analysis: BehaviorAnalysis


class KeywordAnalysis(BaseModel):
    top_words: List[TopWordItem]
    top_phrases: List[TopPhraseItem]


class IssueMentionItem(BaseModel):
    category: str
    count: int


class KeyUserItem(BaseModel):
    username: str
    recent_7d_complaints: int
    issue_mentions: List[IssueMentionItem]
    sentiment: str
    recommendation: str


class RawStatistics(BaseModel):
    total_messages: int
    participant_count: int
    sender_counts: Dict[str, int]
    top_words: List[TopWordItem]
    top_phrases: List[TopPhraseItem]
    emoji_count: int
    media_message_count: int


class AiSummaryResponse(BaseModel):
    generated_at: datetime
    analysis_target: str
    analysis_time_range: str
    chat_type: Literal["group", "direct", "unknown"] = "unknown"
    analysis_mode: Literal["auto", "group", "direct"] = "auto"
    effective_analysis_mode: Literal["group", "direct"] = "group"
    chat_scenario: Literal[
        "customer_private_chat",
        "official_support_group",
        "game_trade_group",
        "game_community_group",
        "kol_cooperation",
        "payment_support",
        "unknown",
    ] = "unknown"
    scenario_confidence: float = 0
    confidence_report: Dict[str, Any] = {}
    report_generation_limits: Dict[str, Any] = {}
    operator_sender: Optional[str] = None
    timezone: str = "Europe/Istanbul"
    covered_messages: int
    covered_users: int
    overall_analysis: OverallAnalysis
    user_portraits: UserPortraits
    issue_analysis: IssueAnalysis
    sentiment_analysis: SentimentAnalysis
    risk_analysis: RiskAnalysis
    operational_opportunities: OperationalOpportunities
    time_patterns: TimePatterns
    keyword_analysis: KeywordAnalysis
    key_users: List[KeyUserItem]
    raw_statistics: RawStatistics
    group_overview: Dict[str, Any] = Field(default_factory=dict)
    group_purpose_analysis: Dict[str, Any] = Field(default_factory=dict)
    topic_analysis: List[Any] = Field(default_factory=list)
    structured_risk_analysis: Dict[str, Any] = Field(default_factory=dict)
    action_suggestions: List[Any] = Field(default_factory=list)
    executive_summary: List[Any] = Field(default_factory=list)
    conversation_dynamics: str = ""
    behavior_patterns: List[Any] = Field(default_factory=list)
    emotion_timeline: List[Any] = Field(default_factory=list)
    key_moments: List[Any] = Field(default_factory=list)
    risk_signals: List[Any] = Field(default_factory=list)
    actionable_insights: List[Any] = Field(default_factory=list)
    engagement_score: float = 0
    emotion_variance: float = 0
    risk_score: float = 0
    activity_score: float = 0
    scenario_report: Dict[str, Any] = {}
    group_report: Optional[Dict[str, Any]] = None
    direct_report: Optional[Dict[str, Any]] = None
