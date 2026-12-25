"""Pydantic request and response schemas for properties."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.property import PropertyType
from app.models.unit import MAX_UNIT_CAPACITY

MAX_ROOMS_PER_HOUSE = 30


class PropertyBase(BaseModel):
    name: str = Field(min_length=1)
    address_line1: str = Field(min_length=1)
    address_line2: str | None = None
    city: str = Field(min_length=1)
    region: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)
    property_type: PropertyType
    shared_bathrooms: Decimal | None = Field(default=None, ge=0)


class RoomCreate(BaseModel):
    """One rentable room, created together with its student house."""

    model_config = ConfigDict(str_strip_whitespace=True)

    label: str = Field(min_length=1)
    market_rent: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    capacity: int = Field(default=1, ge=1, le=MAX_UNIT_CAPACITY)
    square_feet: int | None = Field(default=None, gt=0)


class PropertyCreate(PropertyBase):
    # Student houses only: the rooms to create with the house, labelled by the
    # landlord ("Room 1", "101", "Basement A"...). More can be added later as units.
    rooms: list[RoomCreate] = Field(default_factory=list, max_length=MAX_ROOMS_PER_HOUSE)

    @model_validator(mode="after")
    def _rooms_belong_to_student_houses(self) -> PropertyCreate:
        if self.rooms and self.property_type != PropertyType.STUDENT_HOUSE:
            raise ValueError("rooms can only be given for a student_house")
        labels = [room.label.strip().casefold() for room in self.rooms]
        if len(labels) != len(set(labels)):
            raise ValueError("room labels must be unique within the house")
        return self


class PropertyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    address_line1: str | None = Field(default=None, min_length=1)
    address_line2: str | None = None
    city: str | None = Field(default=None, min_length=1)
    region: str | None = Field(default=None, min_length=1)
    postal_code: str | None = Field(default=None, min_length=1)
    country: str | None = Field(default=None, min_length=1)
    property_type: PropertyType | None = None
    shared_bathrooms: Decimal | None = Field(default=None, ge=0)


class PropertyRead(PropertyBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class PropertyList(BaseModel):
    items: list[PropertyRead]
    total: int
    page: int
    page_size: int


__all__ = [
    "MAX_ROOMS_PER_HOUSE",
    "PropertyCreate",
    "PropertyList",
    "PropertyRead",
    "PropertyUpdate",
    "RoomCreate",
]
