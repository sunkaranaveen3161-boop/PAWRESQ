"""Background job: write an AI description of an emergency report's photo (trial feature).

Runs after the report is saved and the response is sent. It never changes the report's status,
and nothing else depends on it: any failure just sets ai_description_status = FAILED.
"""
import logging

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.integrations.groq_client import GroqError, GroqVisionClient, to_data_url
from app.integrations.storage import S3Storage, Storage
from app.models.emergency import AIDescriptionStatus, EmergencyReport
from app.models.upload import Upload

log = logging.getLogger(__name__)


def _image_url(storage: Storage, upload: Upload) -> str | None:
    """A URL Groq can read: a presigned S3 link, or the bytes inline as a data URL.
    Local storage links point at this machine, which Groq can't reach, so those go inline."""
    s = get_settings()
    if isinstance(storage, S3Storage):
        return storage.presign_get(upload.storage_key, upload.content_type, 300)
    if upload.file_size > s.GROQ_MAX_INLINE_IMAGE_BYTES:
        return None
    data = storage.read_head(upload.storage_key, upload.file_size)
    return to_data_url(data, upload.content_type)


def _describe(db: Session, report: EmergencyReport, storage: Storage, client: GroqVisionClient) -> None:
    url = None
    for upload in report.images:  # first photo that can be sent
        url = _image_url(storage, upload)
        if url:
            break
    if url is None:
        log.info("AI description skipped for %s: no photo small enough to send", report.report_code)
        report.ai_description_status = AIDescriptionStatus.FAILED
        return
    try:
        result = client.describe(image_url=url, animal_hint=report.animal_type.value)
    except GroqError as e:
        log.warning("AI description failed for %s: %s", report.report_code, e)
        report.ai_description_status = AIDescriptionStatus.FAILED
        return
    report.ai_description = result.text
    report.ai_description_status = AIDescriptionStatus.UNCLEAR if result.unclear else AIDescriptionStatus.DONE


def describe_report_images(
    report_id: int, session_factory: sessionmaker, storage: Storage, client: GroqVisionClient | None
) -> None:
    db = session_factory()
    try:
        report = db.get(EmergencyReport, report_id)
        if report is None or report.ai_description_status != AIDescriptionStatus.PENDING:
            return
        if client is None:
            report.ai_description_status = AIDescriptionStatus.DISABLED
        else:
            try:
                _describe(db, report, storage, client)
            except Exception:  # never let a background job crash silently mid-way
                log.exception("AI description crashed for report %s", report_id)
                report.ai_description_status = AIDescriptionStatus.FAILED
        db.commit()
    finally:
        db.close()
