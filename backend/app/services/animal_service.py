"""Animal profiles, health records, files and reminders (spec Module 5, Scenario C).

Privacy: every record belongs to its owner. Other users and admins get 404, as if the record
did not exist (spec: admins don't need access to personal animal records).
"""
import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, BadRequest, Conflict, NotFound
from app.database.base import utcnow
from app.integrations.storage import Storage
from app.models.animal import (
    AnimalHealthRecord,
    AnimalProfile,
    HealthRecordType,
    HealthReminder,
    ReminderStatus,
    ReminderType,
)
from app.models.emergency import AnimalType
from app.models.notification import NotificationType as NT
from app.models.upload import Upload, UploadPurpose, UploadStatus
from app.models.user import User
from app.schemas.animal import (
    AnimalCreate,
    AnimalDetail,
    AnimalFile,
    AnimalSummary,
    AnimalUpdate,
    AttachFiles,
    HealthRecordCreate,
    HealthRecordOut,
    HealthRecordUpdate,
    ReminderCreate,
    ReminderOut,
    ReminderUpdate,
)
from app.schemas.common import PageParams
from app.services import notification_service as notes
from app.utils.dates import local_to_utc, local_today

log = logging.getLogger(__name__)

ANIMAL_PURPOSES = {UploadPurpose.ANIMAL_PHOTO, UploadPurpose.ANIMAL_DOCUMENT}


# ------------------------------------------------------------------------------- output


def to_file(storage: Storage, u: Upload) -> AnimalFile:
    expires = get_settings().PRESIGN_EXPIRE_SECONDS
    return AnimalFile(
        upload_id=u.id, purpose=u.purpose, document_type=u.document_type, filename=u.original_filename,
        content_type=u.content_type, file_size=u.file_size, health_record_id=u.health_record_id,
        created_at=u.created_at, url=storage.presign_get(u.storage_key, u.content_type, expires),
        expires_in=expires,
    )


def to_reminder(r: HealthReminder) -> ReminderOut:
    fields = {name: getattr(r, name) for name in ReminderOut.model_fields if name != "animal_name"}
    return ReminderOut(**fields, animal_name=r.animal.animal_name)


def _next_reminders(db: Session, animal_ids: list[int]) -> dict[int, HealthReminder]:
    """The earliest open reminder of each animal."""
    if not animal_ids:
        return {}
    rows = db.scalars(select(HealthReminder).where(
        HealthReminder.animal_profile_id.in_(animal_ids), HealthReminder.status != ReminderStatus.DONE,
    ).order_by(HealthReminder.due_date, HealthReminder.id)).unique().all()
    first: dict[int, HealthReminder] = {}
    for r in rows:
        first.setdefault(r.animal_profile_id, r)
    return first


def _summary_fields(a: AnimalProfile, storage: Storage, nxt: HealthReminder | None) -> dict:
    return dict(
        id=a.id, animal_code=a.animal_code, animal_name=a.animal_name, animal_type=a.animal_type, breed=a.breed,
        gender=a.gender, date_of_birth=a.date_of_birth, estimated_age=a.estimated_age,
        profile_photo=to_file(storage, a.profile_photo) if a.profile_photo else None,
        next_reminder=to_reminder(nxt) if nxt else None, created_at=a.created_at,
    )


def to_detail(db: Session, a: AnimalProfile, storage: Storage) -> AnimalDetail:
    def count(q):
        return db.scalar(q) or 0

    files = select(func.count()).select_from(Upload).where(Upload.animal_profile_id == a.id)
    return AnimalDetail(
        **_summary_fields(a, storage, _next_reminders(db, [a.id]).get(a.id)),
        colour=a.colour, identifying_marks=a.identifying_marks, general_notes=a.general_notes,
        updated_at=a.updated_at,
        health_record_count=count(select(func.count()).select_from(AnimalHealthRecord)
                                  .where(AnimalHealthRecord.animal_profile_id == a.id)),
        photo_count=count(files.where(Upload.purpose == UploadPurpose.ANIMAL_PHOTO)),
        document_count=count(files.where(Upload.purpose == UploadPurpose.ANIMAL_DOCUMENT)),
    )


def to_record(r: AnimalHealthRecord, storage: Storage) -> HealthRecordOut:
    return HealthRecordOut(
        id=r.id, animal_profile_id=r.animal_profile_id, record_type=r.record_type, title=r.title,
        description=r.description, record_date=r.record_date, next_reminder_date=r.next_reminder_date,
        documents=[to_file(storage, u) for u in r.documents],
        reminder=to_reminder(r.reminder) if r.reminder else None,
        created_at=r.created_at, updated_at=r.updated_at,
    )


# ------------------------------------------------------------------------------- animals


