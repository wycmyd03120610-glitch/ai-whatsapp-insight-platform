import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Download,
  Globe2,
  LayoutDashboard,
  LineChart as LineChartIcon,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Users,
} from "lucide-react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { AnalysisBoundary, AnalysisSkeleton } from "./components/analysis/AnalysisBoundary";
import { UploadPanel } from "./components/UploadPanel";
import { aiWhatsappInsightApi } from "./services/aiWhatsappInsightApi";
import { AnalysisProvider, useAnalysis } from "./store/analysisStore";
import type { AiSummary, BatchUploadResult, ChatScenario, ChatType, DateRange, ImportRecord, Message, Overview } from "./types";

const PAGE_SIZE = 50;
const LANGUAGE_STORAGE_KEY = "ai-whatsapp-insight-language";

const ROUTES = [
  { path: "/dashboard", labelKey: "dashboard", titleKey: "dashboard", icon: LayoutDashboard },
  { path: "/conversation-intelligence", labelKey: "conversation", titleKey: "conversationTitle", icon: Bot },
  { path: "/user-intelligence", labelKey: "users", titleKey: "usersTitle", icon: Users },
  { path: "/risk", labelKey: "risk", titleKey: "risk", icon: ShieldAlert },
  { path: "/trends", labelKey: "trends", titleKey: "trends", icon: LineChartIcon },
] as const;

const SCENARIO_OPTIONS: Array<{ value: ChatScenario; en: string; zh: string }> = [
  { value: "auto", en: "Auto detect", zh: "自动识别" },
  { value: "customer_private_chat", en: "1V1 customer chat", zh: "1V1 客户对话" },
  { value: "official_support_group", en: "Official support / complaints", zh: "官方支持 / 客诉群" },
  { value: "game_trade_group", en: "Game trade group", zh: "游戏交易群" },
  { value: "game_community_group", en: "Game community", zh: "游戏社群" },
  { value: "kol_cooperation", en: "KOL / business", zh: "KOL / 商务合作" },
  { value: "unknown", en: "Other / unknown", zh: "其它 / 未知" },
];

const DATE_RANGE_SHORTCUTS: Array<{ days: number; en: string; zh: string }> = [
  { days: 3, en: "Last 3 days", zh: "\u6700\u8fd1\u4e09\u5929" },
  { days: 7, en: "Last 7 days", zh: "\u6700\u8fd1 7 \u5929" },
  { days: 15, en: "Last 15 days", zh: "\u6700\u8fd1 15 \u5929" },
  { days: 30, en: "Last 30 days", zh: "\u6700\u8fd1 30 \u5929" },
];

const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const ConversationPage = lazy(() => import("./pages/ConversationPage"));
const UsersPage = lazy(() => import("./pages/UsersPage"));
const RiskPage = lazy(() => import("./pages/RiskPage"));
const TrendPage = lazy(() => import("./pages/TrendPage"));

type AppRoute = (typeof ROUTES)[number]["path"];
type Language = "en" | "zh";
type UiText = typeof UI_TEXT.en;
type Tone = "green" | "red" | "orange" | "blue";
type KpiMetric = { label: string; value: string; detail: string; criteria?: string; tone: Tone; icon: typeof Activity };
type TopicItem = { name: string; count: number };
type RiskRow = { type: string; level: string; count: number };
type ActionBlock = { title: string; text: string; tone: Tone };
type DashboardModel = {
  metrics: KpiMetric[];
  summaryText: string;
  keywords: string[];
  topics: TopicItem[];
  riskRows: RiskRow[];
  actions: ActionBlock[];
};

