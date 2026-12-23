"""Reaching rescuers (no automatic assignment). See docs/BACKEND_PLAN.md, "How rescuers are reached".

Concurrency: every operation that changes a case first locks the report row
(SELECT ... FOR UPDATE, see emergency_status.lock_report) and then re-checks its state. On MySQL a
second rescuer accepting at the same moment waits for the first transaction, then sees the case
already taken: only one acceptance can ever succeed.
"""
from datetime import timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequest, Conflict, Forbidden, NotFound
from app.database.base import utcnow
from app.models.emergency import EmergencyReport
from app.models.emergency import EmergencyStatus as S
from app.models.notification import NotificationType as NT
from app.models.rescuer import (
    OPEN_REQUEST_STATUSES,
    ApprovalStatus,
    AvailabilityStatus,
    EmergencyAssignment,
    RescuerProfile,
)
from app.models.rescuer import AssignmentStatus as A
from app.models.upload import Upload, UploadPurpose, UploadStatus
from app.models.user import AccountStatus, User, UserRole
from app.schemas.rescuer import AvailableRescuer, NotifyResult, RescueStatusUpdate
from app.services import notification_service as notes
from app.services.emergency_status import change_status, lock_report
from app.utils.geo import bounding_box, haversine_km

ENTITY = "EMERGENCY_REPORT"
RESCUER_CASE_STATUSES = (S.ASSIGNED, S.ACCEPTED, S.ON_THE_WAY)  # rescuer is busy with the case


def _label(report: EmergencyReport) -> str:
    return f"{report.emergency_type.value.replace('_', ' ').lower()} {report.animal_type.value.lower()}"


def _km(d: float | None) -> str:
    return "unknown distance" if d is None else f"{d:.1f} km away"


# ---------------------------------------------------------------------------- eligibility


def busy_rescuer_ids(db: Session, exclude_report_id: int | None = None) -> set[int]:
    q = select(EmergencyReport.assigned_rescuer_id).where(
        EmergencyReport.status.in_(RESCUER_CASE_STATUSES), EmergencyReport.assigned_rescuer_id.is_not(None)
    )
    if exclude_report_id is not None:
        q = q.where(EmergencyReport.id != exclude_report_id)
    return set(db.scalars(q).all())


def _location_fresh(profile: RescuerProfile) -> bool:
    if profile.last_location_updated_at is None or profile.latitude is None:
        return False
    stale = timedelta(minutes=get_settings().LOCATION_STALE_MINUTES)
    return profile.last_location_updated_at >= utcnow() - stale


def _distance(report: EmergencyReport, profile: RescuerProfile | None) -> float | None:
    if profile is None or profile.latitude is None or profile.longitude is None:
        return None
    return round(haversine_km(report.latitude, report.longitude, profile.latitude, profile.longitude), 2)


def find_eligible(
    db: Session, report: EmergencyReport, radius_km: float, limit: int, exclude_ids: set[int]
) -> list[tuple[RescuerProfile, float]]:
    """APPROVED + AVAILABLE + ACTIVE rescuers with a fresh location within radius_km, who support
    the animal type and aren't busy with another case. Nearest first."""
    s = get_settings()
    min_lat, max_lat, min_lng, max_lng = bounding_box(report.latitude, report.longitude, radius_km)
    rows = db.scalars(
        select(RescuerProfile)
        .join(User, User.id == RescuerProfile.user_id)
        .where(
            RescuerProfile.approval_status == ApprovalStatus.APPROVED,
            RescuerProfile.availability_status == AvailabilityStatus.AVAILABLE,
            User.account_status == AccountStatus.ACTIVE,
            User.role == UserRole.RESCUER,
            RescuerProfile.latitude.between(min_lat, max_lat),
            RescuerProfile.longitude.between(min_lng, max_lng),
            RescuerProfile.last_location_updated_at >= utcnow() - timedelta(minutes=s.LOCATION_STALE_MINUTES),
        )
    ).all()
    busy = busy_rescuer_ids(db, exclude_report_id=report.id)
    found = []
    for p in rows:
        if p.user_id in exclude_ids or p.user_id in busy or p.user_id == report.user_id:
            continue
        if report.animal_type.value not in (p.supported_animal_types or []):
            continue
        d = _distance(report, p)
        if d is not None and d <= radius_km:
            found.append((p, d))
    found.sort(key=lambda x: x[1])
    return found[:limit]


