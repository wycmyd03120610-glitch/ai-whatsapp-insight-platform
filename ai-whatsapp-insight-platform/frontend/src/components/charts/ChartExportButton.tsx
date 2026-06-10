import { Download, FileSpreadsheet, ImageDown } from "lucide-react";
import { useState } from "react";
import type { RefObject } from "react";
import { downloadChartExcel, downloadChartImage, safeExportFilename, type ChartExportType, type ExportRow } from "../../lib/chartExport";

type Props = {
  chartRef: RefObject<HTMLElement | null>;
  rows: ExportRow[];
  title: string;
  chartType?: ChartExportType;
  imageLabel?: string;
  excelLabel?: string;
  exportLabel?: string;
};

export function ChartExportButton({
  chartRef,
  rows,
  title,
  chartType = "bar",
  imageLabel,
  excelLabel,
  exportLabel,
}: Props) {
  const [open, setOpen] = useState(false);
  const filename = safeExportFilename(title);

  function run(action: () => void) {
    setOpen(false);
    action();
  }

  return (
    <div className="chart-export-menu">
      <button
        className="chart-export-trigger"
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        title={exportLabel ?? "Export"}
        onClick={() => setOpen((value) => !value)}
      >
        <Download size={16} />
      </button>
      {open && (
        <div className="chart-export-popover" role="menu">
          <button type="button" role="menuitem" onClick={() => run(() => downloadChartImage(chartRef.current, filename))}>
            <ImageDown size={15} />
            {imageLabel ?? "PNG image"}
          </button>
          <button type="button" role="menuitem" onClick={() => run(() => downloadChartExcel(rows, filename, chartType))}>
            <FileSpreadsheet size={15} />
            {excelLabel ?? "Excel data"}
          </button>
        </div>
      )}
    </div>
  );
}
