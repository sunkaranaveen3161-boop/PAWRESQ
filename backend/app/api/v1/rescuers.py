from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database.connection import get_db
from app.integrations.storage import Storage, get_storage
from app.models.rescuer import AssignmentStatus
from app.models.user import User, UserRole
from app.schemas.auth import AuthResponse
from app.schemas.common import Page, PageParams
from app.schemas.emergency import EmergencyDetail, EmergencySummary
from app.schemas.rescuer import (
    AssignmentOut,
    AvailabilityUpdate,
    CancelRequest,
    LocationUpdate,
    RejectRequest,
    RescuerAssignmentOut,
    RescuerProfileOut,
    RescuerProfileUpdate,
    RescuerRegister,
    RescueStatusUpdate,
)
from app.schemas.user import UserOut
from app.services import (
    auth_service,
    dispatch_service,
    emergency_service,
    rescuer_service,
)

router = APIRouter(prefix="/rescuers", tags=["Rescuers"])
require_rescuer = require_roles(UserRole.RESCUER)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(data: RescuerRegister, db: Session = Depends(get_db)):
    """Public. Creates a RESCUER account (approval PENDING) and logs it in. The rescuer gets
    requests only after an admin approves them and they set themselves AVAILABLE."""
    user = rescuer_service.register(db, data)
    tokens = auth_service.issue_tokens(user)
    return AuthResponse(**tokens.model_dump(), user=UserOut.model_validate(user))


@router.get("/profile", response_model=RescuerProfileOut)
def get_profile(user: User = Depends(require_rescuer), db: Session = Depends(get_db)):
    return rescuer_service.get_profile(db, user)


@router.put("/profile", response_model=RescuerProfileOut)
def update_profile(data: RescuerProfileUpdate, user: User = Depends(require_rescuer),
                   db: Session = Depends(get_db)):
    return rescuer_service.update_profile(db, user, data)


@router.put("/availability", response_model=RescuerProfileOut)
def set_availability(data: AvailabilityUpdate, user: User = Depends(require_rescuer),
                     db: Session = Depends(get_db)):
    """Only approved rescuers can go AVAILABLE. Also send a location update."""
    return rescuer_service.set_availability(db, user, data)


@router.put("/location", response_model=RescuerProfileOut)
def update_location(data: LocationUpdate, user: User = Depends(require_rescuer),
                    db: Session = Depends(get_db)):
    """Call when going available and every few minutes while available. Locations older than
    LOCATION_STALE_MINUTES are not used for nearby requests."""
    return rescuer_service.update_location(db, user, data)


@router.get("/assignments", response_model=Page[RescuerAssignmentOut])
def my_assignments(
    status: AssignmentStatus | None = Query(None, description="e.g. NOTIFIED for new requests"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(require_rescuer),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    items, total = dispatch_service.list_for_rescuer(db, user, status, params.offset, params.page_size)
    return Page[RescuerAssignmentOut](
        items=[RescuerAssignmentOut(**AssignmentOut.model_validate(a).model_dump(),
                                    report=EmergencySummary.model_validate(a.report)) for a in items],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.post("/assignments/{assignment_id}/accept", response_model=EmergencyDetail)
def accept(assignment_id: int, user: User = Depends(require_rescuer), db: Session = Depends(get_db),
           storage: Storage = Depends(get_storage)):
    """Accept a nearby request (the first rescuer to accept gets the case; others get 409
    `case_already_taken`) or confirm an admin assignment."""
    report = dispatch_service.accept(db, user, assignment_id)
    return emergency_service.to_detail(report, storage, user)


@router.post("/assignments/{assignment_id}/reject", response_model=AssignmentOut)
def reject(assignment_id: int, data: RejectRequest, user: User = Depends(require_rescuer),
           db: Session = Depends(get_db)):
    return dispatch_service.reject(db, user, assignment_id, data.reason)


@router.post("/assignments/{assignment_id}/cancel", response_model=AssignmentOut)
def cancel(assignment_id: int, data: CancelRequest, user: User = Depends(require_rescuer),
           db: Session = Depends(get_db)):
    """Withdraw from a case you accepted; it goes back to other nearby rescuers."""
    return dispatch_service.cancel(db, user, assignment_id, data.reason)


@router.put("/emergencies/{report_id}/status", response_model=EmergencyDetail)
def update_status(report_id: int, data: RescueStatusUpdate, user: User = Depends(require_rescuer),
                  db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """ACCEPTED → ON_THE_WAY → RESCUED, or UNABLE_TO_RESCUE (with a note). Only the rescuer
    who has the case."""
    report = dispatch_service.update_rescue_status(db, user, report_id, data)
    return emergency_service.to_detail(report, storage, user)