const UI_TEXT = {
  en: {
    dashboard: "Dashboard", conversation: "Conversation", conversationTitle: "Conversation Intelligence", users: "Users", usersTitle: "User Intelligence", risk: "Risk", trends: "Trends", actions: "Actions", reports: "Reports",
    brandSubtitle: "Analysis workspace", language: "Language", import: "Import", selectImport: "Select an import", scenarioType: "Conversation type", dateRange: "Date range", apply: "Apply", clear: "Clear", noImportSelected: "No import selected", export: "Export",
    loadImportsFailed: "Could not load imports. Check that the backend is running.", analysisFailed: "Analysis failed.", exportFailed: "Export failed. Generate a report first and try again.", deleteImportFailed: "Delete failed. Please try again.", endDateBeforeStart: "End date cannot be before start date.",
    uploadTimeout: "Upload timed out: the backend did not respond. Confirm the backend service is running and try again.", backendNetworkError: "Cannot connect to the backend service. Confirm http://localhost:8721 is reachable.", uploadFailed: "Upload failed.",
    aiInsight: "AI insight", writtenSummary: "Text summary", refreshAnalysis: "Refresh analysis", groupPurpose: "Group purpose", totalMessages: "Total messages", activeDays: "Active days", peakHours: "Peak hours",
    riskSignals: "Risk Signals", type: "Type", level: "Level", evidence: "Evidence", topics: "Topics", noTopicData: "No topic data yet.", noActionData: "No action data yet.", recentMessages: "Recent Messages", loadedMessages: "Loaded messages",
    collapseSummary: "Collapse summary", expandSummary: "Expand full summary", noSummary: "No AI summary available.", uploadEmptyTitle: "Upload a WhatsApp export to begin", uploadEmptyBody: "Select an existing import from the sidebar or upload a new chat file. The dashboard stays empty until an import is selected and analyzed.",
    noAnalysisTitle: "No analysis yet", noAnalysisBody: (name: string) => name + " is selected. Generate an AI report to populate dashboard metrics, risks, trends, and actions.", generateAnalysis: "Generate analysis", placeholderBody: (name: string) => name + " has analysis data, but this page is not wired to a dedicated view yet.", noData: "No data yet.",
    activity: "Activity", activityDetail: "Backend activity score", activityCriteria: "Score range 0-100. It combines average daily messages, number of active days, and burst activity bonuses.", engagement: "Engagement", engagementCriteria: "Score range 0-100. It combines participant count, message volume, question ratio, and whether messages are balanced across users.", participants: (count: number) => count + " participants", messages: "Messages", importedData: "Imported data", messagesCriteria: "The total number of messages in the current import and selected date range.", deleteCurrentImport: "Delete current import", deleteImportConfirm: (name: string) => `Delete "${name}"? This will remove the imported chat, parsed messages, and analysis cache.`, suggestion: "Suggestion", action: "Action", opportunity: "Opportunity",
    upload: { waiting: "Waiting", uploading: "Uploading", success: "Parsed", failed: "Failed", noResult: "No upload result returned.", title: "Upload WhatsApp chat export", description: "Drag .txt or .zip files here, or choose files to upload. Batch import is supported.", chooseFile: "Choose files", uploadingButton: "Uploading...", clearResults: "Clear results", messages: "messages", participants: "participants", completed: "Parsed successfully. You can open analysis.", successPrefix: "Parsed", successMiddle: "messages and identified", successSuffix: "participants.", viewAnalysis: "View analysis" },
  },
  zh: {
    dashboard: "\u4eea\u8868\u76d8", conversation: "\u4f1a\u8bdd", conversationTitle: "\u4f1a\u8bdd\u6d1e\u5bdf", users: "\u7528\u6237", usersTitle: "\u7528\u6237\u6d1e\u5bdf", risk: "\u98ce\u9669", trends: "\u8d8b\u52bf", actions: "\u884c\u52a8", reports: "\u62a5\u544a",
    brandSubtitle: "\u5206\u6790\u5de5\u4f5c\u53f0", language: "\u8bed\u8a00", import: "\u5bfc\u5165\u8bb0\u5f55", selectImport: "\u9009\u62e9\u5bfc\u5165\u8bb0\u5f55", scenarioType: "\u5bf9\u8bdd\u7c7b\u578b", dateRange: "\u65e5\u671f\u8303\u56f4", apply: "\u5e94\u7528", clear: "\u6e05\u7a7a", noImportSelected: "\u672a\u9009\u62e9\u5bfc\u5165\u8bb0\u5f55", export: "\u5bfc\u51fa",
    loadImportsFailed: "\u65e0\u6cd5\u52a0\u8f7d\u5bfc\u5165\u8bb0\u5f55\uff0c\u8bf7\u786e\u8ba4\u540e\u7aef\u670d\u52a1\u5df2\u542f\u52a8\u3002", analysisFailed: "\u5206\u6790\u5931\u8d25\u3002", exportFailed: "\u5bfc\u51fa\u5931\u8d25\u3002\u8bf7\u5148\u751f\u6210\u62a5\u544a\u540e\u91cd\u8bd5\u3002", deleteImportFailed: "\u5220\u9664\u5931\u8d25\uff0c\u8bf7\u91cd\u8bd5\u3002", endDateBeforeStart: "\u7ed3\u675f\u65e5\u671f\u4e0d\u80fd\u65e9\u4e8e\u5f00\u59cb\u65e5\u671f\u3002",
    uploadTimeout: "\u4e0a\u4f20\u8d85\u65f6\uff1a\u540e\u7aef\u6ca1\u6709\u54cd\u5e94\uff0c\u8bf7\u786e\u8ba4 backend \u670d\u52a1\u5df2\u542f\u52a8\u540e\u91cd\u8bd5\u3002", backendNetworkError: "\u65e0\u6cd5\u8fde\u63a5\u540e\u7aef\u670d\u52a1\uff0c\u8bf7\u786e\u8ba4 http://localhost:8721 \u53ef\u8bbf\u95ee\u3002", uploadFailed: "\u4e0a\u4f20\u5931\u8d25\u3002",
    aiInsight: "AI \u6d1e\u5bdf", writtenSummary: "\u6587\u5b57\u7248\u603b\u7ed3", refreshAnalysis: "\u5237\u65b0\u5206\u6790", groupPurpose: "\u7fa4\u7ec4\u76ee\u7684", totalMessages: "\u603b\u6d88\u606f\u6570", activeDays: "\u6d3b\u8dc3\u5929\u6570", peakHours: "\u9ad8\u5cf0\u65f6\u6bb5",
    riskSignals: "\u98ce\u9669\u4fe1\u53f7", type: "\u7c7b\u578b", level: "\u7b49\u7ea7", evidence: "\u8bc1\u636e", topics: "\u8bdd\u9898", noTopicData: "\u6682\u65e0\u8bdd\u9898\u6570\u636e\u3002", noActionData: "\u6682\u65e0\u884c\u52a8\u5efa\u8bae\u3002", recentMessages: "\u8fd1\u671f\u6d88\u606f", loadedMessages: "\u5df2\u52a0\u8f7d\u6d88\u606f",
    collapseSummary: "\u6536\u8d77\u603b\u7ed3", expandSummary: "\u5c55\u5f00\u5b8c\u6574\u603b\u7ed3", noSummary: "\u6682\u65e0\u53ef\u5c55\u793a\u7684 AI \u603b\u7ed3\u3002", uploadEmptyTitle: "\u4e0a\u4f20 WhatsApp \u5bfc\u51fa\u6587\u4ef6\u5f00\u59cb\u5206\u6790", uploadEmptyBody: "\u4ece\u4fa7\u8fb9\u680f\u9009\u62e9\u5df2\u6709\u5bfc\u5165\u8bb0\u5f55\uff0c\u6216\u4e0a\u4f20\u65b0\u7684\u804a\u5929\u6587\u4ef6\u3002\u9009\u62e9\u5bfc\u5165\u5e76\u751f\u6210\u5206\u6790\u524d\uff0c\u4eea\u8868\u76d8\u4f1a\u4fdd\u6301\u7a7a\u72b6\u6001\u3002",
    noAnalysisTitle: "\u5c1a\u672a\u751f\u6210\u5206\u6790", noAnalysisBody: (name: string) => "\u5df2\u9009\u62e9 " + name + "\u3002\u751f\u6210 AI \u62a5\u544a\u540e\uff0c\u5c06\u5c55\u793a\u6307\u6807\u3001\u98ce\u9669\u3001\u8d8b\u52bf\u548c\u884c\u52a8\u5efa\u8bae\u3002", generateAnalysis: "\u751f\u6210\u5206\u6790", placeholderBody: (name: string) => name + " \u5df2\u6709\u5206\u6790\u6570\u636e\uff0c\u4f46\u8be5\u9875\u9762\u6682\u672a\u63a5\u5165\u72ec\u7acb\u89c6\u56fe\u3002", noData: "\u6682\u65e0\u6570\u636e\u3002",
    activity: "\u6d3b\u8dc3\u5ea6", activityDetail: "\u540e\u7aef\u6d3b\u8dc3\u5ea6\u8bc4\u5206", activityCriteria: "0-100 \u5206\u3002\u7efc\u5408\u5e73\u5747\u6bcf\u65e5\u6d88\u606f\u6570\u3001\u6d3b\u8dc3\u5929\u6570\u548c\u6d88\u606f\u7a81\u589e\u5956\u52b1\u8ba1\u7b97\u3002", engagement: "\u53c2\u4e0e\u5ea6", engagementCriteria: "0-100 \u5206\u3002\u7efc\u5408\u53c2\u4e0e\u4eba\u6570\u3001\u6d88\u606f\u91cf\u3001\u95ee\u9898\u5360\u6bd4\uff0c\u4ee5\u53ca\u53d1\u8a00\u662f\u5426\u8fc7\u5ea6\u96c6\u4e2d\u5728\u5c11\u6570\u4eba\u8eab\u4e0a\u3002", participants: (count: number) => count + " \u4f4d\u53c2\u4e0e\u8005", messages: "\u6d88\u606f\u6570", importedData: "\u5bfc\u5165\u6570\u636e", messagesCriteria: "\u5f53\u524d\u5bfc\u5165\u8bb0\u5f55\u548c\u5df2\u9009\u65e5\u671f\u8303\u56f4\u5185\u7684\u603b\u6d88\u606f\u6761\u6570\u3002", deleteCurrentImport: "\u5220\u9664\u5f53\u524d\u8bb0\u5f55", deleteImportConfirm: (name: string) => `\u786e\u5b9a\u5220\u9664\u201c${name}\u201d\u5417\uff1f\u8fd9\u4f1a\u540c\u65f6\u5220\u9664\u5df2\u5bfc\u5165\u804a\u5929\u3001\u89e3\u6790\u540e\u7684\u6d88\u606f\u548c\u5206\u6790\u7f13\u5b58\u3002`, suggestion: "\u5efa\u8bae", action: "\u884c\u52a8", opportunity: "\u673a\u4f1a",
    upload: { waiting: "\u7b49\u5f85\u4e0a\u4f20", uploading: "\u4e0a\u4f20\u4e2d", success: "\u5df2\u89e3\u6790", failed: "\u89e3\u6790\u5931\u8d25", noResult: "\u672a\u8fd4\u56de\u4e0a\u4f20\u7ed3\u679c\u3002", title: "\u4e0a\u4f20 WhatsApp \u804a\u5929\u8bb0\u5f55", description: "\u62d6\u62fd .txt \u6216 .zip \u6587\u4ef6\u5230\u8fd9\u91cc\uff0c\u6216\u9009\u62e9\u6587\u4ef6\u4e0a\u4f20\u3002\u652f\u6301\u6279\u91cf\u5bfc\u5165\u3002", chooseFile: "\u9009\u62e9\u6587\u4ef6", uploadingButton: "\u4e0a\u4f20\u4e2d...", clearResults: "\u6e05\u7a7a\u7ed3\u679c", messages: "\u6d88\u606f", participants: "\u53c2\u4e0e\u8005", completed: "\u89e3\u6790\u5b8c\u6210\uff0c\u53ef\u4ee5\u8fdb\u5165\u5206\u6790\u3002", successPrefix: "\u5df2\u89e3\u6790", successMiddle: "\u6761\u6d88\u606f\uff0c\u8bc6\u522b", successSuffix: "\u4f4d\u53c2\u4e0e\u8005\u3002", viewAnalysis: "\u67e5\u770b\u5206\u6790" },
  },
};

