import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, BigIntPK, utcnow


class NotificationType(str, enum.Enum):
    """Stored as a plain string so new types need no migration."""

    EMERGENCY_SUBMITTED = "EMERGENCY_SUBMITTED"        # to the reporter
    NEW_EMERGENCY = "NEW_EMERGENCY"                    # to admins
    EMERGENCY_UPDATED = "EMERGENCY_UPDATED"            # to admins (reporter edited details)
    EMERGENCY_STATUS_CHANGED = "EMERGENCY_STATUS_CHANGED"
    EMERGENCY_CLOSED = "EMERGENCY_CLOSED"
    RESCUE_REQUEST = "RESCUE_REQUEST"                  # to a nearby rescuer
    REQUEST_CLOSED = "REQUEST_CLOSED"                  # to rescuers whose request is no longer open
    EMERGENCY_ACCEPTED = "EMERGENCY_ACCEPTED"          # to reporter and admins
    EMERGENCY_UNDER_REVIEW = "EMERGENCY_UNDER_REVIEW"  # to admins (and the reporter)
    RESCUE_ASSIGNED = "RESCUE_ASSIGNED"                # admin assigned a rescuer
    ASSIGNMENT_CANCELLED = "ASSIGNMENT_CANCELLED"
    RESCUER_APPLICATION = "RESCUER_APPLICATION"        # to admins
    RESCUER_APPROVAL = "RESCUER_APPROVAL"              # to the rescuer
    LOST_FOUND_MATCH = "LOST_FOUND_MATCH"              # possible match for a lost/found report
    LOST_FOUND_REUNITED = "LOST_FOUND_REUNITED"        # the owner confirmed a match
    HEALTH_REMINDER = "HEALTH_REMINDER"                # a health reminder is due


class Notification(Base):
    """In-app notification. Apps poll /notifications/unread-count; the related entity is
    always re-read from the API (notifications are never the source of truth)."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    notification_type: Mapped[str] = mapped_column(String(40), nullable=False)
    related_entity_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    related_entity_id: Mapped[int | None] = mapped_column(BigIntPK, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
