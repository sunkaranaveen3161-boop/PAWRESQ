"""rescuer profiles and emergency assignments

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-21
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLE = dict(mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")


def _enum(name: str, values: tuple[str, ...], length: int = 20) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=length)


def upgrade() -> None:
    op.create_table(
        "rescuer_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("experience", sa.Text(), nullable=True),
        sa.Column("supported_animal_types", sa.JSON(), nullable=False),
        sa.Column("address", sa.String(255), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("last_location_updated_at", sa.DateTime(), nullable=True),
        sa.Column("availability_status", _enum("ck_rescuer_profiles_availability", ("AVAILABLE", "UNAVAILABLE")),
                  nullable=False),
        sa.Column("approval_status", _enum("ck_rescuer_profiles_approval", ("PENDING", "APPROVED", "REJECTED")),
                  nullable=False),
        sa.Column("rejection_note", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_rescuer_profiles_user_id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name="fk_rescuer_profiles_user_id"),
        **_TABLE,
    )
    op.create_index("ix_rescuer_profiles_approval_availability", "rescuer_profiles",
                    ["approval_status", "availability_status"])
    op.create_index("ix_rescuer_profiles_lat_lng", "rescuer_profiles", ["latitude", "longitude"])

    op.create_table(
        "emergency_assignments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("emergency_report_id", sa.BigInteger(), nullable=False),
        sa.Column("rescuer_id", sa.BigInteger(), nullable=False),
        sa.Column("assignment_status",
                  _enum("ck_emergency_assignments_status", ("PENDING", "NOTIFIED", "ACCEPTED", "REJECTED",
                                                            "EXPIRED", "CANCELLED", "COMPLETED")),
                  nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=True),
        sa.Column("assignment_round", sa.Integer(), nullable=False),
        sa.Column("assigned_by_admin_id", sa.BigInteger(), nullable=True),
        sa.Column("notified_at", sa.DateTime(), nullable=False),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(), nullable=True),
        sa.Column("rejection_reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("emergency_report_id", "rescuer_id", "assignment_round",
                            name="uq_emergency_assignments_report_rescuer_round"),
        sa.ForeignKeyConstraint(["emergency_report_id"], ["emergency_reports.id"], ondelete="CASCADE",
                                name="fk_emergency_assignments_report_id"),
        sa.ForeignKeyConstraint(["rescuer_id"], ["users.id"], ondelete="CASCADE",
                                name="fk_emergency_assignments_rescuer_id"),
        sa.ForeignKeyConstraint(["assigned_by_admin_id"], ["users.id"], ondelete="SET NULL",
                                name="fk_emergency_assignments_admin_id"),
        **_TABLE,
    )
    op.create_index("ix_emergency_assignments_rescuer_status", "emergency_assignments",
                    ["rescuer_id", "assignment_status"])
    op.create_index("ix_emergency_assignments_report_status", "emergency_assignments",
                    ["emergency_report_id", "assignment_status"])


def downgrade() -> None:
    # Dropping a table drops its indexes and foreign keys with it.
    op.drop_table("emergency_assignments")
    op.drop_table("rescuer_profiles")
