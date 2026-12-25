"""student houses and room capacity

- property_type: drop ``commercial``, add ``student_house``.
- properties.shared_bathrooms: bathrooms shared by a whole student house.
- unit_status becomes availability only (``available`` | ``unavailable``);
  occupancy is now derived from active leases.
- units.capacity: how many leases a unit can hold at once (shared rooms).
- leases.place: which of the unit's places an active lease holds. The overlap
  exclusion constraint now includes it, so a unit with capacity 2 can have two
  overlapping active leases but never two on the same place.

Revision ID: e8f9a0b1c2d3
Revises: b7e1c2d3f4a5
Create Date: 2026-12-25 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "e8f9a0b1c2d3"
down_revision = "b7e1c2d3f4a5"
branch_labels = None
depends_on = None


def _replace_enum(type_name: str, values: list[str], columns: list[tuple[str, str, str]]) -> None:
    """Swap a Postgres enum for one with ``values``.

    ``columns`` is (table, column, SQL expression giving the new value), where
    the expression may read the old value as text. Postgres can't drop a value
    from an enum in place, and USING clauses can't hold subqueries, so each
    column goes enum -> text -> UPDATE -> new enum.
    """
    for table, column, _ in columns:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN {column} TYPE text USING {column}::text")
    op.execute(f"DROP TYPE {type_name}")
    quoted = ", ".join(f"'{value}'" for value in values)
    op.execute(f"CREATE TYPE {type_name} AS ENUM ({quoted})")
    for table, column, expression in columns:
        if expression != column:
            # Every value here is a literal from this migration, never user input.
            op.execute(f"UPDATE {table} SET {column} = {expression}")  # noqa: S608
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {column} "
            f"TYPE {type_name} USING {column}::{type_name}"
        )


def _refuse_if_any(sql: str, message: str) -> None:
    count = op.get_bind().execute(sa.text(sql)).scalar_one()
    if count:
        raise RuntimeError(f"{message} ({count} row(s)); migrate them first.")


def upgrade() -> None:
    _refuse_if_any(
        "SELECT count(*) FROM properties WHERE property_type = 'commercial'",
        "Commercial properties exist and commercial is being removed",
    )
    _replace_enum(
        "property_type",
        ["single_family", "multi_family", "condo", "student_house"],
        [("properties", "property_type", "property_type")],
    )
    op.add_column("properties", sa.Column("shared_bathrooms", sa.Numeric(), nullable=True))

    _replace_enum(
        "unit_status",
        ["available", "unavailable"],
        [
            (
                "units",
                "status",
                "CASE WHEN status = 'unavailable' THEN 'unavailable' ELSE 'available' END",
            )
        ],
    )
    op.add_column(
        "units",
        sa.Column("capacity", sa.SmallInteger(), nullable=False, server_default="1"),
    )
    op.create_check_constraint("ck_units_capacity_range", "units", "capacity BETWEEN 1 AND 10")

    op.add_column("leases", sa.Column("place", sa.SmallInteger(), nullable=True))
    # Every existing unit had capacity 1, so every active lease holds place 1.
    op.execute("UPDATE leases SET place = 1 WHERE status = 'active'")
    op.create_check_constraint("ck_leases_place_positive", "leases", "place >= 1")
    op.create_check_constraint(
        "ck_leases_active_has_place", "leases", "status <> 'active' OR place IS NOT NULL"
    )
    op.drop_constraint("exclude_overlapping_active_leases", "leases")
    op.execute(
        "ALTER TABLE leases ADD CONSTRAINT exclude_overlapping_active_leases "
        "EXCLUDE USING gist (unit_id WITH =, place WITH =, "
        "daterange(start_date, end_date, '[)') WITH &&) WHERE (status = 'active')"
    )


def downgrade() -> None:
    _refuse_if_any(
        "SELECT count(*) FROM properties WHERE property_type = 'student_house'",
        "Student houses exist and the old schema has no student_house type",
    )
    _refuse_if_any(
        "SELECT count(*) FROM leases WHERE status = 'active' AND place > 1",
        "Units hold more than one active lease at a time (shared rooms)",
    )
    op.drop_constraint("exclude_overlapping_active_leases", "leases")
    op.execute(
        "ALTER TABLE leases ADD CONSTRAINT exclude_overlapping_active_leases "
        "EXCLUDE USING gist (unit_id WITH =, "
        "daterange(start_date, end_date, '[)') WITH &&) WHERE (status = 'active')"
    )
    op.drop_constraint("ck_leases_active_has_place", "leases", type_="check")
    op.drop_constraint("ck_leases_place_positive", "leases", type_="check")
    op.drop_column("leases", "place")

    op.drop_constraint("ck_units_capacity_range", "units", type_="check")
    op.drop_column("units", "capacity")
    # Restore the old manual occupied/vacant flag from today's active leases.
    _replace_enum(
        "unit_status",
        ["vacant", "occupied", "unavailable"],
        [
            (
                "units",
                "status",
                "CASE WHEN status = 'unavailable' THEN 'unavailable' "
                "WHEN EXISTS (SELECT 1 FROM leases l WHERE l.unit_id = units.id "
                "AND l.status = 'active' AND l.start_date <= current_date "
                "AND l.end_date > current_date) THEN 'occupied' ELSE 'vacant' END",
            )
        ],
    )

    op.drop_column("properties", "shared_bathrooms")
    _replace_enum(
        "property_type",
        ["single_family", "multi_family", "condo", "commercial"],
        [("properties", "property_type", "property_type")],
    )
