import type { AINativeReport } from "../../types";

export function SceneCard({ report }: { report: AINativeReport }) {
  const languages = report.insights.language_distribution ?? {};
  return (
    <section className="ai-card">
      <h3>场景识别</h3>
      <strong>{report.scene || "unknown"}</strong>
      <div className="status-tags">
        {Object.entries(languages).map(([language, count]) => (
          <span key={language}>{language}: {count}</span>
        ))}
      </div>
    </section>
  );
}

