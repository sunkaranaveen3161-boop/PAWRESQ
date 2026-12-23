import pytest

from app.core.config import get_settings
from app.integrations.groq_client import (
    GroqError,
    VisionResult,
    get_vision_client,
    parse_description,
)
from app.main import app
from app.models.emergency import EmergencyReport, EmergencyStatus
from app.models.user import UserRole
from app.services.emergency_status import ALLOWED, can_transition
from tests.conftest import API, auth_header, login

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 200


def _user(client, make_user, email, role=UserRole.USER):
    make_user(email, role=role)
    return auth_header(login(client, email))


def _photo(client, h, purpose="EMERGENCY_IMAGE") -> int:
    p = client.post(f"{API}/uploads/presign", headers=h, json={
        "purpose": purpose, "filename": "dog.jpg", "content_type": "image/jpeg", "file_size": len(JPEG)})
    assert p.status_code == 201, p.text
    body = p.json()
    assert client.put(body["upload_url"], content=JPEG, headers=body["headers"]).status_code == 200
    r = client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]})
    assert r.status_code == 200, r.text
    return body["upload_id"]


def _report_body(image_ids, **extra):
    return {
        "animal_type": "DOG", "emergency_type": "INJURED",
        "description": "  Brown dog limping near the bus stop  ",
        "latitude": 17.4401, "longitude": 78.3489, "address": "Near Gachibowli bus stop",
        "image_upload_ids": image_ids, **extra,
    }


def _create(client, h, **extra):
    r = client.post(f"{API}/emergency-reports", headers=h, json=_report_body([_photo(client, h)], **extra))
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------------------------ create


def test_create_report(client, make_user):
    admin = _user(client, make_user, "admin@example.com", UserRole.ADMIN)
    h = _user(client, make_user, "ravi@example.com")
    report = _create(client, h, contact_phone="+91 90000 00002")

    assert report["report_code"] == f"ER-{1000 + report['id']}"
    assert report["status"] == "UNDER_REVIEW"  # no rescuers exist in this test
    assert report["description"] == "Brown dog limping near the bus stop"  # trimmed
    assert report["ai_description_status"] == "DISABLED"  # no Groq key in tests
    assert report["assigned_rescuer_id"] is None
    assert [s["to_status"] for s in report["history"]] == ["SUBMITTED", "AWAITING_RESCUER", "UNDER_REVIEW"]
    assert report["history"][0]["changed_by_user_id"] is not None
    assert report["history"][1]["changed_by_user_id"] is None  # system
    assert len(report["images"]) == 1
    image = client.get(report["images"][0]["url"])
    assert image.status_code == 200 and image.content == JPEG

    # Reporter and admin get in-app notifications.
    mine = client.get(f"{API}/notifications", headers=h).json()["items"]
    assert {n["notification_type"] for n in mine} == {"EMERGENCY_SUBMITTED", "EMERGENCY_STATUS_CHANGED"}
    assert all(n["related_entity_id"] == report["id"] for n in mine)
    adm = client.get(f"{API}/notifications", headers=admin).json()["items"]
    assert {n["notification_type"] for n in adm} == {"NEW_EMERGENCY", "EMERGENCY_UNDER_REVIEW"}
    assert all(report["report_code"] in n["title"] for n in adm)


def test_create_validation(client, make_user):
    h = _user(client, make_user, "v@example.com")
    pid = _photo(client, h)
    bad = [
        _report_body([]),                                   # at least one photo
        _report_body([pid, pid]),                           # no repeats
        _report_body([pid], latitude=91),
        _report_body([pid], longitude=-181),
        _report_body([pid], animal_type="DRAGON"),
        _report_body([pid], emergency_type="BORED"),
        _report_body([pid], address="   "),
        _report_body([pid], contact_phone="call me"),
    ]
    for body in bad:
        assert client.post(f"{API}/emergency-reports", headers=h, json=body).status_code == 422, body
    assert client.post(f"{API}/emergency-reports", json=_report_body([pid])).status_code == 401


