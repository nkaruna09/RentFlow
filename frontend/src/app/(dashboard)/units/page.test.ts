import { describe, expect, it } from "vitest";

import { filterUnits } from "@/lib/dashboard";
import { describeOccupancy } from "@/lib/occupancy";

describe("unit filters", () => {
  it("combines property and occupancy filters", () => {
    const rows = [
      { id: "1", property_id: "prop-a", occupancy: "vacant" },
      { id: "2", property_id: "prop-a", occupancy: "partial" },
      { id: "3", property_id: "prop-b", occupancy: "vacant" },
      { id: "4", property_id: "prop-b", occupancy: "full" },
    ];

    expect(filterUnits(rows, "prop-a", "vacant")).toEqual([
      { id: "1", property_id: "prop-a", occupancy: "vacant" },
    ]);
    expect(filterUnits(rows, undefined, "partial")).toEqual([
      { id: "2", property_id: "prop-a", occupancy: "partial" },
    ]);
  });
});

describe("occupancy badge", () => {
  it("shows how many places are taken", () => {
    expect(describeOccupancy({ occupancy: "vacant", occupied_places: 0, capacity: 1 }).label).toBe(
      "Vacant · 0/1",
    );
    expect(
      describeOccupancy({ occupancy: "partial", occupied_places: 1, capacity: 2 }).label,
    ).toBe("Partly occupied · 1/2");
    expect(describeOccupancy({ occupancy: "full", occupied_places: 2, capacity: 2 }).label).toBe(
      "Occupied · 2/2",
    );
    expect(
      describeOccupancy({ occupancy: "unavailable", occupied_places: 0, capacity: 1 }).label,
    ).toBe("Unavailable");
  });
});
