"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  duplicateRoomLabels,
  MAX_ROOM_CAPACITY,
  MAX_ROOMS,
  propertyTypeLabels,
  resizeRooms,
  totalPlaces,
} from "@/lib/rooms";
import type { Property, PropertyCreate, PropertyType, RoomCreate } from "@/types/api";

export type PropertyFormValues = PropertyCreate;

const emptyValues: PropertyFormValues = {
  name: "",
  address_line1: "",
  address_line2: "",
  city: "",
  region: "",
  postal_code: "",
  country: "",
  property_type: "single_family",
  shared_bathrooms: null,
  rooms: [],
};

const propertyTypeOptions = (Object.keys(propertyTypeLabels) as PropertyType[]).map((value) => ({
  value,
  label: propertyTypeLabels[value],
}));

const DEFAULT_ROOM_RENT = "750.00";

type PropertyFormProps = {
  initialValues?: Partial<PropertyFormValues> | Property | null;
  /** Editing an existing property: its rooms are managed on the Units page. */
  isEditing?: boolean;
  submitLabel?: string;
  isSaving?: boolean;
  onSubmit: (values: PropertyFormValues) => Promise<void> | void;
  onCancel?: () => void;
};

export function PropertyForm({
  initialValues,
  isEditing = false,
  submitLabel = "Save property",
  isSaving = false,
  onSubmit,
  onCancel,
}: PropertyFormProps) {
  const [values, setValues] = useState<PropertyFormValues>(
    initialValues ? { ...emptyValues, ...initialValues, address_line2: initialValues.address_line2 ?? "" } : emptyValues,
  );

  useEffect(() => {
    setValues(
      initialValues
        ? {
            ...emptyValues,
            ...initialValues,
            address_line2: initialValues.address_line2 ?? "",
          }
        : emptyValues,
    );
  }, [initialValues]);

  function updateField<K extends keyof PropertyFormValues>(field: K, value: PropertyFormValues[K]) {
    setValues((current) => ({
      ...current,
      [field]: value,
    }));
  }

  const [defaultRent, setDefaultRent] = useState(DEFAULT_ROOM_RENT);
  const isStudentHouse = values.property_type === "student_house";
  const showRooms = isStudentHouse && !isEditing;
  const rooms = values.rooms ?? [];
  const duplicates = duplicateRoomLabels(rooms);

  function setRoomCount(count: number) {
    updateField("rooms", resizeRooms(rooms, count, defaultRent));
  }

  function updateRoom(index: number, changes: Partial<RoomCreate>) {
    updateField(
      "rooms",
      rooms.map((room, roomIndex) => (roomIndex === index ? { ...room, ...changes } : room)),
    );
  }

  function applyRentToAll() {
    updateField(
      "rooms",
      rooms.map((room) => ({ ...room, market_rent: defaultRent })),
    );
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (showRooms && duplicates.length) return;
    await onSubmit({
      ...values,
      address_line2: values.address_line2 || null,
      shared_bathrooms: isStudentHouse ? values.shared_bathrooms || null : null,
      rooms: showRooms
        ? rooms.map((room) => ({ ...room, capacity: Number(room.capacity ?? 1) }))
        : [],
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="grid gap-5 md:grid-cols-2">
        <div className="md:col-span-2">
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-name">
            Property name
          </label>
          <Input
            id="property-name"
            value={values.name}
            onChange={(event) => updateField("name", event.target.value)}
            placeholder="Sunset Apartments"
            required
          />
        </div>

        <div className="md:col-span-2">
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-address-1">
            Street address
          </label>
          <Input
            id="property-address-1"
            value={values.address_line1}
            onChange={(event) => updateField("address_line1", event.target.value)}
            placeholder="123 Main Street"
            required
          />
        </div>

        <div className="md:col-span-2">
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-address-2">
            Address line 2
          </label>
          <Input
            id="property-address-2"
            value={values.address_line2 ?? ""}
            onChange={(event) => updateField("address_line2", event.target.value)}
            placeholder="Suite 200"
          />
        </div>

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-city">
            City
          </label>
          <Input
            id="property-city"
            value={values.city}
            onChange={(event) => updateField("city", event.target.value)}
            placeholder="Austin"
            required
          />
        </div>

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-region">
            State / region
          </label>
          <Input
            id="property-region"
            value={values.region}
            onChange={(event) => updateField("region", event.target.value)}
            placeholder="TX"
            required
          />
        </div>

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-postal-code">
            Postal code
          </label>
          <Input
            id="property-postal-code"
            value={values.postal_code}
            onChange={(event) => updateField("postal_code", event.target.value)}
            placeholder="78701"
            required
          />
        </div>

        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-country">
            Country
          </label>
          <Input
            id="property-country"
            value={values.country}
            onChange={(event) => updateField("country", event.target.value)}
            placeholder="United States"
            required
          />
        </div>

        <div className="md:col-span-2">
          <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="property-type">
            Property type
          </label>
          <select
            id="property-type"
            value={values.property_type}
            onChange={(event) => updateField("property_type", event.target.value as PropertyType)}
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-700 shadow-sm outline-none transition focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
          >
            {propertyTypeOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {isStudentHouse ? (
        <fieldset className="space-y-4 rounded-xl border border-sky-200 bg-sky-50/40 p-4">
          <legend className="px-1 text-sm font-semibold text-slate-800">Rooms</legend>
          <p className="text-sm text-slate-600">
            Each bedroom is rented separately with its own lease. For a shared room, set its
            capacity to 2: each person gets their own lease and rent.
          </p>

          <div className="grid gap-4 md:grid-cols-3">
            {showRooms ? (
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="house-bedrooms">
                  Bedrooms
                </label>
                <Input
                  id="house-bedrooms"
                  type="number"
                  min="0"
                  max={MAX_ROOMS}
                  step="1"
                  value={rooms.length}
                  onChange={(event) => setRoomCount(Number(event.target.value))}
                />
              </div>
            ) : null}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="house-bathrooms">
                Shared bathrooms
              </label>
              <Input
                id="house-bathrooms"
                type="number"
                min="0"
                step="0.5"
                value={values.shared_bathrooms ?? ""}
                onChange={(event) => updateField("shared_bathrooms", event.target.value || null)}
                placeholder="2.5"
              />
            </div>
            {showRooms ? (
              <div>
                <label className="mb-1.5 block text-sm font-medium text-slate-700" htmlFor="house-default-rent">
                  Default rent per room
                </label>
                <div className="flex gap-2">
                  <Input
                    id="house-default-rent"
                    type="number"
                    min="0"
                    step="0.01"
                    value={defaultRent}
                    onChange={(event) => setDefaultRent(event.target.value)}
                  />
                  <Button type="button" variant="secondary" onClick={applyRentToAll} disabled={!rooms.length}>
                    Apply to all
                  </Button>
                </div>
              </div>
            ) : null}
          </div>

          {showRooms && rooms.length ? (
            <div className="space-y-2">
              <div className="hidden grid-cols-12 gap-2 px-1 text-xs font-medium uppercase tracking-wide text-slate-500 md:grid">
                <span className="col-span-5">Room name / number</span>
                <span className="col-span-4">Rent per person</span>
                <span className="col-span-3">People (capacity)</span>
              </div>
              {rooms.map((room, index) => (
                <div key={index} className="grid grid-cols-12 gap-2">
                  <Input
                    aria-label={`Room ${index + 1} name`}
                    className="col-span-12 md:col-span-5"
                    value={room.label}
                    onChange={(event) => updateRoom(index, { label: event.target.value })}
                    required
                  />
                  <Input
                    aria-label={`Room ${index + 1} rent`}
                    className="col-span-6 md:col-span-4"
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={room.market_rent}
                    onChange={(event) => updateRoom(index, { market_rent: event.target.value })}
                    required
                  />
                  <Input
                    aria-label={`Room ${index + 1} capacity`}
                    className="col-span-6 md:col-span-3"
                    type="number"
                    min="1"
                    max={MAX_ROOM_CAPACITY}
                    step="1"
                    value={room.capacity ?? 1}
                    onChange={(event) => updateRoom(index, { capacity: Number(event.target.value) })}
                    required
                  />
                </div>
              ))}
              <p className="text-xs text-slate-500">
                {rooms.length} rooms · up to {totalPlaces(rooms)} leases at once
              </p>
              {duplicates.length ? (
                <p role="alert" className="text-sm text-red-700">
                  Room names must be unique: {duplicates.join(", ")}
                </p>
              ) : null}
            </div>
          ) : null}

          {isEditing ? (
            <p className="text-sm text-slate-600">Add, rename or change rooms on the Units page.</p>
          ) : null}
        </fieldset>
      ) : null}

      <div className="flex items-center justify-end gap-3 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
        ) : null}
        <Button type="submit" disabled={isSaving}>
          {isSaving ? "Saving..." : submitLabel}
        </Button>
      </div>
    </form>
  );
}
