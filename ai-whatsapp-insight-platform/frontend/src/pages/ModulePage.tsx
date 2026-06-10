import { useMemo, useRef } from "react";
import type { ReactNode } from "react";
import { DrilldownDrawer } from "../components/analysis/DrilldownDrawer";
import { ChartExportButton } from "../components/charts/ChartExportButton";
import { ClickableBarChart, ClickableLineChart } from "../components/charts/ClickableCharts";
import { useDrilldown } from "../hooks/useDrilldown";
import {
  buildActionModel,
  buildConversationModel,
  buildEmotionModel,
  buildReportModel,
  buildRiskModel,
  buildTrendModel,
  buildUsersModel,
  type AnalysisLocale,
  type ChartDatum,
  type ModuleModel,
} from "../lib/analysisSelectors";
import { useAnalysis } from "../store/analysisStore";

export type ModuleKind = "conversation" | "emotion" | "users" | "risk" | "trend" | "action" | "report";

export function ModulePage({ kind, locale: localeProp }: { kind: ModuleKind; locale?: AnalysisLocale }) {
  const { summary, overview, messages } = useAnalysis();
  const { drilldown, openDrilldown, closeDrilldown } = useDrilldown();
  const locale = localeProp ?? currentLocale();
  const copy = PAGE_COPY[locale];
  const model = useMemo(() => buildModel(kind, summary, overview, locale, messages), [kind, locale, messages, overview, summary]);
  const useLine = kind === "trend";
  const sparsePrimaryTicks = kind === "trend";
  const sparseSecondaryTicks = kind === "trend";

  function openChart(item: ChartDatum) {
    openDrilldown({
      title: item.label,
      subtitle: item.detail,
      items: toDrilldownRows(item.payload ?? item),
    });
  }

  function openDetail(detailTitle: string) {
    const detail = model.details.find((item) => item.title === detailTitle);
    openDrilldown({
      title: detail?.title ?? detailTitle,
      subtitle: detail?.description,
      items: detail?.evidence?.length ? detail.evidence.map(normalizeEvidenceRow) : [detailToRow(detail)],
    });
  }

  return (
    <div className={`module-page module-page-${kind}`}>
      <section className="module-hero dashboard-card">
        <span>{model.title}</span>
        <h2>{model.coreInsight}</h2>
      </section>

      <section className="kpi-row module-kpi-row">
        {model.metrics.map((metric) => {
          const Icon = metric.icon;
          return (
            <article className={`dashboard-card kpi-card ${metric.tone}`} key={metric.label}>
              <div className="kpi-topline">
                <div className="kpi-icon"><Icon size={19} /></div>
                <span>{metric.label}</span>
              </div>
              <strong>{metric.value}</strong>
              <p className="metric-detail">{metric.detail}</p>
            </article>
          );
        })}
      </section>

      <section className="module-grid">
        <ModuleChartCard title={model.primaryTitle ?? copy.primarySignal} description={model.primaryDescription} rows={model.primaryChart} chartType={useLine ? "line" : "bar"} copy={copy}>
          <ChartGuide content={model.primaryDescription} readHint={model.primaryReadHint} copy={copy} />
          {model.primaryChart.length ? (
            useLine ? <ClickableLineChart data={model.primaryChart} onSelect={openChart} valueLabel={copy.valueLabel} sparseTicks={sparsePrimaryTicks} /> : <ClickableBarChart data={model.primaryChart} onSelect={openChart} valueLabel={copy.valueLabel} sparseTicks={sparsePrimaryTicks} />
          ) : (
            <p className="dashboard-table-empty">{model.emptyText}</p>
          )}
        </ModuleChartCard>

        <ModuleChartCard title={model.secondaryTitle ?? copy.breakdown} description={model.secondaryDescription} rows={model.secondaryChart} chartType="bar" copy={copy}>
          <ChartGuide content={model.secondaryDescription} readHint={model.secondaryReadHint} copy={copy} />
          {model.secondaryChart.length ? <ClickableBarChart data={model.secondaryChart} onSelect={openChart} valueLabel={copy.valueLabel} sparseTicks={sparseSecondaryTicks} /> : <p className="dashboard-table-empty">{model.emptyText}</p>}
        </ModuleChartCard>
      </section>

      <section className="dashboard-card">
        <div className="card-heading"><h2>{model.detailsTitle ?? copy.details}</h2></div>
        <div className="module-detail-list">
          {model.details.slice(0, 12).map((item, index) => (
            <button className="module-detail-row" key={`${item.title}-${item.meta ?? "none"}-${index}`} onClick={() => openDetail(item.title)}>
              <strong>{item.title}</strong>
              <span>{item.description ?? item.meta ?? copy.viewDetails}</span>
              {item.meta && <em>{item.meta}</em>}
            </button>
          ))}
          {!model.details.length && <p className="dashboard-table-empty">{model.emptyText}</p>}
        </div>
      </section>

      <DrilldownDrawer drilldown={drilldown} onClose={closeDrilldown} emptyText={copy.noDrilldown} />
    </div>
  );
}