# ---------------------------------------------------------------------------- requests


def send_requests(db: Session, report: EmergencyReport, radius_km: float) -> int:
    """Send in-app requests to eligible rescuers who haven't already got an open request for, or
    declined, this case. Returns how many were sent (0 changes nothing)."""
    skip = {a.rescuer_id for a in report.assignments
            if a.assignment_status in (A.NOTIFIED, A.PENDING, A.REJECTED, A.CANCELLED)}
    found = find_eligible(db, report, radius_km, get_settings().NOTIFY_MAX_RESCUERS, skip)
    if not found:
        return 0
    report.notify_round += 1
    report.last_notified_at = utcnow()
    report.admin_alerted_at = None
    for profile, d in found:
        report.assignments.append(EmergencyAssignment(
            rescuer_id=profile.user_id, assignment_status=A.NOTIFIED, distance_km=d,
            assignment_round=report.notify_round, notified_at=utcnow(),
        ))
        notes.notify(db, profile.user_id, NT.RESCUE_REQUEST, f"Rescue request: {_label(report)}",
                     f"{report.report_code}: {_label(report).capitalize()}, {_km(d)} at {report.address}. "
                     "Open the request to accept or reject.", ENTITY, report.id)
    return len(found)


def move_to_review(db: Session, report: EmergencyReport, reason: str) -> None:
    """Hand the case to the admins (no rescuer reachable, all declined, or nobody answered)."""
    change_status(db, report, S.UNDER_REVIEW, None, reason)
    report.admin_alerted_at = utcnow()
    notes.notify_admins(db, NT.EMERGENCY_UNDER_REVIEW, f"{report.report_code} needs a rescuer",
                        f"{reason}. Assign a rescuer or send the request again.", ENTITY, report.id)
    notes.notify(db, report.user_id, NT.EMERGENCY_STATUS_CHANGED, "Finding a rescuer",
                 f"An admin is now helping to find a rescuer for {report.report_code}.", ENTITY, report.id)


def dispatch_new_report(db: Session, report: EmergencyReport) -> int:
    """Called right after a report reaches AWAITING_RESCUER. Does not commit."""
    sent = send_requests(db, report, get_settings().NOTIFY_RADIUS_KM)
    if sent == 0:
        move_to_review(db, report, "No eligible rescuer nearby")
    return sent


def _close_open_requests(db: Session, report: EmergencyReport, why: str,
                         except_id: int | None = None, quiet_ids: frozenset[int] = frozenset()) -> None:
    for a in report.assignments:
        if a.assignment_status in OPEN_REQUEST_STATUSES and a.id != except_id:
            a.assignment_status = A.EXPIRED
            if a.rescuer_id not in quiet_ids:
                notes.notify(db, a.rescuer_id, NT.REQUEST_CLOSED, f"{report.report_code} is no longer open",
                             f"No action needed: {why}.", ENTITY, report.id)


def on_report_closed(db: Session, report: EmergencyReport) -> None:
    """Called by emergency_service.close_report. Does not commit."""
    _close_open_requests(db, report, "the case was closed")
    for a in report.assignments:
        if a.assignment_status == A.ACCEPTED:  # admin closed a case mid-rescue
            a.assignment_status = A.CANCELLED
            a.rejection_reason = a.rejection_reason or "Case closed by admin"


# ------------------------------------------------------------------------ rescuer actions


def _approved_profile(db: Session, user: User) -> RescuerProfile:
    profile = db.scalar(select(RescuerProfile).where(RescuerProfile.user_id == user.id))
    if profile is None or profile.approval_status != ApprovalStatus.APPROVED:
        raise Forbidden("Your rescuer account has not been approved")
    return profile


