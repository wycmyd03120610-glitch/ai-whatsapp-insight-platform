import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function ActionPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="action" locale={locale} />;
}
