import { Download, RefreshCw, Sparkles } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { DrilldownDrawer } from "../components/analysis/DrilldownDrawer";
import { ChartExportButton } from "../components/charts/ChartExportButton";
import { ClickableBarChart, ClickableLineChart } from "../components/charts/ClickableCharts";
import { useDrilldown } from "../hooks/useDrilldown";
import { aiWhatsappInsightApi } from "../services/aiWhatsappInsightApi";
import { useAnalysis } from "../store/analysisStore";
import { buildDashboardModel, type ChartDatum, type DetailRow } from "../lib/analysisSelectors";
import type { FilteredMessageAnalysis } from "../types";

export function DashboardPage({ t }: { t: any }) {
  const { summary, overview, messages, generateAnalysis, selectedId, range } = useAnalysis();
  const { drilldown, openDrilldown, closeDrilldown } = useDrilldown();
  const dashboard = useMemo(() => buildDashboardModel(summary, overview, messages, t), [messages, overview, summary, t]);
  const copy = useMemo(() => dashboardCopy(), []);
  const [senders, setSenders] = useState<string[]>([]);
  const [filterSender, setFilterSender] = useState("all");
  const [senderSearch, setSenderSearch] = useState("");
  const [senderMenuOpen, setSenderMenuOpen] = useState(false);
  const [filterKeyword, setFilterKeyword] = useState("");
  const [filterAnalysis, setFilterAnalysis] = useState<FilteredMessageAnalysis | null>(null);
  const [filterBusy, setFilterBusy] = useState<"analyze" | "export" | null>(null);
  const [filterError, setFilterError] = useState<string | null>(null);
  const hasFilter = filterSender !== "all" || Boolean(filterKeyword.trim());
  const senderOptions = useMemo(() => buildSenderOptions(senders, overview, summary, messages), [messages, overview, senders, summary]);
  const senderSearchTerm = normalizeSenderSearch(senderSearch);
  const filteredSenders = useMemo(() => {
    if (!senderSearchTerm) return senderOptions;
    return senderOptions.filter((sender) => normalizeSenderSearch(sender).includes(senderSearchTerm));
  }, [senderOptions, senderSearchTerm]);
  const visibleSenders = filteredSenders.slice(0, 50);

  useEffect(() => {
    let cancelled = false;
    if (!selectedId) {
      setSenders([]);
      setFilterSender("all");
      setSenderSearch("");
      setSenderMenuOpen(false);
      setFilterAnalysis(null);
      return () => {
        cancelled = true;
      };
    }
    const importId = selectedId;
    async function loadSenders() {
      try {
        const nextSenders = await aiWhatsappInsightApi.getSenders(importId);
        if (cancelled) return;
        if (Array.isArray(nextSenders) && nextSenders.some(isSelectableSender)) {
          setSenders(nextSenders.filter(isSelectableSender));
          return;
        }
      } catch {
        // Fall back to message-derived senders below.
      }

      try {
        const nextMessages = await aiWhatsappInsightApi.getMessages(importId, { page: 1, page_size: 200 });
        if (!cancelled) {
          setSenders(uniqueSenders(nextMessages.items.map((message) => message.sender)));
        }
      } catch {
        if (!cancelled) setSenders([]);
      }
    }

    loadSenders();
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  function filterParams() {
    return cleanParams({
      sender: filterSender === "all" ? "" : filterSender,
      keyword: filterKeyword.trim(),
      start_date: range.start_date ?? "",
      end_date: range.end_date ?? "",
    });
  }

  async function exportFilteredMessages() {
    if (!selectedId || !hasFilter) return;
    try {
      setFilterBusy("export");
      setFilterError(null);
      const result = await aiWhatsappInsightApi.exportFilteredMessagesExcel(selectedId, filterParams());
      downloadBlob(result.blob, result.filename || `filtered-messages-${selectedId}.xlsx`);
    } catch (error: any) {
      setFilterError(errorMessage(error, copy.filterExportFailed));
    } finally {
      setFilterBusy(null);
    }
  }

  async function analyzeFilteredMessages() {
    if (!selectedId || !hasFilter) return;
    try {
      setFilterBusy("analyze");
      setFilterError(null);
      const result = await aiWhatsappInsightApi.analyzeFilteredMessages(selectedId, filterParams());
      setFilterAnalysis(result);
    } catch (error: any) {
      setFilterAnalysis(null);
      setFilterError(errorMessage(error, copy.filterAnalyzeFailed));
    } finally {
      setFilterBusy(null);
    }
  }

  function openChart(item: ChartDatum) {
    openDrilldown({
      title: item.label,
      subtitle: item.detail,
      items: toDrilldownRows(item.payload ?? item),
    });
  }

  function openDetail(item: DetailRow) {
    openDrilldown({
      title: item.title,
      subtitle: item.description,
      items: item.evidence?.length ? item.evidence.map(normalizeEvidenceRow) : [detailToRow(item)],
    });
  }

  function selectFilterSender(sender: string) {
    setFilterSender(sender);
    setSenderSearch(sender === "all" ? "" : sender);
    setSenderMenuOpen(false);
    setFilterError(null);
    setFilterAnalysis(null);
  }

  return (
    <>
      <section className="kpi-row">
        {dashboard.metrics.map((metric) => {
          const Icon = metric.icon;
          return (
            <article className={`dashboard-card kpi-card ${metric.tone}`} key={metric.label}>
              <div className="kpi-topline">
                <div className="kpi-icon"><Icon size={19} /></div>
                <span>{metric.label}</span>
                {metric.criteria && (
                  <button className="kpi-help" type="button" aria-label={`${metric.label} 判断标准`}>
                    ?
                    <span role="tooltip">{metric.criteria}</span>
                  </button>
                )}
              </div>
              <strong>{metric.value}</strong>
              <p className="metric-detail">{metric.detail}</p>
            </article>
          );
        })}
      </section>

      <section className={`dashboard-card filter-analysis-panel ${senderMenuOpen ? "menu-open" : ""}`}>
        <div className="card-heading">
          <div>
            <span>{copy.filterEyebrow}</span>
            <h2>{copy.filterTitle}</h2>
          </div>
        </div>
        <div className="filter-analysis-controls">
          <label>
            <span>{copy.filterSender}</span>
            <div className={`sender-combobox ${senderMenuOpen ? "open" : ""}`}>
              <input
                value={senderSearch}
                onChange={(event) => {
                  setSenderSearch(event.target.value);
                  if (!event.target.value.trim()) setFilterSender("all");
                  setSenderMenuOpen(true);
                }}
                onClick={() => setSenderMenuOpen(true)}
                onFocus={() => {
                  setSenderMenuOpen(true);
                  setSenderSearch(filterSender === "all" ? senderSearch : filterSender);
                }}
                onBlur={() => window.setTimeout(() => setSenderMenuOpen(false), 120)}
                placeholder={filterSender === "all" ? copy.senderSearchPlaceholder : filterSender}
              />
              <div className="sender-combobox-menu">
                <button
                  type="button"
                  className={filterSender === "all" ? "active" : ""}
                  onMouseDown={(event) => {
                    event.preventDefault();
                    selectFilterSender("all");
                  }}
                >
                  {copy.allSenders}
                </button>
                {visibleSenders.map((sender) => (
                  <button
                    type="button"
                    className={filterSender === sender ? "active" : ""}
                    key={sender}
                    onMouseDown={(event) => {
                      event.preventDefault();
                      selectFilterSender(sender);
                    }}
                  >
                    {sender}
                  </button>
                ))}
                {!visibleSenders.length && <span>{copy.noSenderMatches}</span>}
              </div>
            </div>
          </label>
          <label>
            <span>{copy.filterKeyword}</span>
            <input value={filterKeyword} onChange={(event) => setFilterKeyword(event.target.value)} placeholder={copy.keywordPlaceholder} />
          </label>
          <button className="secondary-button" type="button" disabled={!selectedId || !hasFilter || filterBusy !== null} onClick={exportFilteredMessages}>
            <Download size={16} />
            {filterBusy === "export" ? copy.exporting : copy.exportFiltered}
          </button>
          <button className="primary-button" type="button" disabled={!selectedId || !hasFilter || filterBusy !== null} onClick={analyzeFilteredMessages}>
            <Sparkles size={16} />
            {filterBusy === "analyze" ? copy.analyzing : copy.analyzeFiltered}
          </button>
        </div>
        {!hasFilter && <p className="filter-analysis-hint">{copy.filterHint}</p>}
        {filterError && <p className="filter-analysis-error">{filterError}</p>}
        {filterAnalysis && (
          <div className="filter-analysis-result">
            <div className="filter-analysis-summary">
              <span>{copy.matchedMessages}</span>
              <strong>{filterAnalysis.total.toLocaleString()}</strong>
              <p>{filterAnalysis.summary || copy.noFilterSummary}</p>
            </div>
            <div className="filter-analysis-keywords">
              {(filterAnalysis.top_words ?? []).slice(0, 8).map((item) => (
                <span key={item.word}>{item.word}<em>{item.count}</em></span>
              ))}
            </div>
            <div className="filter-analysis-samples">
              {(filterAnalysis.sample_messages ?? []).slice(0, 3).map((message) => (
                <div key={message.message_id}>
                  <strong>{message.sender || copy.systemSender}</strong>
                  <span>{formatSampleTime(message.timestamp)}</span>
                  <p>{message.content}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className="ai-insight-row ai-insight-row-single">
        <article className="dashboard-card ai-summary-card ai-summary-card-featured">
          <div className="card-heading">
            <div>
              <span>{t.aiInsight}</span>
              <h2>{t.writtenSummary}</h2>
            </div>
            <button onClick={() => generateAnalysis(Boolean(summary))} title={t.refreshAnalysis}><RefreshCw size={17} /></button>
          </div>
          <div className="ai-summary-layout">
            <div className="ai-summary-main">
              <AiSummaryText text={dashboard.summaryText} t={t} />
              <div className="keyword-row summary-keyword-row">
                {dashboard.keywords.map((keyword, index) => <span key={`${keyword}-${index}`}>{keyword}</span>)}
              </div>
            </div>
            <div className="summary-json-grid summary-json-grid-featured">
              <div><span>{t.groupPurpose}</span><strong>{(summary as any).group_purpose_analysis?.purpose ?? "unknown"}</strong></div>
              <div><span>{t.totalMessages}</span><strong>{(summary as any).group_overview?.total_messages ?? summary?.covered_messages}</strong></div>
              <div><span>{t.activeDays}</span><strong>{(summary as any).group_overview?.active_days ?? summary?.overall_analysis?.active_days}</strong></div>
              <div><span>{t.peakHours}</span><strong>{(summary as any).group_overview?.peak_active_hours ?? summary?.overall_analysis?.peak_active_period}</strong></div>
            </div>
          </div>
        </article>
      </section>

      <section className="dashboard-card dashboard-command-center">
        <div className="card-heading">
          <div>
            <span>{copy.commandCenterEyebrow}</span>
            <h2>{copy.commandCenterTitle}</h2>
          </div>
        </div>
        <div className="dashboard-chart-grid">
          <DashboardChartCard title={copy.dailyTrend} subtitle={copy.dailyTrendHint} rows={dashboard.dailyTrend} copy={copy} chartType="line" wide>
            {dashboard.dailyTrend.length ? (
              <ClickableLineChart data={dashboard.dailyTrend} onSelect={openChart} valueLabel={copy.messages} sparseTicks />
            ) : (
              <EmptyLabel text={t.noData} />
            )}
          </DashboardChartCard>

          <DashboardChartCard title={copy.userRank} subtitle={copy.userRankHint} rows={dashboard.userSpeechRank} copy={copy}>
            {dashboard.userSpeechRank.length ? (
              <ClickableBarChart data={dashboard.userSpeechRank} onSelect={openChart} valueLabel={copy.messages} />
            ) : (
              <EmptyLabel text={t.noData} />
            )}
          </DashboardChartCard>

          <DashboardChartCard title={copy.hourlyActive} subtitle={copy.hourlyActiveHint} rows={dashboard.hourlyActivity} copy={copy}>
            {dashboard.hourlyActivity.length ? (
              <ClickableBarChart data={dashboard.hourlyActivity} onSelect={openChart} valueLabel={copy.messages} sparseTicks />
            ) : (
              <EmptyLabel text={t.noData} />
            )}
          </DashboardChartCard>

          <DashboardChartCard title={copy.topicFocus} subtitle={copy.topicFocusHint} rows={dashboard.topicConcentration} copy={copy}>
            {dashboard.topicConcentration.length ? (
              <ClickableBarChart data={dashboard.topicConcentration} onSelect={openChart} valueLabel={copy.mentions} />
            ) : (
              <EmptyLabel text={t.noTopicData} />
            )}
          </DashboardChartCard>

          <DashboardChartCard title={copy.keywords} subtitle={copy.keywordsHint} rows={dashboard.highFrequencyKeywords} copy={copy}>
            {dashboard.highFrequencyKeywords.length ? (
              <ClickableBarChart data={dashboard.highFrequencyKeywords} onSelect={openChart} valueLabel={copy.mentions} />
            ) : (
              <EmptyLabel text={t.noData} />
            )}
          </DashboardChartCard>
        </div>
      </section>

      <section className="analysis-grid-v2">
        <article className="dashboard-card">
          <div className="card-heading"><h2>{t.topics}</h2></div>
          <div className="progress-list">
            {dashboard.topics.map((topic, index) => (
              <div className="progress-item" key={`${topic.name}-${index}`}>
                <div><span>{topic.name}</span><strong>{topic.count}</strong></div>
                <div className="progress-track"><span style={{ width: `${Math.max(8, topic.count)}%` }} /></div>
              </div>
            ))}
            {!dashboard.topics.length && <p className="dashboard-table-empty">{t.noTopicData}</p>}
          </div>
        </article>

        <article className="dashboard-card">
          <div className="card-heading"><h2>{copy.sourceDetails}</h2></div>
          <div className="dashboard-source-list">
            {dashboard.detailSections.slice(0, 8).map((item, index) => (
              <button type="button" key={`${item.title}-${item.meta ?? index}`} onClick={() => openDetail(item)}>
                <strong>{item.title}</strong>
                <span>{item.description ?? copy.viewSource}</span>
                {item.meta && <em>{item.meta}</em>}
              </button>
            ))}
            {!dashboard.detailSections.length && <p className="dashboard-table-empty">{t.noData}</p>}
          </div>
        </article>
      </section>

      <DrilldownDrawer drilldown={drilldown} onClose={closeDrilldown} emptyText={copy.noDrilldown} />
    </>
  );
}

export default DashboardPage;

function AiSummaryText({ text, t }: { text: string; t: any }) {
  const [expanded, setExpanded] = useState(false);
  const normalized = normalizeSummaryText(text, t);
  const shouldCollapse = normalized.length > 180;
  const visibleText = shouldCollapse && !expanded ? `${normalized.slice(0, 180)}...` : normalized;

  return (
    <div className="ai-summary-text">
      <p>{visibleText}</p>
      {shouldCollapse && (
        <button className="summary-expand-button" type="button" onClick={() => setExpanded((value) => !value)}>
          {expanded ? t.collapseSummary : t.expandSummary}
        </button>
      )}
    </div>
  );
}

function normalizeSummaryText(text: string, t: any) {
  const compact = String(text || "").replace(/\s+/g, "");
  if (!compact) return t.noSummary;
  return compact.length > 500 ? `${compact.slice(0, 497)}...` : compact;
}

function DashboardChartCard({
  title,
  subtitle,
  rows,
  copy,
  chartType = "bar",
  wide = false,
  children,
}: {
  title: string;
  subtitle: string;
  rows: ChartDatum[];
  copy: ReturnType<typeof dashboardCopy>;
  chartType?: "bar" | "line";
  wide?: boolean;
  children: ReactNode;
}) {
  const chartRef = useRef<HTMLDivElement | null>(null);
  return (
    <article className={`dashboard-chart-card ${wide ? "wide" : ""}`}>
      <div className="dashboard-chart-title">
        <div>
          <h3>{title}</h3>
          <p>{subtitle}</p>
        </div>
        <ChartExportButton chartRef={chartRef} rows={rows} title={title} chartType={chartType} exportLabel={copy.exportChart} imageLabel={copy.exportImage} excelLabel={copy.exportExcel} />
      </div>
      <div className="chart-export-target" ref={chartRef}>{children}</div>
    </article>
  );
}

function EmptyLabel({ text }: { text: string }) {
  return <p className="dashboard-table-empty">{text}</p>;
}

function toDrilldownRows(value: unknown): Array<Record<string, ReactNode>> {
  if (Array.isArray(value)) return value.flatMap(toDrilldownRows);
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .filter(([, item]) => item === null || ["string", "number", "boolean"].includes(typeof item))
      .slice(0, 8);
    return [Object.fromEntries(entries.map(([key, item]) => [key, String(item ?? "-")]))];
  }
  return [{ value: String(value ?? "-") }];
}

function normalizeEvidenceRow(value: any) {
  if (typeof value === "string") return { source: value };
  return {
    timestamp: value?.timestamp ?? "-",
    sender: value?.sender ?? "-",
    message: value?.excerpt ?? value?.content ?? value?.text ?? "-",
  };
}

function detailToRow(value: DetailRow) {
  return {
    title: value.title,
    description: value.description ?? "-",
    meta: value.meta ?? "-",
  };
}

function cleanParams(params: Record<string, string>) {
  return Object.fromEntries(Object.entries(params).filter(([, value]) => Boolean(value)));
}

function buildSenderOptions(senders: string[], overview: any, summary: any, messages: Array<{ sender: string | null }>) {
  const weighted = new Map<string, number>();
  const add = (sender: unknown, weight = 0) => {
    const normalized = String(sender ?? "").trim();
    if (!isSelectableSender(normalized)) return;
    weighted.set(normalized, Math.max(weighted.get(normalized) ?? 0, weight));
  };

  senders.forEach((sender, index) => add(sender, 100000 - index));
  addSenderCounts(weighted, overview?.sender_counts);
  addSenderCounts(weighted, summary?.raw_statistics?.sender_counts);
  addSenderCounts(weighted, summary?.group_overview?.sender_counts);
  messages.forEach((message) => add(message.sender, 1));

  return Array.from(weighted.entries())
    .sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]))
    .map(([sender]) => sender);
}

function addSenderCounts(target: Map<string, number>, counts: unknown) {
  if (!counts || typeof counts !== "object") return;
  Object.entries(counts as Record<string, unknown>).forEach(([sender, count]) => {
    if (!isSelectableSender(sender)) return;
    const numericCount = Number(count);
    target.set(sender, Math.max(target.get(sender) ?? 0, Number.isFinite(numericCount) ? numericCount : 0));
  });
}

function uniqueSenders(values: Array<string | null | undefined>) {
  return Array.from(new Set(values.map((value) => String(value ?? "").trim()).filter(isSelectableSender)));
}

function isSelectableSender(sender: string | null | undefined) {
  const normalized = String(sender ?? "").trim().toLowerCase();
  return !["", "system", "unknown"].includes(normalized);
}

function errorMessage(error: any, fallback: string) {
  return error?.response?.data?.detail ?? error?.message ?? fallback;
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function formatSampleTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function normalizeSenderSearch(value: string) {
  return value.toLowerCase().normalize("NFKC").replace(/\s+/g, "");
}

function dashboardCopy() {
  return {
        filterEyebrow: "筛选分析",
        filterTitle: "按用户或关键词筛选聊天记录",
        filterSender: "发言人",
        filterKeyword: "关键词",
        allSenders: "全部发言人",
        senderSearchPlaceholder: "输入号码搜索",
        noSenderMatches: "没有匹配的发言人",
        keywordPlaceholder: "输入关键词，例如 price / 退款 / bug",
        exportFiltered: "导出筛选记录",
        analyzeFiltered: "分析筛选内容",
        exporting: "导出中...",
        analyzing: "分析中...",
        filterHint: "请选择某个发言人，或输入关键词后再导出/分析。",
        filterExportFailed: "筛选记录导出失败。",
        filterAnalyzeFailed: "筛选内容分析失败。",
        matchedMessages: "命中消息",
        noFilterSummary: "暂无筛选分析摘要。",
        systemSender: "系统",
        commandCenterEyebrow: "综合分析",
        commandCenterTitle: "关键洞察一次看完",
        userRank: "用户发言量排行",
        userRankHint: "识别谁在推动讨论，以及发言是否集中在少数用户。",
        dailyTrend: "每日消息趋势",
        dailyTrendHint: "观察消息量的波峰波谷，定位需要复盘的日期。",
        hourlyActive: "24 小时活跃分布",
        hourlyActiveHint: "判断一天中最适合监控、回复或运营介入的时段。",
        topicFocus: "话题/问题集中度",
        topicFocusHint: "快速查看讨论最集中的问题或主题。",
        keywords: "高频关键词",
        keywordsHint: "理解用户反复提到的词和需求信号。",
        sourceDetails: "重点来源追踪",
        viewSource: "查看主句来源和证据",
        noDrilldown: "暂无可追踪来源。",
        messages: "消息数",
        mentions: "提及数",
        exportChart: "导出图表",
        exportImage: "导出图片",
        exportExcel: "导出 Excel",
      };
}