def _own_assignment_locked(db: Session, user: User, assignment_id: int) -> tuple[EmergencyAssignment, EmergencyReport]:
    a = db.get(EmergencyAssignment, assignment_id)
    if a is None or a.rescuer_id != user.id:
        raise NotFound("Assignment")
    report = lock_report(db, a.emergency_report_id)
    db.refresh(a)  # re-read after taking the lock
    return a, report


def accept(db: Session, user: User, assignment_id: int) -> EmergencyReport:
    a, report = _own_assignment_locked(db, user, assignment_id)
    profile = _approved_profile(db, user)

    if a.assignment_status == A.NOTIFIED:
        if report.status not in (S.AWAITING_RESCUER, S.UNDER_REVIEW) or report.assigned_rescuer_id is not None:
            a.assignment_status = A.EXPIRED
            db.commit()
            raise Conflict("case_already_taken", "Another rescuer has already taken this case")
    elif a.assignment_status == A.PENDING:  # confirming an admin assignment
        if report.status != S.ASSIGNED or report.assigned_rescuer_id != user.id:
            a.assignment_status = A.EXPIRED
            db.commit()
            raise Conflict("assignment_no_longer_valid", "This assignment is no longer valid")
    elif a.assignment_status == A.EXPIRED:  # closed when someone else took the case (or it closed)
        raise Conflict("case_already_taken", "This case has already been taken or closed")
    else:
        raise Conflict("request_not_open", f"This request is {a.assignment_status.value}")
    if user.id in busy_rescuer_ids(db, exclude_report_id=report.id):
        raise Conflict("already_on_a_case", "Finish or cancel your current rescue first")

    now = utcnow()
    a.assignment_status, a.responded_at, a.accepted_at = A.ACCEPTED, now, now
    if a.distance_km is None:
        a.distance_km = _distance(report, profile)
    report.assigned_rescuer_id = user.id
    change_status(db, report, S.ACCEPTED, user.id, f"Accepted by {user.name}")
    _close_open_requests(db, report, "another rescuer accepted it", except_id=a.id)

    msg = f"{user.name} accepted {report.report_code} and is {_km(a.distance_km)}."
    notes.notify(db, report.user_id, NT.EMERGENCY_ACCEPTED, "A rescuer is coming", msg, ENTITY, report.id)
    notes.notify_admins(db, NT.EMERGENCY_ACCEPTED, f"{report.report_code} accepted", msg, ENTITY, report.id,
                        exclude_user_id=user.id)
    db.commit()
    db.refresh(report)
    return report


def reject(db: Session, user: User, assignment_id: int, reason: str) -> EmergencyAssignment:
    a, report = _own_assignment_locked(db, user, assignment_id)
    if a.assignment_status not in OPEN_REQUEST_STATUSES:
        raise Conflict("request_not_open", f"This request is {a.assignment_status.value}")
    was_admin_assignment = a.assignment_status == A.PENDING
    a.assignment_status, a.responded_at, a.rejection_reason = A.REJECTED, utcnow(), reason

    if was_admin_assignment:
        if report.status == S.ASSIGNED and report.assigned_rescuer_id == user.id:
            report.assigned_rescuer_id = None
            move_to_review(db, report, f"{user.name} declined the assignment ({reason})")
    elif (report.status == S.AWAITING_RESCUER and report.assigned_rescuer_id is None
          and not any(x.assignment_status == A.NOTIFIED for x in report.assignments)):
        move_to_review(db, report, "Every notified rescuer declined")
    db.commit()
    db.refresh(a)
    return a


