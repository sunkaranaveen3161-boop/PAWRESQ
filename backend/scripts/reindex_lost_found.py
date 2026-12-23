"""Rebuild the ChromaDB photo index for Lost & Found from MySQL (the source of truth).

Use it after deleting the chroma_data/ folder, after changing CLIP_MODEL_NAME (vectors from
different models can't be compared), or when reports are stuck in FAILED.

Usage (from the backend/ folder, venv active):
    python -m scripts.reindex_lost_found

Every ACTIVE report is embedded again and matched. Pairs already found are not notified again.
"""
import sys

from sqlalchemy import select

from app.ai.image_matching import get_image_matcher
from app.core.config import get_settings
from app.database.connection import SessionLocal
from app.integrations.storage import get_storage
from app.models.lost_found import LostFoundReport, LostFoundStatus, MatchingStatus
from app.services.lost_found_matching import process_report


def main() -> int:
    if not get_settings().IMAGE_MATCHING_ENABLED:
        print("IMAGE_MATCHING_ENABLED is false; nothing to do.")
        return 1
    matcher = get_image_matcher()
    if matcher is None:
        print("Image matching could not start (see the log above).")
        return 1

    with SessionLocal() as db:
        ids = db.scalars(select(LostFoundReport.id).where(LostFoundReport.status == LostFoundStatus.ACTIVE)
                         .order_by(LostFoundReport.id)).all()
    matcher.index.clear()
    print(f"Index cleared. Re-indexing {len(ids)} active report(s)...")

    storage = get_storage()
    for rid in ids:
        process_report(rid, SessionLocal, storage, matcher)

    with SessionLocal() as db:
        failed = db.scalars(select(LostFoundReport.report_code).where(
            LostFoundReport.id.in_(ids), LostFoundReport.matching_status == MatchingStatus.FAILED)).all()
    print("Done." + (f" Failed: {', '.join(failed)}" if failed else ""))
    return 0 if not failed else 2


if __name__ == "__main__":
    sys.exit(main())
