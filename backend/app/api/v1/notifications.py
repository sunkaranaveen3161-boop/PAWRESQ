from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.common import Message, Page, PageParams
from app.schemas.notification import NotificationOut, UnreadCount
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=Page[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    items, total = notification_service.list_for_user(db, user, params, unread_only)
    return Page[NotificationOut](
        items=[NotificationOut.model_validate(n) for n in items],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Cheap call for apps to poll (e.g. every 15-30 s while open)."""
    return UnreadCount(unread=notification_service.unread_count(db, user))


@router.put("/read-all", response_model=Message)
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = notification_service.mark_all_read(db, user)
    return Message(message=f"{n} notifications marked as read")


@router.put("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return notification_service.mark_read(db, user, notification_id)
