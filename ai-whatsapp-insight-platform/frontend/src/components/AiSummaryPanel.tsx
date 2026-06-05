import { useState } from "react";
import type { AiSummary, AnalysisMode, ChatType, InsightTimezone } from "../types";

interface Props {
  summary: AiSummary | null;
  loading: boolean;
  chatType: ChatType;
  analysisMode: AnalysisMode;
  operatorSender: string;
  timezone: InsightTimezone;
  senders: string[];
  onAnalysisModeChange: (mode: AnalysisMode) => void;
  onOperatorSenderChange: (sender: string) => void;
  onTimezoneChange: (timezone: InsightTimezone) => void;
  onGenerate: () => void;
  onJumpToMessage: (messageId: number) => void;
}

const SECTIONS = [
  "执行摘要",
  "会话动态",
  "行为模式",
  "关键时刻",
  "风险信号",
  "行动洞察",
] as const;

type Section = (typeof SECTIONS)[number];

export function AiSummaryPanel({
  summary,
  loading,
  chatType,
  analysisMode,
  operatorSender,
  timezone,
  senders,
  onAnalysisModeChange,
  onOperatorSenderChange,
  onTimezoneChange,
  onGenerate,
  onJumpToMessage,
}: Props) {
  const [activeSection, setActiveSection] = useState<Section>("执行摘要");
  const isDirect = analysisMode === "direct" || summary?.chat_scenario === "customer_private_chat" || (analysisMode === "auto" && chatType === "direct");

  return (
    <section className="panel summary-panel">
      <div className="section-heading">
        <h2>AI 洞察</h2>
        <button className="primary-button" onClick={onGenerate} disabled={loading}>
          {loading ? "生成中..." : "生成 AI 报告"}
        </button>
      </div>

      <div className="summary-controls">
        <label>
          分析模式
          <select value={analysisMode} onChange={(event) => onAnalysisModeChange(event.target.value as AnalysisMode)}>
            <option value="auto">自动识别</option>
            <option value="group">群聊分析</option>
            <option value="direct">1V1 对话</option>
          </select>
        </label>
        <label>
          时区
          <select value={timezone} onChange={(event) => onTimezoneChange(event.target.value as InsightTimezone)}>
            <option value="Europe/Istanbul">Europe/Istanbul</option>
            <option value="Asia/Shanghai">Asia/Shanghai</option>
            <option value="UTC">UTC</option>
          </select>
        </label>
        {isDirect && (
          <label>
            我方人员
            <select value={operatorSender} onChange={(event) => onOperatorSenderChange(event.target.value)}>
              <option value="">自动识别</option>
              {senders.map((sender) => <option value={sender} key={sender}>{sender}</option>)}
            </select>
          </label>
        )}
      </div>

      {!summary ? (
        <p className="muted">请选择时间范围并生成 AI 报告，以查看结构化运营洞察。</p>
      ) : (
        <>
          <SummaryMeta summary={summary} timezone={timezone} />
          <div className="tabs">
            {SECTIONS.map((section) => (
              <button key={section} className={section === activeSection ? "active" : ""} onClick={() => setActiveSection(section)}>
                {section}
              </button>
            ))}
          </div>
          <StructuredSection summary={summary} section={activeSection} onJumpToMessage={onJumpToMessage} />
        </>
      )}
    </section>
  );
}

function SummaryMeta({ summary, timezone }: { summary: AiSummary; timezone: InsightTimezone }) {
  const report = summary.scenario_report ?? {};
  const overview = report.overview ?? {};
  return (
    <div className="summary-meta">
      <Meta label="场景" value={scenarioLabel(summary.chat_scenario)} />
      <Meta label="置信度" value={confidenceLabel(summary.scenario_confidence)} />
      <Meta label="消息数" value={summary.covered_messages.toLocaleString()} />
      <Meta label="参与人数" value={summary.covered_users.toLocaleString()} />
      <Meta label="范围" value={overview.time_range ?? summary.analysis_time_range} />
      <Meta label="模式" value={summary.effective_analysis_mode === "direct" ? "1V1 对话" : "群聊分析"} />
      <Meta label="时区" value={summary.timezone ?? timezone} />
      <Meta label="我方人员" value={summary.operator_sender ?? "自动识别"} />
    </div>
  );
}

function StructuredSection({ summary, section, onJumpToMessage }: { summary: AiSummary; section: Section; onJumpToMessage: (messageId: number) => void }) {
  if (section === "执行摘要") return <ExecutiveSummary summary={summary} />;
  if (section === "会话动态") return <ConversationDynamics summary={summary} />;
  if (section === "行为模式") return <BehaviorPatterns summary={summary} />;
  if (section === "关键时刻") return <KeyMoments summary={summary} onJumpToMessage={onJumpToMessage} />;
  if (section === "风险信号") return <RiskSignals summary={summary} onJumpToMessage={onJumpToMessage} />;
  return <ActionableInsights summary={summary} />;
}

