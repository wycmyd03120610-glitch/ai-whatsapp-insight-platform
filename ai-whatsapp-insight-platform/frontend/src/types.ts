export interface ImportRecord {
  id: number;
  original_filename: string;
  saved_path: string;
  source_type: "txt" | "zip" | "csv" | "xlsx" | "unknown";
  status: "pending" | "success" | "failed";
  chat_type: ChatType;
  message_count: number;
  participant_count: number;
  error_message: string | null;
  created_at: string;
}

export type ChatType = "group" | "direct" | "unknown";
export type AnalysisMode = "auto" | "group" | "direct";
export type ChatScenario =
  | "auto"
  | "customer_private_chat"
  | "official_support_group"
  | "game_trade_group"
  | "game_community_group"
  | "kol_cooperation"
  | "unknown";
export type InsightTimezone = "Europe/Istanbul" | "Asia/Shanghai" | "UTC";

export interface BatchUploadResult {
  filename: string;
  status: "success" | "failed";
  import_id: number | null;
  message_count: number;
  participant_count: number;
  error_message: string | null;
}

export interface BatchUploadResponse {
  total: number;
  success: number;
  failed: number;
  results: BatchUploadResult[];
}

export interface Message {
  id: number;
  import_id: number;
  message_id?: string | null;
  timestamp: string;
  sender: string | null;
  content: string;
  message_type: "text" | "media" | "system" | "deleted" | "unknown";
  has_media: boolean;
  source_file?: string | null;
  raw_line: string;
}

export interface PaginatedMessages {
  items: Message[];
  total: number;
  page: number;
  page_size: number;
}

export type AnalysisJobStatus = "queued" | "running" | "succeeded" | "failed";

