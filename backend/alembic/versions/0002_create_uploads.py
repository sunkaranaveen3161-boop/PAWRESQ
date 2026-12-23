"""create uploads table

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "uploads",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("owner_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "purpose",
            sa.Enum("EMERGENCY_IMAGE", "LOST_FOUND_IMAGE", "RESCUE_COMPLETION_IMAGE", "ANIMAL_PHOTO",
                    "ANIMAL_DOCUMENT", name="upload_purpose", native_enum=False,
                    create_constraint=True, length=30),
            nullable=False,
        ),
        sa.Column("storage_key", sa.String(255), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column(
            "document_type",
            sa.Enum("VACCINATION_CERTIFICATE", "PRESCRIPTION", "MEDICAL_REPORT", "VET_VISIT_DOCUMENT",
                    "OTHER", name="document_type", native_enum=False, create_constraint=True, length=30),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.Enum("PENDING", "CONFIRMED", name="upload_status", native_enum=False,
                    create_constraint=True, length=20),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE",
                                name="fk_uploads_owner_user_id"),
        sa.UniqueConstraint("storage_key", name="uq_uploads_storage_key"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_uploads_owner_status", "uploads", ["owner_user_id", "status"])
    op.create_index("ix_uploads_status_created", "uploads", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_uploads_status_created", table_name="uploads")
    op.drop_index("ix_uploads_owner_status", table_name="uploads")
    op.drop_table("uploads")
