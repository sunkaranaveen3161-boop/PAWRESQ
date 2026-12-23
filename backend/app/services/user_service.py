from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequest, NotFound
from app.core.security import hash_password, verify_password
from app.models.user import AccountStatus, User, UserRole
from app.schemas.common import PageParams
from app.schemas.user import PasswordChange, UserUpdate


def update_profile(db: Session, user: User, data: UserUpdate) -> User:
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is None:
        raise BadRequest("invalid_name", "Name cannot be empty")
    for field, value in changes.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, data: PasswordChange) -> None:
    if not verify_password(data.current_password, user.password_hash):
        raise BadRequest("wrong_password", "Current password is incorrect")
    if data.current_password == data.new_password:
        raise BadRequest("same_password", "New password must be different")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1  # log out all sessions
    db.commit()


def list_users(
    db: Session,
    params: PageParams,
    role: UserRole | None = None,
    status: AccountStatus | None = None,
    search: str | None = None,
) -> tuple[list[User], int]:
    query = select(User)
    if role is not None:
        query = query.where(User.role == role)
    if status is not None:
        query = query.where(User.account_status == status)
    if search:
        like = f"%{search.strip()}%"
        query = query.where(or_(User.name.ilike(like), User.email.ilike(like)))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(User.created_at.desc(), User.id.desc())
        .offset(params.offset)
        .limit(params.page_size)
    ).all()
    return list(items), total


def set_account_status(db: Session, admin: User, user_id: int, status: AccountStatus) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("User")
    if user.id == admin.id:
        raise BadRequest("cannot_change_self", "Admins cannot change their own account status")
    if user.account_status != status:
        user.account_status = status
        if status == AccountStatus.INACTIVE:
            user.token_version += 1  # kick out existing sessions immediately
        db.commit()
        db.refresh(user)
    return user
