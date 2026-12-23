from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.models.emergency import AnimalType, EmergencyStatus
from app.models.rescuer import ApprovalStatus, AssignmentStatus, AvailabilityStatus
from app.schemas.emergency import EmergencySummary
from app.schemas.user import Name, Password, Phone, UserOut


def _strip(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def _unique_types(v: list[AnimalType]) -> list[AnimalType]:
    if len(set(v)) != len(v):
        raise ValueError("supported_animal_types must not repeat")
    return v


class RescuerRegister(BaseModel):
    name: Name
    email: EmailStr
    phone: Phone = Field(description="Required: the reporter and admin need to reach rescuers")
    password: Password
    experience: str | None = Field(None, max_length=2000)
    supported_animal_types: list[AnimalType] = Field(min_length=1)
    address: str | None = Field(None, max_length=255)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

    @field_validator("experience", "address", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("supported_animal_types")
    @classmethod
    def unique_types(cls, v):
        return _unique_types(v)

    @model_validator(mode="after")
    def check(self):
        if not self.phone:
            raise ValueError("phone is required for rescuers")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Give both latitude and longitude, or neither")
        return self


class RescuerProfileUpdate(BaseModel):
    experience: str | None = Field(None, max_length=2000)
    supported_animal_types: list[AnimalType] | None = Field(None, min_length=1)
    address: str | None = Field(None, max_length=255)

    @field_validator("experience", "address", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @field_validator("supported_animal_types")
    @classmethod
    def unique_types(cls, v):
        return v if v is None else _unique_types(v)


class AvailabilityUpdate(BaseModel):
    availability_status: AvailabilityStatus


class LocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class RescuerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    experience: str | None
    supported_animal_types: list[str]
    address: str | None
    latitude: float | None
    longitude: float | None
    last_location_updated_at: datetime | None
    availability_status: AvailabilityStatus
    approval_status: ApprovalStatus
    rejection_note: str | None
    created_at: datetime


class RescuerOut(RescuerProfileOut):
    """Profile plus the account it belongs to (admin views)."""

    user: UserOut


class ApprovalUpdate(BaseModel):
    approval_status: Literal[ApprovalStatus.APPROVED, ApprovalStatus.REJECTED]
    note: str | None = Field(None, max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)


class RejectRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


class CancelRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


class RescueStatusUpdate(BaseModel):
    status: Literal[EmergencyStatus.ON_THE_WAY, EmergencyStatus.RESCUED, EmergencyStatus.UNABLE_TO_RESCUE]
    note: str | None = Field(None, max_length=500)
    completion_image_ids: list[int] = Field(
        default_factory=list, max_length=5,
        description="Optional confirmed RESCUE_COMPLETION_IMAGE uploads (only with RESCUED)",
    )

    @field_validator("note", mode="before")
    @classmethod
    def strip_text(cls, v):
        return _strip(v)

    @model_validator(mode="after")
    def check(self):
        if self.status == EmergencyStatus.UNABLE_TO_RESCUE and not self.note:
            raise ValueError("A note explaining why is required for UNABLE_TO_RESCUE")
        if self.completion_image_ids and self.status != EmergencyStatus.RESCUED:
            raise ValueError("completion_image_ids can only be sent with RESCUED")
        if len(set(self.completion_image_ids)) != len(self.completion_image_ids):
            raise ValueError("completion_image_ids must not repeat")
        return self


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    emergency_report_id: int
    rescuer_id: int
    assignment_status: AssignmentStatus
    distance_km: float | None
    assignment_round: int
    assigned_by_admin_id: int | None
    notified_at: datetime
    responded_at: datetime | None
    accepted_at: datetime | None
    rejection_reason: str | None


class RescuerAssignmentOut(AssignmentOut):
    """What a rescuer sees in their request list."""

    report: EmergencySummary


class AdminAssignmentOut(AssignmentOut):
    rescuer_name: str


class AssignRequest(BaseModel):
    rescuer_id: int
    note: str | None = Field(None, max_length=500)


class NotifyRescuersRequest(BaseModel):
    radius_km: float | None = Field(None, gt=0, description="Defaults to NOTIFY_RADIUS_KM")


class NotifyResult(BaseModel):
    notified: int
    radius_km: float
    status: EmergencyStatus


class AvailableRescuer(BaseModel):
    user_id: int
    name: str
    phone: str | None
    distance_km: float | None
    availability_status: AvailabilityStatus
    supports_animal_type: bool
    location_fresh: bool
    busy: bool
    eligible: bool = Field(description="Would receive an automatic nearby request right now")
