import { Bot, Filter, RotateCcw } from "lucide-react";
import type { DateRange } from "../types";

type PresetKey = "3d" | "7d" | "15d" | "30d";

interface Props {
  draftRange: DateRange;
  appliedRange: DateRange;
  error: string | null;
  summaryLoading: boolean;
  canGenerateSummary: boolean;
  onChange: (range: DateRange) => void;
  onApply: () => void;
  onClear: () => void;
  onGenerateSummary: () => void;
}

const PRESETS: Array<{ key: PresetKey; label: string }> = [
  { key: "3d", label: "最近三天" },
  { key: "7d", label: "最近 7 天" },
  { key: "15d", label: "最近 15 天" },
  { key: "30d", label: "最近 30 天" },
];

export function TimeRangeFilter({
  draftRange,
  appliedRange,
  error,
  summaryLoading,
  canGenerateSummary,
  onChange,
  onApply,
  onClear,
  onGenerateSummary,
}: Props) {
  return (
    <section className="panel time-range-panel">
      <div className="time-range-main">
        <div className="time-range-fields">
          <label>
            开始时间
            <input
              type="date"
              value={draftRange.start_date ?? ""}
              onChange={(event) => onChange({ ...draftRange, start_date: event.target.value || undefined })}
            />
          </label>
          <label>
            结束时间
            <input
              type="date"
              value={draftRange.end_date ?? ""}
              onChange={(event) => onChange({ ...draftRange, end_date: event.target.value || undefined })}
            />
          </label>
        </div>
        <div className="time-range-actions">
          <button className="primary-button" onClick={onGenerateSummary} disabled={summaryLoading || !canGenerateSummary}>
            <Bot size={17} />
            {summaryLoading ? "生成中..." : "生成 AI 报告"}
          </button>
          <button className="subprimary-button" onClick={onApply}>
            <Filter size={17} />
            应用筛选
          </button>
          <button className="secondary-button" onClick={onClear}>
            <RotateCcw size={16} />
            清空筛选
          </button>
        </div>
      </div>
      <div className="preset-row">
        {PRESETS.map((preset) => (
          <button key={preset.key} onClick={() => onChange(rangeForPreset(preset.key))}>
            {preset.label}
          </button>
        ))}
      </div>
      <div className="range-status">
        <strong>当前分析范围</strong>
        <span>{formatRange(appliedRange)}</span>
        {error && <p className="filter-error">{error}</p>}
      </div>
    </section>
  );
}

function rangeForPreset(key: PresetKey): DateRange {
  const today = new Date();
  const end = toDateInputValue(today);
  const days = Number.parseInt(key, 10);
  const start = new Date(today);
  start.setDate(today.getDate() - (days - 1));
  return { start_date: toDateInputValue(start), end_date: end };
}

function formatRange(range: DateRange) {
  if (!range.start_date && !range.end_date) return "全部聊天记录";
  if (range.start_date && range.end_date) return `${range.start_date} 至 ${range.end_date}`;
  if (range.start_date) return `${range.start_date} 起`;
  return `截至 ${range.end_date}`;
}

function toDateInputValue(value: Date) {
  const year = value.getFullYear();
  const month = `${value.getMonth() + 1}`.padStart(2, "0");
  const day = `${value.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}
