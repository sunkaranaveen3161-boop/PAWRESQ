"""emergency reports, status history, notifications; link uploads to emergency reports

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-21
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLE = dict(mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")

STATUSES = ("SUBMITTED", "AWAITING_RESCUER", "UNDER_REVIEW", "ASSIGNED", "ACCEPTED", "ON_THE_WAY",
            "RESCUED", "UNABLE_TO_RESCUE", "CLOSED")


def _enum(name: str, values: tuple[str, ...], length: int = 30) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=length)


def upgrade() -> None:
    op.create_table(
        "emergency_reports",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("report_code", sa.String(20), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("animal_type", _enum("ck_emergency_reports_animal_type", ("DOG", "CAT", "COW", "BIRD", "GOAT", "SHEEP", "OTHER"), 20),
                  nullable=False),
        sa.Column("emergency_type", _enum("ck_emergency_reports_emergency_type", ("INJURED", "ACCIDENT", "SICK", "TRAPPED", "ABANDONED",
                                                             "IN_DANGER", "OTHER"), 20), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("address", sa.String(255), nullable=False),
        sa.Column("contact_phone", sa.String(20), nullable=True),
        sa.Column("ai_description", sa.Text(), nullable=True),
        sa.Column("ai_description_status",
                  _enum("ck_emergency_reports_ai_status", ("PENDING", "DONE", "UNCLEAR", "FAILED", "DISABLED"), 20),
                  nullable=False),
        sa.Column("status", _enum("ck_emergency_reports_status", STATUSES), nullable=False),
        sa.Column("assigned_rescuer_id", sa.BigInteger(), nullable=True),
        sa.Column("notify_round", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_notified_at", sa.DateTime(), nullable=True),
        sa.Column("admin_alerted_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("report_code", name="uq_emergency_reports_report_code"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT",
                                name="fk_emergency_reports_user_id"),
        sa.ForeignKeyConstraint(["assigned_rescuer_id"], ["users.id"], ondelete="SET NULL",
                                name="fk_emergency_reports_assigned_rescuer_id"),
        **_TABLE,
    )
    op.create_index("ix_emergency_reports_status_created", "emergency_reports", ["status", "created_at"])
    op.create_index("ix_emergency_reports_user_created", "emergency_reports", ["user_id", "created_at"])
    op.create_index("ix_emergency_reports_assigned_rescuer_id", "emergency_reports", ["assigned_rescuer_id"])

    op.create_table(
        "emergency_status_history",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("emergency_report_id", sa.BigInteger(), nullable=False),
        sa.Column("from_status", _enum("ck_status_history_from_status", STATUSES), nullable=True),
        sa.Column("to_status", _enum("ck_status_history_to_status", STATUSES), nullable=False),
        sa.Column("changed_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("note", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["emergency_report_id"], ["emergency_reports.id"], ondelete="CASCADE",
                                name="fk_emergency_status_history_report_id"),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], ondelete="SET NULL",
                                name="fk_emergency_status_history_changed_by"),
        **_TABLE,
    )
    op.create_index("ix_emergency_status_history_emergency_report_id", "emergency_status_history",
                    ["emergency_report_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("notification_type", sa.String(40), nullable=False),
        sa.Column("related_entity_type", sa.String(40), nullable=True),
        sa.Column("related_entity_id", sa.BigInteger(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE",
                                name="fk_notifications_user_id"),
        **_TABLE,
    )
    op.create_index("ix_notifications_user_read_created", "notifications", ["user_id", "is_read", "created_at"])

    op.add_column("uploads", sa.Column("emergency_report_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_uploads_emergency_report_id", "uploads", "emergency_reports",
                          ["emergency_report_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_uploads_emergency_report_id", "uploads", ["emergency_report_id"])


def downgrade() -> None:
    # MySQL won't drop an index a foreign key still uses, so drop the foreign key first; whole
    # tables are dropped directly (their indexes and keys go with them).
    op.drop_constraint("fk_uploads_emergency_report_id", "uploads", type_="foreignkey")
    op.drop_index("ix_uploads_emergency_report_id", table_name="uploads")
    op.drop_column("uploads", "emergency_report_id")
    op.drop_table("notifications")
    op.drop_table("emergency_status_history")
    op.drop_table("emergency_reports")
