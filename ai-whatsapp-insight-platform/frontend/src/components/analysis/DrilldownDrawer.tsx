import { X } from "lucide-react";
import type { DrilldownState } from "../../hooks/useDrilldown";

export function DrilldownDrawer({
  drilldown,
  onClose,
  emptyText = "No drill-down details.",
}: {
  drilldown: DrilldownState | null;
  onClose: () => void;
  emptyText?: string;
}) {
  if (!drilldown) return null;
  const columns = Array.from(new Set(drilldown.items.flatMap((item) => Object.keys(item))));
  return (
    <aside className="drilldown-drawer" aria-label={emptyText}>
      <div className="drilldown-header">
        <div>
          <h2>{drilldown.title}</h2>
          {drilldown.subtitle && <p>{drilldown.subtitle}</p>}
        </div>
        <button onClick={onClose} title="Close"><X size={18} /></button>
      </div>
      {!drilldown.items.length ? (
        <p className="dashboard-table-empty">{emptyText}</p>
      ) : (
        <div className="drilldown-table">
          <div className="drilldown-table-head" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))` }}>
            {columns.map((column) => <span key={column}>{column}</span>)}
          </div>
          {drilldown.items.map((item, index) => (
            <div className="drilldown-table-row" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))` }} key={index}>
              {columns.map((column) => <span key={column}>{item[column] ?? "-"}</span>)}
            </div>
          ))}
        </div>
      )}
    </aside>
  );
}
