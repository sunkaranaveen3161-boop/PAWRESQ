from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session, sessionmaker

from app.ai.image_observation import describe_report_images
from app.core.dependencies import get_current_user, require_admin
from app.database.connection import get_db, get_session_factory
from app.integrations.groq_client import GroqVisionClient, get_vision_client
from app.integrations.storage import Storage, get_storage
from app.models.emergency import (
    AIDescriptionStatus,
    AnimalType,
    EmergencyStatus,
    EmergencyType,
)
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.emergency import (
    EmergencyClose,
    EmergencyCreate,
    EmergencyDetail,
    EmergencySummary,
    EmergencyUpdate,
)
from app.services import emergency_service

router = APIRouter(prefix="/emergency-reports", tags=["Emergency reports"])
admin_router = APIRouter(prefix="/admin/emergency-reports", tags=["Admin: Emergencies"])


def _summaries(items, total, params: PageParams) -> Page[EmergencySummary]:
    return Page[EmergencySummary](
        items=[EmergencySummary.model_validate(r) for r in items],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.post("", response_model=EmergencyDetail, status_code=status.HTTP_201_CREATED)
def create_report(
    data: EmergencyCreate,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    session_factory: sessionmaker = Depends(get_session_factory),
    vision: GroqVisionClient | None = Depends(get_vision_client),
):
    """Report an animal emergency. Upload the photos first (`/uploads`, purpose
    EMERGENCY_IMAGE) and pass their ids. The AI photo description (if enabled) is written in
    the background: re-fetch the report to see it."""
    report = emergency_service.create_report(db, user, data)
    if report.ai_description_status == AIDescriptionStatus.PENDING:
        background.add_task(describe_report_images, report.id, session_factory, storage, vision)
    return emergency_service.to_detail(report, storage, user)


@router.get("/my", response_model=Page[EmergencySummary])
def my_reports(
    status: EmergencyStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    items, total = emergency_service.list_mine(db, user, params, status)
    return _summaries(items, total, params)


@router.get("/{report_id}", response_model=EmergencyDetail)
def get_report(
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    """Visible to the reporter, the assigned rescuer and admins."""
    report = emergency_service.get_for_viewer(db, user, report_id)
    return emergency_service.to_detail(report, storage, user)


@router.put("/{report_id}", response_model=EmergencyDetail)
def update_report(
    report_id: int,
    data: EmergencyUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    """Reporter only, and only before a rescuer has taken the case."""
    report = emergency_service.update_report(db, user, report_id, data)
    return emergency_service.to_detail(report, storage, user)


@router.post("/{report_id}/close", response_model=EmergencyDetail)
def close_report(
    report_id: int,
    data: EmergencyClose,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    """Admin: close any open case (a note is required unless it is RESCUED or
    UNABLE_TO_RESCUE). Reporter: withdraw the report before a rescuer has taken it."""
    report = emergency_service.close_report(db, user, report_id, data.note)
    return emergency_service.to_detail(report, storage, user)


@admin_router.get("", response_model=Page[EmergencySummary])
def admin_list_reports(
    status: EmergencyStatus | None = None,
    animal_type: AnimalType | None = None,
    emergency_type: EmergencyType | None = None,
    search: str | None = Query(None, max_length=100, description="Report code or address"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    items, total = emergency_service.list_all(db, params, status, animal_type, emergency_type, search)
    return _summaries(items, total, params)