def get_animal(db: Session, user: User, animal_id: int) -> AnimalProfile:
    a = db.get(AnimalProfile, animal_id)
    if a is None or a.owner_user_id != user.id:
        raise NotFound("Animal")
    return a


def _check_files(db: Session, user: User, animal: AnimalProfile | None, ids: list[int],
                 purposes: set[UploadPurpose]) -> list[Upload]:
    uploads = {u.id: u for u in db.scalars(select(Upload).where(Upload.id.in_(ids)).with_for_update()).all()}
    result = []
    for upload_id in ids:
        u = uploads.get(upload_id)
        ok = (u is not None and u.owner_user_id == user.id and u.purpose in purposes
              and u.status == UploadStatus.CONFIRMED
              and (u.animal_profile_id is None or (animal is not None and u.animal_profile_id == animal.id)))
        if not ok:
            kinds = " or ".join(sorted(p.value for p in purposes))
            raise BadRequest("invalid_file", f"Upload {upload_id} is not a confirmed {kinds} of yours "
                                             "(or it belongs to another animal)")
        result.append(u)
    return result


def _set_profile_photo(db: Session, user: User, a: AnimalProfile, upload_id: int | None) -> None:
    if upload_id is None:
        a.profile_photo = None
        return
    [u] = _check_files(db, user, a, [upload_id], {UploadPurpose.ANIMAL_PHOTO})
    u.animal_profile = a
    a.profile_photo = u


def create_animal(db: Session, user: User, data: AnimalCreate) -> AnimalProfile:
    s = get_settings()
    count = db.scalar(select(func.count()).select_from(AnimalProfile)
                      .where(AnimalProfile.owner_user_id == user.id)) or 0
    if count >= s.MAX_ANIMALS_PER_USER:
        raise AppError(429, "too_many_animals", f"You can keep up to {s.MAX_ANIMALS_PER_USER} animal profiles")
    a = AnimalProfile(**data.model_dump(exclude={"profile_photo_upload_id"}), owner_user_id=user.id,
                      animal_code=f"TMP-{utcnow():%H%M%S%f}-{user.id}"[:20])
    db.add(a)
    db.flush()
    a.animal_code = f"AN-{1000 + a.id}"
    _set_profile_photo(db, user, a, data.profile_photo_upload_id)
    db.commit()
    db.refresh(a)
    return a


def list_animals(db: Session, user: User, params: PageParams, animal_type: AnimalType | None,
                 storage: Storage) -> tuple[list[AnimalSummary], int]:
    q = select(AnimalProfile).where(AnimalProfile.owner_user_id == user.id)
    if animal_type is not None:
        q = q.where(AnimalProfile.animal_type == animal_type)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AnimalProfile.animal_name, AnimalProfile.id)
                      .offset(params.offset).limit(params.page_size)).unique().all()
    nxt = _next_reminders(db, [a.id for a in rows])
    return [AnimalSummary(**_summary_fields(a, storage, nxt.get(a.id))) for a in rows], total


def update_animal(db: Session, user: User, animal_id: int, data: AnimalUpdate) -> AnimalProfile:
    a = get_animal(db, user, animal_id)
    fields = data.model_dump(exclude_unset=True)
    if "profile_photo_upload_id" in fields:
        _set_profile_photo(db, user, a, fields.pop("profile_photo_upload_id"))
    for name, value in fields.items():
        setattr(a, name, value)
    db.commit()
    db.refresh(a)
    return a


def delete_animal(db: Session, storage: Storage, user: User, animal_id: int) -> None:
    """Deletes the profile with its health records, reminders, photos and documents."""
    a = get_animal(db, user, animal_id)
    files = list(db.scalars(select(Upload).where(Upload.animal_profile_id == a.id)).all())
    keys = [u.storage_key for u in files]
    a.profile_photo = None
    db.flush()
    for u in files:
        db.delete(u)
    db.flush()
    db.delete(a)  # health records and reminders go with it
    db.commit()
    for key in keys:  # after the commit: a storage error must not undo the delete
        try:
            storage.delete(key)
        except Exception:
            log.exception("Could not delete stored file %s", key)


# --------------------------------------------------------------------------------- files


def attach_files(db: Session, user: User, animal_id: int, data: AttachFiles) -> list[Upload]:
    a = get_animal(db, user, animal_id)
    record = None
    if data.health_record_id is not None:
        record = db.get(AnimalHealthRecord, data.health_record_id)
        if record is None or record.animal_profile_id != a.id:
            raise NotFound("Health record")
    uploads = _check_files(db, user, a, data.upload_ids, ANIMAL_PURPOSES)
    new = [u for u in uploads if u.animal_profile_id is None]
    have = db.scalar(select(func.count()).select_from(Upload).where(Upload.animal_profile_id == a.id)) or 0
    limit = get_settings().MAX_FILES_PER_ANIMAL
    if have + len(new) > limit:
        raise AppError(429, "too_many_files", f"An animal can have up to {limit} photos and documents")
    for u in uploads:
        u.animal_profile = a
        u.health_record = record
    db.commit()
    return uploads