def cancel(db: Session, user: User, assignment_id: int, reason: str) -> EmergencyAssignment:
    """Rescuer withdraws after accepting: the case goes back to nearby rescuers."""
    a, report = _own_assignment_locked(db, user, assignment_id)
    if (a.assignment_status != A.ACCEPTED or report.assigned_rescuer_id != user.id
            or report.status not in (S.ACCEPTED, S.ON_THE_WAY)):
        raise Conflict("cannot_cancel", "Only an active rescue you accepted can be cancelled")
    a.assignment_status, a.rejection_reason = A.CANCELLED, reason
    report.assigned_rescuer_id = None
    change_status(db, report, S.AWAITING_RESCUER, user.id, f"Cancelled by {user.name}: {reason}")
    notes.notify(db, report.user_id, NT.ASSIGNMENT_CANCELLED, "Rescuer cancelled",
                 f"{user.name} can no longer help with {report.report_code}. We're finding another rescuer.",
                 ENTITY, report.id)
    notes.notify_admins(db, NT.ASSIGNMENT_CANCELLED, f"{report.report_code}: rescuer cancelled",
                        f"{user.name} cancelled: {reason}", ENTITY, report.id)
    if send_requests(db, report, get_settings().NOTIFY_RADIUS_KM) == 0:
        move_to_review(db, report, "The rescuer cancelled and no other eligible rescuer is nearby")
    db.commit()
    db.refresh(a)
    return a


def _completion_images(db: Session, user: User, ids: list[int]) -> list[Upload]:
    if not ids:
        return []
    result = []
    uploads = {u.id: u for u in db.scalars(select(Upload).where(Upload.id.in_(ids))).all()}
    for upload_id in ids:
        u = uploads.get(upload_id)
        if (u is None or u.owner_user_id != user.id or u.purpose != UploadPurpose.RESCUE_COMPLETION_IMAGE
                or u.status != UploadStatus.CONFIRMED or u.emergency_report_id is not None):
            raise BadRequest("invalid_image",
                             f"Upload {upload_id} is not a confirmed, unused RESCUE_COMPLETION_IMAGE of yours")
        result.append(u)
    return result


_STATUS_MESSAGES = {
    S.ON_THE_WAY: ("Rescuer on the way", "{name} is on the way to {code}."),
    S.RESCUED: ("Animal rescued", "{name} has rescued the animal ({code}). Thank you for reporting!"),
    S.UNABLE_TO_RESCUE: ("Rescue not possible", "{name} could not complete the rescue for {code}: {note}"),
}


def update_rescue_status(db: Session, user: User, report_id: int, data: RescueStatusUpdate) -> EmergencyReport:
    report = lock_report(db, report_id)
    if report is None or report.assigned_rescuer_id != user.id:
        raise NotFound("Emergency report")
    images = _completion_images(db, user, data.completion_image_ids)  # validate before changing anything
    change_status(db, report, data.status, user.id, data.note)
    for upload in images:
        upload.emergency_report = report
    if data.status in (S.RESCUED, S.UNABLE_TO_RESCUE):
        for a in report.assignments:
            if a.rescuer_id == user.id and a.assignment_status == A.ACCEPTED:
                a.assignment_status = A.COMPLETED

    title, template = _STATUS_MESSAGES[data.status]
    msg = template.format(name=user.name, code=report.report_code, note=data.note or "")
    notes.notify(db, report.user_id, NT.EMERGENCY_STATUS_CHANGED, title, msg, ENTITY, report.id)
    if data.status != S.ON_THE_WAY:
        notes.notify_admins(db, NT.EMERGENCY_STATUS_CHANGED, f"{report.report_code}: {data.status.value}",
                            msg + " Ready to verify and close.", ENTITY, report.id, exclude_user_id=user.id)
    db.commit()
    db.refresh(report)
    return report


def list_for_rescuer(db: Session, user: User, status: A | None, offset: int, limit: int):
    q = select(EmergencyAssignment).where(EmergencyAssignment.rescuer_id == user.id)
    if status is not None:
        q = q.where(EmergencyAssignment.assignment_status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.order_by(EmergencyAssignment.id.desc()).offset(offset).limit(limit)).unique().all()
    return list(items), total


# ---------------------------------------------------------------------------- admin actions


def _report_or_404(db: Session, report_id: int, lock: bool = False) -> EmergencyReport:
    report = lock_report(db, report_id) if lock else db.get(EmergencyReport, report_id)
    if report is None:
        raise NotFound("Emergency report")
    return report


