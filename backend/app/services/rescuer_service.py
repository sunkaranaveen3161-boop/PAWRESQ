"""Rescuer accounts: registration, profile, availability, location, admin approval."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound
from app.database.base import utcnow
from app.models.notification import NotificationType as NT
from app.models.rescuer import ApprovalStatus, AvailabilityStatus, RescuerProfile
from app.models.user import User, UserRole
from app.schemas.common import PageParams
from app.schemas.rescuer import (
    ApprovalUpdate,
    AvailabilityUpdate,
    LocationUpdate,
    RescuerProfileUpdate,
    RescuerRegister,
)
from app.schemas.user import UserRegister
from app.services import notification_service as notes
from app.services.auth_service import create_user

ENTITY = "RESCUER"


def register(db: Session, data: RescuerRegister) -> User:
    """Creates a RESCUER account plus a profile waiting for admin approval, in one transaction."""
    user = create_user(
        db, UserRegister(name=data.name, email=data.email, phone=data.phone, password=data.password),
        role=UserRole.RESCUER, commit=False,
    )
    has_location = data.latitude is not None
    db.add(RescuerProfile(
        user_id=user.id,
        experience=data.experience,
        supported_animal_types=[t.value for t in data.supported_animal_types],
        address=data.address,
        latitude=data.latitude,
        longitude=data.longitude,
        last_location_updated_at=utcnow() if has_location else None,
        availability_status=AvailabilityStatus.UNAVAILABLE,
        approval_status=ApprovalStatus.PENDING,
    ))
    notes.notify_admins(db, NT.RESCUER_APPLICATION, "New rescuer application",
                        f"{user.name} registered as a rescuer and is waiting for approval.", ENTITY, user.id)
    db.commit()
    db.refresh(user)
    return user


def get_profile(db: Session, user: User) -> RescuerProfile:
    profile = db.scalar(select(RescuerProfile).where(RescuerProfile.user_id == user.id))
    if profile is None:
        raise NotFound("Rescuer profile")
    return profile


def update_profile(db: Session, user: User, data: RescuerProfileUpdate) -> RescuerProfile:
    profile = get_profile(db, user)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("supported_animal_types", ...) is None:
        changes.pop("supported_animal_types", None)  # null means "no change"
    if "supported_animal_types" in changes:
        changes["supported_animal_types"] = [t.value for t in data.supported_animal_types]
    for field, value in changes.items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


def set_availability(db: Session, user: User, data: AvailabilityUpdate) -> RescuerProfile:
    profile = get_profile(db, user)
    if (data.availability_status == AvailabilityStatus.AVAILABLE
            and profile.approval_status != ApprovalStatus.APPROVED):
        raise Conflict("not_approved", "You can go available once an admin approves your account")
    profile.availability_status = data.availability_status
    db.commit()
    db.refresh(profile)
    return profile


def update_location(db: Session, user: User, data: LocationUpdate) -> RescuerProfile:
    """Apps call this when the rescuer goes available and then every few minutes while available."""
    profile = get_profile(db, user)
    profile.latitude, profile.longitude = data.latitude, data.longitude
    profile.last_location_updated_at = utcnow()
    db.commit()
    db.refresh(profile)
    return profile


def list_rescuers(
    db: Session, params: PageParams, approval_status: ApprovalStatus | None = None,
    availability_status: AvailabilityStatus | None = None,
) -> tuple[list[RescuerProfile], int]:
    q = select(RescuerProfile)
    if approval_status is not None:
        q = q.where(RescuerProfile.approval_status == approval_status)
    if availability_status is not None:
        q = q.where(RescuerProfile.availability_status == availability_status)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(RescuerProfile.created_at.desc(), RescuerProfile.id.desc())
        .offset(params.offset).limit(params.page_size)
    ).unique().all()
    return list(items), total


def set_approval(db: Session, admin: User, user_id: int, data: ApprovalUpdate) -> RescuerProfile:
    profile = db.scalar(select(RescuerProfile).where(RescuerProfile.user_id == user_id))
    if profile is None:
        raise NotFound("Rescuer")
    profile.approval_status = data.approval_status
    if data.approval_status == ApprovalStatus.APPROVED:
        profile.rejection_note = None
        message = "Your rescuer account is approved. Set yourself as available to receive rescue requests."
    else:
        profile.rejection_note = data.note
        profile.availability_status = AvailabilityStatus.UNAVAILABLE
        message = "Your rescuer application was not approved." + (f" Note: {data.note}" if data.note else "")
    notes.notify(db, user_id, NT.RESCUER_APPROVAL, f"Rescuer account {data.approval_status.value.lower()}",
                 message, ENTITY, user_id)
    db.commit()
    db.refresh(profile)
    return profile
