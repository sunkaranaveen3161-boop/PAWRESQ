import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, BigIntPK, utcnow


class UploadPurpose(str, enum.Enum):
    EMERGENCY_IMAGE = "EMERGENCY_IMAGE"
    LOST_FOUND_IMAGE = "LOST_FOUND_IMAGE"
    RESCUE_COMPLETION_IMAGE = "RESCUE_COMPLETION_IMAGE"
    ANIMAL_PHOTO = "ANIMAL_PHOTO"
    ANIMAL_DOCUMENT = "ANIMAL_DOCUMENT"


class UploadStatus(str, enum.Enum):
    PENDING = "PENDING"      # link issued, file not yet verified
    CONFIRMED = "CONFIRMED"  # file exists and passed size/type checks


class DocumentType(str, enum.Enum):
    VACCINATION_CERTIFICATE = "VACCINATION_CERTIFICATE"
    PRESCRIPTION = "PRESCRIPTION"
    MEDICAL_REPORT = "MEDICAL_REPORT"
    VET_VISIT_DOCUMENT = "VET_VISIT_DOCUMENT"
    OTHER = "OTHER"


class Upload(Base):
    """One stored file (image or document). The file itself lives in S3/local storage;
    this row keeps its key and metadata. Links to emergency reports, lost-found reports and
    animal profiles are added by later migrations when those tables exist."""

    __tablename__ = "uploads"
    __table_args__ = (
        Index("ix_uploads_owner_status", "owner_user_id", "status"),
        Index("ix_uploads_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    owner_user_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[UploadPurpose] = mapped_column(
        Enum(UploadPurpose, native_enum=False, create_constraint=True, name="upload_purpose", length=30),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    document_type: Mapped[DocumentType | None] = mapped_column(
        Enum(DocumentType, native_enum=False, create_constraint=True, name="document_type", length=30),
        nullable=True,
    )
    status: Mapped[UploadStatus] = mapped_column(
        Enum(UploadStatus, native_enum=False, create_constraint=True, name="upload_status", length=20),
        nullable=False,
        default=UploadStatus.PENDING,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Link to what the file belongs to (set when the report or animal record is created).
    emergency_report_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("emergency_reports.id", ondelete="CASCADE"), nullable=True, index=True
    )
    emergency_report = relationship("EmergencyReport", back_populates="images")
    lost_found_report_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("lost_found_reports.id", ondelete="CASCADE"), nullable=True, index=True
    )
    lost_found_report = relationship("LostFoundReport", back_populates="images")
    # Private animal files (ANIMAL_PHOTO / ANIMAL_DOCUMENT), optionally tied to one health record.
    animal_profile_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("animal_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    animal_profile = relationship("AnimalProfile", foreign_keys=[animal_profile_id], back_populates="files")
    health_record_id: Mapped[int | None] = mapped_column(
        BigIntPK, ForeignKey("animal_health_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    health_record = relationship("AnimalHealthRecord", back_populates="documents")
