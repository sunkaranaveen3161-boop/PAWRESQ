"""Lost & Found reports (spec Module 4). Photo matching runs in lost_found_matching."""
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, BadRequest, Conflict, Forbidden, NotFound
from app.database.base import utcnow
from app.integrations.storage import Storage
from app.models.emergency import AnimalType
from app.models.lost_found import (
    LostFoundMatch,
    LostFoundReport,
    LostFoundStatus,
    LostFoundType,
    MatchingStatus,
)
from app.models.notification import NotificationType as NT
from app.models.upload import Upload, UploadPurpose, UploadStatus
from app.models.user import User, UserRole
from app.schemas.common import PageParams
from app.schemas.emergency import ReportImage
from app.schemas.lost_found import (
    LostFoundCreate,
    LostFoundDetail,
    LostFoundSummary,
    LostFoundUpdate,
    MatchOut,
    ResolveRequest,
)
from app.services import notification_service as notes
from app.utils.geo import bounding_box, haversine_km

ENTITY = "LOST_FOUND_REPORT"
MAX_NEAR_CANDIDATES = 500


# ---------------------------------------------------------------------------------- create


def _load_images(db: Session, user: User, ids: list[int]) -> list[Upload]:
    uploads = {u.id: u for u in db.scalars(select(Upload).where(Upload.id.in_(ids)).with_for_update()).all()}
    result = []
    for upload_id in ids:
        u = uploads.get(upload_id)
        if (u is None or u.owner_user_id != user.id or u.purpose != UploadPurpose.LOST_FOUND_IMAGE
                or u.status != UploadStatus.CONFIRMED or u.lost_found_report_id is not None):
            raise BadRequest("invalid_image",
                             f"Upload {upload_id} is not a confirmed, unused LOST_FOUND_IMAGE of yours")
        result.append(u)
    return result


def create_report(db: Session, user: User, data: LostFoundCreate) -> LostFoundReport:
    s = get_settings()
    if len(data.image_upload_ids) > s.MAX_IMAGES_PER_LOST_FOUND:
        raise BadRequest("too_many_images", f"At most {s.MAX_IMAGES_PER_LOST_FOUND} photos per report")
    active = db.scalar(select(func.count()).select_from(LostFoundReport).where(
        LostFoundReport.user_id == user.id, LostFoundReport.status == LostFoundStatus.ACTIVE)) or 0
    if active >= s.MAX_ACTIVE_LOST_FOUND_PER_USER:
        raise AppError(429, "too_many_active_reports",
                       f"You already have {active} active reports. Resolve some of them first.")
    images = _load_images(db, user, data.image_upload_ids)

    fields = data.model_dump(exclude={"image_upload_ids"})
    fields["contact_details"] = fields["contact_details"] or user.phone
    report = LostFoundReport(
        **fields, user_id=user.id, report_code=f"TMP-{uuid.uuid4().hex[:16]}",
        status=LostFoundStatus.ACTIVE, matching_status=MatchingStatus.PENDING,
    )
    db.add(report)
    db.flush()
    report.report_code = f"LF-{1000 + report.id}"
    for u in images:
        u.lost_found_report = report
    db.commit()
    db.refresh(report)
    return report


# ------------------------------------------------------------------------------------ read


def get_report(db: Session, report_id: int) -> LostFoundReport:
    """Lost & found posts are visible to every logged-in user (that is their purpose)."""
    report = db.get(LostFoundReport, report_id)
    if report is None:
        raise NotFound("Lost/found report")
    return report


def _can_manage(user: User, report: LostFoundReport) -> bool:
    return report.user_id == user.id or user.role == UserRole.ADMIN


def get_managed(db: Session, user: User, report_id: int) -> LostFoundReport:
    report = get_report(db, report_id)
    if not _can_manage(user, report):
        raise Forbidden("Only the person who posted this report (or an admin) can do this")
    return report


def search(
    db: Session,
    params: PageParams,
    report_type: LostFoundType | None = None,
    animal_type: AnimalType | None = None,
    status: LostFoundStatus | None = LostFoundStatus.ACTIVE,
    breed: str | None = None,
    colour: str | None = None,
    near: tuple[float, float, float] | None = None,
    user_id: int | None = None,
) -> tuple[list[tuple[LostFoundReport, float | None]], int]:
    q = select(LostFoundReport)
    if user_id is not None:
        q = q.where(LostFoundReport.user_id == user_id)
    if report_type is not None:
        q = q.where(LostFoundReport.report_type == report_type)
    if animal_type is not None:
        q = q.where(LostFoundReport.animal_type == animal_type)
    if status is not None:
        q = q.where(LostFoundReport.status == status)
    if breed:
        q = q.where(LostFoundReport.breed.ilike(f"%{breed.strip()}%"))
    if colour:
        q = q.where(LostFoundReport.colour.ilike(f"%{colour.strip()}%"))
    q = q.order_by(LostFoundReport.created_at.desc(), LostFoundReport.id.desc())

    if near is None:
        total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
        items = db.scalars(q.offset(params.offset).limit(params.page_size)).unique().all()
        return [(r, None) for r in items], total

    lat, lng, radius = near
    min_lat, max_lat, min_lng, max_lng = bounding_box(lat, lng, radius)
    rows = db.scalars(q.where(LostFoundReport.latitude.between(min_lat, max_lat),
                              LostFoundReport.longitude.between(min_lng, max_lng))
                      .limit(MAX_NEAR_CANDIDATES)).unique().all()
    within = [(r, round(haversine_km(lat, lng, r.latitude, r.longitude), 2)) for r in rows]
    within = sorted([x for x in within if x[1] <= radius], key=lambda x: x[1])
    return within[params.offset: params.offset + params.page_size], len(within)


