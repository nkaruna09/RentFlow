"""Populate a local database with demo properties, tenants and leases.

Run inside the api container: ``docker compose exec api python -m scripts.seed``.
Goes through the service layer so the demo data obeys the same rules as the API.
Idempotent: once seeded, running it again changes nothing. A run that failed
halfway is detected and needs ``scripts/reset-db.ps1`` (services commit as they go).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.models.lease import LeaseStatus
from app.models.maintenance import MaintenancePriority, MaintenanceRequest
from app.models.payment import PaymentMethod
from app.models.property import PropertyType
from app.models.unit import Unit, UnitStatus
from app.models.user import User, UserRole
from app.schemas.user import UserCreate
from app.services import (
    auth_service,
    billing_service,
    lease_service,
    maintenance_service,
    payment_service,
    property_service,
    tenant_service,
    unit_service,
)
from app.utils.dates import add_months, lease_billing_periods

DEMO_PASSWORD = "rentflow-demo"  # noqa: S105 - local demo accounts only
LANDLORD_EMAIL = "landlord@example.com"
TENANT_EMAIL = "tenant@example.com"
LAST_REQUEST_TITLE = "Furnace inspection"

PROPERTIES: list[dict[str, Any]] = [
    {
        "name": "Maple Court",
        "address_line1": "120 King St W",
        "city": "Hamilton",
        "region": "ON",
        "postal_code": "L8P 4V2",
        "country": "CA",
        "property_type": PropertyType.MULTI_FAMILY,
        "units": [
            ("101", "2", "1", 850, "1850.00"),
            ("102", "1", "1", 600, "1450.00"),
            ("201", "3", "2", 1100, "2300.00"),
        ],
    },
    {
        "name": "Westdale House",
        "address_line1": "45 Sterling St",
        "city": "Hamilton",
        "region": "ON",
        "postal_code": "L8S 4H9",
        "country": "CA",
        "property_type": PropertyType.SINGLE_FAMILY,
        "units": [("Main", "4", "2", 1600, "3100.00")],
    },
]

# Rented by the room: 7 bedrooms, 2.5 shared bathrooms, Room 7 shared by two.
STUDENT_HOUSE: dict[str, Any] = {
    "name": "Ainslie Student House",
    "address_line1": "88 Ainslie Ave",
    "city": "Hamilton",
    "region": "ON",
    "postal_code": "L8S 1V5",
    "country": "CA",
    "property_type": PropertyType.STUDENT_HOUSE,
    "shared_bathrooms": Decimal("2.5"),
    "rooms": [
        {"label": f"Room {number}", "market_rent": Decimal("750.00")} for number in range(1, 7)
    ]
    + [{"label": "Room 7", "market_rent": Decimal("600.00"), "capacity": 2}],
}

# (unit label, tenant name, email, months since the lease started, months unpaid)
# Marcus is two months behind so at least one invoice is past due on any day.
LEASES = [
    ("101", "Priya Shah", TENANT_EMAIL, 4, 1),
    ("201", "Marcus Lee", "marcus.lee@example.com", 7, 2),
    ("Main", "The Okafor Family", "okafor@example.com", 2, 1),
    ("Room 1", "Ava Chen", "ava.chen@example.com", 3, 1),
    ("Room 2", "Liam Patel", "liam.patel@example.com", 3, 1),
    ("Room 4", "Noah Kim", "noah.kim@example.com", 3, 1),
    ("Room 7", "Jordan Rivera", "jordan.rivera@example.com", 3, 1),
    ("Room 7", "Sofia Rossi", "sofia.rossi@example.com", 3, 1),
]


async def _user(db: AsyncSession, email: str, name: str, role: UserRole) -> User:
    return await auth_service.create_user(
        db, UserCreate(email=email, password=DEMO_PASSWORD, full_name=name, role=role)
    )


async def seed(db: AsyncSession) -> bool:
    """Create the demo data. Returns False when it was already seeded."""
    landlord_id = await db.scalar(select(User.id).where(User.email == LANDLORD_EMAIL))
    if landlord_id is not None:
        # The last record seed() writes; without it an earlier run stopped partway.
        finished = await db.scalar(
            select(MaintenanceRequest.id).where(
                MaintenanceRequest.reported_by == landlord_id,
                MaintenanceRequest.title == LAST_REQUEST_TITLE,
            )
        )
        if finished is None:
            raise SystemExit(
                "Demo data is only partly seeded. Run scripts/reset-db.ps1 to start over."
            )
        return False

    today = date.today()
    landlord = await _user(db, LANDLORD_EMAIL, "Demo Landlord", UserRole.LANDLORD)
    tenant_user = await _user(db, TENANT_EMAIL, "Priya Shah", UserRole.TENANT)

    units: dict[str, Unit] = {}
    for spec in PROPERTIES:
        unit_specs = spec["units"]
        values: dict[str, object] = {k: v for k, v in spec.items() if k != "units"}
        property_ = await property_service.create_property(db, landlord.id, values)
        for label, bedrooms, bathrooms, square_feet, rent in unit_specs:
            units[label] = await unit_service.create_unit(
                db,
                landlord.id,
                {
                    "property_id": property_.id,
                    "label": label,
                    "bedrooms": Decimal(bedrooms),
                    "bathrooms": Decimal(bathrooms),
                    "square_feet": square_feet,
                    "market_rent": Decimal(rent),
                    "status": UnitStatus.AVAILABLE,
                },
            )

    house = await property_service.create_property(db, landlord.id, dict(STUDENT_HOUSE))
    rooms, _ = await unit_service.list_units(
        db, landlord.id, property_id=house.id, unit_status=None, page=1, page_size=100
    )
    units.update({room.label: room for room in rooms})

    for label, name, email, months_ago, months_unpaid in LEASES:
        unit = units[label]
        tenant = await tenant_service.create_tenant(
            db,
            {
                "user_id": tenant_user.id if email == TENANT_EMAIL else None,
                "full_name": name,
                "email": email,
                "phone": "905-555-0100",
            },
        )
        start = add_months(today.replace(day=1), -months_ago)
        lease = await lease_service.create_lease(
            db,
            landlord,
            {
                "unit_id": unit.id,
                "tenant_id": tenant.id,
                "start_date": start,
                "end_date": add_months(start, 12),  # exclusive, like every lease date range
                "rent_amount": unit.market_rent,
                "deposit_amount": unit.market_rent,
                "billing_day": 1,
                "status": LeaseStatus.ACTIVE,
            },
        )

        # Bill every period up to this month and leave the newest unpaid, so the
        # ledger has history and the arrears view has something to show.
        invoices = [
            await billing_service.generate_invoice(db, lease, period_start=period.period_start)
            for period in lease_billing_periods(lease.start_date, lease.end_date, lease.billing_day)
            if period.period_start <= today
        ]
        for invoice in invoices[:-months_unpaid]:
            await payment_service.record_payment(
                db,
                invoice.id,
                landlord,
                {
                    "amount": invoice.amount_due,
                    "paid_at": datetime.combine(invoice.due_date, time(12), tzinfo=UTC),
                    "method": PaymentMethod.BANK_TRANSFER,
                    "reference": f"ETR-{invoice.period_start:%Y%m}",
                },
            )

    await billing_service.apply_late_fees(db, as_of=today)

    await maintenance_service.create_request(
        db,
        tenant_user,
        {
            "unit_id": units["101"].id,
            "title": "Kitchen faucet dripping",
            "description": "The cold tap keeps dripping even when fully closed.",
            "priority": MaintenancePriority.MEDIUM,
        },
    )
    await maintenance_service.create_request(
        db,
        landlord,
        {
            "unit_id": units["Main"].id,
            "title": LAST_REQUEST_TITLE,
            "description": "Annual furnace service before winter.",
            "priority": MaintenancePriority.LOW,
        },
    )
    return True


async def main() -> None:
    if get_settings().environment not in {"local", "test"}:
        raise SystemExit("Refusing to seed outside a local environment")
    async with async_session_factory() as db:
        created = await seed(db)
    if created:
        print(f"Seeded demo data. Log in as {LANDLORD_EMAIL} or {TENANT_EMAIL} / {DEMO_PASSWORD}")
    else:
        print("Demo data already present; nothing to do.")


if __name__ == "__main__":
    asyncio.run(main())
