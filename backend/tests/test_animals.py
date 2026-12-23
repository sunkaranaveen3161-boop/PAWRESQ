"""Animal profiles, health records, files and reminders (Milestone 6, Scenario C)."""
from datetime import date, datetime, timedelta

from app.core.config import get_settings
from app.database.base import utcnow
from app.integrations.storage import get_storage
from app.models.animal import HealthReminder, ReminderStatus
from app.models.upload import Upload
from app.models.user import UserRole
from app.services.animal_service import send_due_reminders
from app.utils.dates import local_to_utc, local_today
from tests.conftest import API, auth_header, login

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 200
PDF = b"%PDF-1.4\n" + b"0" * 300


def _user(client, make_user, email, role=UserRole.USER):
    make_user(email, role=role)
    return auth_header(login(client, email))


def _upload(client, h, purpose="ANIMAL_PHOTO", data=JPEG, content_type="image/jpeg", **extra) -> int:
    p = client.post(f"{API}/uploads/presign", headers=h, json={
        "purpose": purpose, "filename": "file", "content_type": content_type, "file_size": len(data), **extra})
    assert p.status_code == 201, p.text
    body = p.json()
    assert client.put(body["upload_url"], content=data, headers=body["headers"]).status_code == 200
    assert client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]}).status_code == 200
    return body["upload_id"]


def _certificate(client, h) -> int:
    return _upload(client, h, "ANIMAL_DOCUMENT", PDF, "application/pdf", document_type="VACCINATION_CERTIFICATE")


