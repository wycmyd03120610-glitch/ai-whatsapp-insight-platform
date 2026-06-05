import { ModulePage } from "./ModulePage";
import type { AnalysisLocale } from "../lib/analysisSelectors";

export default function UsersPage({ locale }: { locale?: AnalysisLocale }) {
  return <ModulePage kind="users" locale={locale} />;
}