function ExecutiveSummary({ summary }: { summary: AiSummary }) {
  const report = summary.scenario_report ?? {};
  const overview = report.overview ?? {};
  return (
    <div className="report-grid structured-report">
      <Conclusion text={summary.overall_analysis?.summary || overview.summary || report.summary || "暂无可展示的执行摘要。"} />
      <ReportCard title="分析范围">
        <MetricList items={[
          ["场景", scenarioLabel(summary.chat_scenario)],
          ["置信度", confidenceLabel(summary.scenario_confidence)],
          ["消息数", summary.covered_messages],
          ["参与人数", summary.covered_users],
          ["分析范围", overview.time_range ?? summary.analysis_time_range],
        ]} />
      </ReportCard>
      <ReportCard title="核心信号">
        <MiniList items={[
          `高峰时段：${summary.overall_analysis?.peak_active_period ?? "暂无数据"}`,
          `日均消息数：${summary.overall_analysis?.average_daily_messages ?? "暂无数据"}`,
          `活跃天数：${summary.overall_analysis?.active_days ?? "暂无数据"}`,
          `场景依据：${confidenceEvidence(summary)}`,
        ]} />
      </ReportCard>
    </div>
  );
}

function ConversationDynamics({ summary }: { summary: AiSummary }) {
  const structure = summary.overall_analysis?.conversation_structure;
  return (
    <div className="report-grid structured-report">
      <ReportCard title="活跃结构">
        <MetricList items={[
          ["活跃天数", summary.overall_analysis?.active_days ?? "-"],
          ["高峰活跃时段", summary.overall_analysis?.peak_active_period ?? "-"],
          ["系统消息占比", formatPercent(summary.overall_analysis?.system_message_ratio)],
          ["深夜活跃占比", formatPercent(summary.overall_analysis?.late_night_activity_ratio)],
        ]} />
      </ReportCard>
      <ReportCard title="参与结构">
        <MetricList items={[
          ["头部用户占比", formatPercent(structure?.top_user_message_share)],
          ["核心活跃用户占比", formatPercent(structure?.active_core_ratio)],
          ["核心活跃用户数", structure?.active_core_user_count ?? "-"],
          ["覆盖用户数", summary.covered_users],
        ]} />
      </ReportCard>
      <ReportCard title="低活跃时段">
        <MiniList items={summary.overall_analysis?.silent_periods ?? []} empty="未检测到明显低活跃时段。" />
      </ReportCard>
      <ReportCard title="问题分布">
        <ListPreview items={summary.issue_analysis?.clusters ?? []} itemTitle={(item, index) => item.category ?? `聚类 ${index + 1}`} />
      </ReportCard>
    </div>
  );
}

function BehaviorPatterns({ summary }: { summary: AiSummary }) {
  return (
    <div className="report-grid structured-report">
      <ReportCard title="时间模式">
        <MetricList items={[
          ["高峰时段", summary.time_patterns?.peak_period ?? "-"],
          ["工作日消息数", summary.time_patterns?.weekday_message_count ?? "-"],
          ["周末消息数", summary.time_patterns?.weekend_message_count ?? "-"],
          ["深夜用户占比", formatPercent(summary.time_patterns?.late_night_user_ratio)],
        ]} />
      </ReportCard>
      <ReportCard title="响应行为">
        <MetricList items={[
          ["平均响应间隔", `${summary.time_patterns?.behavior_analysis?.average_response_gap_minutes ?? 0} 分钟`],
          ["提问占比", formatPercent(summary.time_patterns?.behavior_analysis?.question_ratio)],
          ["周末 / 工作日比值", formatNumber(summary.time_patterns?.behavior_analysis?.weekend_vs_weekday_ratio)],
        ]} />
      </ReportCard>
      <ReportCard title="活跃用户">
        <ListPreview items={topUsers(summary)} itemTitle={(item) => item.username ?? item.sender ?? item.user ?? "未知用户"} />
      </ReportCard>
      <ReportCard title="关键词">
        <MiniList items={(summary.keyword_analysis?.top_words ?? []).map((item) => `${item.word}: ${item.count}`)} empty="暂无关键词数据。" />
      </ReportCard>
    </div>
  );
}

