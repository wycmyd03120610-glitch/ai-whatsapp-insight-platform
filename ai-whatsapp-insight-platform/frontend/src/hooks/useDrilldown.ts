import { useCallback, useState } from "react";
import type { ReactNode } from "react";

export type DrilldownItem = Record<string, ReactNode>;

export type DrilldownState = {
  title: string;
  subtitle?: string;
  items: DrilldownItem[];
};

export function useDrilldown() {
  const [drilldown, setDrilldown] = useState<DrilldownState | null>(null);
  const openDrilldown = useCallback((next: DrilldownState) => setDrilldown(next), []);
  const closeDrilldown = useCallback(() => setDrilldown(null), []);
  return { drilldown, openDrilldown, closeDrilldown };
}