def test_create_rejects_unusable_images(client, make_user):
    h = _user(client, make_user, "img@example.com")
    other = _user(client, make_user, "other@example.com")

    # Someone else's photo
    r = client.post(f"{API}/emergency-reports", headers=h, json=_report_body([_photo(client, other)]))
    assert r.status_code == 400 and r.json()["code"] == "invalid_image"
    # Not confirmed
    p = client.post(f"{API}/uploads/presign", headers=h, json={
        "purpose": "EMERGENCY_IMAGE", "filename": "a.jpg", "content_type": "image/jpeg", "file_size": 10}).json()
    r = client.post(f"{API}/emergency-reports", headers=h, json=_report_body([p["upload_id"]]))
    assert r.status_code == 400
    # Wrong purpose
    r = client.post(f"{API}/emergency-reports", headers=h,
                    json=_report_body([_photo(client, h, purpose="LOST_FOUND_IMAGE")]))
    assert r.status_code == 400
    # Already used by another report
    used = _create(client, h)["images"][0]["upload_id"]
    r = client.post(f"{API}/emergency-reports", headers=h, json=_report_body([used]))
    assert r.status_code == 400 and "already used" in r.json()["detail"]
    # A photo attached to a report can't be deleted
    assert client.delete(f"{API}/uploads/{used}", headers=h).json()["code"] == "upload_in_use"


def test_open_report_limit(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "MAX_OPEN_REPORTS_PER_USER", 2)
    h = _user(client, make_user, "spam@example.com")
    _create(client, h)
    second = _create(client, h)
    r = client.post(f"{API}/emergency-reports", headers=h, json=_report_body([_photo(client, h)]))
    assert r.status_code == 429 and r.json()["code"] == "too_many_open_reports"
    # Withdrawing one frees a slot.
    assert client.post(f"{API}/emergency-reports/{second['id']}/close", headers=h, json={}).status_code == 200
    _create(client, h)


# -------------------------------------------------------------------------------- read


def test_visibility(client, make_user):
    h = _user(client, make_user, "owner@example.com")
    stranger = _user(client, make_user, "stranger@example.com")
    rescuer = _user(client, make_user, "rescuer@example.com", UserRole.RESCUER)
    admin = _user(client, make_user, "admin2@example.com", UserRole.ADMIN)
    report = _create(client, h)
    url = f"{API}/emergency-reports/{report['id']}"

    assert client.get(url, headers=h).status_code == 200
    assert client.get(url, headers=admin).status_code == 200
    assert client.get(url, headers=stranger).status_code == 404
    assert client.get(url, headers=rescuer).status_code == 404  # not assigned
    assert client.get(f"{API}/emergency-reports/999999", headers=h).status_code == 404
    # Strangers can't fetch the photo either.
    upload_id = report["images"][0]["upload_id"]
    assert client.get(f"{API}/uploads/{upload_id}/download-url", headers=stranger).status_code == 404
    assert client.get(f"{API}/uploads/{upload_id}/download-url", headers=admin).status_code == 200


def test_assigned_rescuer_can_view(client, make_user, db_session):
    h = _user(client, make_user, "o2@example.com")
    rescuer_user = make_user("r2@example.com", role=UserRole.RESCUER)
    rh = auth_header(login(client, "r2@example.com"))
    report = _create(client, h)
    db_session.get(EmergencyReport, report["id"]).assigned_rescuer_id = rescuer_user.id
    db_session.commit()
    assert client.get(f"{API}/emergency-reports/{report['id']}", headers=rh).status_code == 200
    upload_id = report["images"][0]["upload_id"]
    assert client.get(f"{API}/uploads/{upload_id}/download-url", headers=rh).status_code == 200


def test_my_reports_and_admin_list(client, make_user):
    h = _user(client, make_user, "list@example.com")
    other = _user(client, make_user, "list2@example.com")
    admin = _user(client, make_user, "admin3@example.com", UserRole.ADMIN)
    a = _create(client, h)
    _create(client, h, animal_type="CAT", emergency_type="TRAPPED", address="Drain near Madhapur metro")
    _create(client, other)

    mine = client.get(f"{API}/emergency-reports/my", headers=h).json()
    assert mine["total"] == 2 and {i["animal_type"] for i in mine["items"]} == {"DOG", "CAT"}
    assert "description" not in mine["items"][0]  # summaries only

    assert client.get(f"{API}/admin/emergency-reports", headers=h).status_code == 403
    r = client.get(f"{API}/admin/emergency-reports", headers=admin).json()
    assert r["total"] == 3
    r = client.get(f"{API}/admin/emergency-reports?animal_type=CAT", headers=admin).json()
    assert r["total"] == 1 and r["items"][0]["emergency_type"] == "TRAPPED"
    r = client.get(f"{API}/admin/emergency-reports?search=Madhapur", headers=admin).json()
    assert r["total"] == 1
    r = client.get(f"{API}/admin/emergency-reports?search={a['report_code']}", headers=admin).json()
    assert r["total"] == 1 and r["items"][0]["id"] == a["id"]
    r = client.get(f"{API}/admin/emergency-reports?status=CLOSED", headers=admin).json()
    assert r["total"] == 0


