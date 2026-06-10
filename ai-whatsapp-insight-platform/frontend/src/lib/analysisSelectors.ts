import { Activity, AlertTriangle, BarChart3, CheckCircle2, Clock3, Gauge, MessageSquareText, SmilePlus, Users } from "lucide-react";
import type { AiSummary, Message, Overview } from "../types";

type Tone = "green" | "red" | "orange" | "blue";
export type AnalysisLocale = "en" | "zh";

export type KpiMetric = { label: string; value: string; detail: string; criteria?: string; tone: Tone; icon: typeof Activity };
export type TopicItem = { name: string; count: number };
export type RiskRow = { type: string; level: string; count: number };
export type ActionBlock = { title: string; text: string; tone: Tone };
export type DashboardModel = {
  metrics: KpiMetric[];
  summaryText: string;
  keywords: string[];
  topics: TopicItem[];
  riskRows: RiskRow[];
  actions: ActionBlock[];
  userSpeechRank: ChartDatum[];
  dailyTrend: ChartDatum[];
  hourlyActivity: ChartDatum[];
  topicConcentration: ChartDatum[];
  highFrequencyKeywords: ChartDatum[];
  detailSections: DetailRow[];
};

export type ChartDatum = {
  label: string;
  value: number;
  detail?: string;
  payload?: unknown;
  showTick?: boolean;
};

export type DetailRow = {
  title: string;
  description?: string;
  meta?: string;
  evidence?: Array<{ timestamp?: string; sender?: string | null; excerpt?: string; content?: string; text?: string; message_id?: number | string; source_file?: string | null } | string>;
};

export type ModuleModel = {
  title: string;
  coreInsight: string;
  metrics: KpiMetric[];
  primaryTitle?: string;
  primaryDescription?: string;
  primaryReadHint?: string;
  primaryChart: ChartDatum[];
  secondaryTitle?: string;
  secondaryDescription?: string;
  secondaryReadHint?: string;
  secondaryChart: ChartDatum[];
  detailsTitle?: string;
  details: DetailRow[];
  emptyText: string;
};

