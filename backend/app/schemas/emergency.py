from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.emergency import (
    AIDescriptionStatus,
    AnimalType,
    EmergencyStatus,
    EmergencyType,
)

_PHONE = r"^\+?[0-9][0-9 \-]{6,18}[0-9]$"


def _strip(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class EmergencyCreate(BaseModel):
    animal_type: AnimalType
    emergency_type: EmergencyType
    description: str | None = Field(None, max_length=2000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    address: str = Field(min_length=3, max_length=255, description="Human-readable location")
    contact_phone: str | None = Field(None, pattern=_PHONE)
    image_upload_ids: list[int] = Field(
        min_length=1, description="Confirmed EMERGENCY_IMAGE uploads (see /uploads)"
    )

    @field_validator("description", "address", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("image_upload_ids")
    @classmethod
    def unique_ids(cls, v: list[int]) -> list[int]:
        if len(set(v)) != len(v):
            raise ValueError("image_upload_ids must not repeat")
        return v


class EmergencyUpdate(BaseModel):
    """Reporter edits, only before a rescuer takes the case. Omitted fields are unchanged."""

    emergency_type: EmergencyType | None = None
    description: str | None = Field(None, max_length=2000)
    address: str | None = Field(None, min_length=3, max_length=255)
    contact_phone: str | None = Field(None, pattern=_PHONE)

    @field_validator("description", "address", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)


class EmergencyClose(BaseModel):
    note: str | None = Field(None, max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)


class ReportImage(BaseModel):
    upload_id: int
    purpose: str = Field(description="EMERGENCY_IMAGE (reporter) or RESCUE_COMPLETION_IMAGE (rescuer)")
    content_type: str
    url: str = Field(description="Short-lived download link")
    expires_in: int


class StatusHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: EmergencyStatus | None
    to_status: EmergencyStatus
    changed_by_user_id: int | None
    note: str | None
    created_at: datetime


class PersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str | None


class EmergencySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_code: str
    animal_type: AnimalType
    emergency_type: EmergencyType
    address: str
    latitude: float
    longitude: float
    status: EmergencyStatus
    assigned_rescuer_id: int | None
    created_at: datetime
    updated_at: datetime


class EmergencyDetail(EmergencySummary):
    description: str | None
    contact_phone: str | None
    ai_description: str | None = Field(
        description="AI description of the photo. May be inaccurate; never a diagnosis."
    )
    ai_description_status: AIDescriptionStatus
    closed_at: datetime | None
    reporter: PersonOut
    assigned_rescuer: PersonOut | None
    images: list[ReportImage]
    history: list[StatusHistoryOut]
