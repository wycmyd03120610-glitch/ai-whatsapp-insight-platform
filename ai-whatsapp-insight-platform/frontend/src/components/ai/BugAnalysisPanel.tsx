import type { AINativeReport } from "../../types";

export function BugAnalysisPanel({ report }: { report: AINativeReport }) {
  return (
    <section className="ai-card">
      <h3>BUG 分析</h3>
      <ul className="mini-list">{report.keywords.bugs.slice(0, 10).map((item, index) => <li key={index}>{item}</li>)}</ul>
    </section>
  );
}