function currentRoute(): AppRoute {
  const path = window.location.pathname;
  if (path === "/" || path === "/ai-whatsapp-insight" || path === "/ai-whatsapp-insight/") return "/dashboard";
  return ROUTES.some((route) => route.path === path) ? (path as AppRoute) : "/dashboard";
}

function recentDateRange(days: number): DateRange {
  const today = new Date();
  const start = new Date(today);
  start.setDate(today.getDate() - (days - 1));
  return {
    start_date: toDateInputValue(start),
    end_date: toDateInputValue(today),
  };
}

function toDateInputValue(value: Date) {
  const year = value.getFullYear();
  const month = `${value.getMonth() + 1}`.padStart(2, "0");
  const day = `${value.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function App() {
  const [activeRoute, setActiveRoute] = useState<AppRoute>(() => currentRoute());
  const [language, setLanguage] = useState<Language>(() => {
    const saved = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
    return saved === "zh" || saved === "en" ? saved : "zh";
  });
  const [imports, setImports] = useState<ImportRecord[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [summary, setSummary] = useState<AiSummary | null>(null);
  const [draftRange, setDraftRange] = useState<DateRange>({});
  const [appliedRange, setAppliedRange] = useState<DateRange>({});
  const [scenarioOverride, setScenarioOverride] = useState<ChatScenario>("auto");
  const [loading, setLoading] = useState(false);
  const [deletingImport, setDeletingImport] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadImports();
  }, []);

  useEffect(() => {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, language);
    document.documentElement.lang = language === "zh" ? "zh-CN" : "en";
  }, [language]);

  useEffect(() => {
    const onPopState = () => setActiveRoute(currentRoute());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    setSummary(null);
    setOverview(null);
    setMessages([]);
    setAppliedRange({});
    setDraftRange({});
    setScenarioOverride("auto");
  }, [selectedId]);

  async function loadImports(retries = 4) {
    for (let attempt = 0; attempt <= retries; attempt += 1) {
      try {
        const nextImports = await aiWhatsappInsightApi.listImports();
        setImports(nextImports);
        setError(null);
        return;
      } catch {
        if (attempt >= retries) {
          setError(t.loadImportsFailed);
          return;
        }
        await wait(800 + attempt * 500);
      }
    }
  }

  function navigate(path: AppRoute) {
    window.history.pushState({}, "", path);
    setActiveRoute(path);
  }

  async function handleUpload(files: File[]): Promise<BatchUploadResult[]> {
    try {
      setError(null);
      const response = await aiWhatsappInsightApi.uploadBatch(files);
      await loadImports();
      return response.results;
    } catch (requestError: any) {
      const message = uploadErrorMessage(requestError, t);
      setError(message);
      return files.map((file) => ({
        filename: file.name,
        status: "failed",
        import_id: null,
        message_count: 0,
        participant_count: 0,
        error_message: message,
      }));
    }
  }

  async function generateAnalysis(forceRefresh = false) {
    if (!selectedId) return;
    try {
      setLoading(true);
      setError(null);
      const [nextSummary, nextOverview, nextMessages] = await Promise.all([
        aiWhatsappInsightApi.createSummary(selectedId, appliedRange, forceRefresh),
        aiWhatsappInsightApi.getOverview(selectedId, appliedRange),
        aiWhatsappInsightApi.getMessages(selectedId, { page: 1, page_size: PAGE_SIZE, ...appliedRange }),
      ]);
      setSummary(nextSummary);
      setOverview(nextOverview);
      setMessages(nextMessages.items);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail ?? t.analysisFailed);
    } finally {
      setLoading(false);
    }
  }

  async function exportReport() {
    if (!selectedId) return;
    try {
      const result = await aiWhatsappInsightApi.exportExcel(selectedId);
      const url = URL.createObjectURL(result.blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename || `whatsapp-report-${selectedId}.xlsx`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch {
      setError(t.exportFailed);
    }
  }

  async function deleteSelectedImport() {
    const record = selectedImport;
    if (!record || deletingImport) return;
    if (!window.confirm(t.deleteImportConfirm(record.original_filename))) return;
    try {
      setDeletingImport(true);
      setError(null);
      await aiWhatsappInsightApi.deleteImport(record.id);
      setSelectedId(null);
      setSummary(null);
      setOverview(null);
      setMessages([]);
      setAppliedRange({});
      setDraftRange({});
      setScenarioOverride("auto");
      await loadImports();
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail ?? t.deleteImportFailed);
    } finally {
      setDeletingImport(false);
    }
  }

  function applyRange() {
    if (!selectedId) return;
    if (draftRange.start_date && draftRange.end_date && draftRange.end_date < draftRange.start_date) {
      setError(t.endDateBeforeStart);
      return;
    }
    setAppliedRange(draftRange);
    setSummary(null);
    setOverview(null);
    setMessages([]);
  }

  function clearRange() {
    setDraftRange({});
    setAppliedRange({});
    setSummary(null);
    setOverview(null);
    setMessages([]);
  }

  const selectedImport = imports.find((item) => item.id === selectedId) ?? null;
  const routeMeta = ROUTES.find((route) => route.path === activeRoute) ?? ROUTES[0];
  const t = UI_TEXT[language];
  const dashboard = useMemo(() => buildDashboardModel(summary, overview, messages, t), [summary, overview, messages, t]);

  return (
    <main className="dashboard-v2-shell">
      <aside className="dashboard-sidebar">
        <div className="brand-mark">
          <div className="brand-icon"><BarChart3 size={18} /></div>
          <div>
            <strong>WhatsApp Insight</strong>
            <span>{t.brandSubtitle}</span>
          </div>
        </div>

        <nav className="dashboard-nav">
          {ROUTES.map(({ path, labelKey, icon: Icon }) => (
            <button className={activeRoute === path ? "active" : ""} key={path} onClick={() => navigate(path)}>
              <Icon size={17} />
              {t[labelKey]}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-control">
            <label>{t.language}</label>
            <div className="language-toggle">
              <Globe2 size={16} />
              <button className={language === "zh" ? "active" : ""} onClick={() => setLanguage("zh")}>中文</button>
              <button className={language === "en" ? "active" : ""} onClick={() => setLanguage("en")}>EN</button>
            </div>
          </div>

          <div className="sidebar-control">
            <label>{t.import}</label>
            <select value={selectedId ?? ""} onChange={(event) => setSelectedId(event.target.value ? Number(event.target.value) : null)}>
              <option value="">{t.selectImport}</option>
              {imports.map((record) => <option value={record.id} key={record.id}>{record.original_filename}</option>)}
            </select>
            <button className="danger-sidebar-button" onClick={deleteSelectedImport} disabled={!selectedImport || deletingImport}>
              {t.deleteCurrentImport}
            </button>
          </div>

          <div className="sidebar-control">
            <label>{t.scenarioType}</label>
            <select value={scenarioOverride} onChange={(event) => setScenarioOverride(event.target.value as ChatScenario)} disabled={!selectedId}>
              {SCENARIO_OPTIONS.map((option) => (
                <option value={option.value} key={option.value}>{language === "zh" ? option.zh : option.en}</option>
              ))}
            </select>
          </div>

          <div className="sidebar-control">
            <label>{t.dateRange}</label>
            <input type="date" value={draftRange.start_date ?? ""} onChange={(event) => setDraftRange({ ...draftRange, start_date: event.target.value || undefined })} />
            <input type="date" value={draftRange.end_date ?? ""} onChange={(event) => setDraftRange({ ...draftRange, end_date: event.target.value || undefined })} />
            <div className="date-shortcut-row">
              {DATE_RANGE_SHORTCUTS.map((shortcut) => (
                <button type="button" key={shortcut.days} onClick={() => setDraftRange(recentDateRange(shortcut.days))}>
                  {language === "zh" ? shortcut.zh : shortcut.en}
                </button>
              ))}
            </div>
            <div className="sidebar-actions">
              <button onClick={applyRange} disabled={!selectedId}>{t.apply}</button>
              <button onClick={clearRange} disabled={!selectedId}>{t.clear}</button>
            </div>
          </div>

          <div className="sidebar-upload">
            <UploadPanel onUpload={handleUpload} error={null} onViewAnalysis={(id) => setSelectedId(id)} copy={t.upload} />
          </div>
        </div>
      </aside>

      <AnalysisProvider selectedId={selectedId} range={appliedRange} chatType={selectedImport?.chat_type ?? "unknown"} scenarioOverride={scenarioOverride} analysisFailedMessage={t.analysisFailed}>
        <AnalysisWorkspace
          activeRoute={activeRoute}
          routeTitle={t[routeMeta.titleKey]}
          selectedImport={selectedImport}
          language={language}
          t={t}
          shellError={error}
          onExport={exportReport}
        />
      </AnalysisProvider>
    </main>
  );
}

function AnalysisWorkspace({
  activeRoute,
  routeTitle,
  selectedImport,
  language,
  t,
  shellError,
  onExport,
}: {
  activeRoute: AppRoute;
  routeTitle: string;
  selectedImport: ImportRecord | null;
  language: Language;
  t: UiText;
  shellError: string | null;
  onExport: () => void;
}) {
  const { summary, loading, error, hasAnalysis, generateAnalysis, jobProgress } = useAnalysis();
  const Page = routePage(activeRoute);

  return (
    <section className="dashboard-v2-main">
      <header className="dashboard-topbar">
        <div>
          <h1>{routeTitle}</h1>
          <p>{selectedImport ? selectedImport.original_filename : t.noImportSelected}</p>
        </div>
        <div className="topbar-actions">
          <button className="export-button" onClick={onExport} disabled={!selectedImport || !summary}>
            <Download size={17} />
            {t.export}
          </button>
        </div>
      </header>

      {shellError && <div className="dashboard-alert">{shellError}</div>}

      <AnalysisBoundary
        selectedImport={selectedImport}
        loading={loading}
        error={error}
        progress={jobProgress}
        hasAnalysis={hasAnalysis}
        t={t}
        onGenerate={() => generateAnalysis(Boolean(summary))}
      >
        <Suspense fallback={<AnalysisSkeleton />}>
          {activeRoute === "/dashboard" ? <Page t={t} /> : <Page locale={language} />}
        </Suspense>
      </AnalysisBoundary>
    </section>
  );
}

function routePage(route: AppRoute): any {
  if (route === "/conversation-intelligence") return ConversationPage;
  if (route === "/user-intelligence") return UsersPage;
  if (route === "/risk") return RiskPage;
  if (route === "/trends") return TrendPage;
  return DashboardPage;
}

function RouteContent({
  route,
  title,
  selectedImport,
  summary,
  loading,
  dashboard,
  t,
  onGenerate,
}: {
  route: AppRoute;
  title: string;
  selectedImport: ImportRecord | null;
  summary: AiSummary | null;
  loading: boolean;
  dashboard: DashboardModel;
  t: UiText;
  onGenerate: () => void;
}) {
  if (loading) return <DashboardSkeleton />;
  if (!selectedImport) return <UploadEmptyState t={t} />;
  if (!summary) return <AnalysisEmptyState importName={selectedImport.original_filename} onGenerate={onGenerate} t={t} />;
  if (route !== "/dashboard") return <PlaceholderRoutePage title={title} importName={selectedImport.original_filename} t={t} />;

  return (
    <>
      <section className="kpi-row">
        {dashboard.metrics.map((metric) => {
          const Icon = metric.icon;
          return (
            <article className={`dashboard-card kpi-card ${metric.tone}`} key={metric.label}>
              <div className="kpi-topline">
                <div className="kpi-icon"><Icon size={19} /></div>
                <span>{metric.label}</span>
                {metric.criteria && (
                  <button className="kpi-help" type="button" aria-label={`${metric.label} 判断标准`}>
                    ?
                    <span role="tooltip">{metric.criteria}</span>
                  </button>
                )}
              </div>
              <strong>{metric.value}</strong>
              <p className="metric-detail">{metric.detail}</p>
            </article>
          );
        })}
      </section>

      <section className="ai-insight-row">
        <article className="dashboard-card ai-summary-card">
          <div className="card-heading">
            <div>
              <span>{t.aiInsight}</span>
              <h2>{t.writtenSummary}</h2>
            </div>
            <button onClick={onGenerate} title={t.refreshAnalysis}><RefreshCw size={17} /></button>
          </div>
          <AiSummaryText text={dashboard.summaryText} t={t} />
          <div className="summary-json-grid">
            <div><span>{t.groupPurpose}</span><strong>{(summary as any).group_purpose_analysis?.purpose ?? "unknown"}</strong></div>
            <div><span>{t.totalMessages}</span><strong>{(summary as any).group_overview?.total_messages ?? summary.covered_messages}</strong></div>
            <div><span>{t.activeDays}</span><strong>{(summary as any).group_overview?.active_days ?? summary.overall_analysis?.active_days}</strong></div>
            <div><span>{t.peakHours}</span><strong>{(summary as any).group_overview?.peak_active_hours ?? summary.overall_analysis?.peak_active_period}</strong></div>
          </div>
          <div className="keyword-row">
            {dashboard.keywords.map((keyword, index) => <span key={`${keyword}-${index}`}>{keyword}</span>)}
          </div>
        </article>

        <article className="dashboard-card">
          <div className="card-heading"><h2>{t.riskSignals}</h2></div>
          <DashboardTable columns={[t.type, t.level, t.evidence]} rows={dashboard.riskRows.map((row) => [row.type, row.level, row.count.toLocaleString()])} emptyLabel={t.noData} />
        </article>
      </section>

      <section className="analysis-grid-v2">
        <article className="dashboard-card">
          <div className="card-heading"><h2>{t.topics}</h2></div>
          <div className="progress-list">
            {dashboard.topics.map((topic, index) => (
              <div className="progress-item" key={`${topic.name}-${index}`}>
                <div><span>{topic.name}</span><strong>{topic.count}</strong></div>
                <div className="progress-track"><span style={{ width: `${Math.max(8, topic.count)}%` }} /></div>
              </div>
            ))}
            {!dashboard.topics.length && <p className="dashboard-table-empty">{t.noTopicData}</p>}
          </div>
        </article>

        <article className="dashboard-card action-panel">
          <div className="card-heading"><h2>{t.actions}</h2></div>
          <div className="action-blocks">
            {dashboard.actions.map((action, index) => (
              <div className={`action-block ${action.tone}`} key={`${action.title}-${action.text}-${index}`}>
                <strong>{action.title}</strong>
                <p>{action.text}</p>
              </div>
            ))}
            {!dashboard.actions.length && <p className="dashboard-table-empty">{t.noActionData}</p>}
          </div>
        </article>

        <article className="dashboard-card">
          <div className="card-heading"><h2>{t.recentMessages}</h2></div>
          <p className="metric-detail">{t.loadedMessages}: {dashboard.metrics.find((metric) => metric.label === t.messages)?.value ?? "0"}</p>
        </article>
      </section>
    </>
  );
}

function AiSummaryText({ text, t }: { text: string; t: UiText }) {
  const [expanded, setExpanded] = useState(false);
  const normalized = normalizeSummaryText(text, t);
  const shouldCollapse = normalized.length > 180;
  const visibleText = shouldCollapse && !expanded ? `${normalized.slice(0, 180)}...` : normalized;

  return (
    <div className="ai-summary-text">
      <p>{visibleText}</p>
      {shouldCollapse && (
        <button className="summary-expand-button" type="button" onClick={() => setExpanded((value) => !value)}>
          {expanded ? t.collapseSummary : t.expandSummary}
        </button>
      )}
    </div>
  );
}

function normalizeSummaryText(text: string, t: UiText) {
  const compact = String(text || "").replace(/\s+/g, "");
  if (!compact) return t.noSummary;
  return compact.length > 500 ? `${compact.slice(0, 497)}...` : compact;
}

function DashboardSkeleton() {
  return (
    <div className="dashboard-skeleton-page">
      <section className="kpi-row">
        {Array.from({ length: 3 }, (_, index) => <article className="dashboard-card kpi-card" key={index}><Skeleton lines={3} /></article>)}
      </section>
      <section className="ai-insight-row">
        <article className="dashboard-card"><Skeleton lines={7} /></article>
        <article className="dashboard-card"><Skeleton lines={7} /></article>
      </section>
      <section className="analysis-grid-v2">
        <article className="dashboard-card"><Skeleton lines={6} /></article>
        <article className="dashboard-card"><Skeleton lines={6} /></article>
        <article className="dashboard-card"><Skeleton lines={6} /></article>
      </section>
    </div>
  );
}

function UploadEmptyState({ t }: { t: UiText }) {
  return (
    <section className="dashboard-empty-state">
      <h2>{t.uploadEmptyTitle}</h2>
      <p>{t.uploadEmptyBody}</p>
    </section>
  );
}

function AnalysisEmptyState({ importName, onGenerate, t }: { importName: string; onGenerate: () => void; t: UiText }) {
  return (
    <section className="dashboard-empty-state">
      <h2>{t.noAnalysisTitle}</h2>
      <p>{t.noAnalysisBody(importName)}</p>
      <button className="export-button" onClick={onGenerate}>
        <Sparkles size={17} />
        {t.generateAnalysis}
      </button>
    </section>
  );
}

function PlaceholderRoutePage({ title, importName, t }: { title: string; importName: string; t: UiText }) {
  return (
    <section className="dashboard-empty-state">
      <h2>{title}</h2>
      <p>{t.placeholderBody(importName)}</p>
    </section>
  );
}

function Skeleton({ lines }: { lines: number }) {
  return <div className="skeleton-stack">{Array.from({ length: lines }, (_, index) => <span key={index} />)}</div>;
}

function DashboardTable({ columns, rows, emptyLabel }: { columns: string[]; rows: Array<Array<ReactNode>>; emptyLabel: string }) {
  return (
    <div className="dashboard-table">
      <div className="dashboard-table-head" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))` }}>
        {columns.map((column) => <span key={column}>{column}</span>)}
      </div>
      {!rows.length && <p className="dashboard-table-empty">{emptyLabel}</p>}
      {rows.map((row, index) => (
        <div className="dashboard-table-row" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))` }} key={index}>
          {row.map((cell, cellIndex) => <span key={cellIndex}>{cell}</span>)}
        </div>
      ))}
    </div>
  );
}

function uploadErrorMessage(error: any, t: UiText) {
  if (error?.code === "ECONNABORTED") return t.uploadTimeout;
  if (error?.message === "Network Error") return t.backendNetworkError;
  return error?.response?.data?.detail ?? t.uploadFailed;
}

function wait(milliseconds: number) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

function buildDashboardModel(summary: AiSummary | null, overview: Overview | null, messages: Message[], t: UiText): DashboardModel {
  if (!summary) {
    return { metrics: [], summaryText: "", keywords: [], topics: [], riskRows: [], actions: [] };
  }

  const riskItems = summary.risk_analysis?.items ?? [];
  const totalMessages = overview?.total_messages ?? summary.covered_messages ?? messages.length;
  const participantCount = overview?.participant_count ?? summary.covered_users ?? 0;
  const activityScore = Number((summary as any).activity_score ?? 0);
  const engagementScore = Number((summary as any).engagement_score ?? 0);

  return {
    summaryText: (summary as any).conversation_dynamics || summary.overall_analysis?.summary || "",
    keywords: [
      ...(summary.keyword_analysis?.top_words ?? []).map((item) => item.word),
      ...(overview?.top_words ?? []).map((item) => item.word),
    ].filter(Boolean).slice(0, 6),
    topics: ((summary as any).topic_analysis ?? []).length
      ? ((summary as any).topic_analysis ?? []).slice(0, 5).map((item: any) => ({ name: item.topic, count: item.count ?? 0 }))
      : (summary.keyword_analysis?.top_words ?? overview?.top_words ?? []).slice(0, 5).map((item) => ({ name: item.word, count: item.count })),
    riskRows: riskItems.slice(0, 5).map((item) => ({
      type: item.risk_type,
      level: String((item as any).risk_level ?? item.severity ?? "low"),
      count: item.evidence?.length ?? 0,
    })),
    actions: buildActions(summary, t),
    metrics: [
      { label: t.activity, value: `${activityScore}`, detail: t.activityDetail, criteria: t.activityCriteria, tone: "blue", icon: Activity },
      { label: t.engagement, value: `${engagementScore}`, detail: t.participants(participantCount), criteria: t.engagementCriteria, tone: "green", icon: Users },
      { label: t.messages, value: totalMessages.toLocaleString(), detail: t.importedData, criteria: t.messagesCriteria, tone: "blue", icon: BarChart3 },
    ],
  };
}

function buildActions(summary: AiSummary, t: UiText): ActionBlock[] {
  const suggestions = ((summary as any).action_suggestions ?? []).slice(0, 4);
  if (suggestions.length) {
    return suggestions.map((item: any, index: number) => ({
      title: item.priority || `${t.suggestion} ${index + 1}`,
      text: item.action || String(item),
      tone: index === 0 ? "orange" : "blue",
    }));
  }
  const structured = ((summary as any).actionable_insights ?? []).slice(0, 4);
  if (structured.length) {
    return structured.map((item: any, index: number) => ({
      title: item.source || `${t.action} ${index + 1}`,
      text: item.action || item.basis || String(item),
      tone: index === 0 ? "orange" : "blue",
    }));
  }
  return (summary.operational_opportunities?.high_frequency_demands ?? []).slice(0, 4).map((text, index) => ({
    title: `${t.opportunity} ${index + 1}`,
    text,
    tone: "blue",
  }));
}

function isNegativeLabel(label: string) {
  const normalized = label.toLowerCase();
  return normalized.includes("negative") || normalized.includes("risk") || normalized.includes("complaint");
}
