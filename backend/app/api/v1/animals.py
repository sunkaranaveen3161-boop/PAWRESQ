"""Personal animal records. Everything is private to the owner (admins included get 404)."""
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.integrations.storage import Storage, get_storage
from app.models.animal import HealthRecordType, ReminderStatus
from app.models.emergency import AnimalType
from app.models.upload import UploadPurpose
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
from app.schemas.common import Page, PageParams
from app.services import animal_service as svc

router = APIRouter(tags=["Animal profiles & health records"])
NO_CONTENT = status.HTTP_204_NO_CONTENT


# ------------------------------------------------------------------------------- animals


@router.post("/animals", response_model=AnimalDetail, status_code=status.HTTP_201_CREATED)
def create_animal(data: AnimalCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
                  storage: Storage = Depends(get_storage)):
    """Upload the profile photo first (`/uploads`, purpose ANIMAL_PHOTO), then pass its id."""
    return svc.to_detail(db, svc.create_animal(db, user, data), storage)


@router.get("/animals", response_model=Page[AnimalSummary])
def list_animals(animal_type: AnimalType | None = None, page: int = Query(1, ge=1),
                 page_size: int = Query(20, ge=1, le=100), user: User = Depends(get_current_user),
                 db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """Your animals, by name, each with its next open reminder."""
    params = PageParams(page=page, page_size=page_size)
    items, total = svc.list_animals(db, user, params, animal_type, storage)
    return Page[AnimalSummary](items=items, total=total, page=page, page_size=page_size)


@router.get("/animals/{animal_id}", response_model=AnimalDetail)
def get_animal(animal_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
               storage: Storage = Depends(get_storage)):
    return svc.to_detail(db, svc.get_animal(db, user, animal_id), storage)


@router.put("/animals/{animal_id}", response_model=AnimalDetail)
def update_animal(animal_id: int, data: AnimalUpdate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    return svc.to_detail(db, svc.update_animal(db, user, animal_id, data), storage)


@router.delete("/animals/{animal_id}", status_code=NO_CONTENT)
def delete_animal(animal_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
                  storage: Storage = Depends(get_storage)):
    """Deletes the profile with its health records, reminders, photos and documents."""
    svc.delete_animal(db, storage, user, animal_id)
    return Response(status_code=NO_CONTENT)


# --------------------------------------------------------------------------------- files


@router.post("/animals/{animal_id}/files", response_model=list[AnimalFile])
def attach_files(animal_id: int, data: AttachFiles, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """Add confirmed ANIMAL_PHOTO / ANIMAL_DOCUMENT uploads (e.g. a vaccination certificate) to the
    animal, optionally linked to one health record. Sending a file already on this animal moves it
    to the given record (or unlinks it with no record). Delete a file with `DELETE /uploads/{id}`."""
    return [svc.to_file(storage, u) for u in svc.attach_files(db, user, animal_id, data)]


@router.get("/animals/{animal_id}/files", response_model=list[AnimalFile])
def list_files(animal_id: int, purpose: UploadPurpose | None = None, health_record_id: int | None = None,
               user: User = Depends(get_current_user), db: Session = Depends(get_db),
               storage: Storage = Depends(get_storage)):
    """Newest first. `purpose=ANIMAL_PHOTO` for the gallery, `ANIMAL_DOCUMENT` for documents."""
    return [svc.to_file(storage, u) for u in svc.list_files(db, user, animal_id, purpose, health_record_id)]


# ------------------------------------------------------------------------ health records


@router.post("/animals/{animal_id}/health-records", response_model=HealthRecordOut,
             status_code=status.HTTP_201_CREATED)
def create_record(animal_id: int, data: HealthRecordCreate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """Vaccination, deworming, illness, treatment, medication, vet visit, check-up or other.
    With `next_reminder_date` (today or later) a reminder is created automatically."""
    return svc.to_record(svc.create_record(db, user, animal_id, data), storage)


@router.get("/animals/{animal_id}/health-records", response_model=Page[HealthRecordOut])
def list_records(animal_id: int, record_type: HealthRecordType | None = None, page: int = Query(1, ge=1),
                 page_size: int = Query(20, ge=1, le=100), user: User = Depends(get_current_user),
                 db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """Health history, newest first."""
    rows, total = svc.list_records(db, user, animal_id, PageParams(page=page, page_size=page_size), record_type)
    return Page[HealthRecordOut](items=[svc.to_record(r, storage) for r in rows], total=total, page=page,
                                 page_size=page_size)


@router.get("/health-records/{record_id}", response_model=HealthRecordOut)
def get_record(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
               storage: Storage = Depends(get_storage)):
    return svc.to_record(svc.get_record(db, user, record_id), storage)


@router.put("/health-records/{record_id}", response_model=HealthRecordOut)
def update_record(record_id: int, data: HealthRecordUpdate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    return svc.to_record(svc.update_record(db, user, record_id, data), storage)


@router.delete("/health-records/{record_id}", status_code=NO_CONTENT)
def delete_record(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Its documents stay on the animal's profile; its reminder is removed."""
    svc.delete_record(db, user, record_id)
    return Response(status_code=NO_CONTENT)


# ----------------------------------------------------------------------------- reminders


@router.post("/animals/{animal_id}/reminders", response_model=ReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder(animal_id: int, data: ReminderCreate, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """An in-app notification is sent at 9 am (local) `remind_days_before` days before `due_date`."""
    return svc.to_reminder(svc.create_reminder(db, user, animal_id, data))


@router.get("/animals/{animal_id}/reminders", response_model=list[ReminderOut])
def list_reminders(animal_id: int, status: ReminderStatus | None = None, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    return [svc.to_reminder(r) for r in svc.list_reminders(db, user, animal_id, status)]


@router.get("/reminders/upcoming", response_model=list[ReminderOut])
def upcoming_reminders(days: int = Query(30, ge=1, le=365), user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Open reminders for all your animals due in the next `days` days, overdue ones first."""
    return [svc.to_reminder(r) for r in svc.upcoming_reminders(db, user, days)]


@router.put("/reminders/{reminder_id}", response_model=ReminderOut)
def update_reminder(reminder_id: int, data: ReminderUpdate, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Changing the date or `remind_days_before` schedules the notification again."""
    return svc.to_reminder(svc.update_reminder(db, user, reminder_id, data))


@router.put("/reminders/{reminder_id}/done", response_model=ReminderOut)
def mark_done(reminder_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.to_reminder(svc.mark_done(db, user, reminder_id))


@router.delete("/reminders/{reminder_id}", status_code=NO_CONTENT)
def delete_reminder(reminder_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.delete_reminder(db, user, reminder_id)
    return Response(status_code=NO_CONTENT)
