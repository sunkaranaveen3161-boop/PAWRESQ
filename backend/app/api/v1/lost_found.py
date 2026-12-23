from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from sqlalchemy.orm import Session, sessionmaker

from app.ai.image_matching import ImageMatcher, get_image_matcher
from app.core.dependencies import get_current_user
from app.core.exceptions import BadRequest
from app.database.connection import get_db, get_session_factory
from app.integrations.storage import Storage, get_storage
from app.models.emergency import AnimalType
from app.models.lost_found import LostFoundStatus, LostFoundType
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.lost_found import (
    LostFoundCreate,
    LostFoundDetail,
    LostFoundSummary,
    LostFoundUpdate,
    MatchOut,
    ResolveRequest,
)
from app.services import lost_found_matching, lost_found_service

router = APIRouter(prefix="/lost-found", tags=["Lost & Found"])


def _page(rows, total, params: PageParams, storage: Storage) -> Page[LostFoundSummary]:
    return Page[LostFoundSummary](
        items=[lost_found_service.to_summary(r, storage, d) for r, d in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.post("", response_model=LostFoundDetail, status_code=status.HTTP_201_CREATED)
def create_report(
    data: LostFoundCreate,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    session_factory: sessionmaker = Depends(get_session_factory),
    matcher: ImageMatcher | None = Depends(get_image_matcher),
):
    """Post a LOST or FOUND animal. Upload photos first (`/uploads`, purpose LOST_FOUND_IMAGE).
    Photo matching (dogs and cats) runs in the background; possible matches arrive as
    notifications and under `/lost-found/{id}/potential-matches`."""
    report = lost_found_service.create_report(db, user, data)
    background.add_task(lost_found_matching.process_report, report.id, session_factory, storage, matcher)
    return lost_found_service.to_detail(report, storage)


@router.get("", response_model=Page[LostFoundSummary])
def search_reports(
    report_type: LostFoundType | None = None,
    animal_type: AnimalType | None = None,
    status: LostFoundStatus | None = LostFoundStatus.ACTIVE,
    breed: str | None = Query(None, max_length=100),
    colour: str | None = Query(None, max_length=100),
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
    radius_km: float = Query(10, gt=0, le=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    """Browse posts (newest first), or nearest first when `lat` and `lng` are given."""
    if (lat is None) != (lng is None):
        raise BadRequest("invalid_location", "Give both lat and lng, or neither")
    params = PageParams(page=page, page_size=page_size)
    near = (lat, lng, radius_km) if lat is not None else None
    rows, total = lost_found_service.search(db, params, report_type, animal_type, status, breed, colour, near)
    return _page(rows, total, params, storage)


@router.get("/my", response_model=Page[LostFoundSummary])
def my_reports(
    status: LostFoundStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    params = PageParams(page=page, page_size=page_size)
    rows, total = lost_found_service.search(db, params, status=status, user_id=user.id)
    return _page(rows, total, params, storage)


@router.get("/{report_id}", response_model=LostFoundDetail)
def get_report(report_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db),
               storage: Storage = Depends(get_storage)):
    return lost_found_service.to_detail(lost_found_service.get_report(db, report_id), storage)


@router.put("/{report_id}", response_model=LostFoundDetail)
def update_report(report_id: int, data: LostFoundUpdate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db), storage: Storage = Depends(get_storage)):
    return lost_found_service.to_detail(lost_found_service.update_report(db, user, report_id, data), storage)


@router.put("/{report_id}/resolve", response_model=LostFoundDetail)
def resolve_report(
    report_id: int,
    data: ResolveRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    matcher: ImageMatcher | None = Depends(get_image_matcher),
):
    """REUNITED (optionally with the confirmed `match_id`: both reports close) or RESOLVED.
    Closed reports are removed from photo matching."""
    for closed_id in lost_found_service.resolve(db, user, report_id, data):
        lost_found_matching.remove_from_index(matcher, closed_id)
    db.expire_all()
    return lost_found_service.to_detail(lost_found_service.get_report(db, report_id), storage)


@router.get("/{report_id}/potential-matches", response_model=list[MatchOut])
def potential_matches(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
                      storage: Storage = Depends(get_storage)):
    """Owner or admin. Best first. Scores are hints, not proof."""
    return lost_found_service.potential_matches(db, user, report_id, storage)


@router.post("/{report_id}/refresh-matches", status_code=status.HTTP_202_ACCEPTED, response_model=LostFoundDetail)
def refresh_matches(
    report_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    session_factory: sessionmaker = Depends(get_session_factory),
    matcher: ImageMatcher | None = Depends(get_image_matcher),
):
    """Run photo matching again (e.g. after it FAILED). Owner or admin."""
    report = lost_found_service.mark_for_rematch(db, user, report_id)
    background.add_task(lost_found_matching.process_report, report.id, session_factory, storage, matcher)
    return lost_found_service.to_detail(report, storage)


@router.post("/matches/{match_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_match(match_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """'Not a match': hides it from both people and it won't be suggested again."""
    lost_found_service.dismiss_match(db, user, match_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
