"""Upload flow (spec §16):
  1. presign  -> validate purpose/type/size, create PENDING row with a server-generated key,
                 return a short-lived upload link
  2. client PUTs the file to the link
  3. confirm  -> check the stored object exists, real size <= limit, real type (magic bytes)
                 matches the declared type; mark CONFIRMED (otherwise delete it)
  4. download -> authorised users get a short-lived link

Linking a confirmed upload to an emergency report, lost-found report or animal profile is done
by those modules. Animal photos and documents stay deletable here (they are private to the owner).
"""
import uuid
from datetime import timedelta
from pathlib import PurePath

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, BadRequest, Conflict, Forbidden, NotFound
from app.database.base import utcnow
from app.integrations.storage import Storage
from app.models.upload import Upload, UploadPurpose, UploadStatus
from app.models.user import User, UserRole
from app.schemas.upload import PresignRequest, PresignResponse
from app.services import animal_service, emergency_service
from app.utils.file_types import (
    DOCUMENT_TYPES,
    EXTENSIONS,
    IMAGE_TYPES,
    SNIFF_BYTES,
    detect_content_type,
)

_KEY_PREFIX = {
    UploadPurpose.EMERGENCY_IMAGE: "emergency-reports",
    UploadPurpose.LOST_FOUND_IMAGE: "lost-found",
    UploadPurpose.RESCUE_COMPLETION_IMAGE: "rescue-completion",
    UploadPurpose.ANIMAL_PHOTO: "animal-profiles",
    UploadPurpose.ANIMAL_DOCUMENT: "animal-documents",
}

# Private animal files: only the owner, never admin (spec §8 privacy).
_OWNER_ONLY = {UploadPurpose.ANIMAL_PHOTO, UploadPurpose.ANIMAL_DOCUMENT}


def _allowed_types(purpose: UploadPurpose) -> set[str]:
    return DOCUMENT_TYPES if purpose == UploadPurpose.ANIMAL_DOCUMENT else IMAGE_TYPES


def max_bytes_for(purpose: UploadPurpose) -> int:
    s = get_settings()
    mb = s.MAX_DOCUMENT_MB if purpose == UploadPurpose.ANIMAL_DOCUMENT else s.MAX_IMAGE_MB
    return mb * 1024 * 1024


def _clean_filename(name: str) -> str:
    base = PurePath(name.replace("\\", "/")).name.strip()
    base = "".join(ch for ch in base if ch.isprintable())
    return (base or "file")[:255]


def _new_key(purpose: UploadPurpose, content_type: str) -> str:
    now = utcnow()
    return f"{_KEY_PREFIX[purpose]}/{now:%Y/%m}/{uuid.uuid4().hex}{EXTENSIONS[content_type]}"


def create_presigned_upload(db: Session, storage: Storage, user: User, data: PresignRequest) -> PresignResponse:
    s = get_settings()
    content_type = data.content_type.strip().lower()
    if content_type == "image/jpg":
        content_type = "image/jpeg"

    if data.purpose == UploadPurpose.RESCUE_COMPLETION_IMAGE and user.role != UserRole.RESCUER:
        raise Forbidden("Only rescuers can upload rescue-completion photos")
    if content_type not in _allowed_types(data.purpose):
        allowed = ", ".join(sorted(_allowed_types(data.purpose)))
        raise BadRequest("unsupported_file_type", f"File type not allowed for {data.purpose.value}. Allowed: {allowed}")
    limit = max_bytes_for(data.purpose)
    if data.file_size > limit:
        raise BadRequest("file_too_large", f"File is larger than {limit // (1024 * 1024)} MB")
    if data.document_type is not None and data.purpose != UploadPurpose.ANIMAL_DOCUMENT:
        raise BadRequest("invalid_document_type", "document_type is only used for ANIMAL_DOCUMENT")

    pending = db.scalar(
        select(func.count()).select_from(Upload)
        .where(Upload.owner_user_id == user.id, Upload.status == UploadStatus.PENDING)
    ) or 0
    if pending >= s.MAX_PENDING_UPLOADS_PER_USER:
        raise AppError(429, "too_many_pending_uploads",
                       "Too many unfinished uploads. Confirm or delete them first.")

    upload = Upload(
        owner_user_id=user.id,
        purpose=data.purpose,
        storage_key=_new_key(data.purpose, content_type),
        original_filename=_clean_filename(data.filename),
        content_type=content_type,
        file_size=data.file_size,
        document_type=data.document_type,
        status=UploadStatus.PENDING,
    )
    db.add(upload)
    db.commit()
    db.refresh(upload)

    url = storage.presign_put(upload.storage_key, content_type, limit, s.PRESIGN_EXPIRE_SECONDS)
    return PresignResponse(
        upload_id=upload.id,
        upload_url=url,
        headers={"Content-Type": content_type},
        expires_in=s.PRESIGN_EXPIRE_SECONDS,
        max_bytes=limit,
    )


