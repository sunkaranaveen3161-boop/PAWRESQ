"""Lost & Found photo matching (spec Scenario B), run in the background after a report is saved.

1. CLIP turns each photo into a vector, stored in ChromaDB with the report's metadata.
2. ChromaDB returns the most similar photos from ACTIVE reports of the opposite type (LOST vs
   FOUND) and the same animal type.
3. MySQL is the source of truth: candidates are re-checked there (still ACTIVE, not the same
   person) and filtered by distance and dates.
4. A final score combines photo similarity (70%), colour/breed agreement (15%) and distance (15%).
   The best matches are saved and both people are told once per pair.

Scores only suggest; the owner decides (and can dismiss a suggestion).
"""
import logging
import re
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.ai.image_matching import ImageMatcher
from app.core.config import get_settings
from app.database.base import utcnow
from app.integrations.storage import Storage
from app.models.lost_found import (
    LostFoundMatch,
    LostFoundReport,
    LostFoundStatus,
    LostFoundType,
    MatchingStatus,
)
from app.models.notification import NotificationType as NT
from app.services import notification_service as notes
from app.utils.geo import haversine_km

log = logging.getLogger(__name__)

ENTITY = "LOST_FOUND_REPORT"
QUERY_PER_PHOTO = 30
FOUND_BEFORE_LOST_TOLERANCE = timedelta(days=2)  # dates are entered by people; allow small mistakes
W_IMAGE, W_ATTRIBUTES, W_DISTANCE = 0.70, 0.15, 0.15


def vector_id(report_id: int, upload_id: int) -> str:
    return f"lf-{report_id}-{upload_id}"


def _words(text: str | None) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", (text or "").lower()) if len(w) > 2}


