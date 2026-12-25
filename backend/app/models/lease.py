"""Lease table: term, rent amount, deposit, unit + tenant links."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import UUID, ExcludeConstraint
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

from app.db.base import Base
from app.models.unit import Unit

if TYPE_CHECKING:
    from app.models.payment import Invoice
    from app.models.tenant import Tenant


class LeaseStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class Lease(Base):
    __tablename__ = "leases"
    __table_args__ = (
        Index("ix_leases_unit_id", "unit_id"),
        Index("ix_leases_tenant_id", "tenant_id"),
        Index("ix_leases_status", "status"),
        # A unit has `capacity` places (1 unless it's a shared room). Each active
        # lease holds one place, and no two active leases may hold the same place
        # on overlapping dates. lease_service picks a free place <= capacity.
        ExcludeConstraint(
            ("unit_id", "="),
            ("place", "="),
            (text("daterange(start_date, end_date, '[)')"), "&&"),
            name="exclude_overlapping_active_leases",
            where=text("status = 'active'"),
            using="gist",
        ),
        CheckConstraint(
            "status <> 'active' OR place IS NOT NULL", name="ck_leases_active_has_place"
        ),
        CheckConstraint("place >= 1", name="ck_leases_place_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("units.id"), nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    rent_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    deposit_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    billing_day: Mapped[int] = mapped_column(Integer, nullable=False)
    # Which of the unit's places this lease holds (1-based). Assigned when the
    # lease becomes active; null while it's a draft.
    place: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    status: Mapped[LeaseStatus] = mapped_column(
        Enum(
            LeaseStatus,
            name="lease_status",
            values_callable=lambda statuses: [s.value for s in statuses],
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    unit: Mapped[Unit] = relationship(back_populates="leases")
    tenant: Mapped[Tenant] = relationship(back_populates="leases")
    invoices: Mapped[list[Invoice]] = relationship(back_populates="lease")


# Defined here rather than in unit.py because it needs the Lease table. Computed
# in SQL on every load, so lists, filters and single reads always agree.
Unit.occupied_places = column_property(
    select(func.count(Lease.id))
    .where(
        Lease.unit_id == Unit.id,
        Lease.status == LeaseStatus.ACTIVE,
        Lease.start_date <= func.current_date(),
        Lease.end_date > func.current_date(),
    )
    .correlate_except(Lease)
    .scalar_subquery()
)


__all__ = ["Lease", "LeaseStatus"]
