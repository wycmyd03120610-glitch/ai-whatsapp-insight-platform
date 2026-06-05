import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function ConversationPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="conversation" locale={locale} />;
}