def _agreement(a: str | None, b: str | None) -> float:
    """1 if the descriptions share a word, 0 if both are given and share none, 0.5 if unknown."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return 0.5
    return 1.0 if wa & wb else 0.0


def attribute_score(r1: LostFoundReport, r2: LostFoundReport) -> float:
    return (_agreement(r1.colour, r2.colour) + _agreement(r1.breed, r2.breed)) / 2


def final_score(image: float, attributes: float, distance_km: float) -> float:
    distance_part = max(0.0, 1.0 - distance_km / get_settings().MATCH_MAX_DISTANCE_KM)
    return round(W_IMAGE * image + W_ATTRIBUTES * attributes + W_DISTANCE * distance_part, 4)


def _metadata(report: LostFoundReport, upload_id: int) -> dict:
    return {
        "report_id": report.id,
        "report_code": report.report_code,
        "report_type": report.report_type.value,
        "animal_type": report.animal_type.value,
        "status": report.status.value,
        "upload_id": upload_id,
        "location": report.location_description[:100],
    }


def _dates_compatible(lost: LostFoundReport, found: LostFoundReport) -> bool:
    if found.incident_date < lost.incident_date - FOUND_BEFORE_LOST_TOLERANCE:
        return False  # can't be found long before it was lost
    return abs((found.incident_date - lost.incident_date).days) <= get_settings().MATCH_MAX_DAYS_APART


def _animal_label(r: LostFoundReport) -> str:
    return r.animal_name or f"the {r.animal_type.value.lower()}"


def _notify_pair(db: Session, lost: LostFoundReport, found: LostFoundReport, score: float) -> None:
    pct = round(score * 100)
    notes.notify(db, lost.user_id, NT.LOST_FOUND_MATCH, f"Possible match for {_animal_label(lost)}",
                 f"A {found.colour or ''} {found.animal_type.value.lower()} found near {found.location_description} "
                 f"looks similar ({pct}% match score). Compare the photos and details before contacting.".replace("  ", " "),
                 ENTITY, lost.id)
    notes.notify(db, found.user_id, NT.LOST_FOUND_MATCH, "The animal you found may be someone's lost pet",
                 f"It looks similar to {lost.report_code}, lost near {lost.location_description} "
                 f"({pct}% match score).", ENTITY, found.id)


def find_matches(db: Session, report: LostFoundReport, vectors: list[list[float]], matcher: ImageMatcher) -> int:
    """Search, score and save matches for one report. Returns how many new pairs were found."""
    s = get_settings()
    opposite = LostFoundType.FOUND if report.report_type == LostFoundType.LOST else LostFoundType.LOST
    where = {"$and": [{"report_type": opposite.value}, {"animal_type": report.animal_type.value},
                      {"status": LostFoundStatus.ACTIVE.value}]}
    best: dict[int, float] = {}
    for v in vectors:
        for _, sim, meta in matcher.index.query(v, where, QUERY_PER_PHOTO):
            rid = int(meta["report_id"])
            best[rid] = max(best.get(rid, 0.0), sim)
    if not best:
        return 0

    candidates = db.scalars(select(LostFoundReport).where(
        LostFoundReport.id.in_(best),
        LostFoundReport.status == LostFoundStatus.ACTIVE,
        LostFoundReport.report_type == opposite,
        LostFoundReport.animal_type == report.animal_type,
        LostFoundReport.user_id != report.user_id,
    )).unique().all()

    scored = []
    for other in candidates:
        image = best[other.id]
        if image < s.MATCH_MIN_IMAGE_SCORE:
            continue
        lost, found = (report, other) if report.report_type == LostFoundType.LOST else (other, report)
        if not _dates_compatible(lost, found):
            continue
        d = haversine_km(lost.latitude, lost.longitude, found.latitude, found.longitude)
        if d > s.MATCH_MAX_DISTANCE_KM:
            continue
        score = final_score(image, attribute_score(lost, found), d)
        if score >= s.MATCH_MIN_FINAL_SCORE:
            scored.append((score, image, round(d, 2), lost, found))
    scored.sort(key=lambda x: x[0], reverse=True)

    new = 0
    for score, image, d, lost, found in scored[: s.MATCH_MAX_RESULTS]:
        existing = db.scalar(select(LostFoundMatch).where(
            LostFoundMatch.lost_report_id == lost.id, LostFoundMatch.found_report_id == found.id))
        if existing is not None:
            if existing.dismissed_at is None:  # refresh scores, don't notify again
                existing.image_score, existing.final_score, existing.distance_km = round(image, 4), score, d
            continue
        try:
            with db.begin_nested():  # another background job may save the same pair at the same time
                db.add(LostFoundMatch(lost_report_id=lost.id, found_report_id=found.id,
                                      image_score=round(image, 4), final_score=score, distance_km=d,
                                      notified_at=utcnow()))
        except IntegrityError:
            continue
        _notify_pair(db, lost, found, score)
        new += 1
    return new


def process_report(report_id: int, session_factory: sessionmaker, storage: Storage,
                   matcher: ImageMatcher | None) -> None:
    """Background job: index the report's photos and look for matches."""
    s = get_settings()
    db = session_factory()
    try:
        report = db.get(LostFoundReport, report_id)
        if report is None or report.status != LostFoundStatus.ACTIVE:
            return
        if report.animal_type.value not in s.match_animal_types:
            report.matching_status = MatchingStatus.NOT_SUPPORTED
        elif matcher is None:
            report.matching_status = (
                MatchingStatus.FAILED if s.IMAGE_MATCHING_ENABLED else MatchingStatus.DISABLED
            )
        else:
            try:
                images = [storage.read_head(u.storage_key, u.file_size) for u in report.images]
                vectors = matcher.embedder.embed(images)
                matcher.index.upsert(
                    [vector_id(report.id, u.id) for u in report.images], vectors,
                    [_metadata(report, u.id) for u in report.images],
                )
                found = find_matches(db, report, vectors, matcher)
                report.matching_status = MatchingStatus.DONE
                log.info("%s indexed; %d new match(es)", report.report_code, found)
            except Exception:
                log.exception("Image matching failed for lost/found report %s", report_id)
                db.rollback()
                report = db.get(LostFoundReport, report_id)
                report.matching_status = MatchingStatus.FAILED
        db.commit()
    finally:
        db.close()


def remove_from_index(matcher: ImageMatcher | None, report_id: int) -> None:
    """Called when a report stops being ACTIVE: it must no longer show up as a candidate."""
    if matcher is None:
        return
    try:
        matcher.index.delete_report(report_id)
    except Exception:  # MySQL status already excludes it from matches; log and carry on
        log.exception("Could not remove report %s from the image index", report_id)
