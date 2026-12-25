import { describe, expect, it } from "vitest";

import { duplicateRoomLabels, MAX_ROOMS, resizeRooms, totalPlaces } from "@/lib/rooms";

describe("student house rooms", () => {
  it("adds numbered rooms with the default rent", () => {
    expect(resizeRooms([], 3, "750.00")).toEqual([
      { label: "Room 1", market_rent: "750.00", capacity: 1 },
      { label: "Room 2", market_rent: "750.00", capacity: 1 },
      { label: "Room 3", market_rent: "750.00", capacity: 1 },
    ]);
  });

  it("keeps rooms the landlord edited and skips labels already in use", () => {
    const edited = [
      { label: "Room 2", market_rent: "800.00", capacity: 1 },
      { label: "Basement", market_rent: "600.00", capacity: 2 },
    ];
    expect(resizeRooms(edited, 4, "750.00")).toEqual([
      ...edited,
      { label: "Room 1", market_rent: "750.00", capacity: 1 },
      { label: "Room 3", market_rent: "750.00", capacity: 1 },
    ]);
    expect(resizeRooms(edited, 1, "750.00")).toEqual([edited[0]]);
  });

  it("caps the number of rooms", () => {
    expect(resizeRooms([], 500, "750.00")).toHaveLength(MAX_ROOMS);
    expect(resizeRooms([], -2, "750.00")).toEqual([]);
  });

  it("flags duplicate room names regardless of case", () => {
    expect(
      duplicateRoomLabels([
        { label: "Room 1", market_rent: "1" },
        { label: " room 1", market_rent: "1" },
        { label: "Attic", market_rent: "1" },
      ]),
    ).toEqual(["Room 1"]);
  });

  it("counts each person in a shared room", () => {
    expect(
      totalPlaces([
        { label: "Room 1", market_rent: "1", capacity: 1 },
        { label: "Room 7", market_rent: "1", capacity: 2 },
      ]),
    ).toBe(3);
  });
});
