import { describe, expect, it } from "vitest";

import type { Lease, Unit } from "@/types/api";

import { computeOverviewStats, listAllPages } from "@/lib/dashboard";

type UnitStats = Pick<Unit, "occupancy" | "occupied_places" | "capacity">;

describe("dashboard overview stats", () => {
  it("counts occupancy in places, so a half-full shared room counts as half", () => {
    const units: UnitStats[] = [
      { occupancy: "vacant", occupied_places: 0, capacity: 1 },
      { occupancy: "full", occupied_places: 1, capacity: 1 },
      { occupancy: "partial", occupied_places: 1, capacity: 2 },
      { occupancy: "full", occupied_places: 2, capacity: 2 },
      // Off the market: not counted as rentable or as vacant.
      { occupancy: "unavailable", occupied_places: 0, capacity: 1 },
    ];
    const leases: Pick<Lease, "status">[] = [
      { status: "active" },
      { status: "draft" },
      { status: "active" },
    ];

    expect(computeOverviewStats(units, leases)).toEqual({
      totalUnits: 5,
      totalPlaces: 6,
      occupiedPlaces: 4,
      openPlaces: 2,
      vacantUnits: 1,
      activeLeaseCount: 2,
      occupancyPercentage: 67,
    });
  });

  it("returns zero occupancy when the portfolio has no units", () => {
    expect(computeOverviewStats([], [])).toEqual({
      totalUnits: 0,
      totalPlaces: 0,
      occupiedPlaces: 0,
      openPlaces: 0,
      vacantUnits: 0,
      activeLeaseCount: 0,
      occupancyPercentage: 0,
    });
  });

  it("loads every API page", async () => {
    const loadPage = async (page: number) => ({
      items: [`page-${page}`],
      total: 201,
    });

    await expect(listAllPages(loadPage)).resolves.toEqual([
      "page-1",
      "page-2",
      "page-3",
    ]);
  });
});
