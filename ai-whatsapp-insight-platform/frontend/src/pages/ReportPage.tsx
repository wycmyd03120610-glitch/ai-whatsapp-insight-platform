import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function ReportPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="report" locale={locale} />;
}
