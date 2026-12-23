from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.database.base import utcnow
from app.models.emergency import EmergencyReport, EmergencyStatus
from app.models.rescuer import ApprovalStatus, AvailabilityStatus, RescuerProfile
from app.models.user import UserRole
from app.services.dispatch_service import escalate_unanswered
from app.utils.geo import bounding_box, haversine_km
from tests.conftest import API, PASSWORD, auth_header, login
from tests.test_emergency_reports import _photo, _report_body

LAT, LNG = 17.4401, 78.3489  # report location (Gachibowli)
KM = 1 / 111.0  # ~1 km of latitude in degrees


@pytest.fixture()
def world(client, make_user, db_session):
    """Helpers to build users, rescuers and reports."""

    class W:
        def user(self, email, role=UserRole.USER):
            make_user(email, role=role)
            return auth_header(login(client, email))

        def rescuer(self, email, km=1.0, types=("DOG", "CAT"), approved=True, available=True,
                    fresh=True, located=True):
            u = make_user(email, role=UserRole.RESCUER)
            db_session.add(RescuerProfile(
                user_id=u.id, supported_animal_types=list(types),
                latitude=LAT + km * KM if located else None, longitude=LNG if located else None,
                last_location_updated_at=(utcnow() if fresh else utcnow() - timedelta(days=1)) if located else None,
                availability_status=AvailabilityStatus.AVAILABLE if available else AvailabilityStatus.UNAVAILABLE,
                approval_status=ApprovalStatus.APPROVED if approved else ApprovalStatus.PENDING,
            ))
            db_session.commit()
            return u, auth_header(login(client, email))

        def report(self, h, **extra):
            r = client.post(f"{API}/emergency-reports", headers=h,
                            json=_report_body([_photo(client, h)], **extra))
            assert r.status_code == 201, r.text
            return r.json()

        def requests(self, h, status=None):
            params = {"status": status} if status else {}
            r = client.get(f"{API}/rescuers/assignments", headers=h, params=params)
            assert r.status_code == 200, r.text
            return r.json()["items"]

        def request_for(self, h, report_id):
            return next(a for a in self.requests(h) if a["emergency_report_id"] == report_id)

        def accept(self, h, assignment_id):
            return client.post(f"{API}/rescuers/assignments/{assignment_id}/accept", headers=h)

        def notes(self, h):
            return [n["notification_type"] for n in client.get(f"{API}/notifications", headers=h).json()["items"]]

        def get(self, h, report_id):
            return client.get(f"{API}/emergency-reports/{report_id}", headers=h)

        def status(self, h, report_id, status, **extra):
            return client.put(f"{API}/rescuers/emergencies/{report_id}/status", headers=h,
                              json={"status": status, **extra})

    return W()


# ----------------------------------------------------------------- registration and approval


