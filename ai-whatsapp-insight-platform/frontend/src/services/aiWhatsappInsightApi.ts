import axios from "axios";
import type { AIChatAnswer, AINativeReport, AiSummary, AiSummaryJob, AnalysisMode, BatchUploadResponse, ChatScenario, ChatType, DateRange, FilteredMessageAnalysis, ImportRecord, InsightTimezone, MessageLocateResult, Overview, PaginatedMessages } from "../types";

const apiOrigin = (import.meta.env.VITE_API_ORIGIN || "http://localhost:8721").replace(/\/$/, "");
const apiBaseUrl = import.meta.env.VITE_AI_WHATSAPP_API_BASE_URL || `${apiOrigin}/api/ai-whatsapp-insight/v1`;
const aiBaseUrl = import.meta.env.VITE_AI_NATIVE_API_BASE_URL || `${apiOrigin}/api/ai`;

const client = axios.create({
  baseURL: apiBaseUrl,
  timeout: 20000,
});

const aiClient = axios.create({
  baseURL: aiBaseUrl,
  timeout: 20000,
});

installLocalhostFallback(client);
installLocalhostFallback(aiClient);

function installLocalhostFallback(instance: ReturnType<typeof axios.create>) {
  instance.interceptors.response.use(
    (response) => response,
    async (error) => {
      const config = error?.config as any;
      const baseURL = String(config?.baseURL ?? "");
      const canRetry =
        config &&
        !config.__localhostFallbackRetried &&
        isNetworkConnectionError(error) &&
        baseURL.startsWith("http://localhost:");

      if (!canRetry) throw error;

      config.__localhostFallbackRetried = true;
      config.baseURL = baseURL.replace("http://localhost:", "http://127.0.0.1:");
      return instance.request(config);
    },
  );
}

function isNetworkConnectionError(error: any) {
  return error?.code === "ERR_NETWORK" || error?.message === "Network Error";
}

export interface ExportResponse {
  blob: Blob;
  importId: number | null;
  chatName: string | null;
  filename: string | null;
  warnings: string[];
}

async function exportResponse(response: { data: Blob; headers: any }, expectedContentType?: string): Promise<ExportResponse> {
  const contentType = String(response.headers["content-type"] ?? "");
  if (expectedContentType && !contentType.includes(expectedContentType)) {
    const text = await response.data.text();
    throw new Error(`Backend did not return a ${expectedContentType} file: ${text}`);
  }
  if (response.data.size === 0) {
    throw new Error("Exported file is empty");
  }
  const disposition = response.headers["content-disposition"] as string | undefined;
  const filenameStar = disposition?.match(/filename\*=UTF-8''([^;]+)/)?.[1];
  const filename = filenameStar ? decodeURIComponent(filenameStar) : disposition?.match(/filename="([^"]+)"/)?.[1] ?? null;
  const importId = Number(response.headers["x-import-id"]);
  const rawChatName = response.headers["x-chat-name"] as string | undefined;
  const rawWarnings = response.headers["x-report-warnings"] as string | undefined;
  return {
    blob: response.data,
    importId: Number.isFinite(importId) ? importId : null,
    chatName: rawChatName ? decodeURIComponent(rawChatName) : null,
    filename,
    warnings: rawWarnings ? decodeURIComponent(rawWarnings).split(",").filter(Boolean) : [],
  };
}

