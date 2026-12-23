from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.connection import get_db
from app.models.user import AccountStatus, User, UserRole
from app.schemas.common import Page, PageParams
from app.schemas.stats import AdminStats
from app.schemas.user import UserOut, UserStatusUpdate
from app.services import stats_service, user_service

router = APIRouter(prefix="/admin/users", tags=["Admin: Users"])


@router.get("", response_model=Page[UserOut])
def list_users(
    role: UserRole | None = None,
    status: AccountStatus | None = None,
    search: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    items, total = user_service.list_users(db, params, role=role, status=status, search=search)
    return Page[UserOut](
        items=[UserOut.model_validate(u) for u in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.put("/{user_id}/status", response_model=UserOut)
def set_user_status(
    user_id: int,
    data: UserStatusUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return user_service.set_account_status(db, admin, user_id, data.account_status)


stats_router = APIRouter(prefix="/admin", tags=["Admin: Users"])


@stats_router.get("/stats", response_model=AdminStats)
def admin_stats(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Dashboard counts. Personal animal records are not included (they are private)."""
    return stats_service.admin_stats(db)
