import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function RiskPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="risk" locale={locale} />;
}