function KeyMoments({ summary, onJumpToMessage }: { summary: AiSummary; onJumpToMessage: (messageId: number) => void }) {
  const report = summary.scenario_report ?? {};
  const evidence = collectEvidence(report).concat(collectEvidence(summary.risk_analysis ?? {}));
  return (
    <div className="report-grid structured-report">
      <ReportCard title="问题聚类">
        <ListPreview items={summary.issue_analysis?.clusters ?? []} itemTitle={(item, index) => item.category ?? `关键时刻 ${index + 1}`} />
      </ReportCard>
      <ReportCard title="新用户趋势">
        <MiniList items={(summary.overall_analysis?.newcomer_trend ?? []).slice(0, 8).map((item) => `${item.date}: ${item.count}`)} empty="暂无新用户趋势。" />
      </ReportCard>
      <ReportCard title="证据消息">
        <Evidence items={evidence} onJumpToMessage={onJumpToMessage} />
      </ReportCard>
      <ReportCard title="场景说明">
        <ObjectDetails data={report.overview ?? report.trade_overview ?? {}} />
      </ReportCard>
    </div>
  );
}

function RiskSignals({ summary, onJumpToMessage }: { summary: AiSummary; onJumpToMessage: (messageId: number) => void }) {
  const report = summary.scenario_report ?? {};
  const scenarioRisks = report.risk_alerts ?? report.risks ?? report.risk_governance ?? [];
  const risks = [...(summary.risk_analysis?.items ?? []), ...asArray(scenarioRisks)];
  return (
    <div className="report-grid structured-report">
      <ReportCard title="已识别风险">
        <ListPreview items={risks} itemTitle={(item, index) => item.risk_type ?? item.type ?? item["risk_type"] ?? `风险 ${index + 1}`} />
      </ReportCard>
      <ReportCard title="风险指标">
        <MetricList items={[
          ["风险项", risks.length],
          ["问题用户", (summary.user_portraits?.problem_users ?? []).length],
          ["疑似广告用户", (summary.user_portraits?.suspected_ad_users ?? []).length],
          ["支持案例", (report.support_cases ?? []).length],
        ]} />
      </ReportCard>
      <ReportCard title="问题用户">
        <ListPreview items={summary.user_portraits?.problem_users ?? []} itemTitle={(item) => item.username ?? "未知用户"} />
      </ReportCard>
      <ReportCard title="风险证据">
        <Evidence items={collectEvidence(summary.risk_analysis ?? {}).concat(collectEvidence(scenarioRisks))} onJumpToMessage={onJumpToMessage} />
      </ReportCard>
    </div>
  );
}

function ActionableInsights({ summary }: { summary: AiSummary }) {
  const report = summary.scenario_report ?? {};
  const opportunities = [
    ...(summary.operational_opportunities?.potential_paying_users ?? []),
    ...(summary.operational_opportunities?.kol_users ?? []),
    ...asArray(report.commercial_opportunities),
    ...asArray(report.ugphone_opportunities),
  ];
  return (
    <div className="report-grid structured-report">
      <ReportCard title="推荐动作">
        <MiniList items={summary.key_users?.map((user) => `${user.username}: ${user.recommendation}`) ?? []} empty="暂无用户级建议。" />
      </ReportCard>
      <ReportCard title="机会点">
        <ListPreview items={opportunities} itemTitle={(item, index) => item.username ?? item.user ?? item.type ?? `机会 ${index + 1}`} />
      </ReportCard>
      <ReportCard title="需求信号">
        <MiniList
          items={[
            ...(summary.operational_opportunities?.high_frequency_demands ?? []),
            ...(summary.operational_opportunities?.most_requested_features ?? []).map((item) => `${item.phrase}: ${item.count}`),
          ]}
          empty="暂无需求信号。"
        />
      </ReportCard>
      <ReportCard title="跟进事项">
        <ListPreview items={asArray(report.follow_up).concat(summary.key_users ?? [])} itemTitle={(item, index) => item.username ?? item.user ?? `跟进 ${index + 1}`} />
      </ReportCard>
    </div>
  );
}

function ReportCard({ title, children }: { title: string; children: React.ReactNode }) {
  return <article className="report-card"><h3>{title}</h3>{children}</article>;
}

function Conclusion({ text }: { text: string }) {
  return <article className="report-card conclusion-card"><strong>结论</strong><p>{text}</p></article>;
}

function Meta({ label, value }: { label: string; value: string }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}

