"""Personal animal records (spec Module 5): profiles, user-entered health records, reminders.
Photos and documents are rows in `uploads` linked by animal_profile_id (and optionally
health_record_id). Everything here is private to the owner; admins have no access."""
import enum
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, BigIntPK, TimestampMixin
from app.models.emergency import AnimalType


def _enum(cls: type[enum.Enum], name: str, length: int = 20) -> Enum:
    return Enum(cls, native_enum=False, create_constraint=True, name=name, length=length)


class Gender(str, enum.Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    UNKNOWN = "UNKNOWN"


class HealthRecordType(str, enum.Enum):
    VACCINATION = "VACCINATION"
    DEWORMING = "DEWORMING"
    ILLNESS = "ILLNESS"
    TREATMENT = "TREATMENT"
    MEDICATION = "MEDICATION"
    VETERINARY_VISIT = "VETERINARY_VISIT"
    CHECKUP = "CHECKUP"
    OTHER = "OTHER"


class ReminderType(str, enum.Enum):
    VACCINATION = "VACCINATION"
    DEWORMING = "DEWORMING"
    CHECKUP = "CHECKUP"
    FOLLOW_UP = "FOLLOW_UP"
    CUSTOM = "CUSTOM"


class ReminderStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"  # waiting for remind_at
    SENT = "SENT"            # in-app notification sent
    DONE = "DONE"            # owner marked it done


class AnimalProfile(TimestampMixin, Base):
    __tablename__ = "animal_profiles"
    __table_args__ = (Index("ix_animal_profiles_owner_name", "owner_user_id", "animal_name"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    animal_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    owner_user_id: Mapped[int] = mapped_column(BigIntPK, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    animal_name: Mapped[str] = mapped_column(String(100), nullable=False)
    animal_type: Mapped[AnimalType] = mapped_column(_enum(AnimalType, "ck_animal_profiles_animal_type"), nullable=False)
    breed: Mapped[str | None] = mapped_column(String(100), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    estimated_age: Mapped[str | None] = mapped_column(String(50), nullable=True)  # when DOB is unknown
    gender: Mapped[Gender] = mapped_column(_enum(Gender, "ck_animal_profiles_gender"), nullable=False,
                                           default=Gender.UNKNOWN)
    colour: Mapped[str | None] = mapped_column(String(100), nullable=True)
    identifying_marks: Mapped[str | None] = mapped_column(String(500), nullable=True)
    general_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # One of the animal's own ANIMAL_PHOTO uploads. uploads also points back here, hence use_alter.
    profile_photo_upload_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("uploads.id", ondelete="SET NULL", use_alter=True,
                             name="fk_animal_profiles_profile_photo"), nullable=True
    )

    profile_photo = relationship("Upload", foreign_keys=[profile_photo_upload_id], lazy="joined",
                                 post_update=True)
    files = relationship("Upload", foreign_keys="Upload.animal_profile_id", back_populates="animal_profile",
                         order_by="Upload.id")
    health_records = relationship("AnimalHealthRecord", back_populates="animal", cascade="all, delete-orphan")
    reminders = relationship("HealthReminder", back_populates="animal", cascade="all, delete-orphan")


class AnimalHealthRecord(TimestampMixin, Base):
    """Entered by the owner: not a diagnosis and not a verified veterinary record."""

    __tablename__ = "animal_health_records"
    __table_args__ = (Index("ix_animal_health_records_animal_date", "animal_profile_id", "record_date"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    animal_profile_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("animal_profiles.id", ondelete="CASCADE"), nullable=False
    )
    record_type: Mapped[HealthRecordType] = mapped_column(
        _enum(HealthRecordType, "ck_animal_health_records_type"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)  # e.g. "Rabies vaccine", "Fever"
    description: Mapped[str | None] = mapped_column(Text, nullable=True)  # vet, dose, medicine, notes
    record_date: Mapped[date] = mapped_column(Date, nullable=False)
    next_reminder_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # next dose / follow-up

    animal = relationship("AnimalProfile", back_populates="health_records")
    documents = relationship("Upload", foreign_keys="Upload.health_record_id", back_populates="health_record",
                             order_by="Upload.id")
    reminder = relationship("HealthReminder", back_populates="health_record", uselist=False)


class HealthReminder(TimestampMixin, Base):
    """In-app reminder. Either created directly (custom) or kept in step with a health record's
    next_reminder_date (health_record_id set, one per record)."""

    __tablename__ = "health_reminders"
    __table_args__ = (
        Index("ix_health_reminders_status_remind_at", "status", "remind_at"),
        Index("ix_health_reminders_animal_due", "animal_profile_id", "due_date"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    animal_profile_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("animal_profiles.id", ondelete="CASCADE"), nullable=False
    )
    health_record_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("animal_health_records.id", ondelete="CASCADE"), nullable=True, unique=True
    )
    reminder_type: Mapped[ReminderType] = mapped_column(_enum(ReminderType, "ck_health_reminders_type"),
                                                        nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    remind_days_before: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    remind_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # UTC, computed
    status: Mapped[ReminderStatus] = mapped_column(_enum(ReminderStatus, "ck_health_reminders_status"),
                                                   nullable=False, default=ReminderStatus.SCHEDULED)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    animal = relationship("AnimalProfile", back_populates="reminders", lazy="joined")
    health_record = relationship("AnimalHealthRecord", back_populates="reminder")