def get_owned_upload(db: Session, user: User, upload_id: int) -> Upload:
    upload = db.get(Upload, upload_id)
    if upload is None or upload.owner_user_id != user.id:
        raise NotFound("Upload")  # 404 also for other users' uploads: don't reveal they exist
    return upload


def confirm_upload(db: Session, storage: Storage, user: User, upload_id: int) -> Upload:
    upload = get_owned_upload(db, user, upload_id)
    if upload.status == UploadStatus.CONFIRMED:
        return upload  # idempotent: safe to retry after a network failure

    size = storage.size(upload.storage_key)
    if size is None:
        raise BadRequest("file_not_uploaded", "The file has not been uploaded yet")

    problem: AppError | None = None
    if size == 0:
        problem = BadRequest("empty_file", "The uploaded file is empty")
    elif size > max_bytes_for(upload.purpose):
        problem = BadRequest("file_too_large", "The uploaded file is larger than allowed")
    else:
        actual = detect_content_type(storage.read_head(upload.storage_key, SNIFF_BYTES))
        if actual != upload.content_type:
            problem = BadRequest("invalid_file_content",
                                 "The file content does not match its declared type")

    if problem is not None:
        storage.delete(upload.storage_key)
        db.delete(upload)
        db.commit()
        raise problem

    upload.file_size = size
    upload.status = UploadStatus.CONFIRMED
    upload.confirmed_at = utcnow()
    db.commit()
    db.refresh(upload)
    return upload


def can_view(user: User, upload: Upload) -> bool:
    """Who may download a file. Later milestones extend this (e.g. rescuers invited to an
    emergency may see its photos; any logged-in user may see lost & found photos)."""
    if upload.owner_user_id == user.id:
        return True
    if user.role == UserRole.ADMIN and upload.purpose not in _OWNER_ONLY:
        return True
    if upload.lost_found_report_id is not None:
        return True  # lost & found photos are visible to every logged-in user
    report = upload.emergency_report
    if report is not None:
        # Reporter (sees the rescuer's completion photos), assigned and invited rescuers.
        return emergency_service.can_view(user, report)
    return False


def get_download_url(db: Session, storage: Storage, user: User, upload_id: int) -> tuple[str, int]:
    upload = db.get(Upload, upload_id)
    if upload is None or not can_view(user, upload):
        raise NotFound("Upload")
    if upload.status != UploadStatus.CONFIRMED:
        raise BadRequest("upload_not_confirmed", "This upload has not been confirmed")
    expires = get_settings().PRESIGN_EXPIRE_SECONDS
    return storage.presign_get(upload.storage_key, upload.content_type, expires), expires


def delete_upload(db: Session, storage: Storage, user: User, upload_id: int) -> None:
    upload = get_owned_upload(db, user, upload_id)
    if upload.emergency_report_id is not None or upload.lost_found_report_id is not None:
        raise Conflict("upload_in_use", "This photo is part of a report and can't be deleted")
    if upload.animal_profile_id is not None:
        animal_service.before_file_delete(db, upload)
    storage.delete(upload.storage_key)
    db.delete(upload)
    db.commit()


def cleanup_stale_pending(db: Session, storage: Storage) -> int:
    """Delete PENDING uploads older than PENDING_UPLOAD_TTL_HOURS (abandoned uploads).
    Run periodically by the scheduler (milestone 4)."""
    cutoff = utcnow() - timedelta(hours=get_settings().PENDING_UPLOAD_TTL_HOURS)
    stale = db.scalars(
        select(Upload).where(Upload.status == UploadStatus.PENDING, Upload.created_at < cutoff)
    ).all()
    for upload in stale:
        storage.delete(upload.storage_key)
        db.delete(upload)
    db.commit()
    return len(stale)
