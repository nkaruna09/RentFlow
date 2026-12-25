"""HTTP tests for student houses: rooms created with the house, shared rooms,
capacity-aware lease places and derived occupancy."""

from __future__ import annotations

from datetime import date, timedelta

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.tenant import Tenant
from app.services import lease_service

HOUSE = {
    "name": "Sterling Student House",
    "address_line1": "45 Sterling St",
    "city": "Hamilton",
    "region": "ON",
    "postal_code": "L8S 4H9",
    "country": "CA",
    "property_type": "student_house",
    "shared_bathrooms": "2.5",
}
ROOMS = [
    {"label": "Room 1", "market_rent": "750.00"},
    {"label": "Room 2", "market_rent": "750.00"},
    {"label": "101", "market_rent": "800.00"},
    {"label": "Attic", "market_rent": "700.00", "square_feet": 140},
    {"label": "Basement A", "market_rent": "650.00"},
    {"label": "Basement B", "market_rent": "650.00"},
    {"label": "Room 7", "market_rent": "600.00", "capacity": 2},
]

TODAY = date.today()
START = (TODAY - timedelta(days=30)).isoformat()
END = (TODAY + timedelta(days=300)).isoformat()


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _headers(user_id) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


async def _tenants(db: AsyncSession, count: int) -> list[Tenant]:
    tenants = [
        Tenant(full_name=f"Student {i}", email=f"student{i}@example.com", phone="905-555-0100")
        for i in range(count)
    ]
    db.add_all(tenants)
    await db.flush()
    return tenants


def _lease(unit_id: str, tenant: Tenant, status: str = "active") -> dict[str, object]:
    return {
        "unit_id": unit_id,
        "tenant_id": str(tenant.id),
        "start_date": START,
        "end_date": END,
        "rent_amount": "600.00",
        "deposit_amount": "600.00",
        "billing_day": 1,
        "status": status,
    }


async def _setup(db_session: AsyncSession, make_user):
    owner = await make_user()

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    return owner, _headers(owner.id)


async def test_student_house_is_created_with_landlord_labelled_rooms(
    db_session: AsyncSession, make_user
) -> None:
    _, headers = await _setup(db_session, make_user)
    try:
        async with _client() as client:
            created = await client.post(
                "/api/v1/properties", json={**HOUSE, "rooms": ROOMS}, headers=headers
            )
            assert created.status_code == 201
            house = created.json()
            assert house["property_type"] == "student_house"
            assert house["shared_bathrooms"] == "2.5"
            assert "rooms" not in house

            units = await client.get(
                "/api/v1/units", params={"property_id": house["id"]}, headers=headers
            )
            by_label = {unit["label"]: unit for unit in units.json()["items"]}
            assert sorted(by_label) == sorted(room["label"] for room in ROOMS)
            assert by_label["Room 7"]["capacity"] == 2
            assert by_label["Attic"]["square_feet"] == 140
            assert by_label["101"]["market_rent"] == "800.00"
            for unit in by_label.values():
                assert unit["bedrooms"] == "1"
                assert unit["bathrooms"] == "0"
                assert unit["status"] == "available"
                assert unit["occupancy"] == "vacant"
                assert unit["occupied_places"] == 0
    finally:
        app.dependency_overrides.clear()


async def test_rooms_are_validated(db_session: AsyncSession, make_user) -> None:
    _, headers = await _setup(db_session, make_user)
    try:
        async with _client() as client:
            not_a_house = await client.post(
                "/api/v1/properties",
                json={**HOUSE, "property_type": "multi_family", "rooms": ROOMS[:1]},
                headers=headers,
            )
            duplicate = await client.post(
                "/api/v1/properties",
                json={**HOUSE, "rooms": [ROOMS[0], {**ROOMS[1], "label": " room 1 "}]},
                headers=headers,
            )
            too_crowded = await client.post(
                "/api/v1/properties",
                json={**HOUSE, "rooms": [{**ROOMS[0], "capacity": 11}]},
                headers=headers,
            )
            commercial = await client.post(
                "/api/v1/properties",
                json={**HOUSE, "property_type": "commercial"},
                headers=headers,
            )
            assert not_a_house.status_code == 422
            assert duplicate.status_code == 422
            assert too_crowded.status_code == 422
            assert commercial.status_code == 422

            # Rooms are optional: a student house can be filled in on the Units page.
            empty_house = await client.post("/api/v1/properties", json=HOUSE, headers=headers)
            assert empty_house.status_code == 201
    finally:
        app.dependency_overrides.clear()