def list_files(db: Session, user: User, animal_id: int, purpose: UploadPurpose | None,
               health_record_id: int | None) -> list[Upload]:
    a = get_animal(db, user, animal_id)
    q = select(Upload).where(Upload.animal_profile_id == a.id)
    if purpose is not None:
        q = q.where(Upload.purpose == purpose)
    if health_record_id is not None:
        q = q.where(Upload.health_record_id == health_record_id)
    return list(db.scalars(q.order_by(Upload.id.desc())).all())


def before_file_delete(db: Session, upload: Upload) -> None:
    """Called by upload_service.delete_upload: forget it as a profile photo first."""
    a = upload.animal_profile
    if a is not None and a.profile_photo_upload_id == upload.id:
        a.profile_photo = None
        db.flush()


# ------------------------------------------------------------------------- health records

_REMINDER_FOR_RECORD = {
    HealthRecordType.VACCINATION: (ReminderType.VACCINATION, "Next vaccination"),
    HealthRecordType.DEWORMING: (ReminderType.DEWORMING, "Next deworming"),
    HealthRecordType.CHECKUP: (ReminderType.CHECKUP, "Vet check-up"),
    HealthRecordType.VETERINARY_VISIT: (ReminderType.CHECKUP, "Vet check-up"),
}


def _schedule(r: HealthReminder) -> None:
    """(Re)compute remind_at and make the reminder pending again."""
    r.remind_at = local_to_utc(r.due_date - timedelta(days=r.remind_days_before),
                               get_settings().REMINDER_HOUR_LOCAL)
    r.status, r.notified_at, r.completed_at = ReminderStatus.SCHEDULED, None, None


def _sync_record_reminder(db: Session, record: AnimalHealthRecord) -> None:
    """Keep the record's reminder in step with next_reminder_date. Past dates get no reminder."""
    r, due = record.reminder, record.next_reminder_date
    rtype, label = _REMINDER_FOR_RECORD.get(record.record_type, (ReminderType.FOLLOW_UP, "Follow-up"))
    title = f"{label}: {record.title}"[:200]
    if due is None or due < local_today():
        if r is not None and r.due_date != due:
            record.reminder = None
            db.delete(r)
        return
    if r is None:
        r = HealthReminder(animal_profile_id=record.animal_profile_id, reminder_type=rtype, title=title,
                           due_date=due, remind_days_before=get_settings().REMINDER_DEFAULT_DAYS_BEFORE)
        r.health_record = record
        _schedule(r)
        db.add(r)
        return
    r.reminder_type, r.title = rtype, title
    if r.due_date != due:
        r.due_date = due
        _schedule(r)


def create_record(db: Session, user: User, animal_id: int, data: HealthRecordCreate) -> AnimalHealthRecord:
    a = get_animal(db, user, animal_id)
    record = AnimalHealthRecord(**data.model_dump(), animal_profile_id=a.id)
    db.add(record)
    db.flush()
    _sync_record_reminder(db, record)
    db.commit()
    db.refresh(record)
    return record


def list_records(db: Session, user: User, animal_id: int, params: PageParams,
                 record_type: HealthRecordType | None) -> tuple[list[AnimalHealthRecord], int]:
    a = get_animal(db, user, animal_id)
    q = select(AnimalHealthRecord).where(AnimalHealthRecord.animal_profile_id == a.id)
    if record_type is not None:
        q = q.where(AnimalHealthRecord.record_type == record_type)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AnimalHealthRecord.record_date.desc(), AnimalHealthRecord.id.desc())
                      .offset(params.offset).limit(params.page_size)).all()
    return list(rows), total


def get_record(db: Session, user: User, record_id: int) -> AnimalHealthRecord:
    r = db.get(AnimalHealthRecord, record_id)
    if r is None or r.animal.owner_user_id != user.id:
        raise NotFound("Health record")
    return r


def update_record(db: Session, user: User, record_id: int, data: HealthRecordUpdate) -> AnimalHealthRecord:
    r = get_record(db, user, record_id)
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(r, name, value)
    if r.next_reminder_date is not None and r.next_reminder_date <= r.record_date:
        raise BadRequest("invalid_dates", "next_reminder_date must be after record_date")
    _sync_record_reminder(db, r)
    db.commit()
    db.refresh(r)
    return r


