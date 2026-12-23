import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, BigIntPK, TimestampMixin, utcnow


def _enum(cls: type[enum.Enum], name: str, length: int = 20) -> Enum:
    return Enum(cls, native_enum=False, create_constraint=True, name=name, length=length)


class AvailabilityStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class ApprovalStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class AssignmentStatus(str, enum.Enum):
    PENDING = "PENDING"        # admin assigned this rescuer; waiting for them to confirm
    NOTIFIED = "NOTIFIED"      # nearby request sent; rescuer may accept or reject
    ACCEPTED = "ACCEPTED"      # this rescuer has the case
    REJECTED = "REJECTED"      # rescuer declined
    EXPIRED = "EXPIRED"        # closed without a response: someone else took it, admin assigned, or case closed
    CANCELLED = "CANCELLED"    # rescuer withdrew after accepting, or admin reassigned
    COMPLETED = "COMPLETED"    # rescue finished (RESCUED or UNABLE_TO_RESCUE)


OPEN_REQUEST_STATUSES = (AssignmentStatus.NOTIFIED, AssignmentStatus.PENDING)


class RescuerProfile(TimestampMixin, Base):
    __tablename__ = "rescuer_profiles"
    __table_args__ = (
        Index("ix_rescuer_profiles_approval_availability", "approval_status", "availability_status"),
        Index("ix_rescuer_profiles_lat_lng", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    experience: Mapped[str | None] = mapped_column(Text, nullable=True)
    # List of AnimalType values, e.g. ["DOG", "CAT"].
    supported_animal_types: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_location_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    availability_status: Mapped[AvailabilityStatus] = mapped_column(
        _enum(AvailabilityStatus, "ck_rescuer_profiles_availability"),
        nullable=False, default=AvailabilityStatus.UNAVAILABLE,
    )
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        _enum(ApprovalStatus, "ck_rescuer_profiles_approval"), nullable=False, default=ApprovalStatus.PENDING
    )
    rejection_note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    user = relationship("User", lazy="joined")


class EmergencyAssignment(Base):
    """One row per rescuer request or admin assignment: the full history is kept."""

    __tablename__ = "emergency_assignments"
    __table_args__ = (
        UniqueConstraint("emergency_report_id", "rescuer_id", "assignment_round",
                         name="uq_emergency_assignments_report_rescuer_round"),
        Index("ix_emergency_assignments_rescuer_status", "rescuer_id", "assignment_status"),
        Index("ix_emergency_assignments_report_status", "emergency_report_id", "assignment_status"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    emergency_report_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("emergency_reports.id", ondelete="CASCADE"), nullable=False
    )
    rescuer_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assignment_status: Mapped[AssignmentStatus] = mapped_column(
        _enum(AssignmentStatus, "ck_emergency_assignments_status"), nullable=False
    )
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    assignment_round: Mapped[int] = mapped_column(Integer, nullable=False)
    assigned_by_admin_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notified_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    report = relationship("EmergencyReport", back_populates="assignments", lazy="joined")
    rescuer = relationship("User", foreign_keys=[rescuer_id], lazy="joined")
