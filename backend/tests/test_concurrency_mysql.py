"""Two rescuers accept the same case at the same instant: exactly one must win.

Needs a real MySQL (SQLite can't show row locking). Skipped unless PAWRESQ_TEST_MYSQL_URL is set,
for example to the same URL as DATABASE_URL in .env:

    $env:PAWRESQ_TEST_MYSQL_URL = "mysql+pymysql://pawresq:...@localhost:3306/pawresq?charset=utf8mb4"
    pytest tests/test_concurrency_mysql.py

The database must already be migrated (alembic upgrade head). The test only adds its own rows
(throwaway accounts with random emails) and deletes them at the end; it never drops anything.
"""
import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker

from app.core.exceptions import AppError
from app.database.base import utcnow
from app.models.emergency import (
    AnimalType,
    EmergencyReport,
    EmergencyStatus,
    EmergencyType,
)
from app.models.notification import Notification
from app.models.rescuer import (
    ApprovalStatus,
    AssignmentStatus,
    AvailabilityStatus,
    EmergencyAssignment,
    RescuerProfile,
)
from app.models.user import User, UserRole
from app.schemas.user import UserRegister
from app.services import dispatch_service
from app.services.auth_service import create_user
from app.services.emergency_status import record_history

URL = os.environ.get("PAWRESQ_TEST_MYSQL_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set PAWRESQ_TEST_MYSQL_URL to run against MySQL")

ROUNDS = 10
LAT, LNG = 17.4401, 78.3489


@pytest.fixture()
def mysql():
    engine = create_engine(URL, isolation_level="READ COMMITTED", pool_size=5)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:10]
    created = {"users": [], "reports": []}
    yield factory, tag, created
    with factory() as db:
        ids = created["reports"]
        if ids:
            db.execute(delete(Notification).where(Notification.related_entity_type == "EMERGENCY_REPORT",
                                                  Notification.related_entity_id.in_(ids)))
            db.execute(delete(EmergencyReport).where(EmergencyReport.id.in_(ids)))
        if created["users"]:
            db.execute(delete(User).where(User.id.in_(created["users"])))
        db.commit()
    engine.dispose()


def _user(db, created, email, role):
    u = create_user(db, UserRegister(name="Concurrency Test", email=email, password="Passw0rd123"), role=role)
    created["users"].append(u.id)
    return u


def test_only_one_rescuer_can_accept(mysql):
    factory, tag, created = mysql
    with factory() as db:
        reporter = _user(db, created, f"ct-rep-{tag}@example.com", UserRole.USER)
        rescuers = []
        for i in range(2):
            r = _user(db, created, f"ct-res{i}-{tag}@example.com", UserRole.RESCUER)
            db.add(RescuerProfile(user_id=r.id, supported_animal_types=["DOG"], latitude=LAT + 0.005 * (i + 1),
                                  longitude=LNG, last_location_updated_at=utcnow(),
                                  availability_status=AvailabilityStatus.AVAILABLE,
                                  approval_status=ApprovalStatus.APPROVED))
            rescuers.append(r)
        db.commit()

    for round_no in range(ROUNDS):
        with factory() as db:
            report = EmergencyReport(report_code=f"CT{round_no}-{tag}", user_id=reporter.id,
                                     animal_type=AnimalType.DOG, emergency_type=EmergencyType.INJURED,
                                     latitude=LAT, longitude=LNG, address="Concurrency test",
                                     status=EmergencyStatus.AWAITING_RESCUER)
            db.add(report)
            db.flush()
            created["reports"].append(report.id)
            record_history(db, report, None, EmergencyStatus.AWAITING_RESCUER, None)
            assert dispatch_service.send_requests(db, report, 5) == 2
            db.commit()
            requests = {a.rescuer_id: a.id for a in report.assignments}

        barrier = threading.Barrier(2)
        results: dict[int, str] = {}

        def accept(rescuer: User, barrier=barrier, requests=requests, results=results):
            with factory() as db:
                me = db.get(User, rescuer.id)
                barrier.wait()
                try:
                    dispatch_service.accept(db, me, requests[rescuer.id])
                    results[rescuer.id] = "won"
                except AppError as e:
                    db.rollback()
                    results[rescuer.id] = e.code

        threads = [threading.Thread(target=accept, args=(r,)) for r in rescuers]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        winners = [rid for rid, res in results.items() if res == "won"]
        losers = [res for res in results.values() if res != "won"]
        assert len(winners) == 1, f"round {round_no}: {results}"
        assert losers == ["case_already_taken"], f"round {round_no}: {results}"

        with factory() as db:
            report = db.get(EmergencyReport, created["reports"][-1])
            assert report.status == EmergencyStatus.ACCEPTED
            assert report.assigned_rescuer_id == winners[0]
            statuses = {a.rescuer_id: a.assignment_status for a in db.scalars(
                select(EmergencyAssignment).where(EmergencyAssignment.emergency_report_id == report.id))}
            assert statuses[winners[0]] == AssignmentStatus.ACCEPTED
            assert list(statuses.values()).count(AssignmentStatus.ACCEPTED) == 1
            # Free the winner for the next round.
            report.status = EmergencyStatus.CLOSED
            db.commit()
