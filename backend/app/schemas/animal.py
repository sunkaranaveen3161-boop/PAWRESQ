from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.animal import Gender, HealthRecordType, ReminderStatus, ReminderType
from app.models.emergency import AnimalType
from app.models.upload import DocumentType, UploadPurpose
from app.utils.dates import local_today


def _strip(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def _not_future(v: date | None, field: str) -> date | None:
    if v is not None and v > local_today():
        raise ValueError(f"{field} can't be in the future")
    return v


# ------------------------------------------------------------------------------------ files


class AnimalFile(BaseModel):
    upload_id: int
    purpose: UploadPurpose
    document_type: DocumentType | None
    filename: str
    content_type: str
    file_size: int
    health_record_id: int | None
    created_at: datetime
    url: str
    expires_in: int


class AttachFiles(BaseModel):
    upload_ids: list[int] = Field(min_length=1, max_length=10,
                                  description="Your confirmed ANIMAL_PHOTO / ANIMAL_DOCUMENT uploads")
    health_record_id: int | None = Field(None, description="Optional: link the files to one health record")

    @field_validator("upload_ids")
    @classmethod
    def unique_ids(cls, v: list[int]) -> list[int]:
        if len(set(v)) != len(v):
            raise ValueError("upload_ids must not repeat")
        return v


# ---------------------------------------------------------------------------------- animals

_ANIMAL_TEXT = ("animal_name", "breed", "estimated_age", "colour", "identifying_marks", "general_notes")


class AnimalCreate(BaseModel):
    animal_name: str = Field(min_length=1, max_length=100)
    animal_type: AnimalType
    breed: str | None = Field(None, max_length=100)
    date_of_birth: date | None = None
    estimated_age: str | None = Field(None, max_length=50, description='When the birth date is unknown, e.g. "about 2 years"')
    gender: Gender = Gender.UNKNOWN
    colour: str | None = Field(None, max_length=100)
    identifying_marks: str | None = Field(None, max_length=500)
    general_notes: str | None = Field(None, max_length=2000)
    profile_photo_upload_id: int | None = Field(None, description="A confirmed ANIMAL_PHOTO upload of yours")

    @field_validator(*_ANIMAL_TEXT, mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("date_of_birth")
    @classmethod
    def dob_not_future(cls, v):
        return _not_future(v, "date_of_birth")


class AnimalUpdate(BaseModel):
    """Only the fields sent are changed. Send null to clear an optional field."""

    animal_name: str | None = Field(None, min_length=1, max_length=100)
    animal_type: AnimalType | None = None
    breed: str | None = Field(None, max_length=100)
    date_of_birth: date | None = None
    estimated_age: str | None = Field(None, max_length=50)
    gender: Gender | None = None
    colour: str | None = Field(None, max_length=100)
    identifying_marks: str | None = Field(None, max_length=500)
    general_notes: str | None = Field(None, max_length=2000)
    profile_photo_upload_id: int | None = Field(None, description="null removes the profile photo")

    @field_validator(*_ANIMAL_TEXT, mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("date_of_birth")
    @classmethod
    def dob_not_future(cls, v):
        return _not_future(v, "date_of_birth")

    @model_validator(mode="after")
    def required_not_cleared(self):
        for name in ("animal_name", "animal_type", "gender"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} can't be cleared")
        return self


class AnimalSummary(BaseModel):
    id: int
    animal_code: str
    animal_name: str
    animal_type: AnimalType
    breed: str | None
    gender: Gender
    date_of_birth: date | None
    estimated_age: str | None
    profile_photo: AnimalFile | None
    next_reminder: "ReminderOut | None" = None
    created_at: datetime


class AnimalDetail(AnimalSummary):
    colour: str | None
    identifying_marks: str | None
    general_notes: str | None
    updated_at: datetime
    health_record_count: int
    photo_count: int
    document_count: int


# ---------------------------------------------------------------------------- health records


class HealthRecordCreate(BaseModel):
    record_type: HealthRecordType
    title: str = Field(min_length=1, max_length=200, description='e.g. "Rabies vaccine", "Deworming tablet"')
    description: str | None = Field(None, max_length=5000, description="Vet, clinic, medicine, dose, notes")
    record_date: date
    next_reminder_date: date | None = Field(
        None, description="Next dose / follow-up. If today or later, a reminder is set automatically")

    @field_validator("title", "description", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("record_date")
    @classmethod
    def date_not_future(cls, v):
        return _not_future(v, "record_date")

    @model_validator(mode="after")
    def next_after_record(self):
        if self.next_reminder_date is not None and self.next_reminder_date <= self.record_date:
            raise ValueError("next_reminder_date must be after record_date")
        return self


class HealthRecordUpdate(BaseModel):
    """Only the fields sent are changed. next_reminder_date: null removes the reminder."""

    record_type: HealthRecordType | None = None
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)
    record_date: date | None = None
    next_reminder_date: date | None = None

    @field_validator("title", "description", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("record_date")
    @classmethod
    def date_not_future(cls, v):
        return _not_future(v, "record_date")

    @model_validator(mode="after")
    def required_not_cleared(self):
        for name in ("record_type", "title", "record_date"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} can't be cleared")
        return self


class HealthRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    animal_profile_id: int
    record_type: HealthRecordType
    title: str
    description: str | None
    record_date: date
    next_reminder_date: date | None
    documents: list[AnimalFile]
    reminder: "ReminderOut | None"
    created_at: datetime
    updated_at: datetime
    note: str = "Entered by the owner; not a veterinary-verified record."


# --------------------------------------------------------------------------------- reminders


class ReminderCreate(BaseModel):
    reminder_type: ReminderType = ReminderType.CUSTOM
    title: str = Field(min_length=1, max_length=200)
    notes: str | None = Field(None, max_length=1000)
    due_date: date
    remind_days_before: int | None = Field(None, ge=0, le=30, description="Default 1: the day before, at 9 am")

    @field_validator("title", "notes", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("due_date")
    @classmethod
    def not_past(cls, v: date) -> date:
        if v < local_today():
            raise ValueError("due_date can't be in the past")
        return v


class ReminderUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    notes: str | None = Field(None, max_length=1000)
    due_date: date | None = None
    remind_days_before: int | None = Field(None, ge=0, le=30)

    @field_validator("title", "notes", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("due_date")
    @classmethod
    def not_past(cls, v):
        if v is not None and v < local_today():
            raise ValueError("due_date can't be in the past")
        return v

    @model_validator(mode="after")
    def required_not_cleared(self):
        for name in ("title", "due_date", "remind_days_before"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} can't be cleared")
        return self


class ReminderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    animal_profile_id: int
    animal_name: str
    health_record_id: int | None
    reminder_type: ReminderType
    title: str
    notes: str | None
    due_date: date
    remind_days_before: int
    remind_at: datetime = Field(description="UTC time the in-app notification is sent")
    status: ReminderStatus
    notified_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


AnimalSummary.model_rebuild()
AnimalDetail.model_rebuild()
HealthRecordOut.model_rebuild()