def test_rescuer_registration_and_approval(client, world):
    admin = world.user("admin@example.com", UserRole.ADMIN)
    body = {"name": "Arjun Rao", "email": "arjun@example.com", "password": PASSWORD,
            "phone": "+91 90000 00004", "supported_animal_types": ["DOG", "CAT"],
            "experience": "2 years with a local shelter", "latitude": LAT, "longitude": LNG}
    assert client.post(f"{API}/rescuers/register", json={**body, "phone": None}).status_code == 422
    assert client.post(f"{API}/rescuers/register",
                       json={**body, "supported_animal_types": []}).status_code == 422
    assert client.post(f"{API}/rescuers/register", json={**body, "longitude": None}).status_code == 422
    r = client.post(f"{API}/rescuers/register", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["user"]["role"] == "RESCUER"
    rid = r.json()["user"]["id"]
    h = auth_header(r.json())
    assert client.post(f"{API}/rescuers/register", json=body).json()["code"] == "email_taken"

    profile = client.get(f"{API}/rescuers/profile", headers=h).json()
    assert profile["approval_status"] == "PENDING" and profile["availability_status"] == "UNAVAILABLE"
    assert profile["supported_animal_types"] == ["DOG", "CAT"]
    r = client.put(f"{API}/rescuers/availability", headers=h, json={"availability_status": "AVAILABLE"})
    assert r.status_code == 409 and r.json()["code"] == "not_approved"

    assert "RESCUER_APPLICATION" in world.notes(admin)
    pending = client.get(f"{API}/admin/rescuers?approval_status=PENDING", headers=admin).json()
    assert pending["total"] == 1 and pending["items"][0]["user"]["email"] == "arjun@example.com"
    assert client.put(f"{API}/admin/rescuers/{rid}/approval", headers=h,
                      json={"approval_status": "APPROVED"}).status_code == 403
    assert client.put(f"{API}/admin/rescuers/{rid}/approval", headers=admin,
                      json={"approval_status": "PENDING"}).status_code == 422
    r = client.put(f"{API}/admin/rescuers/{rid}/approval", headers=admin, json={"approval_status": "APPROVED"})
    assert r.status_code == 200 and r.json()["approval_status"] == "APPROVED"
    assert "RESCUER_APPROVAL" in world.notes(h)

    assert client.put(f"{API}/rescuers/availability", headers=h,
                      json={"availability_status": "AVAILABLE"}).status_code == 200
    r = client.put(f"{API}/rescuers/location", headers=h, json={"latitude": 17.45, "longitude": 78.39})
    assert r.status_code == 200 and r.json()["latitude"] == 17.45
    r = client.put(f"{API}/rescuers/profile", headers=h, json={"supported_animal_types": ["BIRD"]})
    assert r.json()["supported_animal_types"] == ["BIRD"]

    r = client.put(f"{API}/admin/rescuers/{rid}/approval", headers=admin,
                   json={"approval_status": "REJECTED", "note": "Incomplete details"})
    assert r.json()["availability_status"] == "UNAVAILABLE" and r.json()["rejection_note"] == "Incomplete details"

    user_h = world.user("plain@example.com")
    assert client.get(f"{API}/rescuers/profile", headers=user_h).status_code == 403


# ------------------------------------------------------------------------------- dispatch


def test_requests_go_only_to_eligible_rescuers(world):
    reporter = world.user("rep@example.com")
    near, near_h = world.rescuer("near@example.com", km=1)
    mid, mid_h = world.rescuer("mid@example.com", km=3)
    world.rescuer("far@example.com", km=20)
    world.rescuer("off@example.com", km=1, available=False)
    world.rescuer("pending@example.com", km=1, approved=False)
    world.rescuer("stale@example.com", km=1, fresh=False)
    world.rescuer("cats@example.com", km=1, types=("CAT",))
    world.rescuer("nowhere@example.com", located=False)

    report = world.report(reporter)
    assert report["status"] == "AWAITING_RESCUER"
    a = world.requests(near_h, "NOTIFIED")
    b = world.requests(mid_h, "NOTIFIED")
    assert len(a) == 1 and len(b) == 1
    assert a[0]["distance_km"] == pytest.approx(1.0, abs=0.05)
    assert a[0]["report"]["report_code"] == report["report_code"]
    assert "RESCUE_REQUEST" in world.notes(near_h)

    # Invited rescuers can see the case and its photo, but not the reporter's phone yet.
    detail = world.get(near_h, report["id"]).json()
    assert detail["contact_phone"] is None and detail["reporter"]["phone"] is None


def test_max_rescuers_and_busy_rescuers(world, monkeypatch, db_session):
    monkeypatch.setattr(get_settings(), "NOTIFY_MAX_RESCUERS", 1)
    reporter = world.user("rep2@example.com")
    near, near_h = world.rescuer("n1@example.com", km=1)
    _, mid_h = world.rescuer("n2@example.com", km=2)
    first = world.report(reporter)
    assert len(world.requests(near_h)) == 1 and world.requests(mid_h) == []

    # Once `near` has a case, the next report goes to the other rescuer.
    assert world.accept(near_h, world.request_for(near_h, first["id"])["id"]).status_code == 200
    second = world.report(reporter)
    assert world.request_for(mid_h, second["id"])["assignment_status"] == "NOTIFIED"
    assert all(a["emergency_report_id"] != second["id"] for a in world.requests(near_h))


def test_first_acceptance_wins(world, client):
    reporter = world.user("rep3@example.com")
    admin = world.user("admin3@example.com", UserRole.ADMIN)
    a_user, a = world.rescuer("a@example.com", km=1)
    _, b = world.rescuer("b@example.com", km=2)
    report = world.report(reporter, contact_phone="+919000000002")
    a_req, b_req = world.request_for(a, report["id"]), world.request_for(b, report["id"])

    r = world.accept(a, a_req["id"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ACCEPTED" and body["assigned_rescuer_id"] == a_user.id
    assert body["contact_phone"] == "+919000000002"  # the rescuer who took the case sees contacts
    assert body["history"][-1]["to_status"] == "ACCEPTED"

    r = world.accept(b, b_req["id"])
    assert r.status_code == 409 and r.json()["code"] == "case_already_taken"
    assert world.request_for(b, report["id"])["assignment_status"] == "EXPIRED"
    assert "REQUEST_CLOSED" in world.notes(b)
    assert world.get(b, report["id"]).status_code == 404  # no longer involved
    assert world.accept(a, a_req["id"]).json()["code"] == "request_not_open"

    rep_view = world.get(reporter, report["id"]).json()
    assert rep_view["assigned_rescuer"]["name"] == a_user.name
    assert "EMERGENCY_ACCEPTED" in world.notes(reporter)
    assert "EMERGENCY_ACCEPTED" in world.notes(admin)
    # The reporter can no longer edit or withdraw.
    assert client.post(f"{API}/emergency-reports/{report['id']}/close", headers=reporter,
                       json={}).status_code == 409


def test_rescue_status_updates_and_completion_photo(world, client):
    reporter = world.user("rep4@example.com")
    admin = world.user("admin4@example.com", UserRole.ADMIN)
    _, a = world.rescuer("a4@example.com", km=1)
    _, other = world.rescuer("o4@example.com", km=30)
    report = world.report(reporter)
    rid = report["id"]
    assert world.accept(a, world.request_for(a, rid)["id"]).status_code == 200

    assert world.status(a, rid, "RESCUED").json()["code"] == "invalid_status_transition"
    assert world.status(a, rid, "UNABLE_TO_RESCUE").status_code == 422  # note required
    assert world.status(other, rid, "ON_THE_WAY").status_code == 404
    assert world.status(a, rid, "ACCEPTED").status_code == 422
    assert world.status(a, rid, "ON_THE_WAY").json()["status"] == "ON_THE_WAY"
    assert world.status(a, rid, "ON_THE_WAY", completion_image_ids=[1]).status_code == 422

    photo = _photo(client, a, purpose="RESCUE_COMPLETION_IMAGE")
    wrong = _photo(client, reporter)  # someone else's / wrong purpose
    assert world.status(a, rid, "RESCUED", completion_image_ids=[wrong]).json()["code"] == "invalid_image"
    r = world.status(a, rid, "RESCUED", note="Taken to the shelter", completion_image_ids=[photo])
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "RESCUED"
    assert {i["purpose"] for i in r.json()["images"]} == {"EMERGENCY_IMAGE", "RESCUE_COMPLETION_IMAGE"}
    # The reporter can see the rescuer's completion photo.
    assert client.get(f"{API}/uploads/{photo}/download-url", headers=reporter).status_code == 200
    assert world.request_for(a, rid)["assignment_status"] == "COMPLETED"
    assert "EMERGENCY_STATUS_CHANGED" in world.notes(admin)

    r = client.post(f"{API}/emergency-reports/{rid}/close", headers=admin, json={})
    assert r.status_code == 200 and r.json()["status"] == "CLOSED"
    statuses = [h["to_status"] for h in r.json()["history"]]
    assert statuses == ["SUBMITTED", "AWAITING_RESCUER", "ACCEPTED", "ON_THE_WAY", "RESCUED", "CLOSED"]


def test_unable_to_rescue(world, client):
    reporter = world.user("rep5@example.com")
    _, a = world.rescuer("a5@example.com", km=1)
    report = world.report(reporter)
    world.accept(a, world.request_for(a, report["id"])["id"])
    r = world.status(a, report["id"], "UNABLE_TO_RESCUE", note="Animal ran into a closed compound")
    assert r.json()["status"] == "UNABLE_TO_RESCUE"
    assert r.json()["history"][-1]["note"] == "Animal ran into a closed compound"


def test_all_reject_moves_to_review_then_late_accept(world, client):
    reporter = world.user("rep6@example.com")
    admin = world.user("admin6@example.com", UserRole.ADMIN)
    _, a = world.rescuer("a6@example.com", km=1)
    _, b = world.rescuer("b6@example.com", km=2)
    report = world.report(reporter)
    a_req, b_req = world.request_for(a, report["id"]), world.request_for(b, report["id"])

    reject = lambda h, aid: client.post(f"{API}/rescuers/assignments/{aid}/reject", headers=h,
                                        json={"reason": "Already on another call"})
    assert client.post(f"{API}/rescuers/assignments/{a_req['id']}/reject", headers=a,
                       json={}).status_code == 422  # reason required
    r = reject(a, a_req["id"])
    assert r.json()["assignment_status"] == "REJECTED"
    assert world.get(reporter, report["id"]).json()["status"] == "AWAITING_RESCUER"  # b still open
    assert reject(a, a_req["id"]).json()["code"] == "request_not_open"
    reject(b, b_req["id"])
    after = world.get(reporter, report["id"]).json()
    assert after["status"] == "UNDER_REVIEW"
    assert after["history"][-1]["note"] == "Every notified rescuer declined"
    assert "EMERGENCY_UNDER_REVIEW" in world.notes(admin)

    # A rescuer who rejected can't come back by accepting; someone with an open request could.
    assert world.accept(a, a_req["id"]).json()["code"] == "request_not_open"


def test_late_accept_from_under_review(world, db_session):
    reporter = world.user("rep7@example.com")
    _, a = world.rescuer("a7@example.com", km=1)
    report = world.report(reporter)
    r = db_session.get(EmergencyReport, report["id"])
    r.last_notified_at = utcnow() - timedelta(minutes=10)
    db_session.commit()
    assert escalate_unanswered(db_session) == 1
    assert world.get(reporter, report["id"]).json()["status"] == "UNDER_REVIEW"
    resp = world.accept(a, world.request_for(a, report["id"])["id"])
    assert resp.status_code == 200 and resp.json()["status"] == "ACCEPTED"


def test_rescuer_cancel_sends_request_again(world, client):
    reporter = world.user("rep8@example.com")
    _, a = world.rescuer("a8@example.com", km=1)
    _, b = world.rescuer("b8@example.com", km=2)
    report = world.report(reporter)
    a_req = world.request_for(a, report["id"])
    world.accept(a, a_req["id"])
    assert world.request_for(b, report["id"])["assignment_status"] == "EXPIRED"

    cancel = lambda h, aid: client.post(f"{API}/rescuers/assignments/{aid}/cancel", headers=h,
                                        json={"reason": "Vehicle broke down"})
    assert cancel(b, world.request_for(b, report["id"])["id"]).json()["code"] == "cannot_cancel"
    r = cancel(a, a_req["id"])
    assert r.status_code == 200 and r.json()["assignment_status"] == "CANCELLED"
    detail = world.get(reporter, report["id"]).json()
    assert detail["status"] == "AWAITING_RESCUER" and detail["assigned_rescuer_id"] is None
    assert "ASSIGNMENT_CANCELLED" in world.notes(reporter)
    # b gets a fresh request (round 2); a is not asked again.
    new_b = [x for x in world.requests(b, "NOTIFIED") if x["emergency_report_id"] == report["id"]]
    assert len(new_b) == 1 and new_b[0]["assignment_round"] == 2
    assert world.requests(a, "NOTIFIED") == []

    # If nobody else is left, the case goes to the admin.
    world.accept(b, new_b[0]["id"])
    cancel(b, new_b[0]["id"])
    assert world.get(reporter, report["id"]).json()["status"] == "UNDER_REVIEW"


# ------------------------------------------------------------------------- admin coordination


def test_admin_assign_confirm_reassign_decline(world, client):
    reporter = world.user("rep9@example.com")
    admin = world.user("admin9@example.com", UserRole.ADMIN)
    c_user, c = world.rescuer("c9@example.com", km=20)  # too far for automatic requests
    d_user, d = world.rescuer("d9@example.com", km=25, available=False)
    p_user, _ = world.rescuer("p9@example.com", km=1, approved=False, available=False)
    report = world.report(reporter)
    rid = report["id"]
    assert report["status"] == "UNDER_REVIEW"
    url = f"{API}/admin/emergency-reports/{rid}"

    assert client.post(f"{url}/assign", headers=reporter, json={"rescuer_id": c_user.id}).status_code == 403
    assert client.post(f"{url}/assign", headers=admin, json={"rescuer_id": p_user.id}).json()["code"] \
        == "rescuer_not_assignable"
    assert client.post(f"{url}/assign", headers=admin, json={"rescuer_id": 999999}).status_code == 404
    r = client.post(f"{url}/assign", headers=admin, json={"rescuer_id": c_user.id, "note": "Closest volunteer"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ASSIGNED" and r.json()["assigned_rescuer_id"] == c_user.id
    assert "RESCUE_ASSIGNED" in world.notes(c) and "RESCUE_ASSIGNED" in world.notes(reporter)
    pending = world.request_for(c, rid)
    assert pending["assignment_status"] == "PENDING" and pending["distance_km"] == pytest.approx(20, abs=0.2)

    # Confirm.
    r = world.accept(c, pending["id"])
    assert r.json()["status"] == "ACCEPTED"
    assert client.post(f"{url}/assign", headers=admin, json={"rescuer_id": d_user.id}).json()["code"] \
        == "already_assigned"
    assert client.post(f"{url}/reassign", headers=admin, json={"rescuer_id": c_user.id}).json()["code"] \
        == "same_rescuer"

    # Reassign to d (admin may pick an unavailable rescuer); c's assignment is cancelled.
    r = client.post(f"{url}/reassign", headers=admin, json={"rescuer_id": d_user.id})
    assert r.status_code == 200 and r.json()["status"] == "ASSIGNED"
    assert world.request_for(c, rid)["assignment_status"] == "CANCELLED"
    assert "ASSIGNMENT_CANCELLED" in world.notes(c)
    assert world.status(c, rid, "ON_THE_WAY").status_code == 404

    # d declines: back to the admin.
    d_req = world.request_for(d, rid)
    client.post(f"{API}/rescuers/assignments/{d_req['id']}/reject", headers=d, json={"reason": "Out of town"})
    detail = world.get(reporter, rid).json()
    assert detail["status"] == "UNDER_REVIEW" and detail["assigned_rescuer_id"] is None

    history = client.get(f"{url}/assignment-history", headers=admin).json()
    assert [(h["rescuer_name"], h["assignment_status"]) for h in history] == [
        ("Test User", "CANCELLED"), ("Test User", "REJECTED")]
    assert history[0]["assigned_by_admin_id"] is not None


def test_admin_cannot_assign_busy_rescuer(world, client):
    reporter = world.user("rep10@example.com")
    admin = world.user("admin10@example.com", UserRole.ADMIN)
    a_user, a = world.rescuer("a10@example.com", km=1)
    first = world.report(reporter)
    world.accept(a, world.request_for(a, first["id"])["id"])
    second = world.report(reporter)  # a is busy, so nobody is notified
    assert second["status"] == "UNDER_REVIEW"
    r = client.post(f"{API}/admin/emergency-reports/{second['id']}/assign", headers=admin,
                    json={"rescuer_id": a_user.id})
    assert r.status_code == 409 and r.json()["code"] == "rescuer_busy"

    listing = client.get(f"{API}/admin/available-rescuers?emergency_id={second['id']}", headers=admin).json()
    assert listing[0]["user_id"] == a_user.id and listing[0]["busy"] and not listing[0]["eligible"]


def test_admin_notify_rescuers_with_larger_radius(world, client, db_session):
    reporter = world.user("rep11@example.com")
    admin = world.user("admin11@example.com", UserRole.ADMIN)
    _, far = world.rescuer("far11@example.com", km=12)
    report = world.report(reporter)
    assert report["status"] == "UNDER_REVIEW"
    url = f"{API}/admin/emergency-reports/{report['id']}/notify-rescuers"

    r = client.post(url, headers=admin, json={})
    assert r.status_code == 409 and r.json()["code"] == "no_eligible_rescuers"
    assert client.post(url, headers=admin, json={"radius_km": 1000}).json()["code"] == "radius_too_large"
    r = client.post(url, headers=admin, json={"radius_km": 15})
    assert r.status_code == 200 and r.json() == {"notified": 1, "radius_km": 15, "status": "AWAITING_RESCUER"}
    assert world.request_for(far, report["id"])["assignment_status"] == "NOTIFIED"
    # Sending again doesn't duplicate the open request.
    assert client.post(url, headers=admin, json={"radius_km": 15}).json()["code"] == "no_eligible_rescuers"

    listing = client.get(f"{API}/admin/available-rescuers?emergency_id={report['id']}", headers=admin).json()
    assert listing[0]["distance_km"] == pytest.approx(12, abs=0.2) and listing[0]["eligible"] is False


def test_admin_close_expires_open_requests(world, client):
    reporter = world.user("rep12@example.com")
    admin = world.user("admin12@example.com", UserRole.ADMIN)
    _, a = world.rescuer("a12@example.com", km=1)
    report = world.report(reporter)
    r = client.post(f"{API}/emergency-reports/{report['id']}/close", headers=admin, json={"note": "Duplicate"})
    assert r.status_code == 200
    assert world.request_for(a, report["id"])["assignment_status"] == "EXPIRED"
    assert "REQUEST_CLOSED" in world.notes(a)
    assert world.get(a, report["id"]).status_code == 404


def test_reporter_withdraw_expires_requests(world, client):
    reporter = world.user("rep13@example.com")
    _, a = world.rescuer("a13@example.com", km=1)
    report = world.report(reporter)
    assert client.post(f"{API}/emergency-reports/{report['id']}/close", headers=reporter, json={}).status_code == 200
    assert world.request_for(a, report["id"])["assignment_status"] == "EXPIRED"


# -------------------------------------------------------------------------------- scheduler


def test_escalate_unanswered(world, db_session):
    reporter = world.user("rep14@example.com")
    admin = world.user("admin14@example.com", UserRole.ADMIN)
    world.rescuer("a14@example.com", km=1)
    old = world.report(reporter)
    fresh = world.report(reporter)
    db_session.get(EmergencyReport, old["id"]).last_notified_at = utcnow() - timedelta(minutes=5)
    db_session.commit()

    assert escalate_unanswered(db_session) == 1
    db_session.expire_all()
    assert db_session.get(EmergencyReport, old["id"]).status == EmergencyStatus.UNDER_REVIEW
    assert db_session.get(EmergencyReport, fresh["id"]).status == EmergencyStatus.AWAITING_RESCUER
    assert escalate_unanswered(db_session) == 0  # alerted once only
    assert world.notes(admin).count("EMERGENCY_UNDER_REVIEW") == 1


# ------------------------------------------------------------------------------------- geo


def test_geo_helpers():
    # Gachibowli -> Madhapur is about 4.6 km.
    assert haversine_km(17.4401, 78.3489, 17.4486, 78.3908) == pytest.approx(4.55, abs=0.2)
    min_lat, max_lat, min_lng, max_lng = bounding_box(LAT, LNG, 5)
    assert min_lat < LAT < max_lat and min_lng < LNG < max_lng
    assert haversine_km(LAT, LNG, max_lat, LNG) == pytest.approx(5, abs=0.01)
