import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function TrendPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="trend" locale={locale} />;
}
