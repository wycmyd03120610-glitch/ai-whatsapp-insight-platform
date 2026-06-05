import type React from "react";
import type { AIModuleType, AINativeReport } from "../../types";
import { AIKeywordPanel } from "./AIKeywordPanel";
import { AIRecommendationsPanel } from "./AIRecommendationsPanel";
import { BugAnalysisPanel } from "./BugAnalysisPanel";
import { RiskPanel } from "./RiskPanel";

type ModuleComponent = (props: { report: AINativeReport }) => React.ReactElement;

const MODULE_REGISTRY: Partial<Record<AIModuleType, ModuleComponent>> = {
  keyword_analysis: AIKeywordPanel,
  bug_analysis: BugAnalysisPanel,
  complaint_analysis: AIKeywordPanel,
  risk_detection: RiskPanel,
  ai_recommendations: AIRecommendationsPanel,
  topic_analysis: AIKeywordPanel,
};

export function DynamicModuleRenderer({ report }: { report: AINativeReport }) {
  const modules = report.modules.modules ?? [];
  return (
    <div className="ai-module-grid">
      {modules.map((module, index) => {
        if (!module?.type) return null;
        const Component = MODULE_REGISTRY[module.type];
        if (!Component) return null;
        return <Component key={`${module.type}-${module.priority ?? "none"}-${index}`} report={report} />;
      })}
    </div>
  );
}
