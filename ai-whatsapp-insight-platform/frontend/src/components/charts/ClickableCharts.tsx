import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ChartDatum } from "../../lib/analysisSelectors";

const COLORS = ["#2563eb", "#16a34a", "#f97316", "#dc2626", "#7c3aed", "#0f766e", "#0891b2", "#64748b"];

export function ClickableBarChart({
  data,
  onSelect,
  valueLabel = "value",
  sparseTicks = false,
}: {
  data: ChartDatum[];
  onSelect: (item: ChartDatum) => void;
  valueLabel?: string;
  sparseTicks?: boolean;
}) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="label" interval={0} ticks={sparseTicks ? visibleTickLabels(data) : undefined} height={58} tick={<WrappedAxisTick />} />
        <YAxis allowDecimals={false} />
        <Tooltip formatter={(value) => [value, valueLabel]} />
        <Bar dataKey="value" radius={[8, 8, 0, 0]}>
          {data.map((entry, index) => (
            <Cell key={`${entry.label}-${index}`} fill={COLORS[index % COLORS.length]} cursor="pointer" onClick={() => onSelect(entry)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function ClickableLineChart({
  data,
  onSelect,
  valueLabel = "value",
  sparseTicks = false,
}: {
  data: ChartDatum[];
  onSelect: (item: ChartDatum) => void;
  valueLabel?: string;
  sparseTicks?: boolean;
}) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} onClick={(event) => event?.activePayload?.[0]?.payload && onSelect(event.activePayload[0].payload)}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="label" interval={0} ticks={sparseTicks ? visibleTickLabels(data) : undefined} height={58} tick={<WrappedAxisTick />} />
        <YAxis allowDecimals={false} />
        <Tooltip formatter={(value) => [value, valueLabel]} />
        <Line type="linear" dataKey="value" stroke="#2563eb" strokeWidth={2} dot={{ r: 3, cursor: "pointer" }} activeDot={{ r: 6 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

function WrappedAxisTick({ x, y, payload }: any) {
  const lines = wrapLabel(String(payload?.value ?? ""));
  return (
    <g transform={`translate(${x},${y})`}>
      <text textAnchor="middle" fill="#64748b" fontSize={12}>
        {lines.map((line, index) => (
          <tspan x={0} dy={index === 0 ? 12 : 14} key={`${line}-${index}`}>{line}</tspan>
        ))}
      </text>
    </g>
  );
}

function wrapLabel(label: string) {
  if (label.length <= 8) return [label];
  const parts = label.split(/\s+/).filter(Boolean);
  if (parts.length > 1) {
    const first = parts.slice(0, Math.ceil(parts.length / 2)).join(" ");
    const second = parts.slice(Math.ceil(parts.length / 2)).join(" ");
    return [truncateLabel(first), truncateLabel(second)];
  }
  return [truncateLabel(label.slice(0, 8)), truncateLabel(label.slice(8, 16))].filter(Boolean);
}

function truncateLabel(label: string) {
  return label.length > 12 ? `${label.slice(0, 11)}...` : label;
}

function visibleTickLabels(data: ChartDatum[]) {
  if (data.length <= 6) return data.map((item) => item.label);
  const lastIndex = data.length - 1;
  return Array.from({ length: 6 }, (_, index) => data[Math.round((index * lastIndex) / 5)]?.label).filter(Boolean);
}