# ------------------------------------------------------------------------- edit / close


def test_reporter_can_edit_before_assignment(client, make_user, db_session):
    h = _user(client, make_user, "edit@example.com")
    other = _user(client, make_user, "edit2@example.com")
    admin = _user(client, make_user, "admin4@example.com", UserRole.ADMIN)
    report = _create(client, h)
    url = f"{API}/emergency-reports/{report['id']}"

    r = client.put(url, headers=h, json={"description": "Now bleeding", "address": None,
                                         "contact_phone": "+919000000002"})
    assert r.status_code == 200, r.text
    assert r.json()["description"] == "Now bleeding"
    assert r.json()["address"] == "Near Gachibowli bus stop"  # null = unchanged
    assert client.put(url, headers=other, json={"description": "x"}).status_code == 404
    assert client.put(url, headers=admin, json={"description": "x"}).status_code == 403

    db_session.get(EmergencyReport, report["id"]).status = EmergencyStatus.ACCEPTED
    db_session.commit()
    r = client.put(url, headers=h, json={"description": "late"})
    assert r.status_code == 409 and r.json()["code"] == "report_locked"


def test_reporter_withdraws(client, make_user):
    h = _user(client, make_user, "wd@example.com")
    admin = _user(client, make_user, "admin5@example.com", UserRole.ADMIN)
    report = _create(client, h)
    url = f"{API}/emergency-reports/{report['id']}/close"

    r = client.post(url, headers=h, json={})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "CLOSED" and body["closed_at"] is not None
    assert body["history"][-1]["note"] == "Withdrawn by the reporter"
    assert client.post(url, headers=h, json={}).json()["code"] == "already_closed"
    assert client.put(f"{API}/emergency-reports/{report['id']}", headers=h,
                      json={"description": "x"}).status_code == 409
    types = [n["notification_type"] for n in client.get(f"{API}/notifications", headers=admin).json()["items"]]
    assert "EMERGENCY_CLOSED" in types


def test_reporter_cannot_close_after_rescuer_took_case(client, make_user, db_session):
    h = _user(client, make_user, "late@example.com")
    report = _create(client, h)
    db_session.get(EmergencyReport, report["id"]).status = EmergencyStatus.ON_THE_WAY
    db_session.commit()
    r = client.post(f"{API}/emergency-reports/{report['id']}/close", headers=h, json={})
    assert r.status_code == 409 and r.json()["code"] == "report_locked"


def test_admin_close(client, make_user, db_session):
    h = _user(client, make_user, "ac@example.com")
    admin = _user(client, make_user, "admin6@example.com", UserRole.ADMIN)
    open_case = _create(client, h)
    url = f"{API}/emergency-reports/{open_case['id']}/close"
    r = client.post(url, headers=admin, json={})
    assert r.status_code == 400 and r.json()["code"] == "note_required"
    r = client.post(url, headers=admin, json={"note": "Duplicate of ER-1001"})
    assert r.status_code == 200 and r.json()["status"] == "CLOSED"
    note = client.get(f"{API}/notifications", headers=h).json()["items"][0]
    assert note["notification_type"] == "EMERGENCY_CLOSED" and "Duplicate" in note["message"]

    rescued = _create(client, h)
    db_session.get(EmergencyReport, rescued["id"]).status = EmergencyStatus.RESCUED
    db_session.commit()
    r = client.post(f"{API}/emergency-reports/{rescued['id']}/close", headers=admin, json={})
    assert r.status_code == 200  # no note needed once the rescue is finished
    assert r.json()["history"][-1]["from_status"] == "RESCUED"


# ------------------------------------------------------------------------ status machine


def test_status_machine_rules():
    S = EmergencyStatus
    assert set(ALLOWED) == set(S)
    assert ALLOWED[S.CLOSED] == frozenset()
    assert all(can_transition(s, S.CLOSED) for s in S if s != S.CLOSED)
    assert can_transition(S.AWAITING_RESCUER, S.ACCEPTED)
    assert can_transition(S.UNDER_REVIEW, S.ACCEPTED)  # late accept
    assert not can_transition(S.SUBMITTED, S.ACCEPTED)
    assert not can_transition(S.ACCEPTED, S.RESCUED)  # must go ON_THE_WAY first
    assert not can_transition(S.RESCUED, S.ON_THE_WAY)
    assert not can_transition(S.UNABLE_TO_RESCUE, S.AWAITING_RESCUER)


