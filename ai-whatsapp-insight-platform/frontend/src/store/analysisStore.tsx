import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { aiWhatsappInsightApi } from "../services/aiWhatsappInsightApi";
import type { AiSummary, ChatScenario, ChatType, DateRange, Message, Overview } from "../types";

const PAGE_SIZE = 50;
const ANALYSIS_CLIENT_CACHE_VERSION = "dynamic-topics-v1";
const ANALYSIS_JOB_TIMEOUT_MS = 15 * 60 * 1000;

export type AnalysisSnapshot = {
  summary: AiSummary | null;
  overview: Overview | null;
  messages: Message[];
};

type AnalysisStoreValue = AnalysisSnapshot & {
  loading: boolean;
  error: string | null;
  jobProgress: string | null;
  selectedId: number | null;
  range: DateRange;
  hasAnalysis: boolean;
  setError: (message: string | null) => void;
  generateAnalysis: (forceRefresh?: boolean) => Promise<void>;
};

const EMPTY_SNAPSHOT: AnalysisSnapshot = { summary: null, overview: null, messages: [] };
const AnalysisStoreContext = createContext<AnalysisStoreValue | null>(null);

export function AnalysisProvider({
  selectedId,
  range,
  chatType,
  scenarioOverride = "auto",
  analysisFailedMessage,
  children,
}: {
  selectedId: number | null;
  range: DateRange;
  chatType: ChatType;
  scenarioOverride?: ChatScenario;
  analysisFailedMessage: string;
  children: ReactNode;
}) {
  const cacheRef = useRef(new Map<string, AnalysisSnapshot>());
  const [snapshot, setSnapshot] = useState<AnalysisSnapshot>(EMPTY_SNAPSHOT);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jobProgress, setJobProgress] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const cacheKey = useMemo(() => analysisCacheKey(selectedId, range, chatType, scenarioOverride), [selectedId, range, chatType, scenarioOverride]);

  useEffect(() => {
    setError(null);
    setJobProgress(null);
    if (!selectedId) {
      setSnapshot(EMPTY_SNAPSHOT);
      return;
    }
    setSnapshot(cacheRef.current.get(cacheKey) ?? EMPTY_SNAPSHOT);
  }, [cacheKey, selectedId]);

  const generateAnalysis = useCallback(async (forceRefresh = false) => {
    if (!selectedId) return;
    const importId = selectedId;
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    try {
      setLoading(true);
      setError(null);
      setJobProgress("queued");
      const analysisMode = chatType === "unknown" ? "auto" : chatType;
      const [job, nextOverview, nextMessages] = await Promise.all([
        aiWhatsappInsightApi.startSummaryJob(importId, range, forceRefresh, analysisMode, scenarioOverride),
        aiWhatsappInsightApi.getOverview(importId, range),
        aiWhatsappInsightApi.getMessages(importId, { page: 1, page_size: PAGE_SIZE, ...range }),
      ]);
      setJobProgress(job.progress || job.status);
      let currentJob = job;
      const jobStartedAt = Date.now();
      while (currentJob.status === "queued" || currentJob.status === "running") {
        if (Date.now() - jobStartedAt > ANALYSIS_JOB_TIMEOUT_MS) {
          throw new Error("Analysis timed out. Please retry later.");
        }
        await wait(2000);
        if (requestSeqRef.current !== requestSeq) return;
        currentJob = await aiWhatsappInsightApi.getSummaryJob(importId, currentJob.job_id);
        setJobProgress(currentJob.progress || currentJob.status);
      }
      if (currentJob.status === "failed") {
        throw new Error(currentJob.error || analysisFailedMessage);
      }
      const nextSummary = await aiWhatsappInsightApi.getLatestSummary(importId, range, analysisMode, scenarioOverride);
      if (requestSeqRef.current !== requestSeq) return;
      const nextSnapshot = { summary: nextSummary, overview: nextOverview, messages: nextMessages.items };
      cacheRef.current.set(cacheKey, nextSnapshot);
      setSnapshot(nextSnapshot);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail ?? requestError?.message ?? analysisFailedMessage);
    } finally {
      if (requestSeqRef.current === requestSeq) {
        setLoading(false);
        setJobProgress(null);
      }
    }
  }, [analysisFailedMessage, cacheKey, chatType, range, scenarioOverride, selectedId]);

  const value = useMemo<AnalysisStoreValue>(() => ({
    ...snapshot,
    loading,
    error,
    jobProgress,
    selectedId,
    range,
    hasAnalysis: Boolean(snapshot.summary),
    setError,
    generateAnalysis,
  }), [error, generateAnalysis, jobProgress, loading, range, selectedId, snapshot]);

  return <AnalysisStoreContext.Provider value={value}>{children}</AnalysisStoreContext.Provider>;
}

function wait(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export function useAnalysis() {
  const context = useContext(AnalysisStoreContext);
  if (!context) throw new Error("useAnalysis must be used within AnalysisProvider");
  return context;
}

function analysisCacheKey(selectedId: number | null, range: DateRange, chatType: ChatType, scenarioOverride: ChatScenario) {
  return JSON.stringify({
    version: ANALYSIS_CLIENT_CACHE_VERSION,
    selectedId,
    start: range.start_date ?? "",
    end: range.end_date ?? "",
    chatType,
    scenarioOverride,
  });
}
