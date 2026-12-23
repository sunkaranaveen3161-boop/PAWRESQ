from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    message: str
    notification_type: str
    related_entity_type: str | None
    related_entity_id: int | None
    is_read: bool
    created_at: datetime


class UnreadCount(BaseModel):
    unread: int
