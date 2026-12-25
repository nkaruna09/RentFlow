import type { Unit, UnitOccupancy } from "@/types/api";

type OccupancyFields = Pick<Unit, "occupancy" | "occupied_places" | "capacity">;

const TONES: Record<UnitOccupancy, string> = {
  vacant: "border-amber-200 bg-amber-50 text-amber-800",
  partial: "border-sky-200 bg-sky-50 text-sky-800",
  full: "border-emerald-200 bg-emerald-50 text-emerald-800",
  unavailable: "border-slate-200 bg-slate-100 text-slate-600",
};

const LABELS: Record<UnitOccupancy, string> = {
  vacant: "Vacant",
  partial: "Partly occupied",
  full: "Occupied",
  unavailable: "Unavailable",
};

export const occupancyFilterOptions: Array<{ value: UnitOccupancy | "all"; label: string }> = [
  { value: "all", label: "All units" },
  { value: "vacant", label: "Vacant" },
  { value: "partial", label: "Partly occupied (shared rooms)" },
  { value: "full", label: "Occupied" },
  { value: "unavailable", label: "Unavailable" },
];

/** Badge text and colours, e.g. "Partly occupied · 1/2" for a shared room. */
export function describeOccupancy(unit: OccupancyFields): { label: string; tone: string } {
  const base = LABELS[unit.occupancy];
  const label =
    unit.occupancy === "unavailable"
      ? base
      : `${base} · ${Math.min(unit.occupied_places, unit.capacity)}/${unit.capacity}`;
  return { label, tone: TONES[unit.occupancy] };
}