function buildModel(kind: ModuleKind, summary: any, overview: any, locale: AnalysisLocale, messages: any[]): ModuleModel {
  if (kind === "conversation") return buildConversationModel(summary, overview, locale);
  if (kind === "emotion") return buildEmotionModel(summary, locale);
  if (kind === "users") return buildUsersModel(summary, overview, locale, messages);
  if (kind === "risk") return buildRiskModel(summary, locale);
  if (kind === "trend") return buildTrendModel(summary, overview, locale, messages);
  if (kind === "action") return buildActionModel(summary, locale, messages);
  return buildReportModel(summary, overview, locale);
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
  if (typeof value === "string") return { evidence: value };
  return {
    message_id: value?.message_id ?? value?.id ?? "-",
    timestamp: value?.timestamp ?? "-",
    sender: value?.sender ?? "-",
    message: value?.excerpt ?? value?.content ?? value?.text ?? "-",
    source: value?.source_file ?? value?.source ?? "-",
  };
}

function detailToRow(value: any) {
  return {
    title: value?.title ?? "-",
    description: value?.description ?? "-",
    meta: value?.meta ?? "-",
  };
}

function ChartGuide({ content, readHint, copy }: { content?: string; readHint?: string; copy: typeof PAGE_COPY.en | typeof PAGE_COPY.zh }) {
  if (!content && !readHint) return null;
  return (
    <div className="chart-guide">
      {content && <div><span>{copy.chartContent}</span><strong>{content}</strong></div>}
      {readHint && <div><span>{copy.howToRead}</span><strong>{readHint}</strong></div>}
    </div>
  );
}

function ModuleChartCard({
  title,
  description,
  rows,
  chartType,
  copy,
  children,
}: {
  title: string;
  description?: string;
  rows: ChartDatum[];
  chartType: "bar" | "line";
  copy: typeof PAGE_COPY.en | typeof PAGE_COPY.zh;
  children: ReactNode;
}) {
  const chartRef = useRef<HTMLDivElement | null>(null);
  return (
    <article className="dashboard-card module-chart-card">
      <div className="card-heading module-chart-heading">
        <div>
          <h2>{title}</h2>
          {description && <p>{description}</p>}
        </div>
        <ChartExportButton chartRef={chartRef} rows={rows} title={title} chartType={chartType} exportLabel={copy.exportChart} imageLabel={copy.exportImage} excelLabel={copy.exportExcel} />
      </div>
      <div className="chart-export-target" ref={chartRef}>{children}</div>
    </article>
  );
}

function currentLocale(): AnalysisLocale {
  return document.documentElement.lang.toLowerCase().startsWith("zh") ? "zh" : "en";
}

const PAGE_COPY = {
  en: {
    primarySignal: "Primary signal",
    breakdown: "Breakdown",
    details: "Details",
    viewDetails: "View details",
    noDrilldown: "No drill-down details.",
    valueLabel: "value",
    chartContent: "Content",
    howToRead: "How to read",
    exportChart: "Export chart",
    exportImage: "Export image",
    exportExcel: "Export Excel",
  },
  zh: {
    primarySignal: "核心信号",
    breakdown: "细分分析",
    details: "明细",
    viewDetails: "查看详情",
    noDrilldown: "暂无下钻详情。",
    valueLabel: "数值",
    chartContent: "图表内容",
    howToRead: "怎么看",
    exportChart: "导出图表",
    exportImage: "导出图片",
    exportExcel: "导出 Excel",
  },
} as const;
