import type { AINativeReport } from "../../types";

export function AIKeywordPanel({ report }: { report: AINativeReport }) {
  return (
    <section className="ai-card">
      <h3>关键词与问题</h3>
      <div className="status-tags">{report.keywords.keywords.slice(0, 18).map((item) => <span key={item}>{item}</span>)}</div>
      <ul className="mini-list">{report.keywords.issues.slice(0, 8).map((item, index) => <li key={index}>{item}</li>)}</ul>
    </section>
  );
}

