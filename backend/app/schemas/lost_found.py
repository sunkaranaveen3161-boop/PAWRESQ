from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.emergency import AnimalType
from app.models.lost_found import LostFoundStatus, LostFoundType, MatchingStatus
from app.schemas.emergency import ReportImage


def _strip(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


_TEXT_FIELDS = ("animal_name", "breed", "colour", "identifying_marks", "description",
                "location_description", "contact_details")


class LostFoundCreate(BaseModel):
    report_type: LostFoundType
    animal_type: AnimalType
    animal_name: str | None = Field(None, max_length=100)
    breed: str | None = Field(None, max_length=100)
    colour: str | None = Field(None, max_length=100)
    identifying_marks: str | None = Field(None, max_length=500)
    description: str | None = Field(None, max_length=2000)
    latitude: float = Field(ge=-90, le=90, description="Last-seen (LOST) or found (FOUND) location")
    longitude: float = Field(ge=-180, le=180)
    location_description: str = Field(min_length=3, max_length=255)
    incident_date: date = Field(description="Date lost or found")
    contact_details: str | None = Field(None, max_length=255, description="Defaults to your phone")
    image_upload_ids: list[int] = Field(min_length=1, description="Confirmed LOST_FOUND_IMAGE uploads")

    @field_validator(*_TEXT_FIELDS, mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("incident_date")
    @classmethod
    def not_in_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("incident_date can't be in the future")
        return v

    @field_validator("image_upload_ids")
    @classmethod
    def unique_ids(cls, v: list[int]) -> list[int]:
        if len(set(v)) != len(v):
            raise ValueError("image_upload_ids must not repeat")
        return v


class LostFoundUpdate(BaseModel):
    """Owner edits while ACTIVE. Report type, animal type, location and photos can't change
    (post a new report instead). Omitted or null fields are unchanged."""

    animal_name: str | None = Field(None, max_length=100)
    breed: str | None = Field(None, max_length=100)
    colour: str | None = Field(None, max_length=100)
    identifying_marks: str | None = Field(None, max_length=500)
    description: str | None = Field(None, max_length=2000)
    contact_details: str | None = Field(None, max_length=255)

    @field_validator("animal_name", "breed", "colour", "identifying_marks", "description", "contact_details",
                     mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)


class ResolveRequest(BaseModel):
    status: Literal[LostFoundStatus.REUNITED, LostFoundStatus.RESOLVED]
    match_id: int | None = Field(
        None, description="With REUNITED: the confirmed match. Both reports are then marked REUNITED."
    )


class LostFoundSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_code: str
    user_id: int
    report_type: LostFoundType
    animal_type: AnimalType
    animal_name: str | None
    breed: str | None
    colour: str | None
    location_description: str
    latitude: float
    longitude: float
    incident_date: date
    status: LostFoundStatus
    created_at: datetime
    distance_km: float | None = Field(None, description="Only with a near= search")
    thumbnail: ReportImage | None = None


class LostFoundDetail(LostFoundSummary):
    identifying_marks: str | None
    description: str | None
    contact_details: str | None
    reporter_name: str
    matching_status: MatchingStatus
    resolved_at: datetime | None
    updated_at: datetime
    images: list[ReportImage]


class MatchOut(BaseModel):
    id: int
    image_score: float
    final_score: float
    distance_km: float
    created_at: datetime
    other_report: LostFoundSummary
    note: str = "A match score is a hint, not proof. Compare the photos and identifying marks."
