"""Owner-scoped property application services."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.property import Property
from app.models.unit import Unit, UnitStatus
from app.repositories import property as property_repository


async def list_properties(
    db: AsyncSession, owner_id: uuid.UUID, *, page: int, page_size: int
) -> tuple[list[Property], int]:
    return await property_repository.list_for_owner(db, owner_id, page=page, page_size=page_size)


async def create_property(
    db: AsyncSession, owner_id: uuid.UUID, values: dict[str, object]
) -> Property:
    rooms = cast(list[dict[str, object]], values.pop("rooms", None) or [])
    if not rooms:
        return await property_repository.create(db, owner_id=owner_id, values=values)
    # Student house: every room is a one-bedroom unit; bathrooms are shared and
    # recorded on the property instead.
    units = [
        {
            "label": room["label"],
            "bedrooms": Decimal(1),
            "bathrooms": Decimal(0),
            "square_feet": room.get("square_feet"),
            "market_rent": room["market_rent"],
            "capacity": room.get("capacity", 1),
            "status": UnitStatus.AVAILABLE,
        }
        for room in rooms
    ]
    return await property_repository.create_with_units(
        db, owner_id=owner_id, values=values, units=units
    )


async def get_property(db: AsyncSession, property_id: uuid.UUID, owner_id: uuid.UUID) -> Property:
    property_ = await property_repository.get_for_owner(db, property_id, owner_id)
    if property_ is None:
        raise NotFoundError("Property not found")
    return property_


async def update_property(
    db: AsyncSession,
    property_id: uuid.UUID,
    owner_id: uuid.UUID,
    values: dict[str, object],
) -> Property:
    property_ = await get_property(db, property_id, owner_id)
    return await property_repository.update(db, property_, values)


async def delete_property(db: AsyncSession, property_id: uuid.UUID, owner_id: uuid.UUID) -> None:
    property_ = await get_property(db, property_id, owner_id)
    await property_repository.delete(db, property_)


async def list_property_units(
    db: AsyncSession, property_id: uuid.UUID, owner_id: uuid.UUID, *, page: int, page_size: int
) -> tuple[list[Unit], int]:
    await get_property(db, property_id, owner_id)
    return await property_repository.list_units(db, property_id, page=page, page_size=page_size)
