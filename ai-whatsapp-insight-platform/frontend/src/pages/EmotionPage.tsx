import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function EmotionPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="emotion" locale={locale} />;
}
