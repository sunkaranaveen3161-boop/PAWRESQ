"""A small in-process scheduler: one background thread runs periodic jobs.

Jobs: move unanswered emergencies to UNDER_REVIEW (every SCHEDULER_INTERVAL_SECONDS) and delete
abandoned unconfirmed uploads (every 10 minutes); send due health reminders (every minute).

Run the API with ONE worker process (the default for `uvicorn`), or each worker would run its
own copy of the jobs. The jobs are safe to run twice, just wasteful.
"""
import logging
import threading
import time
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.connection import SessionLocal
from app.integrations.storage import get_storage
from app.services.animal_service import send_due_reminders
from app.services.dispatch_service import escalate_unanswered
from app.services.upload_service import cleanup_stale_pending

log = logging.getLogger(__name__)


def _job_escalate(db: Session) -> None:
    moved = escalate_unanswered(db)
    if moved:
        log.info("Moved %d unanswered emergencies to UNDER_REVIEW", moved)


def _job_cleanup_uploads(db: Session) -> None:
    removed = cleanup_stale_pending(db, get_storage())
    if removed:
        log.info("Deleted %d abandoned uploads", removed)


def _job_reminders(db: Session) -> None:
    sent = send_due_reminders(db)
    if sent:
        log.info("Sent %d health reminders", sent)


class Scheduler:
    def __init__(self, interval_seconds: int):
        self.interval = interval_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # (job, every_seconds, last_run_monotonic)
        self._jobs: list[list] = [
            [_job_escalate, interval_seconds, 0.0],
            [_job_cleanup_uploads, 600, 0.0],
            [_job_reminders, 60, 0.0],
        ]

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="pawresq-scheduler", daemon=True)
        self._thread.start()
        log.info("Scheduler started (every %ss)", self.interval)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            now = time.monotonic()
            for job in self._jobs:
                func, every, last = job
                if now - last >= every:
                    job[2] = now
                    self._run_job(func)

    @staticmethod
    def _run_job(func: Callable[[Session], None]) -> None:
        db = SessionLocal()
        try:
            func(db)
        except Exception:  # a failing job must not stop the scheduler
            log.exception("Scheduled job %s failed", func.__name__)
            db.rollback()
        finally:
            db.close()


def start_scheduler() -> Scheduler | None:
    s = get_settings()
    if not s.SCHEDULER_ENABLED:
        return None
    scheduler = Scheduler(s.SCHEDULER_INTERVAL_SECONDS)
    scheduler.start()
    return scheduler