export function buildDashboardModel(summary: AiSummary | null, overview: Overview | null, messages: Message[], t: any): DashboardModel {
  if (!summary) {
    return {
      metrics: [],
      summaryText: "",
      keywords: [],
      topics: [],
      riskRows: [],
      actions: [],
      userSpeechRank: [],
      dailyTrend: [],
      hourlyActivity: [],
      topicConcentration: [],
      highFrequencyKeywords: [],
      detailSections: [],
    };
  }

  const riskItems = summary.risk_analysis?.items ?? [];
  const totalMessages = overview?.total_messages ?? summary.covered_messages ?? messages.length;
  const participantCount = overview?.participant_count ?? summary.covered_users ?? 0;
  const activityScore = Number((summary as any).activity_score ?? 0);
  const engagementScore = Number((summary as any).engagement_score ?? 0);
  const clusters = summary.issue_analysis?.clusters ?? [];
  const topSenders = Object.entries(overview?.sender_counts ?? summary.raw_statistics?.sender_counts ?? {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);
  const keywords = summary.keyword_analysis?.top_words?.length ? summary.keyword_analysis.top_words : overview?.top_words ?? [];
  const hourly = overview?.hourly_activity?.length ? overview.hourly_activity : summary.time_patterns?.active_hours ?? [];
  const topicChart = clusters.length
    ? clusters.slice(0, 8).map((item) => ({ label: item.category, value: item.count, detail: item.peak_hour ?? undefined, payload: item }))
    : keywords.slice(0, 8).map((item) => ({ label: item.word, value: item.count, payload: item }));

  return {
    summaryText: (summary as any).conversation_dynamics || summary.overall_analysis?.summary || "",
    keywords: [
      ...(summary.keyword_analysis?.top_words ?? []).map((item) => item.word),
      ...(overview?.top_words ?? []).map((item) => item.word),
    ].filter(Boolean).slice(0, 6),
    topics: ((summary as any).topic_analysis ?? []).length
      ? ((summary as any).topic_analysis ?? []).slice(0, 5).map((item: any) => ({ name: item.topic, count: item.count ?? 0 }))
      : (summary.keyword_analysis?.top_words ?? overview?.top_words ?? []).slice(0, 5).map((item) => ({ name: item.word, count: item.count })),
    riskRows: riskItems.slice(0, 5).map((item) => ({
      type: item.risk_type,
      level: String((item as any).risk_level ?? item.severity ?? "low"),
      count: item.evidence?.length ?? 0,
    })),
    actions: buildActions(summary, t),
    userSpeechRank: topSenders.map(([label, value]) => ({
      label,
      value,
      payload: {
        sender: label,
        count: value,
        share: totalMessages ? `${Math.round((value / totalMessages) * 100)}%` : "-",
      },
    })),
    dailyTrend: (overview?.daily_trend ?? []).map((item) => ({ label: formatDateLabel(item.date), value: item.count, payload: item })),
    hourlyActivity: hourly.map((item) => ({ label: `${String(item.hour).padStart(2, "0")}:00`, value: item.count, payload: item })),
    topicConcentration: topicChart,
    highFrequencyKeywords: keywords.slice(0, 10).map((item) => ({ label: item.word, value: item.count, payload: item })),
    detailSections: [
      ...clusters.slice(0, 6).map((item) => ({
        title: item.category,
        description: item.peak_hour ? `${t.peakHours}: ${item.peak_hour}` : undefined,
        meta: `${item.count}`,
        evidence: item.examples,
      })),
      ...riskItems.slice(0, 5).map((item) => ({
        title: item.risk_type,
        description: item.summary,
        meta: item.severity,
        evidence: item.evidence,
      })),
      ...((summary.user_portraits?.problem_users ?? []).slice(0, 4).map((user) => ({
        title: user.username,
        description: user.reason,
        meta: `${user.message_count}`,
        evidence: user.evidence,
      }))),
    ],
    metrics: [
      { label: t.activity, value: `${activityScore}`, detail: t.activityDetail, criteria: t.activityCriteria, tone: "blue", icon: Activity },
      { label: t.engagement, value: `${engagementScore}`, detail: t.participants(participantCount), criteria: t.engagementCriteria, tone: "green", icon: Users },
      { label: t.messages, value: totalMessages.toLocaleString(), detail: t.importedData, criteria: t.messagesCriteria, tone: "blue", icon: BarChart3 },
    ],
  };
}

export function buildConversationModel(summary: AiSummary | null, overview: Overview | null, locale: AnalysisLocale = "en"): ModuleModel {
  const copy = MODULE_COPY[locale].conversation;
  const clusters = summary?.issue_analysis?.clusters ?? [];
  const structure = summary?.overall_analysis?.conversation_structure;
  return {
    title: copy.title,
    coreInsight: summary?.overall_analysis?.summary || copy.fallbackInsight,
    metrics: [
      metric(copy.messages, overview?.total_messages ?? summary?.covered_messages ?? 0, copy.currentRange, "blue", MessageSquareText),
      metric(copy.activeDays, summary?.overall_analysis?.active_days ?? 0, copy.activeDaysDetail, "green", Activity),
      metric(copy.coreUsers, structure?.active_core_user_count ?? 0, copy.coreUsersDetail, "orange", Users),
    ],
    primaryTitle: copy.topicChartTitle,
    primaryDescription: copy.topicChartDescription,
    primaryReadHint: copy.topicChartReadHint,
    primaryChart: clusters.slice(0, 8).map((item) => ({ label: item.category, value: item.count, payload: item })),
    secondaryTitle: copy.keywordChartTitle,
    secondaryDescription: copy.keywordChartDescription,
    secondaryReadHint: copy.keywordChartReadHint,
    secondaryChart: (summary?.keyword_analysis?.top_words ?? overview?.top_words ?? []).slice(0, 8).map((item) => ({ label: item.word, value: item.count, payload: item })),
    detailsTitle: copy.detailsTitle,
    details: clusters.map((item) => ({
      title: item.category,
      description: `${copy.peakHour}: ${item.peak_hour ?? copy.unknown}`,
      meta: `${item.count} ${copy.mentions}`,
      evidence: item.examples,
    })),
    emptyText: copy.empty,
  };
}

export function buildEmotionModel(summary: AiSummary | null, locale: AnalysisLocale = "en"): ModuleModel {
  const isTrade = (summary as any)?.chat_scenario === "game_trade_group";
  const copy = isTrade ? TRADE_MODULE_COPY[locale].emotion : MODULE_COPY[locale].emotion;
  const distribution = Object.entries(summary?.sentiment_analysis?.distribution ?? {});
  const negativeCount = distribution.reduce((total, [label, value]) => total + (isNegativeLabel(label) ? Number(value) : 0), 0);
  const periods = summary?.sentiment_analysis?.concentrated_complaint_periods ?? [];
  const concernCount = isTrade
    ? distribution.reduce((total, [label, value]) => total + (isTradeConcernLabel(label) ? Number(value) : 0), 0)
    : negativeCount;
  return {
    title: copy.title,
    coreInsight: summary?.sentiment_analysis?.summary || copy.fallbackInsight,
    metrics: [
      metric(copy.negativeSignals, concernCount, copy.negativeSignalsDetail, concernCount > 0 ? "orange" : "green", SmilePlus),
      metric(copy.complaintPeriods, periods.length, copy.complaintPeriodsDetail, periods.length ? "orange" : "green", Clock3),
      metric(copy.emotionalUsers, summary?.user_portraits?.emotional_users?.length ?? 0, copy.emotionalUsersDetail, "blue", Users),
    ],
    primaryTitle: copy.distributionChartTitle,
    primaryDescription: copy.distributionChartDescription,
    primaryReadHint: copy.distributionChartReadHint,
    primaryChart: distribution.map(([label, value]) => ({ label: sentimentLabel(label, locale), value: Number(value), payload: { label, value } })),
    secondaryTitle: copy.periodChartTitle,
    secondaryDescription: copy.periodChartDescription,
    secondaryReadHint: copy.periodChartReadHint,
    secondaryChart: periods.map((item) => ({ label: `${item.start_date} - ${item.end_date}`, value: item.count, detail: item.main_issue, payload: item })),
    detailsTitle: copy.detailsTitle,
    details: [
      ...periods.map((item) => ({ title: `${item.start_date} - ${item.end_date}`, description: item.main_issue, meta: `${item.count} ${copy.complaints}` })),
      ...(summary?.user_portraits?.emotional_users ?? []).map((user) => ({ title: user.username, description: user.reason, meta: `${user.message_count} ${copy.messagesUnit}`, evidence: user.evidence })),
    ],
    emptyText: copy.empty,
  };
}

export function buildUsersModel(summary: AiSummary | null, overview: Overview | null, locale: AnalysisLocale = "en", messages: Message[] = []): ModuleModel {
  const copy = MODULE_COPY[locale].users;
  const portraits = summary?.user_portraits;
  const topSenders = Object.entries(overview?.sender_counts ?? {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10);
  const keyUsers = [
    ...(portraits?.super_active_users ?? []),
    ...(portraits?.problem_users ?? []),
    ...(portraits?.suspected_high_value_users ?? []),
    ...(portraits?.suspected_support ?? []),
  ];
  return {
    title: copy.title,
    coreInsight: keyUsers[0]?.reason || copy.fallbackInsight,
    metrics: [
      metric(copy.participants, overview?.participant_count ?? summary?.covered_users ?? 0, copy.participantsDetail, "blue", Users),
      metric(copy.problemUsers, portraits?.problem_users?.length ?? 0, copy.problemUsersDetail, portraits?.problem_users?.length ? "orange" : "green", AlertTriangle),
      metric(copy.highValueUsers, portraits?.suspected_high_value_users?.length ?? 0, copy.highValueUsersDetail, "green", CheckCircle2),
    ],
    primaryTitle: copy.senderChartTitle,
    primaryDescription: copy.senderChartDescription,
    primaryReadHint: copy.senderChartReadHint,
    primaryChart: topSenders.map(([label, value]) => ({ label, value, payload: { sender: label, count: value } })),
    secondaryTitle: copy.portraitChartTitle,
    secondaryDescription: copy.portraitChartDescription,
    secondaryReadHint: copy.portraitChartReadHint,
    secondaryChart: [
      { label: copy.superActive, value: portraits?.super_active_users?.length ?? 0 },
      { label: copy.problem, value: portraits?.problem_users?.length ?? 0 },
      { label: copy.emotional, value: portraits?.emotional_users?.length ?? 0 },
      { label: copy.support, value: portraits?.suspected_support?.length ?? 0 },
      { label: copy.highValue, value: portraits?.suspected_high_value_users?.length ?? 0 },
      { label: copy.adLike, value: portraits?.suspected_ad_users?.length ?? 0 },
    ],
    detailsTitle: copy.detailsTitle,
    details: keyUsers.map((user) => ({ title: user.username, description: user.reason, meta: `${user.message_count} ${copy.messagesUnit}`, evidence: userEvidence(user, messages) })),
    emptyText: copy.empty,
  };
}

export function buildRiskModel(summary: AiSummary | null, locale: AnalysisLocale = "en"): ModuleModel {
  const copy = MODULE_COPY[locale].risk;
  const risks = summary?.risk_analysis?.items ?? [];
  const severityCounts = risks.reduce<Record<string, number>>((acc, item) => {
    const key = item.severity || "unknown";
    acc[key] = (acc[key] ?? 0) + 1;
    return acc;
  }, {});
  return {
    title: copy.title,
    coreInsight: risks[0]?.summary || copy.fallbackInsight,
    metrics: [
      metric(copy.riskItems, risks.length, copy.riskItemsDetail, risks.length ? "orange" : "green", AlertTriangle),
      metric(copy.evidence, risks.reduce((sum, item) => sum + (item.evidence?.length ?? 0), 0), copy.evidenceDetail, "blue", MessageSquareText),
      metric(copy.problemUsers, summary?.user_portraits?.problem_users?.length ?? 0, copy.problemUsersDetail, "orange", Users),
    ],
    primaryTitle: copy.typeChartTitle,
    primaryDescription: copy.typeChartDescription,
    primaryReadHint: copy.typeChartReadHint,
    primaryChart: risks.map((item) => ({ label: item.risk_type, value: item.evidence?.length ?? 1, detail: item.severity, payload: item })),
    secondaryTitle: copy.severityChartTitle,
    secondaryDescription: copy.severityChartDescription,
    secondaryReadHint: copy.severityChartReadHint,
    secondaryChart: Object.entries(severityCounts).map(([label, value]) => ({ label: severityLabel(label, locale), value })),
    detailsTitle: copy.detailsTitle,
    details: risks.map((item) => ({ title: item.risk_type, description: item.summary, meta: item.severity, evidence: item.evidence })),
    emptyText: copy.empty,
  };
}

export function buildTrendModel(summary: AiSummary | null, overview: Overview | null, locale: AnalysisLocale = "en", messages: Message[] = []): ModuleModel {
  const copy = MODULE_COPY[locale].trend;
  const daily = overview?.daily_trend ?? [];
  const peak = daily.reduce((best, item) => (item.count > (best?.count ?? -1) ? item : best), null as { date: string; count: number } | null);
  return {
    title: copy.title,
    coreInsight: peak ? copy.peakInsight(formatDateLabel(peak.date), peak.count) : copy.fallbackInsight,
    metrics: [
      metric(copy.activeDays, summary?.overall_analysis?.active_days ?? daily.length, copy.activeDaysDetail, "blue", Activity),
      metric(copy.peakHour, summary?.time_patterns?.peak_period ?? summary?.overall_analysis?.peak_active_period ?? "-", copy.peakHourDetail, "orange", Clock3),
      metric(copy.lateNightRatio, formatPercent(summary?.time_patterns?.late_night_user_ratio), copy.lateNightRatioDetail, "green", Gauge),
    ],
    primaryTitle: copy.dailyTitle,
    primaryDescription: copy.dailyDescription,
    primaryReadHint: copy.dailyReadHint,
    primaryChart: daily.map((item) => ({
      label: formatDateLabel(item.date),
      value: item.count,
      payload: { ...item, samples: evidenceFromMessages(messagesByDate(messages, item.date)) },
    })),
    secondaryTitle: copy.hourlyTitle,
    secondaryDescription: copy.hourlyDescription,
    secondaryReadHint: copy.hourlyReadHint,
    secondaryChart: (overview?.hourly_activity ?? summary?.time_patterns?.active_hours ?? []).map((item) => ({
      label: `${String(item.hour).padStart(2, "0")}:00`,
      value: item.count,
      payload: { ...item, samples: evidenceFromMessages(messagesByHour(messages, item.hour)) },
      sparseTick: true,
    })),
    detailsTitle: copy.detailsTitle,
    details: [
      ...daily.slice(-10).map((item) => ({
        title: formatDateLabel(item.date),
        description: copy.dailyDetail,
        meta: `${item.count} ${copy.messagesUnit}`,
        evidence: evidenceFromMessages(messagesByDate(messages, item.date)),
      })),
      ...((summary?.overall_analysis?.newcomer_trend ?? []).slice(-10).map((item) => ({ title: `${copy.newUsers} ${item.date}`, meta: `${item.count}` }))),
    ],
    emptyText: copy.empty,
  };
}

export function buildActionModel(summary: AiSummary | null, locale: AnalysisLocale = "en", messages: Message[] = []): ModuleModel {
  const copy = MODULE_COPY[locale].action;
  const actions = buildActions(summary, {
    suggestion: copy.suggestion,
    action: copy.action,
    opportunity: copy.opportunity,
  });
  const keyUsers = summary?.key_users ?? [];
  return {
    title: copy.title,
    coreInsight: actions[0]?.text || copy.fallbackInsight,
    metrics: [
      metric(copy.actions, actions.length, copy.actionsDetail, "blue", CheckCircle2),
      metric(copy.followUpUsers, keyUsers.length, copy.followUpUsersDetail, keyUsers.length ? "orange" : "green", Users),
      metric(copy.demandSignals, summary?.operational_opportunities?.high_frequency_demands?.length ?? 0, copy.demandSignalsDetail, "green", BarChart3),
    ],
    primaryTitle: copy.priorityChartTitle,
    primaryDescription: copy.priorityChartDescription,
    primaryReadHint: copy.priorityChartReadHint,
    primaryChart: actions.map((item, index) => ({ label: priorityLabel(item.title, locale), value: actions.length - index, detail: item.text, payload: item })),
    secondaryTitle: copy.followUpChartTitle,
    secondaryDescription: copy.followUpChartDescription,
    secondaryReadHint: copy.followUpChartReadHint,
    secondaryChart: keyUsers.map((item) => ({ label: item.username, value: item.recent_7d_complaints ?? 0, detail: item.recommendation, payload: item })),
    detailsTitle: copy.detailsTitle,
    details: [
      ...actions.map((item) => ({ title: item.title, description: item.text, evidence: evidenceFromMessages(messagesByText(messages, item.text)) })),
      ...keyUsers.map((user) => ({ title: user.username, description: user.recommendation, meta: user.sentiment, evidence: evidenceFromMessages(messagesBySender(messages, user.username)) })),
    ],
    emptyText: copy.empty,
  };
}

export function buildReportModel(summary: AiSummary | null, overview: Overview | null, locale: AnalysisLocale = "en"): ModuleModel {
  const copy = MODULE_COPY[locale].report;
  const report = summary?.scenario_report ?? {};
  const sections = Object.entries(report).filter(([, value]) => value !== null && value !== undefined);
  return {
    title: copy.title,
    coreInsight: summary?.overall_analysis?.summary || report.overview?.summary || copy.fallbackInsight,
    metrics: [
      metric(copy.messages, overview?.total_messages ?? summary?.covered_messages ?? 0, copy.reportCoverage, "blue", MessageSquareText),
      metric(copy.participants, overview?.participant_count ?? summary?.covered_users ?? 0, copy.reportCoverage, "green", Users),
      metric(copy.sections, sections.length, copy.sectionsDetail, "orange", BarChart3),
    ],
    primaryTitle: copy.sectionChartTitle,
    primaryDescription: copy.sectionChartDescription,
    primaryReadHint: copy.sectionChartReadHint,
    primaryChart: sections.slice(0, 8).map(([label, value]) => ({ label: reportSectionLabel(label, locale), value: Array.isArray(value) ? value.length : 1, payload: value })),
    secondaryTitle: copy.phraseChartTitle,
    secondaryDescription: copy.phraseChartDescription,
    secondaryReadHint: copy.phraseChartReadHint,
    secondaryChart: (summary?.keyword_analysis?.top_phrases ?? []).slice(0, 8).map((item) => ({ label: reportKeywordLabel(item.phrase, locale), value: item.count, payload: item })),
    detailsTitle: copy.detailsTitle,
    details: sections.map(([key, value]) => ({ title: reportSectionLabel(key, locale), description: stringifyShort(value) })),
    emptyText: copy.empty,
  };
}

const MODULE_COPY = {
  en: {
    conversation: {
      title: "Conversation analysis",
      fallbackInsight: "Use this view to inspect topics, conversation shape, and evidence behind key moments.",
      messages: "Messages",
      currentRange: "Current analysis range",
      activeDays: "Active days",
      activeDaysDetail: "Days with conversation activity",
      coreUsers: "Core users",
      coreUsersDetail: "Users driving the discussion",
      peakHour: "Peak hour",
      unknown: "unknown",
      mentions: "mentions",
      topicChartTitle: "Topic concentration",
      topicChartDescription: "Shows the most frequent issue or topic clusters in the conversation.",
      topicChartReadHint: "Taller bars mean more messages mention that topic; start with the tallest bars first.",
      keywordChartTitle: "High-frequency keywords",
      keywordChartDescription: "Shows words that appear most often in the selected chat range.",
      keywordChartReadHint: "Use it to understand what users repeatedly talk about; click a bar to inspect the source data.",
      detailsTitle: "Topic details",
      empty: "No conversation clusters available.",
    },
    emotion: {
      title: "Emotion analysis",
      fallbackInsight: "Use this view to find emotional pressure, concentrated complaint periods, and emotional users.",
      negativeSignals: "Negative signals",
      negativeSignalsDetail: "Detected negative or complaint labels",
      complaintPeriods: "Complaint periods",
      complaintPeriodsDetail: "Concentrated emotional windows",
      emotionalUsers: "Emotional users",
      emotionalUsersDetail: "Users with emotion-heavy behavior",
      complaints: "complaints",
      messagesUnit: "messages",
      distributionChartTitle: "Sentiment distribution",
      distributionChartDescription: "Shows how many messages fall into each detected sentiment label.",
      distributionChartReadHint: "The tallest bar is the dominant emotion; compare negative-related bars with neutral or positive bars.",
      periodChartTitle: "Complaint concentration periods",
      periodChartDescription: "Shows time windows where complaints or negative emotions are concentrated.",
      periodChartReadHint: "Taller bars mean more complaints in that period; use them to find when sentiment pressure peaked.",
      detailsTitle: "Emotion details",
      empty: "No emotion data available.",
    },
    users: {
      title: "User analysis",
      fallbackInsight: "Use this view to identify active, risky, valuable, and support-like users.",
      participants: "Participants",
      participantsDetail: "Detected senders",
      problemUsers: "Problem users",
      problemUsersDetail: "Need follow-up",
      highValueUsers: "High-value users",
      highValueUsersDetail: "Potential commercial value",
      superActive: "Super active",
      problem: "Problem",
      emotional: "Emotional",
      support: "Support",
      highValue: "High value",
      adLike: "Ad-like",
      messagesUnit: "messages",
      senderChartTitle: "Top senders by message volume",
      senderChartDescription: "Shows which users sent the most messages in the selected range.",
      senderChartReadHint: "Higher bars mean higher participation; check whether activity is concentrated in a few users.",
      portraitChartTitle: "User portrait groups",
      portraitChartDescription: "Shows how many users were classified into each behavioral group.",
      portraitChartReadHint: "Use it to quickly compare active, problem, emotional, support, high-value, and ad-like users.",
      detailsTitle: "User details",
      empty: "No user portrait data available.",
    },
    risk: {
      title: "Risk analysis",
      fallbackInsight: "Use this view to inspect risk categories, severity, and supporting evidence.",
      riskItems: "Risk items",
      riskItemsDetail: "Detected risks",
      evidence: "Evidence",
      evidenceDetail: "Linked messages",
      problemUsers: "Problem users",
      problemUsersDetail: "Users to inspect",
      typeChartTitle: "Risk types by evidence count",
      typeChartDescription: "Shows each risk type and how many evidence messages support it.",
      typeChartReadHint: "Taller bars indicate risks with more supporting messages; prioritize high bars with high severity.",
      severityChartTitle: "Risk severity distribution",
      severityChartDescription: "Shows how many risks fall into each severity level.",
      severityChartReadHint: "More high-severity risks mean the conversation needs faster intervention.",
      detailsTitle: "Risk details",
      empty: "No risk data available.",
    },
    trend: {
      title: "Trend analysis",
      fallbackInsight: "Use this view to inspect activity, hourly behavior, and newcomer trends.",
      peakInsight: (date: string, count: number) => `${date} has the highest message volume (${count}).`,
      dailyTitle: "Daily message trend",
      dailyDescription: "The line shows message volume by day. Higher points mean the conversation was more active on that date.",
      dailyReadHint: "Look for sudden peaks and drops; peaks usually indicate events worth reviewing.",
      hourlyTitle: "24-hour activity",
      hourlyDescription: "Bars show total messages by hour. Taller bars reveal the best time windows to monitor or respond.",
      hourlyReadHint: "Use the tallest hours to plan moderation, customer support, or posting time.",
      detailsTitle: "Trend details",
      dailyDetail: "Daily message volume",
      activeDays: "Active days",
      activeDaysDetail: "Days in current range",
      peakHour: "Peak hour",
      peakHourDetail: "Most active period",
      lateNightRatio: "Late-night ratio",
      lateNightRatioDetail: "User activity pattern",
      messagesUnit: "messages",
      newUsers: "New users",
      empty: "No trend data available.",
    },
    action: {
      title: "Action analysis",
      fallbackInsight: "Use this view to prioritize follow-ups, opportunities, and operational actions.",
      suggestion: "Suggestion",
      action: "Action",
      opportunity: "Opportunity",
      actions: "Actions",
      actionsDetail: "Recommended next steps",
      followUpUsers: "Follow-up users",
      followUpUsersDetail: "Users with recommendations",
      demandSignals: "Demand signals",
      demandSignalsDetail: "Repeated needs",
      priorityChartTitle: "Recommended actions by priority",
      priorityChartDescription: "Shows the recommended next steps ordered from higher to lower priority.",
      priorityChartReadHint: "Start with the leftmost or tallest bars; they represent actions that should be handled first.",
      followUpChartTitle: "Users needing follow-up",
      followUpChartDescription: "Shows users with recommendations and recent complaint signals.",
      followUpChartReadHint: "Higher bars mean more recent complaints; use this to decide who to contact first.",
      detailsTitle: "Action details",
      empty: "No action recommendations available.",
    },
    report: {
      title: "Report analysis",
      fallbackInsight: "Use this view to inspect the structured report and export-ready modules.",
      messages: "Messages",
      participants: "Participants",
      sections: "Sections",
      reportCoverage: "Report coverage",
      sectionsDetail: "Structured report sections",
      sectionChartTitle: "Report module coverage",
      sectionChartDescription: "Shows which structured report modules contain data.",
      sectionChartReadHint: "Modules with taller bars contain more items and usually deserve more review time.",
      phraseChartTitle: "Top report phrases",
      phraseChartDescription: "Shows phrases that appear most often in the report-ready analysis.",
      phraseChartReadHint: "Use these phrases to understand the recurring themes that should appear in the final report.",
      detailsTitle: "Report details",
      empty: "No structured report data available.",
    },
  },
  zh: {
    conversation: {
      title: "会话分析",
      fallbackInsight: "查看话题、会话结构以及关键时刻背后的证据。",
      messages: "消息数",
      currentRange: "当前分析范围",
      activeDays: "活跃天数",
      activeDaysDetail: "发生会话活动的天数",
      coreUsers: "核心用户",
      coreUsersDetail: "推动讨论的用户",
      peakHour: "高峰时段",
      unknown: "未知",
      mentions: "次提及",
      topicChartTitle: "话题/问题集中度",
      topicChartDescription: "展示会话中出现最多的问题或话题类别。",
      topicChartReadHint: "柱子越高，说明该话题被提到越多；优先查看最高的几项。",
      keywordChartTitle: "高频关键词",
      keywordChartDescription: "展示当前聊天范围内最常出现的词。",
      keywordChartReadHint: "用于快速理解用户反复讨论的内容；点击柱子可查看对应数据。",
      detailsTitle: "话题明细",
      empty: "暂无会话聚类数据。",
    },
    emotion: {
      title: "情绪分析",
      fallbackInsight: "查看情绪压力、集中投诉时段和情绪波动用户。",
      negativeSignals: "负面信号",
      negativeSignalsDetail: "检测到的负面或投诉标签",
      complaintPeriods: "投诉时段",
      complaintPeriodsDetail: "情绪集中波动窗口",
      emotionalUsers: "情绪用户",
      emotionalUsersDetail: "情绪表达较强的用户",
      complaints: "次投诉",
      messagesUnit: "条消息",
      distributionChartTitle: "情绪分布",
      distributionChartDescription: "展示消息被识别到的情绪类型及数量。",
      distributionChartReadHint: "最高的柱子代表当前主导情绪；重点对比负面相关情绪与中性、正向情绪。",
      periodChartTitle: "投诉集中时段",
      periodChartDescription: "展示投诉或负面情绪集中出现的时间窗口。",
      periodChartReadHint: "柱子越高，说明该时段投诉越集中；适合定位情绪压力峰值。",
      detailsTitle: "情绪明细",
      empty: "暂无情绪数据。",
    },
    users: {
      title: "用户分析",
      fallbackInsight: "识别活跃、风险、高价值和疑似支持类用户。",
      participants: "参与人数",
      participantsDetail: "识别到的发送者",
      problemUsers: "问题用户",
      problemUsersDetail: "需要跟进",
      highValueUsers: "高价值用户",
      highValueUsersDetail: "潜在商业价值",
      superActive: "超活跃",
      problem: "问题",
      emotional: "情绪",
      support: "支持",
      highValue: "高价值",
      adLike: "疑似广告",
      messagesUnit: "条消息",
      senderChartTitle: "用户发言量排行",
      senderChartDescription: "展示当前范围内发言最多的用户。",
      senderChartReadHint: "柱子越高，说明该用户参与度越高；可判断讨论是否集中在少数用户身上。",
      portraitChartTitle: "用户画像分组",
      portraitChartDescription: "展示不同用户类型下识别到的人数。",
      portraitChartReadHint: "用于快速比较超活跃、问题、情绪、支持、高价值和疑似广告用户规模。",
      detailsTitle: "用户明细",
      empty: "暂无用户画像数据。",
    },
    risk: {
      title: "风险分析",
      fallbackInsight: "查看风险类型、严重程度以及支撑证据。",
      riskItems: "风险项",
      riskItemsDetail: "已识别风险",
      evidence: "证据",
      evidenceDetail: "关联消息",
      problemUsers: "问题用户",
      problemUsersDetail: "需要检查的用户",
      typeChartTitle: "风险类型与证据数量",
      typeChartDescription: "展示每类风险及其对应的证据消息数量。",
      typeChartReadHint: "柱子越高，说明证据越多；优先处理证据多且严重程度高的风险。",
      severityChartTitle: "风险等级分布",
      severityChartDescription: "展示不同风险等级下的风险数量。",
      severityChartReadHint: "高等级风险越多，说明越需要尽快干预。",
      detailsTitle: "风险明细",
      empty: "暂无风险数据。",
    },
    trend: {
      title: "趋势分析",
      fallbackInsight: "查看活跃度、小时行为和新用户趋势。",
      peakInsight: (date: string, count: number) => `${date} 是当前范围内最活跃的一天，共 ${count} 条消息；可重点复盘当天发生了什么。`,
      dailyTitle: "每日消息趋势",
      dailyDescription: "折线表示每天的消息量。线越高，说明当天讨论越活跃；低点代表当天讨论明显减少。",
      dailyReadHint: "重点看突然升高或下降的日期；峰值通常对应需要复盘的事件。",
      hourlyTitle: "24 小时活跃分布",
      hourlyDescription: "柱状图表示一天中每个小时的消息量。柱子越高，说明该时段越适合安排监控、回复或运营动作。",
      hourlyReadHint: "选择最高的几个小时安排客服、监控或运营发布。",
      detailsTitle: "趋势明细",
      dailyDetail: "当天消息量",
      activeDays: "活跃天数",
      activeDaysDetail: "当前范围内的活跃天数",
      peakHour: "高峰时段",
      peakHourDetail: "最活跃时段",
      lateNightRatio: "深夜占比",
      lateNightRatioDetail: "用户活跃模式",
      messagesUnit: "条消息",
      newUsers: "新用户",
      empty: "暂无趋势数据。",
    },
    action: {
      title: "行动分析",
      fallbackInsight: "按优先级查看跟进、机会点和运营动作。",
      suggestion: "建议",
      action: "行动",
      opportunity: "机会",
      actions: "行动数",
      actionsDetail: "推荐的下一步",
      followUpUsers: "跟进用户",
      followUpUsersDetail: "带有建议的用户",
      demandSignals: "需求信号",
      demandSignalsDetail: "重复出现的需求",
      priorityChartTitle: "推荐行动优先级",
      priorityChartDescription: "展示系统建议的下一步行动，并按优先级排序。",
      priorityChartReadHint: "优先处理靠左或柱子更高的行动，它们通常更紧急或更重要。",
      followUpChartTitle: "需要跟进的用户",
      followUpChartDescription: "展示带有跟进建议且近期存在投诉信号的用户。",
      followUpChartReadHint: "柱子越高，说明近期投诉信号越多；可据此决定先联系谁。",
      detailsTitle: "行动明细",
      empty: "暂无行动建议。",
    },
    report: {
      title: "报告分析",
      fallbackInsight: "查看结构化报告和可导出的分析模块。",
      messages: "消息数",
      participants: "参与人数",
      sections: "报告模块",
      reportCoverage: "报告覆盖范围",
      sectionsDetail: "结构化报告模块",
      sectionChartTitle: "报告模块覆盖",
      sectionChartDescription: "展示结构化报告中哪些模块已经产生数据。",
      sectionChartReadHint: "柱子越高，说明该报告模块包含的内容越多，通常需要更多复核时间。",
      phraseChartTitle: "报告高频短语",
      phraseChartDescription: "展示可写入报告的分析内容中最常出现的短语。",
      phraseChartReadHint: "这些短语代表报告中的反复主题，可用于判断报告重点。",
      detailsTitle: "报告明细",
      empty: "暂无结构化报告数据。",
    },
  },
} as const;

const TRADE_MODULE_COPY = {
  en: {
    emotion: {
      title: "Trade sentiment analysis",
      fallbackInsight: "Use this view to inspect buy/sell intent, transaction confidence, and dispute pressure.",
      negativeSignals: "Trust concerns",
      negativeSignalsDetail: "Fraud, fake trade, or dispute signals",
      complaintPeriods: "Concern periods",
      complaintPeriodsDetail: "Windows with transaction trust pressure",
      emotionalUsers: "Concerned users",
      emotionalUsersDetail: "Users with strong trade sentiment",
      complaints: "signals",
      messagesUnit: "messages",
      distributionChartTitle: "Trade sentiment distribution",
      distributionChartDescription: "Shows buy intent, sell signals, price watching, trade activity, trust concerns, and dispute dissatisfaction.",
      distributionChartReadHint: "Compare transaction intent bars with trust or dispute bars to judge whether activity is healthy.",
      periodChartTitle: "Trust and dispute focus periods",
      periodChartDescription: "Shows time windows where fraud concerns, fake trades, or transaction disputes were concentrated.",
      periodChartReadHint: "Higher bars mean stronger transaction trust pressure in that period.",
      detailsTitle: "Trade sentiment details",
      empty: "No trade sentiment data available.",
    },
  },
  zh: {
    emotion: {
      title: "交易情绪分析",
      fallbackInsight: "查看求购/出售意向、交易信任和纠纷压力。",
      negativeSignals: "信任担忧",
      negativeSignalsDetail: "诈骗、虚假交易或纠纷信号",
      complaintPeriods: "关注时段",
      complaintPeriodsDetail: "交易信任压力集中的窗口",
      emotionalUsers: "关注用户",
      emotionalUsersDetail: "交易情绪较强的用户",
      complaints: "个信号",
      messagesUnit: "条消息",
      distributionChartTitle: "交易情绪分布",
      distributionChartDescription: "展示求购意向、出售信号、询价观望、交易活跃、信任担忧和纠纷不满。",
      distributionChartReadHint: "对比交易意向与信任/纠纷柱子，判断交易活跃是否健康。",
      periodChartTitle: "信任与纠纷关注时段",
      periodChartDescription: "展示诈骗担忧、虚假交易或交易纠纷集中的时间窗口。",
      periodChartReadHint: "柱子越高，说明该时段交易信任压力越强。",
      detailsTitle: "交易情绪明细",
      empty: "暂无交易情绪数据。",
    },
  },
} as const;

function metric(label: string, value: string | number, detail: string, tone: Tone, icon: typeof Activity): KpiMetric {
  return { label, value: typeof value === "number" ? value.toLocaleString() : value, detail, tone, icon };
}

function buildActions(summary: AiSummary | null, t: any): ActionBlock[] {
  if (!summary) return [];
  const suggestions = ((summary as any).action_suggestions ?? []).slice(0, 4);
  if (suggestions.length) {
    return suggestions.map((item: any, index: number) => ({
      title: item.priority || `${t.suggestion} ${index + 1}`,
      text: item.action || String(item),
      tone: index === 0 ? "orange" : "blue",
    }));
  }
  const structured = ((summary as any).actionable_insights ?? []).slice(0, 4);
  if (structured.length) {
    return structured.map((item: any, index: number) => ({
      title: item.source || `${t.action} ${index + 1}`,
      text: item.action || item.basis || String(item),
      tone: index === 0 ? "orange" : "blue",
    }));
  }
  return (summary.operational_opportunities?.high_frequency_demands ?? []).slice(0, 4).map((text, index) => ({
    title: `${t.opportunity} ${index + 1}`,
    text,
    tone: "blue",
  }));
}

function evidenceFromMessages(messages: Message[]) {
  return messages.slice(0, 5).map((message) => ({
    timestamp: message.timestamp,
    sender: message.sender,
    content: message.content,
    message_id: message.message_id ?? message.id,
    source_file: message.source_file,
  }));
}

function userEvidence(user: { username: string; evidence?: unknown[] }, messages: Message[]) {
  const directEvidence = Array.isArray(user.evidence) ? user.evidence : [];
  const hasMessageEvidence = directEvidence.some((item) => item && typeof item === "object");
  if (hasMessageEvidence) return directEvidence as DetailRow["evidence"];
  return evidenceFromMessages(messagesBySender(messages, user.username));
}

function messagesByDate(messages: Message[], date: string) {
  return messages.filter((message) => normalizeMessageDate(message.timestamp) === date);
}

function messagesByHour(messages: Message[], hour: number) {
  return messages.filter((message) => {
    const date = new Date(message.timestamp);
    return !Number.isNaN(date.getTime()) && date.getHours() === hour;
  });
}

function messagesBySender(messages: Message[], sender: string) {
  return messages.filter((message) => message.sender === sender);
}

function messagesByText(messages: Message[], text: string) {
  const terms = String(text || "")
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter((term) => term.length >= 3)
    .slice(0, 8);
  if (!terms.length) return [];
  return messages.filter((message) => {
    const content = message.content.toLowerCase();
    return terms.some((term) => content.includes(term));
  });
}

function normalizeMessageDate(value: string) {
  const isoDate = value.match(/^(\d{4}-\d{2}-\d{2})/)?.[1];
  if (isoDate) return isoDate;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toISOString().slice(0, 10);
}

function isNegativeLabel(label: string) {
  const normalized = label.toLowerCase();
  return normalized.includes("negative") || normalized.includes("risk") || normalized.includes("complaint");
}

function isTradeConcernLabel(label: string) {
  return ["信任担忧", "纠纷不满", "trust", "dispute", "fraud", "fake"].some((term) => label.toLowerCase().includes(term.toLowerCase()));
}

function sentimentLabel(label: string, locale: AnalysisLocale) {
  if (locale !== "zh") return label;
  const normalized = label.toLowerCase();
  if (normalized.includes("positive") || normalized.includes("满意")) return "满意/正向";
  if (normalized.includes("negative") || normalized.includes("complaint") || normalized.includes("投诉")) return "投诉/负面";
  if (normalized.includes("angry") || normalized.includes("愤怒")) return "愤怒";
  if (normalized.includes("anxiety") || normalized.includes("焦虑")) return "焦虑";
  if (normalized.includes("neutral") || normalized.includes("中性")) return "中性";
  return label;
}

function severityLabel(label: string, locale: AnalysisLocale) {
  if (locale !== "zh") return label;
  const normalized = label.toLowerCase();
  if (normalized.includes("critical")) return "严重";
  if (normalized.includes("high")) return "高";
  if (normalized.includes("medium")) return "中";
  if (normalized.includes("low")) return "低";
  return label || "未知";
}

function priorityLabel(label: string, locale: AnalysisLocale) {
  if (locale !== "zh") return label;
  const normalized = label.toLowerCase();
  if (normalized.includes("critical")) return "严重";
  if (normalized.includes("high")) return "高优先级";
  if (normalized.includes("medium")) return "中优先级";
  if (normalized.includes("low")) return "低优先级";
  return label;
}

function formatPercent(value: number | undefined) {
  if (value === undefined || Number.isNaN(value)) return "-";
  return `${Math.round(value * 100)}%`;
}

function formatDateLabel(value: string) {
  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return match ? `${match[2]}/${match[3]}` : value;
}


function formatKey(value: string) {
  return value.replaceAll("_", " ");
}

function reportSectionLabel(value: string, locale: AnalysisLocale) {
  const labels: Record<string, Record<AnalysisLocale, string>> = {
    overview: { en: "Overview", zh: "概览" },
    template: { en: "Template", zh: "模板" },
    trade_overview: { en: "Trade overview", zh: "交易概览" },
    active_traders: { en: "Active traders", zh: "活跃交易用户" },
    hot_items: { en: "Hot items", zh: "热门物品" },
    supply_demand: { en: "Supply demand", zh: "供需关系" },
    ugphone_opportunities: { en: "UGPhone opportunities", zh: "UGPhone 机会点" },
    risk_governance: { en: "Risk governance", zh: "风险治理" },
    risk_alerts: { en: "Risk alerts", zh: "风险预警" },
    risks: { en: "Risks", zh: "风险" },
    timeline: { en: "Timeline", zh: "时间线" },
    follow_up: { en: "Follow-up", zh: "跟进事项" },
    support_cases: { en: "Support cases", zh: "支持案例" },
    commercial_opportunities: { en: "Commercial opportunities", zh: "商业机会" },
    hot_keywords: { en: "Hot keywords", zh: "热门关键词" },
    top_keywords: { en: "Top keywords", zh: "高频关键词" },
    top_senders: { en: "Top senders", zh: "高频发送者" },
    confidence: { en: "Confidence", zh: "置信度" },
  };
  return labels[value]?.[locale] ?? (locale === "zh" ? formatKey(value) : formatKey(value));
}

function reportKeywordLabel(value: string, locale: AnalysisLocale) {
  if (locale !== "zh") return value;
  const normalized = value.toLowerCase().trim();
  const exact: Record<string, string> = {
    "gold bar": "金条",
    "sell gb": "出售金币",
    ring: "戒指",
    "alinir sell": "alinir 出售",
    "ranger pendant": "游侠吊坠",
    "hot items": "热门物品",
    "supply demand": "供需关系",
    template: "模板",
  };
  if (exact[normalized]) return exact[normalized];
  return value
    .replace(/\bgold\b/gi, "金币")
    .replace(/\bbar\b/gi, "条")
    .replace(/\bsell\b/gi, "出售")
    .replace(/\bbuy\b/gi, "购买")
    .replace(/\bdemand\b/gi, "需求")
    .replace(/\bsupply\b/gi, "供应")
    .replace(/\bitem(s)?\b/gi, "物品")
    .replace(/\bring\b/gi, "戒指")
    .replace(/\bpendant\b/gi, "吊坠")
    .trim();
}

function stringifyShort(value: unknown) {
  if (typeof value === "string") return value;
  try {
    const text = JSON.stringify(value);
    return text.length > 220 ? `${text.slice(0, 220)}...` : text;
  } catch {
    return String(value);
  }
}
