"""The emergency status machine (docs/BACKEND_PLAN.md, "Emergency status machine").

Every status change goes through change_status(), which rejects transitions not listed here and
writes a row to emergency_status_history. Who may trigger each transition is checked by the
calling service; this module only knows which moves are legal.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict
from app.database.base import utcnow
from app.models.emergency import EmergencyReport, EmergencyStatusHistory
from app.models.emergency import EmergencyStatus as S

OPEN_STATUSES = frozenset(s for s in S if s != S.CLOSED)
# Before any rescuer has taken the case: the reporter may still edit or withdraw the report.
UNASSIGNED_STATUSES = frozenset({S.SUBMITTED, S.AWAITING_RESCUER, S.UNDER_REVIEW})

ALLOWED: dict[S, frozenset[S]] = {
    S.SUBMITTED: frozenset({S.AWAITING_RESCUER, S.CLOSED}),
    S.AWAITING_RESCUER: frozenset({S.UNDER_REVIEW, S.ACCEPTED, S.ASSIGNED, S.CLOSED}),
    S.UNDER_REVIEW: frozenset({S.AWAITING_RESCUER, S.ACCEPTED, S.ASSIGNED, S.CLOSED}),
    S.ASSIGNED: frozenset({S.ACCEPTED, S.UNDER_REVIEW, S.ASSIGNED, S.CLOSED}),
    S.ACCEPTED: frozenset({S.ON_THE_WAY, S.UNABLE_TO_RESCUE, S.AWAITING_RESCUER, S.ASSIGNED, S.CLOSED}),
    S.ON_THE_WAY: frozenset({S.RESCUED, S.UNABLE_TO_RESCUE, S.AWAITING_RESCUER, S.ASSIGNED, S.CLOSED}),
    S.RESCUED: frozenset({S.CLOSED}),
    S.UNABLE_TO_RESCUE: frozenset({S.CLOSED}),
    S.CLOSED: frozenset(),
}


def lock_report(db: Session, report_id: int) -> EmergencyReport | None:
    """Load a report and lock its row until commit (SELECT ... FOR UPDATE on MySQL), re-reading
    it even if the session already holds a copy. Every change to a case starts here, so
    concurrent changes (two rescuers accepting at once) run one after the other."""
    report = db.scalars(
        select(EmergencyReport)
        .where(EmergencyReport.id == report_id)
        .with_for_update(of=EmergencyReport)
        .execution_options(populate_existing=True)
    ).unique().one_or_none()
    if report is not None:
        # Reload child rows on next access too, so checks see what is committed now.
        db.expire(report, ["assignments", "images", "history"])
    return report


def can_transition(current: S, target: S) -> bool:
    return target in ALLOWED[current]


def change_status(
    db: Session,
    report: EmergencyReport,
    target: S,
    changed_by_user_id: int | None,
    note: str | None = None,
) -> None:
    """Validate and apply a status change, and record it. Does not commit."""
    current = report.status
    if not can_transition(current, target):
        raise Conflict(
            "invalid_status_transition",
            f"Cannot change status from {current.value} to {target.value}",
        )
    report.status = target
    if target == S.CLOSED:
        report.closed_at = utcnow()
    record_history(db, report, current, target, changed_by_user_id, note)


def record_history(
    db: Session,
    report: EmergencyReport,
    from_status: S | None,
    to_status: S,
    changed_by_user_id: int | None,
    note: str | None = None,
) -> None:
    report.history.append(
        EmergencyStatusHistory(
            from_status=from_status,
            to_status=to_status,
            changed_by_user_id=changed_by_user_id,
            note=(note or None) and note[:500],
        )
    )