def _assignable_rescuer(db: Session, report: EmergencyReport, rescuer_id: int) -> tuple[User, RescuerProfile]:
    profile = db.scalar(select(RescuerProfile).where(RescuerProfile.user_id == rescuer_id))
    if profile is None or profile.user.role != UserRole.RESCUER:
        raise NotFound("Rescuer")
    if profile.approval_status != ApprovalStatus.APPROVED or profile.user.account_status != AccountStatus.ACTIVE:
        raise Conflict("rescuer_not_assignable", "This rescuer is not approved or not active")
    if rescuer_id in busy_rescuer_ids(db, exclude_report_id=report.id):
        raise Conflict("rescuer_busy", "This rescuer is already handling another case")
    if rescuer_id == report.user_id:
        raise Conflict("rescuer_is_reporter", "The reporter can't be assigned to their own report")
    return profile.user, profile


def _assign_to(db: Session, admin: User, report: EmergencyReport, rescuer: User,
               profile: RescuerProfile, note: str | None) -> None:
    report.notify_round += 1
    _close_open_requests(db, report, "an admin assigned the case", quiet_ids=frozenset({rescuer.id}))
    report.assignments.append(EmergencyAssignment(
        rescuer_id=rescuer.id, assignment_status=A.PENDING, distance_km=_distance(report, profile),
        assignment_round=report.notify_round, assigned_by_admin_id=admin.id, notified_at=utcnow(),
    ))
    report.assigned_rescuer_id = rescuer.id
    change_status(db, report, S.ASSIGNED, admin.id, note or f"Assigned to {rescuer.name}")
    notes.notify(db, rescuer.id, NT.RESCUE_ASSIGNED, f"You were assigned {report.report_code}",
                 f"An admin assigned you a {_label(report)} at {report.address}. Please confirm or decline.",
                 ENTITY, report.id)
    notes.notify(db, report.user_id, NT.RESCUE_ASSIGNED, "Rescuer assigned",
                 f"An admin assigned {rescuer.name} to {report.report_code}.", ENTITY, report.id)


def admin_assign(db: Session, admin: User, report_id: int, rescuer_id: int, note: str | None) -> EmergencyReport:
    report = _report_or_404(db, report_id, lock=True)
    if report.status in RESCUER_CASE_STATUSES:
        raise Conflict("already_assigned", "This case already has a rescuer; use reassign")
    if report.status not in (S.AWAITING_RESCUER, S.UNDER_REVIEW):
        raise Conflict("invalid_status_transition", f"Cannot assign a case in status {report.status.value}")
    rescuer, profile = _assignable_rescuer(db, report, rescuer_id)
    _assign_to(db, admin, report, rescuer, profile, note)
    db.commit()
    db.refresh(report)
    return report


def admin_reassign(db: Session, admin: User, report_id: int, rescuer_id: int, note: str | None) -> EmergencyReport:
    report = _report_or_404(db, report_id, lock=True)
    if report.status not in RESCUER_CASE_STATUSES:
        raise Conflict("not_assigned", "Only a case that has a rescuer can be reassigned; use assign")
    if report.assigned_rescuer_id == rescuer_id:
        raise Conflict("same_rescuer", "This rescuer already has the case")
    rescuer, profile = _assignable_rescuer(db, report, rescuer_id)
    previous_id = report.assigned_rescuer_id
    for a in report.assignments:
        if a.rescuer_id == previous_id and a.assignment_status in (A.PENDING, A.ACCEPTED):
            a.assignment_status, a.rejection_reason = A.CANCELLED, "Reassigned by admin"
    if previous_id is not None:
        notes.notify(db, previous_id, NT.ASSIGNMENT_CANCELLED, f"{report.report_code} reassigned",
                     "An admin reassigned this case to another rescuer. No further action needed.",
                     ENTITY, report.id)
    _assign_to(db, admin, report, rescuer, profile, note)
    db.commit()
    db.refresh(report)
    return report