function MetricList({ items }: { items: Array<[string, string | number]> }) {
  const visible = items.length ? items : [["暂无数据", "-"] as [string, string]];
  return <dl className="metric-list">{visible.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

function MiniList({ items, empty = "暂无数据。" }: { items: string[]; empty?: string }) {
  const visible = items.filter(Boolean).slice(0, 10);
  if (!visible.length) return <p className="muted">{empty}</p>;
  return <ul className="mini-list">{visible.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul>;
}

function ListPreview({ items, itemTitle }: { items: any[]; itemTitle: (item: any, index: number) => string }) {
  const visible = asArray(items).slice(0, 6);
  if (!visible.length) return <p className="muted">暂无数据。</p>;
  return (
    <div className="structured-list">
      {visible.map((item, index) => (
        <div className="structured-list-item" key={`${itemTitle(item, index)}-${index}`}>
          <strong>{itemTitle(item, index)}</strong>
          <ObjectDetails data={item} />
          <Evidence items={asArray(item.evidence).concat(asArray(item.examples), asArray(item.representative_message))} />
        </div>
      ))}
    </div>
  );
}

function ObjectDetails({ data }: { data: Record<string, any> }) {
  const entries = Object.entries(data ?? {})
    .filter(([key, value]) => !["evidence", "examples", "raw_evidence", "representative_message"].includes(key) && value !== undefined && value !== null && typeof value !== "object")
    .slice(0, 8);
  if (!entries.length) return null;
  return <MetricList items={entries.map(([key, value]) => [formatKey(key), formatValue(value)])} />;
}

function Evidence({ items, onJumpToMessage }: { items: any[]; onJumpToMessage?: (messageId: number) => void }) {
  const normalized = asArray(items).map(normalizeEvidence).filter(Boolean).slice(0, 4);
  if (!normalized.length) return null;
  return <>{normalized.map((item, index) => <QuoteCard text={item} key={`${item}-${index}`} onJumpToMessage={onJumpToMessage} />)}</>;
}

function QuoteCard({ text, onJumpToMessage }: { text: string; onJumpToMessage?: (messageId: number) => void }) {
  const match = text.match(/^#(\d+)\s\|/);
  const messageId = match ? Number(match[1]) : null;
  return (
    <blockquote className="evidence-card">
      {messageId ? <button type="button" onClick={() => onJumpToMessage?.(messageId)}>跳转消息 #{messageId}</button> : null}
      <span>{text}</span>
    </blockquote>
  );
}

function topUsers(summary: AiSummary) {
  return [
    ...(summary.user_portraits?.super_active_users ?? []),
    ...(summary.user_portraits?.suspected_high_value_users ?? []),
    ...(summary.user_portraits?.suspected_support ?? []),
  ];
}

function scenarioLabel(scenario: AiSummary["chat_scenario"]) {
  const labels: Record<string, string> = {
    customer_private_chat: "客户 1V1 对话",
    official_support_group: "官方支持群",
    game_trade_group: "游戏交易群",
    game_community_group: "游戏社群",
    kol_cooperation: "KOL 合作",
    payment_support: "支付支持",
    unknown: "未知",
  };
  return labels[scenario] ?? scenario;
}

function confidenceLabel(confidence: number) {
  if (confidence >= 0.8) return "高";
  if (confidence >= 0.55) return "中";
  return "低";
}

function confidenceEvidence(summary: AiSummary) {
  const reportText = JSON.stringify(summary.confidence_report ?? summary.scenario_report?.confidence ?? {});
  const rules = [
    ["support", "客服"],
    ["payment", "支付"],
    ["device", "设备"],
    ["sell", "卖出"],
    ["buy", "买入"],
    ["gb", "游戏币"],
    ["fiyat", "价格"],
    ["refund", "退款"],
  ];
  const hits = rules.filter(([word]) => reportText.toLowerCase().includes(word)).map(([, label]) => label);
  return hits.length ? hits.join(" / ") : "场景与摘要依据";
}

function collectEvidence(value: any): any[] {
  if (!value) return [];
  if (Array.isArray(value)) return value.flatMap(collectEvidence);
  if (typeof value === "object") {
    const ownEvidence = Array.isArray(value.evidence) ? value.evidence : [];
    return ownEvidence.concat(Object.values(value).flatMap(collectEvidence));
  }
  return [];
}

function normalizeEvidence(item: any): string {
  if (!item) return "";
  if (typeof item === "string") return item;
  const id = item.message_id ? `#${item.message_id}` : "";
  return [id, item.timestamp, item.sender, item.content ?? item.excerpt ?? item.raw_line ?? item.text].filter(Boolean).join(" | ");
}

function asArray(value: any): any[] {
  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

function formatKey(key: string) {
  return key.replaceAll("_", " ");
}

function formatValue(value: any): string {
  if (typeof value === "boolean") return value ? "是" : "否";
  if (typeof value === "number") return Number.isInteger(value) ? value.toLocaleString() : value.toFixed(2);
  if (value === null || value === undefined || value === "") return "-";
  return String(value);
}

function formatPercent(value: number | undefined) {
  if (value === undefined || Number.isNaN(value)) return "-";
  return `${(value * 100).toFixed(1)}%`;
}

function formatNumber(value: number | undefined) {
  if (value === undefined || Number.isNaN(value)) return "-";
  return value.toFixed(2);
}