# --------------------------------------------------------------------- AI description


class FakeVision:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    def describe(self, *, image_url, animal_hint=None):
        self.calls.append((image_url, animal_hint))
        if self.error:
            raise self.error
        return self.result


@pytest.fixture()
def ai_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "GROQ_API_KEY", "test-key")

    def _use(fake):
        app.dependency_overrides[get_vision_client] = lambda: fake
        return fake

    yield _use
    app.dependency_overrides.pop(get_vision_client, None)


def _refetch(client, h, db_session, report_id):
    db_session.expire_all()  # the background task wrote through its own session
    return client.get(f"{API}/emergency-reports/{report_id}", headers=h).json()


def test_ai_description_success(client, make_user, db_session, ai_on):
    fake = ai_on(FakeVision(VisionResult(unclear=False, text="A brown dog lying beside the road.")))
    h = _user(client, make_user, "ai@example.com")
    report = _create(client, h)
    assert report["ai_description_status"] == "PENDING"  # response is sent before the AI runs
    after = _refetch(client, h, db_session, report["id"])
    assert after["ai_description_status"] == "DONE"
    assert after["ai_description"] == "A brown dog lying beside the road."
    assert after["status"] == report["status"]  # AI never changes the status
    url, hint = fake.calls[0]
    assert url.startswith("data:image/jpeg;base64,") and hint == "DOG"


def test_ai_description_unclear_and_failure(client, make_user, db_session, ai_on):
    h = _user(client, make_user, "ai2@example.com")
    ai_on(FakeVision(VisionResult(unclear=True, text="The photo is too dark.")))
    r1 = _create(client, h)
    assert _refetch(client, h, db_session, r1["id"])["ai_description_status"] == "UNCLEAR"

    ai_on(FakeVision(error=GroqError("HTTP 429: rate limited")))
    r2 = _create(client, h)
    after = _refetch(client, h, db_session, r2["id"])
    assert after["ai_description_status"] == "FAILED" and after["ai_description"] is None


def test_ai_skips_oversized_photo(client, make_user, db_session, ai_on, monkeypatch):
    monkeypatch.setattr(get_settings(), "GROQ_MAX_INLINE_IMAGE_BYTES", 10)
    fake = ai_on(FakeVision(VisionResult(unclear=False, text="x")))
    h = _user(client, make_user, "ai3@example.com")
    report = _create(client, h)
    assert _refetch(client, h, db_session, report["id"])["ai_description_status"] == "FAILED"
    assert fake.calls == []


def test_parse_description():
    r = parse_description("<think>hmm</think>\n  A dog   lying\non the road. ")
    assert r == VisionResult(unclear=False, text="A dog lying on the road.")
    r = parse_description("UNCLEAR: too blurry")
    assert r.unclear and r.text == "too blurry"
    assert len(parse_description("word " * 500).text) <= 600
    with pytest.raises(GroqError):
        parse_description("<think>only thinking</think>")


def test_groq_client_request_and_errors(monkeypatch):
    import httpx

    from app.integrations.groq_client import GroqVisionClient

    sent = {}

    def fake_post(url, json, headers, timeout):
        sent.update(url=url, json=json, headers=headers)
        return httpx.Response(200, json={"choices": [{"message": {"content": "A cat in a drain."}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    client = GroqVisionClient("k-123", "https://api.groq.com/openai/v1/", "some/vision-model", 5)
    result = client.describe(image_url="data:image/jpeg;base64,AAAA", animal_hint="CAT")
    assert result.text == "A cat in a drain." and not result.unclear
    assert sent["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert sent["headers"]["Authorization"] == "Bearer k-123"
    assert sent["json"]["model"] == "some/vision-model"
    user_parts = sent["json"]["messages"][1]["content"]
    assert user_parts[1] == {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,AAAA"}}
    assert "cat" in user_parts[0]["text"]
    assert "Do not diagnose" in sent["json"]["messages"][0]["content"]

    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(429, text="rate limited"))
    with pytest.raises(GroqError, match="429"):
        client.describe(image_url="data:,")

    def boom(*a, **k):
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(GroqError):
        client.describe(image_url="data:,")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, json={"oops": 1}))
    with pytest.raises(GroqError):
        client.describe(image_url="data:,")
