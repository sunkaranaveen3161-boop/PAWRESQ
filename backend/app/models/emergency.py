import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, BigIntPK, TimestampMixin, utcnow


def _enum(cls: type[enum.Enum], name: str, length: int = 30) -> Enum:
    # Stored as VARCHAR + CHECK constraint (portable, easy to extend with a migration).
    return Enum(cls, native_enum=False, create_constraint=True, name=name, length=length)


class AnimalType(str, enum.Enum):
    DOG = "DOG"
    CAT = "CAT"
    COW = "COW"
    BIRD = "BIRD"
    GOAT = "GOAT"
    SHEEP = "SHEEP"
    OTHER = "OTHER"


class EmergencyType(str, enum.Enum):
    INJURED = "INJURED"
    ACCIDENT = "ACCIDENT"
    SICK = "SICK"
    TRAPPED = "TRAPPED"
    ABANDONED = "ABANDONED"
    IN_DANGER = "IN_DANGER"
    OTHER = "OTHER"


class EmergencyStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    AWAITING_RESCUER = "AWAITING_RESCUER"
    UNDER_REVIEW = "UNDER_REVIEW"
    ASSIGNED = "ASSIGNED"
    ACCEPTED = "ACCEPTED"
    ON_THE_WAY = "ON_THE_WAY"
    RESCUED = "RESCUED"
    UNABLE_TO_RESCUE = "UNABLE_TO_RESCUE"
    CLOSED = "CLOSED"


class AIDescriptionStatus(str, enum.Enum):
    PENDING = "PENDING"    # queued, not finished yet
    DONE = "DONE"          # description stored
    UNCLEAR = "UNCLEAR"    # model said the photo is too unclear to describe
    FAILED = "FAILED"      # API error, rate limit, timeout, or no usable photo
    DISABLED = "DISABLED"  # feature switched off or no API key configured


class EmergencyReport(TimestampMixin, Base):
    __tablename__ = "emergency_reports"
    __table_args__ = (
        Index("ix_emergency_reports_status_created", "status", "created_at"),
        Index("ix_emergency_reports_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    report_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    user_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    animal_type: Mapped[AnimalType] = mapped_column(_enum(AnimalType, "ck_emergency_reports_animal_type", 20), nullable=False)
    emergency_type: Mapped[EmergencyType] = mapped_column(
        _enum(EmergencyType, "ck_emergency_reports_emergency_type", 20), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)

    ai_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_description_status: Mapped[AIDescriptionStatus] = mapped_column(
        _enum(AIDescriptionStatus, "ck_emergency_reports_ai_status", 20),
        nullable=False,
        default=AIDescriptionStatus.DISABLED,
    )

    status: Mapped[EmergencyStatus] = mapped_column(
        _enum(EmergencyStatus, "ck_emergency_reports_status"), nullable=False, default=EmergencyStatus.SUBMITTED
    )
    assigned_rescuer_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Used by rescuer coordination (milestone 4).
    notify_round: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    admin_alerted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    reporter = relationship("User", foreign_keys=[user_id], lazy="joined")
    assigned_rescuer = relationship("User", foreign_keys=[assigned_rescuer_id], lazy="joined")
    assignments = relationship(
        "EmergencyAssignment", back_populates="report", order_by="EmergencyAssignment.id",
        lazy="select", cascade="all, delete-orphan",
    )
    images = relationship(
        "Upload", back_populates="emergency_report", order_by="Upload.id", lazy="selectin"
    )
    history = relationship(
        "EmergencyStatusHistory", order_by="EmergencyStatusHistory.id", lazy="selectin",
        cascade="all, delete-orphan",
    )


class EmergencyStatusHistory(Base):
    """Every status change, for audit and the reporter's timeline (spec rule 20)."""

    __tablename__ = "emergency_status_history"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    emergency_report_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("emergency_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[EmergencyStatus | None] = mapped_column(
        _enum(EmergencyStatus, "ck_status_history_from_status"), nullable=True
    )
    to_status: Mapped[EmergencyStatus] = mapped_column(
        _enum(EmergencyStatus, "ck_status_history_to_status"), nullable=False
    )
    # NULL means the system made the change.
    changed_by_user_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
