import enum
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, BigIntPK, TimestampMixin, utcnow
from app.models.emergency import AnimalType


def _enum(cls: type[enum.Enum], name: str, length: int = 20) -> Enum:
    return Enum(cls, native_enum=False, create_constraint=True, name=name, length=length)


class LostFoundType(str, enum.Enum):
    LOST = "LOST"
    FOUND = "FOUND"


class LostFoundStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    REUNITED = "REUNITED"    # owner confirmed the animal is back
    RESOLVED = "RESOLVED"    # closed for another reason (found elsewhere, handed to a shelter, spam)


class MatchingStatus(str, enum.Enum):
    """Image matching state of a report (CLIP embeddings in ChromaDB)."""

    PENDING = "PENDING"            # queued
    DONE = "DONE"                  # photos indexed and matches searched
    FAILED = "FAILED"              # model or index error; can be retried
    NOT_SUPPORTED = "NOT_SUPPORTED"  # animal type not covered by image matching (dogs and cats only)
    DISABLED = "DISABLED"          # image matching switched off (IMAGE_MATCHING_ENABLED=false)


class LostFoundReport(TimestampMixin, Base):
    __tablename__ = "lost_found_reports"
    __table_args__ = (
        Index("ix_lost_found_type_status_animal", "report_type", "status", "animal_type"),
        Index("ix_lost_found_user_created", "user_id", "created_at"),
        Index("ix_lost_found_lat_lng", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    report_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    user_id: Mapped[int] = mapped_column(BigIntPK, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    report_type: Mapped[LostFoundType] = mapped_column(_enum(LostFoundType, "ck_lost_found_report_type"), nullable=False)
    animal_type: Mapped[AnimalType] = mapped_column(_enum(AnimalType, "ck_lost_found_animal_type"), nullable=False)
    animal_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    breed: Mapped[str | None] = mapped_column(String(100), nullable=True)
    colour: Mapped[str | None] = mapped_column(String(100), nullable=True)
    identifying_marks: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location_description: Mapped[str] = mapped_column(String(255), nullable=False)
    incident_date: Mapped[date] = mapped_column(Date, nullable=False)
    contact_details: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[LostFoundStatus] = mapped_column(
        _enum(LostFoundStatus, "ck_lost_found_status"), nullable=False, default=LostFoundStatus.ACTIVE
    )
    matching_status: Mapped[MatchingStatus] = mapped_column(
        _enum(MatchingStatus, "ck_lost_found_matching_status"), nullable=False, default=MatchingStatus.PENDING
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    owner = relationship("User", lazy="joined")
    images = relationship("Upload", back_populates="lost_found_report", order_by="Upload.id", lazy="selectin")


class LostFoundMatch(Base):
    """A LOST/FOUND pair whose photos look alike. Stored so users are told once per pair and
    can dismiss it. Scores are hints, never proof of identity."""

    __tablename__ = "lost_found_matches"
    __table_args__ = (
        UniqueConstraint("lost_report_id", "found_report_id", name="uq_lost_found_matches_pair"),
        Index("ix_lost_found_matches_found", "found_report_id"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    lost_report_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("lost_found_reports.id", ondelete="CASCADE"), nullable=False
    )
    found_report_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("lost_found_reports.id", ondelete="CASCADE"), nullable=False
    )
    image_score: Mapped[float] = mapped_column(Float, nullable=False)
    final_score: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Set when the LOST report's owner says "not a match"; it is then hidden and not re-suggested.
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    lost_report = relationship("LostFoundReport", foreign_keys=[lost_report_id], lazy="joined")
    found_report = relationship("LostFoundReport", foreign_keys=[found_report_id], lazy="joined")
