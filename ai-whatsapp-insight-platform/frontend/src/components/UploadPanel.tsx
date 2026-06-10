import { CheckCircle2, FileText, Trash2, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import type { BatchUploadResult } from "../types";

type QueueStatus = "waiting" | "uploading" | "success" | "failed";

export interface UploadPanelCopy {
  waiting: string;
  uploading: string;
  success: string;
  failed: string;
  noResult: string;
  title: string;
  description: string;
  chooseFile: string;
  uploadingButton: string;
  clearResults: string;
  messages: string;
  participants: string;
  completed: string;
  successPrefix: string;
  successMiddle: string;
  successSuffix: string;
  viewAnalysis: string;
}

interface QueueItem {
  id: string;
  file: File;
  status: QueueStatus;
  message_count: number;
  participant_count: number;
  error_message: string | null;
}

interface Props {
  onUpload: (files: File[]) => Promise<BatchUploadResult[]>;
  error: string | null;
  onViewAnalysis?: (importId: number) => void;
  copy: UploadPanelCopy;
}

export function UploadPanel({ onUpload, error, onViewAnalysis, copy }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [results, setResults] = useState<BatchUploadResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [dragging, setDragging] = useState(false);

  const statusLabel: Record<QueueStatus, string> = {
    waiting: copy.waiting,
    uploading: copy.uploading,
    success: copy.success,
    failed: copy.failed,
  };

  async function handleFiles(files?: FileList | File[] | null) {
    const selectedFiles = Array.from(files ?? []);
    if (!selectedFiles.length) return;
    const nextQueue = selectedFiles.map((file, index) => ({
      id: `${file.name}-${file.size}-${index}`,
      file,
      status: "waiting" as QueueStatus,
      message_count: 0,
      participant_count: 0,
      error_message: null,
    }));
    setQueue(nextQueue);
    setResults([]);
    setLoading(true);
    setQueue((items) => items.map((item) => ({ ...item, status: "uploading" })));
    try {
      const uploadResults = await onUpload(selectedFiles);
      setResults(uploadResults);
      setQueue((items) =>
        items.map((item, index) => {
          const result = uploadResults[index];
          if (!result) return { ...item, status: "failed", error_message: copy.noResult };
          return {
            ...item,
            status: result.status,
            message_count: result.message_count,
            participant_count: result.participant_count,
            error_message: result.error_message,
          };
        }),
      );
    } finally {
      setLoading(false);
      setDragging(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  const latestSuccess = [...results].reverse().find((item) => item.status === "success" && item.import_id);

  return (
    <section className="panel upload-panel">
      <input
        ref={inputRef}
        type="file"
        accept=".txt,.zip,.csv,.xlsx"
        multiple
        hidden
        onChange={(event) => handleFiles(event.target.files)}
      />
      <div
        className={`upload-dropzone ${dragging ? "dragging" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          handleFiles(event.dataTransfer.files);
        }}
      >
        <div className="upload-icon">
          <UploadCloud size={24} />
        </div>
        <div className="upload-copy">
          <h2>{copy.title}</h2>
          <p>{copy.description}</p>
        </div>
        <div className="upload-actions">
          <button onClick={() => inputRef.current?.click()} disabled={loading}>
            <FileText size={18} />
            {loading ? copy.uploadingButton : copy.chooseFile}
          </button>
          {queue.length > 0 && (
            <button className="secondary-button" onClick={() => { setQueue([]); setResults([]); }} disabled={loading}>
              <Trash2 size={16} />
              {copy.clearResults}
            </button>
          )}
        </div>
      </div>
      {queue.length > 0 && (
        <div className="upload-queue">
          {queue.map((item) => (
            <div className={`upload-row ${item.status}`} key={item.id}>
              <strong>{item.file.name}</strong>
              <span>{statusLabel[item.status]}</span>
              <span>{item.message_count.toLocaleString()} {copy.messages} / {item.participant_count.toLocaleString()} {copy.participants}</span>
              <span>{item.error_message ?? copy.completed}</span>
            </div>
          ))}
        </div>
      )}
      {latestSuccess?.import_id && (
        <div className="upload-result success">
          <CheckCircle2 size={18} />
          <span>
            {copy.successPrefix} {latestSuccess.message_count.toLocaleString()} {copy.successMiddle}{" "}
            {latestSuccess.participant_count.toLocaleString()} {copy.successSuffix}
          </span>
          <button onClick={() => onViewAnalysis?.(latestSuccess.import_id!)}>{copy.viewAnalysis}</button>
        </div>
      )}
      {error && <div className="error-banner">{error}</div>}
    </section>
  );
}
