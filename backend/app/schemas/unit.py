"""Pydantic request and response schemas for units."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models.unit import MAX_UNIT_CAPACITY, UnitStatus


class UnitOccupancy(str, enum.Enum):
    """Derived from today's active leases against the unit's capacity."""

    VACANT = "vacant"
    PARTIAL = "partial"  # a shared room with some, not all, places taken
    FULL = "full"
    UNAVAILABLE = "unavailable"


class UnitCreate(BaseModel):
    property_id: uuid.UUID
    label: str
    bedrooms: Decimal
    bathrooms: Decimal
    square_feet: int | None = None
    market_rent: Decimal
    status: UnitStatus = UnitStatus.AVAILABLE
    capacity: int = Field(default=1, ge=1, le=MAX_UNIT_CAPACITY)


class UnitUpdate(BaseModel):
    label: str | None = None
    bedrooms: Decimal | None = None
    bathrooms: Decimal | None = None
    square_feet: int | None = None
    market_rent: Decimal | None = None
    status: UnitStatus | None = None
    capacity: int | None = Field(default=None, ge=1, le=MAX_UNIT_CAPACITY)


class UnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    label: str
    bedrooms: Decimal
    bathrooms: Decimal
    square_feet: int | None
    market_rent: Decimal
    status: UnitStatus
    capacity: int
    occupied_places: int
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def occupancy(self) -> UnitOccupancy:
        if self.status == UnitStatus.UNAVAILABLE:
            return UnitOccupancy.UNAVAILABLE
        if self.occupied_places == 0:
            return UnitOccupancy.VACANT
        if self.occupied_places < self.capacity:
            return UnitOccupancy.PARTIAL
        return UnitOccupancy.FULL


class UnitList(BaseModel):
    items: list[UnitRead]
    total: int
    page: int
    page_size: int


__all__ = ["UnitCreate", "UnitList", "UnitOccupancy", "UnitRead", "UnitUpdate"]
