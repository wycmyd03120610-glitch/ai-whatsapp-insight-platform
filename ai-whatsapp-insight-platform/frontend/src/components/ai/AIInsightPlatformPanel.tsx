import { Bot, RefreshCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { aiWhatsappInsightApi } from "../../services/aiWhatsappInsightApi";
import type { AINativeReport } from "../../types";
import { ChatWithReport } from "./ChatWithReport";
import { DynamicModuleRenderer } from "./DynamicModuleRenderer";
import { SceneCard } from "./SceneCard";

export function AIInsightPlatformPanel({ importId }: { importId: number }) {
  const [report, setReport] = useState<AINativeReport | null>(null);
  const [activeTab, setActiveTab] = useState<"modules" | "report" | "chat">("modules");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    setReport(null);
    setNotice(null);
    aiWhatsappInsightApi.getNativeReport(importId).then(setReport).catch(() => undefined);
  }, [importId]);

  async function runAnalysis(force = false) {
    setLoading(true);
    setNotice(null);
    try {
      const response = await aiWhatsappInsightApi.analyzeNative(importId, force);
      if (response.result) {
        setReport(response.result);
        setNotice(response.status === "completed" ? "AI 分析已完成。" : response.detail ?? null);
      } else {
        setNotice(response.detail ?? "AI 分析未生成结果。");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel ai-native-panel">
      <div className="section-heading">
        <div>
          <h2><Bot size={18} /> AI 智能洞察</h2>
          <p className="muted">场景识别、动态模块、中文报告与 Chat with Report</p>
        </div>
        <button className="primary-button" onClick={() => runAnalysis(Boolean(report))} disabled={loading} title="运行 AI 分析">
          <RefreshCcw size={16} />{loading ? "分析中..." : report ? "重新分析" : "开始 AI 分析"}
        </button>
      </div>
      {notice && <p className="report-note">{notice}</p>}
      {!report ? (
        <p className="muted">尚未生成 AI 原生报告。无 API Key 时也会使用本地降级分析，基础功能不受影响。</p>
      ) : (
        <>
          <SceneCard report={report} />
          <div className="tabs">
            <button className={activeTab === "modules" ? "active" : ""} onClick={() => setActiveTab("modules")}>动态模块</button>
            <button className={activeTab === "report" ? "active" : ""} onClick={() => setActiveTab("report")}>AI报告</button>
            <button className={activeTab === "chat" ? "active" : ""} onClick={() => setActiveTab("chat")}>AI问答</button>
          </div>
          {activeTab === "modules" && <DynamicModuleRenderer report={report} />}
          {activeTab === "report" && <pre className="json-block report-markdown">{report.report_markdown}</pre>}
          {activeTab === "chat" && <ChatWithReport importId={importId} />}
        </>
      )}
    </section>
  );
}

