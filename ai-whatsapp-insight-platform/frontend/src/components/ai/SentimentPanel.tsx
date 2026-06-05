import type { AINativeReport } from "../../types";

export function SentimentPanel({ report }: { report: AINativeReport }) {
  const total = report.sentiment.positive + report.sentiment.neutral + report.sentiment.negative || 1;
  return (
    <section className="ai-card">
      <h3>情绪分析</h3>
      <dl className="metric-list">
        <div><dt>正面</dt><dd>{Math.round((report.sentiment.positive / total) * 100)}%</dd></div>
        <div><dt>中性</dt><dd>{Math.round((report.sentiment.neutral / total) * 100)}%</dd></div>
        <div><dt>负面</dt><dd>{Math.round((report.sentiment.negative / total) * 100)}%</dd></div>
        <div><dt>风险等级</dt><dd>{report.sentiment.risk_level}</dd></div>
      </dl>
    </section>
  );
}

