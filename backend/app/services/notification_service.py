"""In-app notifications. The helpers add rows to the caller's session and do not commit, so a
notification is saved in the same transaction as the change it reports."""
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound
from app.models.notification import Notification, NotificationType
from app.models.user import AccountStatus, User, UserRole
from app.schemas.common import PageParams


def notify(
    db: Session,
    user_id: int,
    ntype: NotificationType,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
) -> Notification:
    n = Notification(
        user_id=user_id,
        notification_type=ntype.value,
        title=title[:150],
        message=message[:500],
        related_entity_type=entity_type,
        related_entity_id=entity_id,
    )
    db.add(n)
    return n


def notify_admins(
    db: Session,
    ntype: NotificationType,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    exclude_user_id: int | None = None,
) -> int:
    admin_ids = db.scalars(
        select(User.id).where(User.role == UserRole.ADMIN, User.account_status == AccountStatus.ACTIVE)
    ).all()
    count = 0
    for admin_id in admin_ids:
        if admin_id != exclude_user_id:
            notify(db, admin_id, ntype, title, message, entity_type, entity_id)
            count += 1
    return count


def list_for_user(
    db: Session, user: User, params: PageParams, unread_only: bool = False
) -> tuple[list[Notification], int]:
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(params.offset).limit(params.page_size)
    ).all()
    return list(items), total


def unread_count(db: Session, user: User) -> int:
    return db.scalar(
        select(func.count()).select_from(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
    ) or 0


def mark_read(db: Session, user: User, notification_id: int) -> Notification:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise NotFound("Notification")
    if not n.is_read:
        n.is_read = True
        db.commit()
    return n


def mark_all_read(db: Session, user: User) -> int:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return result.rowcount or 0
