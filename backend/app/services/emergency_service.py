"""Emergency reports: create, view, edit, withdraw/close (spec Module 2, Scenario A).
Reaching rescuers lives in dispatch_service."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, BadRequest, Conflict, Forbidden, NotFound
from app.integrations.storage import Storage
from app.models.emergency import (
    AIDescriptionStatus,
    AnimalType,
    EmergencyReport,
    EmergencyType,
)
from app.models.emergency import EmergencyStatus as S
from app.models.notification import NotificationType as NT
from app.models.rescuer import AssignmentStatus as A
from app.models.upload import Upload, UploadPurpose, UploadStatus
from app.models.user import User, UserRole
from app.schemas.common import PageParams
from app.schemas.emergency import (
    EmergencyCreate,
    EmergencyDetail,
    EmergencyUpdate,
    PersonOut,
    ReportImage,
    StatusHistoryOut,
)
from app.services import dispatch_service
from app.services import notification_service as notes
from app.services.emergency_status import (
    UNASSIGNED_STATUSES,
    change_status,
    lock_report,
    record_history,
)

ENTITY = "EMERGENCY_REPORT"


def _label(report: EmergencyReport) -> str:
    return f"{report.emergency_type.value.replace('_', ' ').lower()} {report.animal_type.value.lower()}"


# ------------------------------------------------------------------------------- create


def _load_images(db: Session, user: User, ids: list[int]) -> list[Upload]:
    uploads = db.scalars(select(Upload).where(Upload.id.in_(ids)).with_for_update()).all()
    by_id = {u.id: u for u in uploads}
    result = []
    for upload_id in ids:
        u = by_id.get(upload_id)
        if u is None or u.owner_user_id != user.id:
            raise BadRequest("invalid_image", f"Upload {upload_id} not found")
        if u.purpose != UploadPurpose.EMERGENCY_IMAGE:
            raise BadRequest("invalid_image", f"Upload {upload_id} is not an EMERGENCY_IMAGE upload")
        if u.status != UploadStatus.CONFIRMED:
            raise BadRequest("invalid_image", f"Upload {upload_id} has not been confirmed")
        if u.emergency_report_id is not None:
            raise BadRequest("invalid_image", f"Upload {upload_id} is already used by another report")
        result.append(u)
    return result


def create_report(db: Session, user: User, data: EmergencyCreate) -> EmergencyReport:
    s = get_settings()
    if len(data.image_upload_ids) > s.MAX_IMAGES_PER_REPORT:
        raise BadRequest("too_many_images", f"At most {s.MAX_IMAGES_PER_REPORT} photos per report")
    open_count = db.scalar(
        select(func.count()).select_from(EmergencyReport)
        .where(EmergencyReport.user_id == user.id, EmergencyReport.status != S.CLOSED)
    ) or 0
    if open_count >= s.MAX_OPEN_REPORTS_PER_USER:
        raise AppError(429, "too_many_open_reports",
                       f"You already have {open_count} open reports. Wait for them to be closed.")

    images = _load_images(db, user, data.image_upload_ids)

    report = EmergencyReport(
        report_code=f"TMP-{uuid.uuid4().hex[:16]}",  # replaced once the id is known
        user_id=user.id,
        animal_type=data.animal_type,
        emergency_type=data.emergency_type,
        description=data.description,
        latitude=data.latitude,
        longitude=data.longitude,
        address=data.address,
        contact_phone=data.contact_phone or user.phone,
        status=S.SUBMITTED,
        ai_description_status=(
            AIDescriptionStatus.PENDING if s.ai_description_active else AIDescriptionStatus.DISABLED
        ),
    )
    db.add(report)
    db.flush()
    report.report_code = f"ER-{1000 + report.id}"
    for upload in images:
        upload.emergency_report = report
    record_history(db, report, None, S.SUBMITTED, user.id)

    change_status(db, report, S.AWAITING_RESCUER, None, "Waiting for a nearby rescuer to accept")
    notes.notify(db, user.id, NT.EMERGENCY_SUBMITTED, "Report submitted",
                 f"{report.report_code} was submitted. We'll update you as soon as a rescuer responds.",
                 ENTITY, report.id)
    notes.notify_admins(db, NT.NEW_EMERGENCY, f"New emergency {report.report_code}",
                        f"{_label(report).capitalize()} reported at {report.address}.",
                        ENTITY, report.id, exclude_user_id=user.id)
    # In-app requests to nearby rescuers; with nobody eligible the case goes to UNDER_REVIEW.
    dispatch_service.dispatch_new_report(db, report)
    db.commit()
    db.refresh(report)
    return report


# --------------------------------------------------------------------------------- read


# A rescuer can open a report while their request is open, and after they took the case.
_RESCUER_VISIBLE = (A.NOTIFIED, A.PENDING, A.ACCEPTED, A.COMPLETED)


def can_view(user: User, report: EmergencyReport) -> bool:
    if user.role == UserRole.ADMIN or report.user_id == user.id or report.assigned_rescuer_id == user.id:
        return True
    return user.role == UserRole.RESCUER and any(
        a.rescuer_id == user.id and a.assignment_status in _RESCUER_VISIBLE for a in report.assignments
    )


def shows_contacts(user: User, report: EmergencyReport) -> bool:
    """Rescuers who were only sent a request don't see the reporter's phone until they accept."""
    return user.role == UserRole.ADMIN or report.user_id == user.id or report.assigned_rescuer_id == user.id or any(
        a.rescuer_id == user.id and a.assignment_status == A.COMPLETED for a in report.assignments
    )


def get_for_viewer(db: Session, user: User, report_id: int, lock: bool = False) -> EmergencyReport:
    report = lock_report(db, report_id) if lock else db.get(EmergencyReport, report_id)
    if report is None or not can_view(user, report):
        raise NotFound("Emergency report")  # 404 for others' reports: don't reveal they exist
    return report


def _filtered(q, status: S | None, animal_type: AnimalType | None, emergency_type: EmergencyType | None):
    if status is not None:
        q = q.where(EmergencyReport.status == status)
    if animal_type is not None:
        q = q.where(EmergencyReport.animal_type == animal_type)
    if emergency_type is not None:
        q = q.where(EmergencyReport.emergency_type == emergency_type)
    return q


def _page(db: Session, q, params: PageParams) -> tuple[list[EmergencyReport], int]:
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(EmergencyReport.created_at.desc(), EmergencyReport.id.desc())
        .offset(params.offset).limit(params.page_size)
    ).all()
    return list(items), total


def list_mine(db: Session, user: User, params: PageParams, status: S | None = None):
    q = _filtered(select(EmergencyReport).where(EmergencyReport.user_id == user.id), status, None, None)
    return _page(db, q, params)


def list_all(
    db: Session,
    params: PageParams,
    status: S | None = None,
    animal_type: AnimalType | None = None,
    emergency_type: EmergencyType | None = None,
    search: str | None = None,
):
    q = _filtered(select(EmergencyReport), status, animal_type, emergency_type)
    if search:
        term = f"%{search.strip()}%"
        q = q.where(EmergencyReport.report_code.ilike(term) | EmergencyReport.address.ilike(term))
    return _page(db, q, params)


def to_detail(report: EmergencyReport, storage: Storage, viewer: User) -> EmergencyDetail:
    expires = get_settings().PRESIGN_EXPIRE_SECONDS
    images = [
        ReportImage(
            upload_id=u.id,
            purpose=u.purpose.value,
            content_type=u.content_type,
            url=storage.presign_get(u.storage_key, u.content_type, expires),
            expires_in=expires,
        )
        for u in report.images
    ]
    fields = {
        name: getattr(report, name)
        for name in EmergencyDetail.model_fields
        if name not in ("reporter", "assigned_rescuer", "images", "history")
    }
    reporter = PersonOut.model_validate(report.reporter)
    if not shows_contacts(viewer, report):
        fields["contact_phone"] = None
        reporter.phone = None
    return EmergencyDetail(
        **fields,
        reporter=reporter,
        assigned_rescuer=PersonOut.model_validate(report.assigned_rescuer) if report.assigned_rescuer else None,
        images=images,
        history=[StatusHistoryOut.model_validate(h) for h in report.history],
    )


# ------------------------------------------------------------------------- edit / close


def update_report(db: Session, user: User, report_id: int, data: EmergencyUpdate) -> EmergencyReport:
    report = get_for_viewer(db, user, report_id, lock=True)
    if report.user_id != user.id:
        raise Forbidden("Only the reporter can edit this report")
    if report.status not in UNASSIGNED_STATUSES:
        raise Conflict("report_locked", "The report can't be edited after a rescuer has taken it")

    changes = data.model_dump(exclude_unset=True)
    for field in ("emergency_type", "address"):  # required columns: null means "no change"
        if changes.get(field, ...) is None:
            changes.pop(field)
    if not changes:
        return report
    for field, value in changes.items():
        setattr(report, field, value)
    notes.notify_admins(db, NT.EMERGENCY_UPDATED, f"{report.report_code} updated",
                        "The reporter edited the report details.", ENTITY, report.id,
                        exclude_user_id=user.id)
    db.commit()
    db.refresh(report)
    return report


def close_report(db: Session, user: User, report_id: int, note: str | None) -> EmergencyReport:
    report = get_for_viewer(db, user, report_id, lock=True)
    if report.status == S.CLOSED:
        raise Conflict("already_closed", "This report is already closed")

    is_admin = user.role == UserRole.ADMIN
    if is_admin:
        finished = report.status in (S.RESCUED, S.UNABLE_TO_RESCUE)
        if not finished and not note:
            raise BadRequest("note_required", "A note is required to close a case that is still open")
    elif report.user_id == user.id:
        if report.status not in UNASSIGNED_STATUSES:
            raise Conflict("report_locked",
                           "A rescuer has taken this case; ask an admin to close it")
        note = note or "Withdrawn by the reporter"
    else:
        raise Forbidden("Only an admin or the reporter can close this report")

    change_status(db, report, S.CLOSED, user.id, note)
    dispatch_service.on_report_closed(db, report)

    message = f"{report.report_code} has been closed." + (f" Note: {note}" if note else "")
    if report.user_id != user.id:
        notes.notify(db, report.user_id, NT.EMERGENCY_CLOSED, "Report closed", message, ENTITY, report.id)
    if report.assigned_rescuer_id and report.assigned_rescuer_id != user.id:
        notes.notify(db, report.assigned_rescuer_id, NT.EMERGENCY_CLOSED, "Case closed", message,
                     ENTITY, report.id)
    if not is_admin:
        notes.notify_admins(db, NT.EMERGENCY_CLOSED, f"{report.report_code} withdrawn",
                            "The reporter withdrew the report.", ENTITY, report.id)
    db.commit()
    db.refresh(report)
    return report
