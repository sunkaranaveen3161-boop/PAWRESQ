"""lost & found reports and photo matches

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-21
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLE = dict(mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")
_ANIMALS = ("DOG", "CAT", "COW", "BIRD", "GOAT", "SHEEP", "OTHER")


def _enum(name: str, values: tuple[str, ...], length: int = 20) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=length)


def upgrade() -> None:
    op.create_table(
        "lost_found_reports",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("report_code", sa.String(20), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("report_type", _enum("ck_lost_found_report_type", ("LOST", "FOUND")), nullable=False),
        sa.Column("animal_type", _enum("ck_lost_found_animal_type", _ANIMALS), nullable=False),
        sa.Column("animal_name", sa.String(100), nullable=True),
        sa.Column("breed", sa.String(100), nullable=True),
        sa.Column("colour", sa.String(100), nullable=True),
        sa.Column("identifying_marks", sa.String(500), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("location_description", sa.String(255), nullable=False),
        sa.Column("incident_date", sa.Date(), nullable=False),
        sa.Column("contact_details", sa.String(255), nullable=True),
        sa.Column("status", _enum("ck_lost_found_status", ("ACTIVE", "REUNITED", "RESOLVED")), nullable=False),
        sa.Column("matching_status", _enum("ck_lost_found_matching_status",
                                           ("PENDING", "DONE", "FAILED", "NOT_SUPPORTED", "DISABLED")),
                  nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("report_code", name="uq_lost_found_reports_report_code"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT", name="fk_lost_found_reports_user_id"),
        **_TABLE,
    )
    op.create_index("ix_lost_found_type_status_animal", "lost_found_reports", ["report_type", "status", "animal_type"])
    op.create_index("ix_lost_found_user_created", "lost_found_reports", ["user_id", "created_at"])
    op.create_index("ix_lost_found_lat_lng", "lost_found_reports", ["latitude", "longitude"])

    op.create_table(
        "lost_found_matches",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("lost_report_id", sa.BigInteger(), nullable=False),
        sa.Column("found_report_id", sa.BigInteger(), nullable=False),
        sa.Column("image_score", sa.Float(), nullable=False),
        sa.Column("final_score", sa.Float(), nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=False),
        sa.Column("notified_at", sa.DateTime(), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lost_report_id", "found_report_id", name="uq_lost_found_matches_pair"),
        sa.ForeignKeyConstraint(["lost_report_id"], ["lost_found_reports.id"], ondelete="CASCADE",
                                name="fk_lost_found_matches_lost_report_id"),
        sa.ForeignKeyConstraint(["found_report_id"], ["lost_found_reports.id"], ondelete="CASCADE",
                                name="fk_lost_found_matches_found_report_id"),
        **_TABLE,
    )
    op.create_index("ix_lost_found_matches_found", "lost_found_matches", ["found_report_id"])

    op.add_column("uploads", sa.Column("lost_found_report_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_uploads_lost_found_report_id", "uploads", "lost_found_reports",
                          ["lost_found_report_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_uploads_lost_found_report_id", "uploads", ["lost_found_report_id"])


def downgrade() -> None:
    # MySQL won't drop an index a foreign key still needs: FK first, then index, then column.
    op.drop_constraint("fk_uploads_lost_found_report_id", "uploads", type_="foreignkey")
    op.drop_index("ix_uploads_lost_found_report_id", table_name="uploads")
    op.drop_column("uploads", "lost_found_report_id")
    op.drop_table("lost_found_matches")
    op.drop_table("lost_found_reports")