export const aiWhatsappInsightApi = {
  async upload(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    const response = await client.post<{ import_record: ImportRecord }>("/uploads", formData);
    return response.data.import_record;
  },
  async uploadBatch(files: File[]) {
    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));
    const response = await client.post<BatchUploadResponse>("/uploads/batch", formData);
    return response.data;
  },
  async listImports() {
    const response = await client.get<ImportRecord[]>("/imports");
    return response.data;
  },
  async renameImport(importId: number, name: string) {
    const response = await client.patch<ImportRecord>(`/imports/${importId}`, { name });
    return response.data;
  },
  async updateChatType(importId: number, chatType: ChatType) {
    const response = await client.patch<ImportRecord>(`/imports/${importId}/chat-type`, { chat_type: chatType });
    return response.data;
  },
  async getSenders(importId: number) {
    const response = await client.get<string[]>(`/imports/${importId}/senders`);
    return response.data;
  },
  async deleteImport(importId: number) {
    await client.delete(`/imports/${importId}`);
  },
  async getMessages(importId: number, params?: Record<string, string | number>) {
    const response = await client.get<PaginatedMessages>(`/imports/${importId}/messages`, { params });
    return response.data;
  },
  async locateMessage(importId: number, messageId: number, params?: Record<string, string | number>) {
    const response = await client.get<MessageLocateResult>(`/imports/${importId}/messages/${messageId}/locate`, { params });
    return response.data;
  },
  async exportFilteredMessagesExcel(importId: number, params?: Record<string, string | number>) {
    const response = await client.get<Blob>(`/imports/${importId}/messages/export/filtered/excel`, { params, responseType: "blob" });
    return exportResponse(response, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
  },
  async analyzeFilteredMessages(importId: number, params?: Record<string, string | number>) {
    const response = await client.post<FilteredMessageAnalysis>(`/imports/${importId}/messages/filtered-analysis`, null, { params, timeout: 60000 });
    return response.data;
  },
  async getOverview(importId: number, params?: DateRange & { timezone?: InsightTimezone }) {
    const response = await client.get<Overview>(`/imports/${importId}/analytics/overview`, { params });
    return response.data;
  },
  async createSummary(
    importId: number,
    params: DateRange = {},
    forceRefresh = false,
    analysisMode: AnalysisMode = "auto",
    scenarioOverride: ChatScenario = "auto",
    operatorSender?: string,
    timezone: InsightTimezone = "Europe/Istanbul",
  ) {
    const response = await client.post<AiSummary>(`/imports/${importId}/ai-summary`, {
      ...params,
      analysis_mode: analysisMode,
      scenario_override: scenarioOverride,
      operator_sender: operatorSender || undefined,
      timezone,
      force_refresh: forceRefresh,
    });
    return response.data;
  },
  async startSummaryJob(
    importId: number,
    params: DateRange = {},
    forceRefresh = false,
    analysisMode: AnalysisMode = "auto",
    scenarioOverride: ChatScenario = "auto",
    operatorSender?: string,
    timezone: InsightTimezone = "Europe/Istanbul",
  ) {
    const response = await client.post<AiSummaryJob>(`/imports/${importId}/ai-summary/jobs`, {
      ...params,
      analysis_mode: analysisMode,
      scenario_override: scenarioOverride,
      operator_sender: operatorSender || undefined,
      timezone,
      force_refresh: forceRefresh,
    });
    return response.data;
  },
  async getSummaryJob(importId: number, jobId: string) {
    const response = await client.get<AiSummaryJob>(`/imports/${importId}/ai-summary/jobs/${jobId}`);
    return response.data;
  },
  async getLatestSummary(
    importId: number,
    params: DateRange = {},
    analysisMode: AnalysisMode = "auto",
    scenarioOverride: ChatScenario = "auto",
    operatorSender?: string,
    timezone: InsightTimezone = "Europe/Istanbul",
  ) {
    const response = await client.get<AiSummary>(`/imports/${importId}/ai-summary/latest`, {
      params: {
        ...params,
        analysis_mode: analysisMode,
        scenario_override: scenarioOverride,
        operator_sender: operatorSender || undefined,
        timezone,
      },
    });
    return response.data;
  },
  async exportJson(importId: number) {
    const response = await client.get<Blob>(`/imports/${importId}/export/json`, { responseType: "blob" });
    return exportResponse(response);
  },
  async exportCsv(importId: number) {
    const response = await client.get<Blob>(`/imports/${importId}/export/csv`, { responseType: "blob" });
    return exportResponse(response);
  },
  async exportExcel(importId: number) {
    const response = await client.get<Blob>(`/imports/${importId}/export/excel`, { responseType: "blob" });
    return exportResponse(response, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
  },
  async exportPdf(importId: number) {
    const response = await client.get<Blob>(`/imports/${importId}/export/pdf`, { responseType: "blob" });
    return exportResponse(response, "application/pdf");
  },
  async exportMarkdown(importId: number) {
    const response = await client.get<Blob>(`/imports/${importId}/export/markdown`, { responseType: "blob" });
    return exportResponse(response, "text/markdown");
  },
  async analyzeNative(importId: number, force = false) {
    const response = await aiClient.post<{ status: string; result: AINativeReport | null; detail?: string }>(`/analyze/${importId}`, null, { params: { force } });
    return response.data;
  },
  async getNativeReport(importId: number) {
    const response = await aiClient.get<AINativeReport>(`/report/${importId}`);
    return response.data;
  },
  async chatWithReport(importId: number, question: string) {
    const response = await aiClient.post<AIChatAnswer>(`/chat/${importId}`, { question });
    return response.data;
  },
};
