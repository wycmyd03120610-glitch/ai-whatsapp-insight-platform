import type { AINativeReport } from "../../types";

export function AIRecommendationsPanel({ report }: { report: AINativeReport }) {
  return (
    <section className="ai-card">
      <h3>AI 建议</h3>
      <ul className="mini-list">
        <li>优先处理高频投诉、BUG、退款和封禁类问题。</li>
        <li>为高价值消息建立工单，保留原始聊天证据。</li>
        <li>按动态模块继续拆分运营、风险、情绪和用户分层分析。</li>
      </ul>
      <p className="muted">已规划 {report.modules.modules.length} 个动态模块。</p>
    </section>
  );
}

