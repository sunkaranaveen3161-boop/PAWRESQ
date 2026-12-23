from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.connection import get_db
from app.integrations.storage import Storage, get_storage
from app.models.rescuer import ApprovalStatus, AvailabilityStatus
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.emergency import EmergencyDetail
from app.schemas.rescuer import (
    AdminAssignmentOut,
    ApprovalUpdate,
    AssignmentOut,
    AssignRequest,
    AvailableRescuer,
    NotifyRescuersRequest,
    NotifyResult,
    RescuerOut,
)
from app.services import dispatch_service, emergency_service, rescuer_service

router = APIRouter(prefix="/admin", tags=["Admin: Rescue coordination"])


@router.get("/rescuers", response_model=Page[RescuerOut])
def list_rescuers(
    approval_status: ApprovalStatus | None = None,
    availability_status: AvailabilityStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    items, total = rescuer_service.list_rescuers(db, params, approval_status, availability_status)
    return Page[RescuerOut](items=[RescuerOut.model_validate(p) for p in items], total=total,
                            page=params.page, page_size=params.page_size)


@router.put("/rescuers/{user_id}/approval", response_model=RescuerOut)
def set_approval(user_id: int, data: ApprovalUpdate, admin: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    return rescuer_service.set_approval(db, admin, user_id, data)


@router.get("/available-rescuers", response_model=list[AvailableRescuer])
def available_rescuers(emergency_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Approved, active rescuers for this case with distance, availability and whether they
    are busy. `eligible` ones would get an automatic nearby request."""
    return dispatch_service.available_rescuers(db, emergency_id)


@router.post("/emergency-reports/{report_id}/assign", response_model=EmergencyDetail)
def assign(report_id: int, data: AssignRequest, admin: User = Depends(require_admin),
           db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """For a case without a rescuer (AWAITING_RESCUER or UNDER_REVIEW). The case becomes
    ASSIGNED and the rescuer confirms or declines it."""
    report = dispatch_service.admin_assign(db, admin, report_id, data.rescuer_id, data.note)
    return emergency_service.to_detail(report, storage, admin)


@router.post("/emergency-reports/{report_id}/reassign", response_model=EmergencyDetail)
def reassign(report_id: int, data: AssignRequest, admin: User = Depends(require_admin),
             db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    """Move a case that has a rescuer (ASSIGNED, ACCEPTED, ON_THE_WAY) to another rescuer."""
    report = dispatch_service.admin_reassign(db, admin, report_id, data.rescuer_id, data.note)
    return emergency_service.to_detail(report, storage, admin)


@router.post("/emergency-reports/{report_id}/notify-rescuers", response_model=NotifyResult)
def notify_rescuers(report_id: int, data: NotifyRescuersRequest, admin: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    """Send the request again to eligible rescuers who haven't got it yet, optionally with a
    larger radius. Moves an UNDER_REVIEW case back to AWAITING_RESCUER."""
    return dispatch_service.admin_notify_rescuers(db, admin, report_id, data.radius_km)


@router.get("/emergency-reports/{report_id}/assignment-history", response_model=list[AdminAssignmentOut])
def assignment_history(report_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [
        AdminAssignmentOut(**AssignmentOut.model_validate(a).model_dump(), rescuer_name=a.rescuer.name)
        for a in dispatch_service.assignment_history(db, report_id)
    ]