async def test_shared_room_holds_capacity_leases_and_reports_occupancy(
    db_session: AsyncSession, make_user
) -> None:
    _, headers = await _setup(db_session, make_user)
    first, second, third = await _tenants(db_session, 3)
    try:
        async with _client() as client:
            house = (
                await client.post(
                    "/api/v1/properties", json={**HOUSE, "rooms": ROOMS}, headers=headers
                )
            ).json()
            units = (
                await client.get(
                    "/api/v1/units", params={"property_id": house["id"]}, headers=headers
                )
            ).json()["items"]
            shared = next(unit for unit in units if unit["label"] == "Room 7")
            single = next(unit for unit in units if unit["label"] == "Room 1")

            async def occupancy(unit_id: str) -> tuple[str, int]:
                unit = (await client.get(f"/api/v1/units/{unit_id}", headers=headers)).json()
                return unit["occupancy"], unit["occupied_places"]

            lease_a = await client.post(
                "/api/v1/leases", json=_lease(shared["id"], first), headers=headers
            )
            assert lease_a.status_code == 201
            assert lease_a.json()["place"] == 1
            assert await occupancy(shared["id"]) == ("partial", 1)

            lease_b = await client.post(
                "/api/v1/leases", json=_lease(shared["id"], second), headers=headers
            )
            assert lease_b.status_code == 201
            assert lease_b.json()["place"] == 2
            assert await occupancy(shared["id"]) == ("full", 2)

            full = await client.post(
                "/api/v1/leases", json=_lease(shared["id"], third), headers=headers
            )
            assert full.status_code == 409
            assert full.json() == {
                "detail": lease_service.SHARED_FULL_DETAIL,
                "code": "lease_overlap",
            }

            # Single rooms keep the original one-lease-at-a-time rule and message.
            await client.post("/api/v1/leases", json=_lease(single["id"], third), headers=headers)
            clash = await client.post(
                "/api/v1/leases", json=_lease(single["id"], first), headers=headers
            )
            assert clash.status_code == 409
            assert clash.json()["detail"] == lease_service.OVERLAP_DETAIL

            filtered = {
                occupancy: [
                    unit["label"]
                    for unit in (
                        await client.get(
                            "/api/v1/units",
                            params={"property_id": house["id"], "occupancy": occupancy},
                            headers=headers,
                        )
                    ).json()["items"]
                ]
                for occupancy in ("vacant", "partial", "full")
            }
            assert filtered["full"] == ["Room 1", "Room 7"]
            assert filtered["partial"] == []
            assert len(filtered["vacant"]) == 5

            # Capacity can't drop below the places active leases hold...
            shrink = await client.patch(
                f"/api/v1/units/{shared['id']}", json={"capacity": 1}, headers=headers
            )
            assert shrink.status_code == 409

            # ...but ending a lease frees its place for the next student.
            terminated = await client.post(
                f"/api/v1/leases/{lease_a.json()['id']}/terminate",
                json={"reason": "Moved out", "end_date": TODAY.isoformat()},
                headers=headers,
            )
            assert terminated.status_code == 200
            assert await occupancy(shared["id"]) == ("partial", 1)

            refill = await client.post(
                "/api/v1/leases",
                json={**_lease(shared["id"], third), "start_date": TODAY.isoformat()},
                headers=headers,
            )
            assert refill.status_code == 201
            assert refill.json()["place"] == 1
    finally:
        app.dependency_overrides.clear()


async def test_activating_a_draft_takes_a_free_place(db_session: AsyncSession, make_user) -> None:
    _, headers = await _setup(db_session, make_user)
    first, second, third = await _tenants(db_session, 3)
    try:
        async with _client() as client:
            house = (
                await client.post(
                    "/api/v1/properties",
                    json={**HOUSE, "rooms": [{**ROOMS[6]}]},
                    headers=headers,
                )
            ).json()
            shared = (
                await client.get(
                    "/api/v1/units", params={"property_id": house["id"]}, headers=headers
                )
            ).json()["items"][0]

            drafts = []
            for tenant in (first, second, third):
                draft = await client.post(
                    "/api/v1/leases", json=_lease(shared["id"], tenant, "draft"), headers=headers
                )
                assert draft.status_code == 201
                assert draft.json()["place"] is None
                drafts.append(draft.json()["id"])

            places = []
            for lease_id in drafts[:2]:
                activated = await client.post(
                    f"/api/v1/leases/{lease_id}/activate", headers=headers
                )
                assert activated.status_code == 200
                places.append(activated.json()["place"])
            assert places == [1, 2]

            no_room = await client.post(f"/api/v1/leases/{drafts[2]}/activate", headers=headers)
            assert no_room.status_code == 409
    finally:
        app.dependency_overrides.clear()


async def test_unavailable_units_report_unavailable(db_session: AsyncSession, make_user) -> None:
    _, headers = await _setup(db_session, make_user)
    try:
        async with _client() as client:
            house = (
                await client.post(
                    "/api/v1/properties", json={**HOUSE, "rooms": ROOMS[:2]}, headers=headers
                )
            ).json()
            units = (
                await client.get(
                    "/api/v1/units", params={"property_id": house["id"]}, headers=headers
                )
            ).json()["items"]
            closed = await client.patch(
                f"/api/v1/units/{units[0]['id']}",
                json={"status": "unavailable"},
                headers=headers,
            )
            assert closed.json()["occupancy"] == "unavailable"

            unavailable = await client.get(
                "/api/v1/units",
                params={"property_id": house["id"], "occupancy": "unavailable"},
                headers=headers,
            )
            assert [unit["id"] for unit in unavailable.json()["items"]] == [units[0]["id"]]

            old_status = await client.patch(
                f"/api/v1/units/{units[1]['id']}", json={"status": "occupied"}, headers=headers
            )
            assert old_status.status_code == 422
    finally:
        app.dependency_overrides.clear()
