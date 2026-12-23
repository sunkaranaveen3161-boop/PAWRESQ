"""Admin dashboard numbers. Counts only: no personal animal records (spec privacy rule)."""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models.emergency import EmergencyReport, EmergencyStatus
from app.models.lost_found import (
    LostFoundMatch,
    LostFoundReport,
    LostFoundStatus,
    LostFoundType,
)
from app.models.rescuer import ApprovalStatus, AvailabilityStatus, RescuerProfile
from app.models.user import AccountStatus, User, UserRole
from app.schemas.stats import AdminStats
from app.services.emergency_status import OPEN_STATUSES


def _grouped(db: Session, column, enum_cls, *where) -> dict[str, int]:
    rows = dict(db.execute(select(column, func.count()).where(*where).group_by(column)).all())
    return {e.value: rows.get(e, 0) for e in enum_cls}


def admin_stats(db: Session) -> AdminStats:
    now = utcnow()
    by_status = _grouped(db, EmergencyReport.status, EmergencyStatus)
    lf = {(t, st): n for t, st, n in db.execute(
        select(LostFoundReport.report_type, LostFoundReport.status, func.count())
        .group_by(LostFoundReport.report_type, LostFoundReport.status)).all()}

    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    return AdminStats(
        generated_at=now,
        users={
            "total": count(User),
            "by_role": _grouped(db, User.role, UserRole),
            "inactive": count(User, User.account_status == AccountStatus.INACTIVE),
            "new_last_7_days": count(User, User.created_at >= now - timedelta(days=7)),
        },
        rescuers={
            "by_approval": _grouped(db, RescuerProfile.approval_status, ApprovalStatus),
            "available_now": count(RescuerProfile, RescuerProfile.approval_status == ApprovalStatus.APPROVED,
                                   RescuerProfile.availability_status == AvailabilityStatus.AVAILABLE),
        },
        emergencies={
            "total": sum(by_status.values()),
            "open": sum(n for st, n in by_status.items() if EmergencyStatus(st) in OPEN_STATUSES),
            "needs_admin": by_status[EmergencyStatus.UNDER_REVIEW.value],
            "by_status": by_status,
            "last_24_hours": count(EmergencyReport, EmergencyReport.created_at >= now - timedelta(days=1)),
            "last_7_days": count(EmergencyReport, EmergencyReport.created_at >= now - timedelta(days=7)),
        },
        lost_found={
            "active_lost": lf.get((LostFoundType.LOST, LostFoundStatus.ACTIVE), 0),
            "active_found": lf.get((LostFoundType.FOUND, LostFoundStatus.ACTIVE), 0),
            "reunited": sum(n for (_, st), n in lf.items() if st == LostFoundStatus.REUNITED),
            "resolved": sum(n for (_, st), n in lf.items() if st == LostFoundStatus.RESOLVED),
            "matches_suggested": count(LostFoundMatch),
        },
    )