def admin_notify_rescuers(db: Session, admin: User, report_id: int, radius_km: float | None) -> NotifyResult:
    s = get_settings()
    radius = radius_km or s.NOTIFY_RADIUS_KM
    if radius > s.MAX_NOTIFY_RADIUS_KM:
        raise BadRequest("radius_too_large", f"radius_km can be at most {s.MAX_NOTIFY_RADIUS_KM}")
    report = _report_or_404(db, report_id, lock=True)
    if report.status not in (S.AWAITING_RESCUER, S.UNDER_REVIEW):
        raise Conflict("invalid_status_transition",
                       f"Requests can only be sent for a case without a rescuer (status is {report.status.value})")
    sent = send_requests(db, report, radius)
    if sent == 0:
        raise Conflict("no_eligible_rescuers",
                       f"No new eligible rescuer within {radius:g} km. Try a larger radius or assign someone.")
    if report.status == S.UNDER_REVIEW:
        change_status(db, report, S.AWAITING_RESCUER, admin.id,
                      f"Request sent again to {sent} rescuer(s) within {radius:g} km")
    db.commit()
    return NotifyResult(notified=sent, radius_km=radius, status=report.status)


def available_rescuers(db: Session, report_id: int) -> list[AvailableRescuer]:
    """All approved, active rescuers with what matters for choosing one, nearest first."""
    s = get_settings()
    report = _report_or_404(db, report_id)
    profiles = db.scalars(
        select(RescuerProfile).join(User, User.id == RescuerProfile.user_id).where(
            RescuerProfile.approval_status == ApprovalStatus.APPROVED,
            User.account_status == AccountStatus.ACTIVE, User.role == UserRole.RESCUER,
        )
    ).all()
    busy = busy_rescuer_ids(db, exclude_report_id=report.id)
    result = []
    for p in profiles:
        if p.user_id == report.user_id:
            continue
        d = _distance(report, p)
        fresh = _location_fresh(p)
        supports = report.animal_type.value in (p.supported_animal_types or [])
        is_busy = p.user_id in busy
        available = p.availability_status == AvailabilityStatus.AVAILABLE
        result.append(AvailableRescuer(
            user_id=p.user_id, name=p.user.name, phone=p.user.phone, distance_km=d,
            availability_status=p.availability_status, supports_animal_type=supports,
            location_fresh=fresh, busy=is_busy,
            eligible=available and fresh and supports and not is_busy and d is not None and d <= s.NOTIFY_RADIUS_KM,
        ))
    result.sort(key=lambda r: (not r.eligible, r.distance_km is None, r.distance_km or 0))
    return result


def assignment_history(db: Session, report_id: int) -> list[EmergencyAssignment]:
    report = _report_or_404(db, report_id)
    return list(report.assignments)


# ------------------------------------------------------------------------- scheduler job


def escalate_unanswered(db: Session) -> int:
    """Cases still waiting RESPONSE_WINDOW_SECONDS after the last request go to UNDER_REVIEW
    (the requests stay open, so a rescuer can still accept late). Returns how many moved."""
    cutoff = utcnow() - timedelta(seconds=get_settings().RESPONSE_WINDOW_SECONDS)
    waiting = or_(EmergencyReport.last_notified_at <= cutoff,
                  and_(EmergencyReport.last_notified_at.is_(None), EmergencyReport.created_at <= cutoff))
    ids = db.scalars(select(EmergencyReport.id).where(
        EmergencyReport.status == S.AWAITING_RESCUER, EmergencyReport.assigned_rescuer_id.is_(None), waiting
    )).all()
    moved = 0
    for report_id in ids:
        report = lock_report(db, report_id)
        last = report.last_notified_at or report.created_at
        if report.status == S.AWAITING_RESCUER and report.assigned_rescuer_id is None and last <= cutoff:
            secs = get_settings().RESPONSE_WINDOW_SECONDS
            window = f"{secs // 60} minute{'s' if secs // 60 != 1 else ''}" if secs % 60 == 0 else f"{secs} seconds"
            move_to_review(db, report, f"No rescuer accepted within {window}")
            moved += 1
        db.commit()  # one case at a time: keeps locks short
    return moved