def _animal(client, h, **extra):
    body = {"animal_name": "Bruno", "animal_type": "DOG", "breed": "Indie", "gender": "MALE",
            "date_of_birth": "2023-05-01", "colour": "Brown", **extra}
    r = client.post(f"{API}/animals", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _record(client, h, animal_id, **extra):
    body = {"record_type": "VACCINATION", "title": "Rabies vaccine", "description": "Dr. Rao, City Pet Clinic",
            "record_date": str(local_today() - timedelta(days=3)), **extra}
    r = client.post(f"{API}/animals/{animal_id}/health-records", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _notes(client, h, kind):
    return [n for n in client.get(f"{API}/notifications?page_size=100", headers=h).json()["items"]
            if n["notification_type"] == kind]


# ---------------------------------------------------------------------------------- profiles


def test_scenario_c_end_to_end(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    # 2-3. profile with a photo
    a = _animal(client, h, profile_photo_upload_id=_upload(client, h), general_notes="  Loves carrots ")
    assert a["animal_code"] == f"AN-{1000 + a['id']}"
    assert a["profile_photo"]["url"] and a["photo_count"] == 1 and a["general_notes"] == "Loves carrots"
    # 4. vaccination with the next dose in a year -> reminder set automatically
    next_dose = local_today() + timedelta(days=365)
    rec = _record(client, h, a["id"], next_reminder_date=str(next_dose))
    rem = rec["reminder"]
    assert rem["reminder_type"] == "VACCINATION" and rem["title"] == "Next vaccination: Rabies vaccine"
    assert rem["due_date"] == str(next_dose) and rem["status"] == "SCHEDULED" and rem["animal_name"] == "Bruno"
    assert rem["remind_at"] == local_to_utc(next_dose - timedelta(days=1), 9).isoformat()
    # 5. certificate linked to the record
    cert = _certificate(client, h)
    files = client.post(f"{API}/animals/{a['id']}/files", headers=h,
                        json={"upload_ids": [cert], "health_record_id": rec["id"]})
    assert files.status_code == 200, files.text
    assert files.json()[0]["document_type"] == "VACCINATION_CERTIFICATE"
    # 6. a custom reminder
    r = client.post(f"{API}/animals/{a['id']}/reminders", headers=h, json={
        "title": "Buy flea medicine", "due_date": str(local_today() + timedelta(days=2)), "remind_days_before": 0})
    assert r.status_code == 201 and r.json()["reminder_type"] == "CUSTOM"
    # 7. information and history
    d = client.get(f"{API}/animals/{a['id']}", headers=h).json()
    assert d["health_record_count"] == 1 and d["document_count"] == 1
    assert d["next_reminder"]["title"] == "Buy flea medicine"  # the earliest open one
    history = client.get(f"{API}/animals/{a['id']}/health-records", headers=h).json()
    assert history["total"] == 1 and history["items"][0]["documents"][0]["upload_id"] == cert
    assert client.get(f"{API}/uploads/{cert}/download-url", headers=h).status_code == 200
    # 8. when the time comes, the scheduler sends an in-app reminder (once)
    db_session.get(HealthReminder, r.json()["id"]).remind_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    assert send_due_reminders(db_session) == 1
    assert send_due_reminders(db_session) == 0
    [n] = _notes(client, h, "HEALTH_REMINDER")
    assert n["title"] == "Reminder for Bruno" and n["message"] == "Bruno: Buy flea medicine is due in 2 days." or "Buy flea medicine is due on" in n["message"]
    assert n["related_entity_type"] == "HEALTH_REMINDER" and n["related_entity_id"] == r.json()["id"]
    db_session.expire_all()
    got = client.get(f"{API}/animals/{a['id']}/reminders?status=SENT", headers=h).json()
    assert [x["id"] for x in got] == [r.json()["id"]] and got[0]["notified_at"]


def test_list_update_and_validation(client, make_user):
    h = _user(client, make_user, "owner@example.com")
    b = _animal(client, h, animal_name="Bruno")
    _animal(client, h, animal_name="Alice", animal_type="CAT", date_of_birth=None, estimated_age="about 2 years")
    page = client.get(f"{API}/animals", headers=h).json()
    assert [x["animal_name"] for x in page["items"]] == ["Alice", "Bruno"] and page["total"] == 2
    assert [x["animal_name"] for x in client.get(f"{API}/animals?animal_type=CAT", headers=h).json()["items"]] == ["Alice"]

    u = client.put(f"{API}/animals/{b['id']}", headers=h, json={"breed": None, "general_notes": "Allergic to chicken"})
    assert u.status_code == 200 and u.json()["breed"] is None and u.json()["general_notes"] == "Allergic to chicken"
    assert u.json()["colour"] == "Brown"  # untouched

    future = str(local_today() + timedelta(days=1))
    bad = [({"animal_name": None}, "put"), ({"gender": None}, "put"), ({"date_of_birth": future}, "put"),
           ({"animal_name": "  "}, "post"), ({"animal_type": "DRAGON"}, "post"), ({"date_of_birth": future}, "post")]
    for body, method in bad:
        if method == "put":
            r = client.put(f"{API}/animals/{b['id']}", headers=h, json=body)
        else:
            r = client.post(f"{API}/animals", headers=h, json={"animal_name": "X", "animal_type": "DOG", **body})
        assert r.status_code == 422, (body, r.text)


def test_profile_photo_rules(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    other = _user(client, make_user, "other@example.com")
    for upload_id in (_upload(client, h, "LOST_FOUND_IMAGE"), _upload(client, other), _certificate(client, h)):
        r = client.post(f"{API}/animals", headers=h,
                        json={"animal_name": "X", "animal_type": "DOG", "profile_photo_upload_id": upload_id})
        assert r.status_code == 400 and r.json()["code"] == "invalid_file"
    a = _animal(client, h, profile_photo_upload_id=_upload(client, h))
    b = _animal(client, h)
    # Another animal's photo can't be used
    r = client.put(f"{API}/animals/{b['id']}", headers=h, json={"profile_photo_upload_id": a["profile_photo"]["upload_id"]})
    assert r.json()["code"] == "invalid_file"
    # Change, then delete the photo through /uploads: the profile forgets it
    new = _upload(client, h)
    r = client.put(f"{API}/animals/{a['id']}", headers=h, json={"profile_photo_upload_id": new})
    assert r.json()["profile_photo"]["upload_id"] == new and r.json()["photo_count"] == 2
    assert client.delete(f"{API}/uploads/{new}", headers=h).status_code == 204
    db_session.expire_all()
    d = client.get(f"{API}/animals/{a['id']}", headers=h).json()
    assert d["profile_photo"] is None and d["photo_count"] == 1
    r = client.put(f"{API}/animals/{a['id']}", headers=h, json={"profile_photo_upload_id": None})
    assert r.status_code == 200


def test_records_are_private(client, make_user):
    owner = _user(client, make_user, "owner@example.com")
    other = _user(client, make_user, "other@example.com")
    admin = _user(client, make_user, "admin@example.com", UserRole.ADMIN)
    a = _animal(client, owner, profile_photo_upload_id=_upload(client, owner))
    rec = _record(client, owner, a["id"], next_reminder_date=str(local_today() + timedelta(days=30)))
    cert = _certificate(client, owner)
    client.post(f"{API}/animals/{a['id']}/files", headers=owner, json={"upload_ids": [cert]})

    for h in (other, admin):
        assert client.get(f"{API}/animals", headers=h).json()["total"] == 0
        for url in (f"/animals/{a['id']}", f"/animals/{a['id']}/health-records", f"/animals/{a['id']}/files",
                    f"/animals/{a['id']}/reminders", f"/health-records/{rec['id']}",
                    f"/uploads/{cert}/download-url", f"/uploads/{a['profile_photo']['upload_id']}/download-url"):
            assert client.get(f"{API}{url}", headers=h).status_code == 404, url
        assert client.put(f"{API}/animals/{a['id']}", headers=h, json={"colour": "x"}).status_code == 404
        assert client.delete(f"{API}/health-records/{rec['id']}", headers=h).status_code == 404
        assert client.put(f"{API}/reminders/{rec['reminder']['id']}/done", headers=h).status_code == 404
        assert client.post(f"{API}/animals/{a['id']}/files", headers=h,
                           json={"upload_ids": [_upload(client, h)]}).status_code == 404
        assert client.get(f"{API}/reminders/upcoming", headers=h).json() == []
    assert client.get(f"{API}/animals").status_code == 401


# ---------------------------------------------------------------------------- health records


def test_record_validation(client, make_user):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h)
    today = local_today()
    bad = [
        {"record_type": "VACCINATION", "title": "x", "record_date": str(today + timedelta(days=1))},
        {"record_type": "VACCINATION", "title": "x", "record_date": str(today), "next_reminder_date": str(today)},
        {"record_type": "SURGERY", "title": "x", "record_date": str(today)},
        {"record_type": "VACCINATION", "title": "   ", "record_date": str(today)},
    ]
    for body in bad:
        assert client.post(f"{API}/animals/{a['id']}/health-records", headers=h, json=body).status_code == 422
    rec = _record(client, h, a["id"], next_reminder_date=str(today + timedelta(days=5)))
    r = client.put(f"{API}/health-records/{rec['id']}", headers=h, json={"record_date": str(today + timedelta(days=1))})
    assert r.status_code == 422
    r = client.put(f"{API}/health-records/{rec['id']}", headers=h,
                   json={"next_reminder_date": str(today - timedelta(days=10))})
    assert r.status_code == 400 and r.json()["code"] == "invalid_dates"
    assert client.put(f"{API}/health-records/{rec['id']}", headers=h, json={"title": None}).status_code == 422


def test_record_reminder_follows_next_date(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h)
    today = local_today()
    # A past follow-up date (history being typed in) sets no reminder
    old = _record(client, h, a["id"], record_type="DEWORMING", title="Deworming tablet",
                  record_date=str(today - timedelta(days=200)), next_reminder_date=str(today - timedelta(days=20)))
    assert old["reminder"] is None

    rec = _record(client, h, a["id"], record_type="ILLNESS", title="Skin infection",
                  next_reminder_date=str(today + timedelta(days=7)))
    rem = rec["reminder"]
    assert rem["reminder_type"] == "FOLLOW_UP" and rem["title"] == "Follow-up: Skin infection"

    # Sent, then the date moves: scheduled again
    db_session.get(HealthReminder, rem["id"]).remind_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    assert send_due_reminders(db_session) == 1
    new_date = today + timedelta(days=14)
    r = client.put(f"{API}/health-records/{rec['id']}", headers=h,
                   json={"next_reminder_date": str(new_date), "record_type": "VETERINARY_VISIT", "title": "Skin check"})
    rem2 = r.json()["reminder"]
    assert rem2["id"] == rem["id"] and rem2["status"] == "SCHEDULED" and rem2["notified_at"] is None
    assert rem2["due_date"] == str(new_date) and rem2["reminder_type"] == "CHECKUP" and rem2["title"] == "Vet check-up: Skin check"

    # The linked reminder can be marked done or edited, but its date follows the record
    rid = rem["id"]
    assert client.put(f"{API}/reminders/{rid}", headers=h,
                      json={"due_date": str(today + timedelta(days=3))}).json()["code"] == "reminder_linked"
    assert client.delete(f"{API}/reminders/{rid}", headers=h).json()["code"] == "reminder_linked"
    assert client.put(f"{API}/reminders/{rid}", headers=h, json={"notes": "Bring the old report"}).status_code == 200

    # Clearing the date removes the reminder
    r = client.put(f"{API}/health-records/{rec['id']}", headers=h, json={"next_reminder_date": None})
    assert r.json()["reminder"] is None and r.json()["next_reminder_date"] is None
    assert client.get(f"{API}/animals/{a['id']}/reminders", headers=h).json() == []

    hist = client.get(f"{API}/animals/{a['id']}/health-records?record_type=DEWORMING", headers=h).json()
    assert [x["id"] for x in hist["items"]] == [old["id"]]


def test_delete_record_keeps_documents(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h)
    rec = _record(client, h, a["id"], next_reminder_date=str(local_today() + timedelta(days=30)))
    cert = _certificate(client, h)
    client.post(f"{API}/animals/{a['id']}/files", headers=h, json={"upload_ids": [cert], "health_record_id": rec["id"]})
    assert client.delete(f"{API}/health-records/{rec['id']}", headers=h).status_code == 204
    db_session.expire_all()
    assert client.get(f"{API}/health-records/{rec['id']}", headers=h).status_code == 404
    [f] = client.get(f"{API}/animals/{a['id']}/files?purpose=ANIMAL_DOCUMENT", headers=h).json()
    assert f["upload_id"] == cert and f["health_record_id"] is None
    assert client.get(f"{API}/animals/{a['id']}/reminders", headers=h).json() == []


# ------------------------------------------------------------------------------------- files


def test_attach_files(client, make_user, monkeypatch):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h)
    b = _animal(client, h)
    rec = _record(client, h, a["id"])
    other_rec = _record(client, h, b["id"])
    photo, cert = _upload(client, h), _certificate(client, h)

    url = f"{API}/animals/{a['id']}/files"
    assert client.post(url, headers=h, json={"upload_ids": [photo, cert]}).status_code == 200
    # Move the certificate onto the record; a record of another animal is refused
    r = client.post(url, headers=h, json={"upload_ids": [cert], "health_record_id": rec["id"]})
    assert r.json()[0]["health_record_id"] == rec["id"]
    assert client.post(url, headers=h, json={"upload_ids": [cert], "health_record_id": other_rec["id"]}).status_code == 404
    # A file of this animal can't be added to another one; wrong purpose is refused
    r = client.post(f"{API}/animals/{b['id']}/files", headers=h, json={"upload_ids": [photo]})
    assert r.json()["code"] == "invalid_file"
    r = client.post(url, headers=h, json={"upload_ids": [_upload(client, h, "EMERGENCY_IMAGE")]})
    assert r.json()["code"] == "invalid_file"
    assert client.post(url, headers=h, json={"upload_ids": [photo, photo]}).status_code == 422

    assert [f["upload_id"] for f in client.get(f"{url}?purpose=ANIMAL_PHOTO", headers=h).json()] == [photo]
    assert [f["upload_id"] for f in client.get(f"{url}?health_record_id={rec['id']}", headers=h).json()] == [cert]

    monkeypatch.setattr(get_settings(), "MAX_FILES_PER_ANIMAL", 2)
    r = client.post(url, headers=h, json={"upload_ids": [_upload(client, h)]})
    assert r.status_code == 429 and r.json()["code"] == "too_many_files"


def test_delete_animal_removes_everything(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h, profile_photo_upload_id=_upload(client, h))
    rec = _record(client, h, a["id"], next_reminder_date=str(local_today() + timedelta(days=30)))
    cert = _certificate(client, h)
    client.post(f"{API}/animals/{a['id']}/files", headers=h, json={"upload_ids": [cert], "health_record_id": rec["id"]})
    client.post(f"{API}/animals/{a['id']}/reminders", headers=h,
                json={"title": "Grooming", "due_date": str(local_today() + timedelta(days=9))})
    keys = [u.storage_key for u in db_session.query(Upload).filter(Upload.animal_profile_id == a["id"])]
    storage = get_storage()
    assert len(keys) == 2 and all(storage.size(k) for k in keys)

    assert client.delete(f"{API}/animals/{a['id']}", headers=h).status_code == 204
    db_session.expire_all()
    assert client.get(f"{API}/animals/{a['id']}", headers=h).status_code == 404
    assert client.get(f"{API}/health-records/{rec['id']}", headers=h).status_code == 404
    assert client.get(f"{API}/reminders/upcoming?days=365", headers=h).json() == []
    assert db_session.query(Upload).filter(Upload.storage_key.in_(keys)).count() == 0
    assert all(storage.size(k) is None for k in keys)


def test_animal_limit(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "MAX_ANIMALS_PER_USER", 1)
    h = _user(client, make_user, "owner@example.com")
    _animal(client, h)
    r = client.post(f"{API}/animals", headers=h, json={"animal_name": "Two", "animal_type": "CAT"})
    assert r.status_code == 429 and r.json()["code"] == "too_many_animals"


# --------------------------------------------------------------------------------- reminders


def test_custom_reminders(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h, animal_name="Bruno")
    c = _animal(client, h, animal_name="Misty", animal_type="CAT")
    today = local_today()

    def add(animal, title, days, **extra):
        r = client.post(f"{API}/animals/{animal['id']}/reminders", headers=h,
                        json={"title": title, "due_date": str(today + timedelta(days=days)), **extra})
        assert r.status_code == 201, r.text
        return r.json()

    r1 = add(c, "Vet check-up", 10, reminder_type="CHECKUP", notes="Annual")
    r2 = add(a, "Deworming", 3, reminder_type="DEWORMING", remind_days_before=2)
    add(a, "Far away", 200)
    assert r2["remind_at"] == local_to_utc(today + timedelta(days=1), 9).isoformat()
    assert r1["remind_days_before"] == 1

    up = client.get(f"{API}/reminders/upcoming", headers=h).json()
    assert [(x["title"], x["animal_name"]) for x in up] == [("Deworming", "Bruno"), ("Vet check-up", "Misty")]

    # Rescheduling resets a sent reminder
    db_session.get(HealthReminder, r1["id"]).remind_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    assert send_due_reminders(db_session) == 1
    u = client.put(f"{API}/reminders/{r1['id']}", headers=h, json={"due_date": str(today + timedelta(days=12))})
    assert u.json()["status"] == "SCHEDULED" and u.json()["notified_at"] is None
    same = client.put(f"{API}/reminders/{r1['id']}", headers=h, json={"title": "Annual check-up"})
    assert same.json()["remind_at"] == u.json()["remind_at"]

    done = client.put(f"{API}/reminders/{r2['id']}/done", headers=h).json()
    assert done["status"] == "DONE" and done["completed_at"]
    assert [x["id"] for x in client.get(f"{API}/reminders/upcoming", headers=h).json()] == [r1["id"]]
    assert client.delete(f"{API}/reminders/{r1['id']}", headers=h).status_code == 204
    assert client.get(f"{API}/reminders/upcoming", headers=h).json() == []

    for body in ({"title": "x", "due_date": str(today - timedelta(days=1))},
                 {"title": "x", "due_date": str(today), "remind_days_before": 31},
                 {"title": "", "due_date": str(today)}, {"title": "x", "due_date": str(today), "reminder_type": "PARTY"}):
        assert client.post(f"{API}/animals/{a['id']}/reminders", headers=h, json=body).status_code == 422


def test_reminder_job_sends_only_due_ones(client, make_user, db_session):
    h = _user(client, make_user, "owner@example.com")
    a = _animal(client, h)
    later = client.post(f"{API}/animals/{a['id']}/reminders", headers=h,
                        json={"title": "Later", "due_date": str(local_today() + timedelta(days=40))}).json()
    overdue = client.post(f"{API}/animals/{a['id']}/reminders", headers=h,
                          json={"title": "Bath", "due_date": str(local_today()), "notes": "Use the mild shampoo"}).json()
    r = db_session.get(HealthReminder, overdue["id"])
    r.remind_at, r.due_date = utcnow() - timedelta(days=2), local_today() - timedelta(days=1)
    db_session.commit()
    assert send_due_reminders(db_session) == 1
    [n] = _notes(client, h, "HEALTH_REMINDER")
    yesterday = local_today() - timedelta(days=1)
    assert n["message"] == f"Bruno: Bath was due on {yesterday:%d %b %Y} (overdue). Note: Use the mild shampoo"
    assert db_session.get(HealthReminder, later["id"]).status == ReminderStatus.SCHEDULED


def test_local_time_helpers():
    assert local_to_utc(date(2026, 1, 2), 9) == datetime(2026, 1, 2, 3, 30)  # 9:00 IST = 3:30 UTC
