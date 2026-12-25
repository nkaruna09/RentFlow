import type { PropertyType, RoomCreate } from "@/types/api";

/** Mirrors MAX_ROOMS_PER_HOUSE / MAX_UNIT_CAPACITY in the backend schemas. */
export const MAX_ROOMS = 30;
export const MAX_ROOM_CAPACITY = 10;

export const propertyTypeLabels: Record<PropertyType, string> = {
  single_family: "Single family",
  multi_family: "Multi-family",
  condo: "Condo",
  student_house: "Student house (rented by the room)",
};

/**
 * Grow or shrink the room list to `count` rows. Rows the landlord already
 * edited are kept as they are; new rows get the next free "Room N" label and
 * the default rent.
 */
export function resizeRooms(rooms: RoomCreate[], count: number, defaultRent: string): RoomCreate[] {
  const target = Math.max(0, Math.min(MAX_ROOMS, Math.floor(count) || 0));
  if (target <= rooms.length) return rooms.slice(0, target);

  const next = [...rooms];
  const used = new Set(next.map((room) => room.label.trim().toLowerCase()));
  let number = 1;
  while (next.length < target) {
    while (used.has(`room ${number}`)) number += 1;
    next.push({ label: `Room ${number}`, market_rent: defaultRent, capacity: 1 });
    used.add(`room ${number}`);
  }
  return next;
}

/** Labels used more than once (case-insensitive), which the API would reject. */
export function duplicateRoomLabels(rooms: RoomCreate[]): string[] {
  // First spelling seen for each case-insensitive label, and how often it occurs.
  const byKey = new Map<string, { label: string; count: number }>();
  for (const room of rooms) {
    const label = room.label.trim();
    if (!label) continue;
    const key = label.toLowerCase();
    const entry = byKey.get(key);
    byKey.set(key, { label: entry?.label ?? label, count: (entry?.count ?? 0) + 1 });
  }
  return [...byKey.values()].filter((entry) => entry.count > 1).map((entry) => entry.label);
}

/** Total people the house can hold: shared rooms count once per person. */
export function totalPlaces(rooms: RoomCreate[]): number {
  return rooms.reduce((sum, room) => sum + (room.capacity ?? 1), 0);
}
