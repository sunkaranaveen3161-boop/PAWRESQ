"""animal profiles, health records, health reminders

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-21
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLE = dict(mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")
_ANIMALS = ("DOG", "CAT", "COW", "BIRD", "GOAT", "SHEEP", "OTHER")
_RECORD_TYPES = ("VACCINATION", "DEWORMING", "ILLNESS", "TREATMENT", "MEDICATION", "VETERINARY_VISIT",
                 "CHECKUP", "OTHER")


def _enum(name: str, values: tuple[str, ...], length: int = 20) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=length)


def _timestamps() -> list[sa.Column]:
    return [sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False)]


def upgrade() -> None:
    op.create_table(
        "animal_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("animal_code", sa.String(20), nullable=False),
        sa.Column("owner_user_id", sa.BigInteger(), nullable=False),
        sa.Column("animal_name", sa.String(100), nullable=False),
        sa.Column("animal_type", _enum("ck_animal_profiles_animal_type", _ANIMALS), nullable=False),
        sa.Column("breed", sa.String(100), nullable=True),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("estimated_age", sa.String(50), nullable=True),
        sa.Column("gender", _enum("ck_animal_profiles_gender", ("MALE", "FEMALE", "UNKNOWN")), nullable=False),
        sa.Column("colour", sa.String(100), nullable=True),
        sa.Column("identifying_marks", sa.String(500), nullable=True),
        sa.Column("general_notes", sa.Text(), nullable=True),
        sa.Column("profile_photo_upload_id", sa.BigInteger(), nullable=True),  # FK added below
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("animal_code", name="uq_animal_profiles_animal_code"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE",
                                name="fk_animal_profiles_owner_user_id"),
        **_TABLE,
    )
    op.create_index("ix_animal_profiles_owner_name", "animal_profiles", ["owner_user_id", "animal_name"])

    op.create_table(
        "animal_health_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("animal_profile_id", sa.BigInteger(), nullable=False),
        sa.Column("record_type", _enum("ck_animal_health_records_type", _RECORD_TYPES), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("next_reminder_date", sa.Date(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["animal_profile_id"], ["animal_profiles.id"], ondelete="CASCADE",
                                name="fk_animal_health_records_animal_id"),
        **_TABLE,
    )
    op.create_index("ix_animal_health_records_animal_date", "animal_health_records",
                    ["animal_profile_id", "record_date"])

    op.create_table(
        "health_reminders",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("animal_profile_id", sa.BigInteger(), nullable=False),
        sa.Column("health_record_id", sa.BigInteger(), nullable=True),
        sa.Column("reminder_type", _enum("ck_health_reminders_type",
                                         ("VACCINATION", "DEWORMING", "CHECKUP", "FOLLOW_UP", "CUSTOM")),
                  nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("notes", sa.String(1000), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("remind_days_before", sa.Integer(), nullable=False),
        sa.Column("remind_at", sa.DateTime(), nullable=False),
        sa.Column("status", _enum("ck_health_reminders_status", ("SCHEDULED", "SENT", "DONE")), nullable=False),
        sa.Column("notified_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("health_record_id", name="uq_health_reminders_health_record_id"),
        sa.ForeignKeyConstraint(["animal_profile_id"], ["animal_profiles.id"], ondelete="CASCADE",
                                name="fk_health_reminders_animal_id"),
        sa.ForeignKeyConstraint(["health_record_id"], ["animal_health_records.id"], ondelete="CASCADE",
                                name="fk_health_reminders_record_id"),
        **_TABLE,
    )
    op.create_index("ix_health_reminders_status_remind_at", "health_reminders", ["status", "remind_at"])
    op.create_index("ix_health_reminders_animal_due", "health_reminders", ["animal_profile_id", "due_date"])

    op.add_column("uploads", sa.Column("animal_profile_id", sa.BigInteger(), nullable=True))
    op.add_column("uploads", sa.Column("health_record_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_uploads_animal_profile_id", "uploads", "animal_profiles",
                          ["animal_profile_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_uploads_health_record_id", "uploads", "animal_health_records",
                          ["health_record_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_uploads_animal_profile_id", "uploads", ["animal_profile_id"])
    op.create_index("ix_uploads_health_record_id", "uploads", ["health_record_id"])

    # animal_profiles <-> uploads point at each other: this FK can only be added now.
    op.create_foreign_key("fk_animal_profiles_profile_photo", "animal_profiles", "uploads",
                          ["profile_photo_upload_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_animal_profiles_profile_photo", "animal_profiles", type_="foreignkey")
    # MySQL won't drop an index a foreign key still needs: FKs first, then indexes, then columns.
    op.drop_constraint("fk_uploads_health_record_id", "uploads", type_="foreignkey")
    op.drop_constraint("fk_uploads_animal_profile_id", "uploads", type_="foreignkey")
    op.drop_index("ix_uploads_health_record_id", table_name="uploads")
    op.drop_index("ix_uploads_animal_profile_id", table_name="uploads")
    op.drop_column("uploads", "health_record_id")
    op.drop_column("uploads", "animal_profile_id")
    op.drop_table("health_reminders")
    op.drop_table("animal_health_records")
    op.drop_table("animal_profiles")