def delete_record(db: Session, user: User, record_id: int) -> None:
    """The record's documents stay on the animal profile; its reminder is removed."""
    r = get_record(db, user, record_id)
    for u in r.documents:
        u.health_record = None
    if r.reminder is not None:
        db.delete(r.reminder)
    db.flush()
    db.delete(r)
    db.commit()


# ------------------------------------------------------------------------------ reminders


def create_reminder(db: Session, user: User, animal_id: int, data: ReminderCreate) -> HealthReminder:
    a = get_animal(db, user, animal_id)
    days = data.remind_days_before
    r = HealthReminder(
        animal_profile_id=a.id, reminder_type=data.reminder_type, title=data.title, notes=data.notes,
        due_date=data.due_date,
        remind_days_before=get_settings().REMINDER_DEFAULT_DAYS_BEFORE if days is None else days,
    )
    _schedule(r)
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


def list_reminders(db: Session, user: User, animal_id: int,
                   status: ReminderStatus | None) -> list[HealthReminder]:
    a = get_animal(db, user, animal_id)
    q = select(HealthReminder).where(HealthReminder.animal_profile_id == a.id)
    if status is not None:
        q = q.where(HealthReminder.status == status)
    return list(db.scalars(q.order_by(HealthReminder.due_date, HealthReminder.id)).unique().all())


def upcoming_reminders(db: Session, user: User, days: int) -> list[HealthReminder]:
    """Open reminders of all the user's animals due within `days` (overdue ones included)."""
    until = local_today() + timedelta(days=days)
    q = (select(HealthReminder).join(AnimalProfile, HealthReminder.animal_profile_id == AnimalProfile.id)
         .where(AnimalProfile.owner_user_id == user.id, HealthReminder.status != ReminderStatus.DONE,
                HealthReminder.due_date <= until)
         .order_by(HealthReminder.due_date, HealthReminder.id))
    return list(db.scalars(q).unique().all())


def get_reminder(db: Session, user: User, reminder_id: int) -> HealthReminder:
    r = db.get(HealthReminder, reminder_id)
    if r is None or r.animal.owner_user_id != user.id:
        raise NotFound("Reminder")
    return r


def update_reminder(db: Session, user: User, reminder_id: int, data: ReminderUpdate) -> HealthReminder:
    r = get_reminder(db, user, reminder_id)
    fields = data.model_dump(exclude_unset=True)
    if r.health_record_id is not None and "due_date" in fields and fields["due_date"] != r.due_date:
        raise Conflict("reminder_linked", "This reminder follows its health record: change the record's "
                                          "next_reminder_date instead")
    reschedule = any(k in fields and fields[k] != getattr(r, k) for k in ("due_date", "remind_days_before"))
    for name, value in fields.items():
        setattr(r, name, value)
    if reschedule:
        _schedule(r)
    db.commit()
    db.refresh(r)
    return r


def mark_done(db: Session, user: User, reminder_id: int) -> HealthReminder:
    r = get_reminder(db, user, reminder_id)
    if r.status != ReminderStatus.DONE:
        r.status, r.completed_at = ReminderStatus.DONE, utcnow()
        db.commit()
        db.refresh(r)
    return r


def delete_reminder(db: Session, user: User, reminder_id: int) -> None:
    r = get_reminder(db, user, reminder_id)
    if r.health_record_id is not None:
        raise Conflict("reminder_linked", "This reminder follows its health record: clear the record's "
                                          "next_reminder_date, or mark the reminder done")
    db.delete(r)
    db.commit()


# ------------------------------------------------------------------------ scheduler job


def send_due_reminders(db: Session, batch: int = 200) -> int:
    """Send an in-app notification for each reminder whose time has come (once each)."""
    due = db.scalars(
        select(HealthReminder)
        .where(HealthReminder.status == ReminderStatus.SCHEDULED, HealthReminder.remind_at <= utcnow())
        .order_by(HealthReminder.remind_at).limit(batch)
        .with_for_update(skip_locked=True)
    ).unique().all()
    today = local_today()
    for r in due:
        if r.due_date < today:
            when = f"was due on {r.due_date:%d %b %Y} (overdue)"
        elif r.due_date == today:
            when = "is due today"
        elif r.due_date == today + timedelta(days=1):
            when = "is due tomorrow"
        else:
            when = f"is due on {r.due_date:%d %b %Y}"
        message = f"{r.animal.animal_name}: {r.title} {when}."
        if r.notes:
            message += f" Note: {r.notes}"
        notes.notify(db, r.animal.owner_user_id, NT.HEALTH_REMINDER, f"Reminder for {r.animal.animal_name}",
                     message, "HEALTH_REMINDER", r.id)
        r.status, r.notified_at = ReminderStatus.SENT, utcnow()
    db.commit()
    return len(due)