def _image(storage: Storage, u: Upload) -> ReportImage:
    expires = get_settings().PRESIGN_EXPIRE_SECONDS
    return ReportImage(upload_id=u.id, purpose=u.purpose.value, content_type=u.content_type,
                       url=storage.presign_get(u.storage_key, u.content_type, expires), expires_in=expires)


def to_summary(report: LostFoundReport, storage: Storage, distance_km: float | None = None) -> LostFoundSummary:
    data = {name: getattr(report, name) for name in LostFoundSummary.model_fields
            if name not in ("distance_km", "thumbnail")}
    return LostFoundSummary(**data, distance_km=distance_km,
                            thumbnail=_image(storage, report.images[0]) if report.images else None)


def to_detail(report: LostFoundReport, storage: Storage) -> LostFoundDetail:
    data = {name: getattr(report, name) for name in LostFoundDetail.model_fields
            if name not in ("distance_km", "thumbnail", "images", "reporter_name")}
    images = [_image(storage, u) for u in report.images]
    return LostFoundDetail(**data, reporter_name=report.owner.name, images=images,
                           thumbnail=images[0] if images else None)


# ----------------------------------------------------------------------- update / resolve


def update_report(db: Session, user: User, report_id: int, data: LostFoundUpdate) -> LostFoundReport:
    report = get_managed(db, user, report_id)
    if report.status != LostFoundStatus.ACTIVE:
        raise Conflict("report_not_active", "Only active reports can be edited")
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None or field in ("animal_name", "identifying_marks", "description"):
            setattr(report, field, value)
    db.commit()
    db.refresh(report)
    return report


def resolve(db: Session, user: User, report_id: int, data: ResolveRequest) -> list[int]:
    """Close a report. With a confirmed match, both reports become REUNITED.
    Returns the ids of every report closed (to remove from the image index)."""
    report = get_managed(db, user, report_id)
    if report.status != LostFoundStatus.ACTIVE:
        raise Conflict("report_not_active", "This report is already closed")
    now = utcnow()
    closed = [report]
    if data.match_id is not None:
        if data.status != LostFoundStatus.REUNITED:
            raise BadRequest("match_needs_reunited", "match_id can only be given with REUNITED")
        match = db.get(LostFoundMatch, data.match_id)
        if match is None or report.id not in (match.lost_report_id, match.found_report_id) or match.dismissed_at:
            raise NotFound("Match")
        other = match.found_report if match.lost_report_id == report.id else match.lost_report
        if other.status == LostFoundStatus.ACTIVE:
            closed.append(other)
            notes.notify(db, other.user_id, NT.LOST_FOUND_REUNITED, "Reunited!",
                         f"{report.report_code} was confirmed as the same animal as your report "
                         f"{other.report_code}. Both reports are now closed. Thank you!", ENTITY, other.id)
    for r in closed:
        r.status, r.resolved_at = data.status, now
    db.commit()
    return [r.id for r in closed]


# ----------------------------------------------------------------------------------- matches


def _visible_matches(db: Session, report: LostFoundReport) -> list[LostFoundMatch]:
    return list(db.scalars(
        select(LostFoundMatch).where(
            or_(LostFoundMatch.lost_report_id == report.id, LostFoundMatch.found_report_id == report.id),
            LostFoundMatch.dismissed_at.is_(None),
        ).order_by(LostFoundMatch.final_score.desc())
    ).unique().all())


def potential_matches(db: Session, user: User, report_id: int, storage: Storage) -> list[MatchOut]:
    report = get_managed(db, user, report_id)
    result = []
    for m in _visible_matches(db, report):
        other = m.found_report if m.lost_report_id == report.id else m.lost_report
        if other.status != LostFoundStatus.ACTIVE and report.status == LostFoundStatus.ACTIVE:
            continue  # the other side was closed (e.g. reunited with someone else)
        result.append(MatchOut(id=m.id, image_score=m.image_score, final_score=m.final_score,
                               distance_km=m.distance_km, created_at=m.created_at,
                               other_report=to_summary(other, storage)))
    return result


def dismiss_match(db: Session, user: User, match_id: int) -> None:
    match = db.get(LostFoundMatch, match_id)
    if match is None or (user.id not in (match.lost_report.user_id, match.found_report.user_id)
                         and user.role != UserRole.ADMIN):
        raise NotFound("Match")
    if match.dismissed_at is None:
        match.dismissed_at = utcnow()
        db.commit()


def mark_for_rematch(db: Session, user: User, report_id: int) -> LostFoundReport:
    report = get_managed(db, user, report_id)
    if report.status != LostFoundStatus.ACTIVE:
        raise Conflict("report_not_active", "Only active reports are matched")
    report.matching_status = MatchingStatus.PENDING
    db.commit()
    return report
