import type { AINativeReport } from "../../types";

export function RiskPanel({ report }: { report: AINativeReport }) {
  return (
    <section className="ai-card">
      <h3>风险内容</h3>
      <ul className="mini-list">{report.insights.risk_messages.slice(0, 10).map((item, index) => <li key={index}>{item}</li>)}</ul>
    </section>
  );
}

