import { Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import type { ImportRecord } from "../../types";

export function AnalysisBoundary({
  selectedImport,
  loading,
  error,
  progress,
  hasAnalysis,
  t,
  onGenerate,
  children,
}: {
  selectedImport: ImportRecord | null;
  loading: boolean;
  error: string | null;
  progress?: string | null;
  hasAnalysis: boolean;
  t: any;
  onGenerate: () => void;
  children: ReactNode;
}) {
  if (loading) return <AnalysisSkeleton progress={progress} />;
  if (!selectedImport) return <UploadEmptyState t={t} />;
  if (error) return <AnalysisErrorState error={error} onRetry={onGenerate} />;
  if (!hasAnalysis) return <AnalysisEmptyState importName={selectedImport.original_filename} onGenerate={onGenerate} t={t} />;
  return <>{children}</>;
}

export function AnalysisSkeleton({ progress }: { progress?: string | null }) {
  return (
    <div className="dashboard-skeleton-page">
      {progress && <div className="dashboard-alert analysis-progress">{progressLabel(progress)}</div>}
      <section className="kpi-row">
        {Array.from({ length: 3 }, (_, index) => <article className="dashboard-card kpi-card" key={index}><Skeleton lines={3} /></article>)}
      </section>
      <section className="ai-insight-row">
        <article className="dashboard-card"><Skeleton lines={7} /></article>
        <article className="dashboard-card"><Skeleton lines={7} /></article>
      </section>
      <section className="analysis-grid-v2">
        <article className="dashboard-card"><Skeleton lines={6} /></article>
        <article className="dashboard-card"><Skeleton lines={6} /></article>
        <article className="dashboard-card"><Skeleton lines={6} /></article>
      </section>
    </div>
  );
}

function progressLabel(progress: string) {
  const isZh = document.documentElement.lang.toLowerCase().startsWith("zh");
  const labels: Record<string, string> = {
    queued: isZh ? "分析任务已加入队列..." : "Analysis job queued...",
    "loading messages": isZh ? "正在读取完整聊天记录..." : "Loading full chat history...",
    analyzing: isZh ? "正在进行全量精确分析，请保持程序运行..." : "Running full precise analysis. Keep the app running...",
    saving: isZh ? "正在保存分析结果..." : "Saving analysis result...",
    cached: isZh ? "正在读取已缓存的分析结果..." : "Reading cached analysis result...",
    succeeded: isZh ? "分析完成，正在加载结果..." : "Analysis complete. Loading result...",
  };
  return labels[progress] ?? (isZh ? `分析中：${progress}` : `Analyzing: ${progress}`);
}

function UploadEmptyState({ t }: { t: any }) {
  return (
    <section className="dashboard-empty-state">
      <h2>{t.uploadEmptyTitle}</h2>
      <p>{t.uploadEmptyBody}</p>
    </section>
  );
}

function AnalysisEmptyState({ importName, onGenerate, t }: { importName: string; onGenerate: () => void; t: any }) {
  return (
    <section className="dashboard-empty-state">
      <h2>{t.noAnalysisTitle}</h2>
      <p>{t.noAnalysisBody(importName)}</p>
      <button className="export-button" onClick={onGenerate}>
        <Sparkles size={17} />
        {t.generateAnalysis}
      </button>
    </section>
  );
}

function AnalysisErrorState({ error, onRetry }: { error: string; onRetry: () => void }) {
  const isZh = document.documentElement.lang.toLowerCase().startsWith("zh");
  return (
    <section className="dashboard-empty-state">
      <h2>{isZh ? "分析出错" : "Analysis error"}</h2>
      <p>{error}</p>
      <button className="export-button" onClick={onRetry}>
        <Sparkles size={17} />
        {isZh ? "重试分析" : "Retry analysis"}
      </button>
    </section>
  );
}

function Skeleton({ lines }: { lines: number }) {
  return <div className="skeleton-stack">{Array.from({ length: lines }, (_, index) => <span key={index} />)}</div>;
}