export interface AiSummaryJob {
  job_id: string;
  import_id: number;
  status: AnalysisJobStatus;
  progress: string;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface MessageLocateResult {
  exists: boolean;
  message_id: number;
  global_index: number | null;
  page: number | null;
  page_size: number;
  index_in_page: number | null;
  in_current_filter: boolean;
}

export interface MessageFilters {
  keyword: string;
  sender: string;
  message_type: "all" | Message["message_type"];
}

export interface FilteredMessageAnalysis {
  filter: {
    sender: string | null;
    keyword: string | null;
    message_type: string | null;
    start_date: string | null;
    end_date: string | null;
  };
  total: number;
  summary: string;
  top_words: Array<{ word: string; count: number }>;
  top_phrases: Array<{ phrase: string; count: number }>;
  topics: Array<{ category?: string; topic?: string; count: number; summary?: string }>;
  sentiment_summary: string;
  active_senders: Record<string, number>;
  sample_messages: Array<{
    message_id: number;
    timestamp: string;
    sender: string;
    message_type: string;
    has_media: string;
    content: string;
  }>;
}

export interface Overview {
  total_messages: number;
  participant_count: number;
  sender_counts: Record<string, number>;
  daily_trend: Array<{ date: string; count: number }>;
  trend_granularity: "day" | "week" | "month";
  hourly_activity: Array<{ hour: number; count: number }>;
  hourly_active_users: Array<{ hour: number; count: number }>;
  top_words: Array<{ word: string; count: number }>;
  emoji_count: number;
  media_message_count: number;
}

export interface UserPortraitItem {
  username: string;
  reason: string;
  message_count: number;
  keywords: string[];
  evidence: string[];
  score?: number;
}

export interface AiSummary {
  generated_at: string;
  analysis_target: string;
  analysis_time_range: string;
  chat_type: ChatType;
  analysis_mode: AnalysisMode;
  effective_analysis_mode: "group" | "direct";
  chat_scenario:
    | "customer_private_chat"
    | "official_support_group"
    | "game_trade_group"
    | "game_community_group"
    | "kol_cooperation"
    | "payment_support"
    | "unknown";
  scenario_confidence: number;
  confidence_report?: Record<string, any>;
  operator_sender: string | null;
  timezone: string;
  covered_messages: number;
  covered_users: number;
  overall_analysis: {
    total_messages: number;
    active_days: number;
    average_daily_messages: number;
    peak_active_period: string;
    silent_periods: string[];
    newcomer_trend: Array<{ date: string; count: number }>;
    system_message_ratio: number;
    late_night_activity_ratio: number;
    summary: string;
    conversation_structure: {
      top_user_message_share: number;
      active_core_ratio: number;
      active_core_user_count: number;
    };
  };
  user_portraits: {
    super_active_users: UserPortraitItem[];
    lurkers: UserPortraitItem[];
    problem_users: UserPortraitItem[];
    emotional_users: UserPortraitItem[];
    admins: UserPortraitItem[];
    suspected_support: UserPortraitItem[];
    suspected_high_value_users: UserPortraitItem[];
    suspected_ad_users: UserPortraitItem[];
  };
  issue_analysis: {
    clusters: Array<{
      category: string;
      count: number;
      top_users: Array<{ sender: string; count: number }>;
      peak_hour: string | null;
      examples: string[];
    }>;
  };
  sentiment_analysis: {
    distribution: Record<string, number>;
    concentrated_complaint_periods: Array<{
      start_date: string;
      end_date: string;
      count: number;
      main_issue: string;
    }>;
    summary: string;
  };
  risk_analysis: {
    items: Array<{
      risk_type: string;
      severity: string;
      summary: string;
      evidence: Array<{ timestamp: string; sender: string | null; excerpt: string }>;
    }>;
  };
  operational_opportunities: {
    high_frequency_demands: string[];
    most_requested_features: Array<{ phrase: string; count: number }>;
    most_mentioned_games: Array<{ name: string; count: number }>;
    potential_paying_users: Array<{ username: string; reason: string; evidence: string[] }>;
    kol_users: Array<{ username: string; reason: string; evidence: string[] }>;
    active_regions: Array<{ region: string; count: number }>;
  };
  time_patterns: {
    active_hours: Array<{ hour: number; count: number }>;
    hourly_active_users: Array<{ hour: number; count: number }>;
    weekday_message_count: number;
    weekend_message_count: number;
    late_night_user_ratio: number;
    peak_period: string;
    behavior_analysis: {
      average_response_gap_minutes: number;
      question_ratio: number;
      weekend_vs_weekday_ratio: number;
    };
  };
  keyword_analysis: {
    top_words: Array<{ word: string; count: number }>;
    top_phrases: Array<{ phrase: string; count: number }>;
  };
  key_users: Array<{
    username: string;
    recent_7d_complaints: number;
    issue_mentions: Array<{ category: string; count: number }>;
    sentiment: string;
    recommendation: string;
  }>;
  raw_statistics: {
    total_messages: number;
    participant_count: number;
    sender_counts: Record<string, number>;
    top_words: Array<{ word: string; count: number }>;
    top_phrases: Array<{ phrase: string; count: number }>;
    emoji_count: number;
    media_message_count: number;
  };
  scenario_report: any;
  group_report?: any;
  direct_report?: any;
}

export interface DateRange {
  start_date?: string;
  end_date?: string;
}

export type AIModuleType =
  | "keyword_analysis"
  | "sentiment_analysis"
  | "bug_analysis"
  | "complaint_analysis"
  | "active_users"
  | "core_users"
  | "risk_detection"
  | "spam_detection"
  | "language_distribution"
  | "topic_analysis"
  | "timeline_analysis"
  | "user_clusters"
  | "suggestion_analysis"
  | "ai_recommendations";

export interface AIModulePlanItem {
  type: AIModuleType;
  priority: number;
}

export interface AINativeReport {
  id: number;
  upload_id: number;
  scene: string;
  modules: { modules: AIModulePlanItem[] };
  keywords: {
    keywords: string[];
    issues: string[];
    requests: string[];
    bugs: string[];
    important_topics: string[];
  };
  sentiment: {
    positive: number;
    neutral: number;
    negative: number;
    risk_level: string;
    emotion_trends: any[];
  };
  insights: {
    valuable_messages: string[];
    risk_messages: string[];
    critical_events: string[];
    language_distribution?: Record<string, number>;
    summary?: any;
  };
  report_markdown: string;
  created_at: string;
}

export interface AIChatAnswer {
  answer: string;
  citations: Array<{ message_id?: number; sender?: string; timestamp?: string; content: string; score?: number }>;
}
