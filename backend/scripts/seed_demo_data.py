"""Demo accounts and sample data for frontend / app development and the project demo.

Usage (from backend/, venv active, after `alembic upgrade head`):
    python -m scripts.seed_demo_data            # create (removes an older demo set first)
    python -m scripts.seed_demo_data --remove   # delete every demo account and its data

Everything is created through the real API (in-process), so validation, notifications, rescuer
requests and Lost & Found photo matching all run as they would for real users. Files go to the
storage configured in .env (local folder or S3).

Demo logins (password for all: PawDemo123):
    demo.admin@example.com     ADMIN
    demo.user@example.com      USER     reporter and pet owner (Ravi)
    demo.finder@example.com    USER     found a dog (Priya)
    demo.rescuer1@example.com  RESCUER  approved, available, on an active rescue (Arjun)
    demo.rescuer2@example.com  RESCUER  approved, available, has a new request (Meena)
    demo.rescuer3@example.com  RESCUER  application waiting for admin approval (Kiran)
"""
import argparse
import os
import sys
from datetime import timedelta

os.environ["SCHEDULER_ENABLED"] = "false"  # no background escalation while seeding

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete, or_, select, update  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.database.connection import SessionLocal  # noqa: E402
from app.integrations.storage import get_storage  # noqa: E402
from app.main import app  # noqa: E402
from app.models.animal import AnimalProfile  # noqa: E402
from app.models.emergency import EmergencyReport  # noqa: E402
from app.models.lost_found import LostFoundReport  # noqa: E402
from app.models.notification import Notification  # noqa: E402
from app.models.upload import Upload  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from app.schemas.user import UserRegister  # noqa: E402
from app.services.auth_service import create_user  # noqa: E402
from app.utils.dates import local_today  # noqa: E402
from scripts.api_walkthrough import PDF, _dog_picture, _emergency_photo  # noqa: E402

PASSWORD = "PawDemo123"
EMAILS = {k: f"demo.{k}@example.com" for k in ("admin", "user", "finder", "rescuer1", "rescuer2", "rescuer3")}
API = "/api/v1"
GACHIBOWLI = (17.4401, 78.3489)


def remove_demo_data() -> int:
    """Delete the demo accounts and everything they created (rows and stored files)."""
    storage = get_storage()
    with SessionLocal() as db:
        uids = list(db.scalars(select(User.id).where(User.email.in_(EMAILS.values()))))
        if not uids:
            return 0
        er = list(db.scalars(select(EmergencyReport.id).where(EmergencyReport.user_id.in_(uids))))
        lf = list(db.scalars(select(LostFoundReport.id).where(LostFoundReport.user_id.in_(uids))))
        conds = [Notification.user_id.in_(uids),
                 (Notification.related_entity_type == "RESCUER") & Notification.related_entity_id.in_(uids)]
        if er:
            conds.append((Notification.related_entity_type == "EMERGENCY_REPORT")
                         & Notification.related_entity_id.in_(er))
        if lf:
            conds.append((Notification.related_entity_type == "LOST_FOUND_REPORT")
                         & Notification.related_entity_id.in_(lf))
        db.execute(delete(Notification).where(or_(*conds)))
        keys = list(db.scalars(select(Upload.storage_key).where(Upload.owner_user_id.in_(uids))))
        db.execute(update(AnimalProfile).where(AnimalProfile.owner_user_id.in_(uids))
                   .values(profile_photo_upload_id=None))
        db.execute(delete(AnimalProfile).where(AnimalProfile.owner_user_id.in_(uids)))
        db.execute(delete(EmergencyReport).where(EmergencyReport.user_id.in_(uids)))
        db.execute(delete(LostFoundReport).where(LostFoundReport.user_id.in_(uids)))
        db.execute(delete(Upload).where(Upload.owner_user_id.in_(uids)))
        db.execute(delete(User).where(User.id.in_(uids)))
        db.commit()
    for key in keys:
        try:
            storage.delete(key)
        except Exception as e:  # noqa: BLE001 - best effort
            print(f"  could not delete stored file {key}: {e}")
    return len(uids)


class Seeder:
    def __init__(self, client: TestClient):
        self.c = client
        self.local = get_settings().STORAGE_BACKEND == "local"

    def call(self, method, path, token=None, body=None, params=None, expect=(200, 201, 202, 204)):
        r = self.c.request(method, API + path, json=body, params=params,
                           headers={"Authorization": f"Bearer {token}"} if token else {})
        if r.status_code not in expect:
            raise SystemExit(f"Seeding failed at {method} {path}: {r.status_code} {r.text}")
        return r.json() if r.content else None

    def login(self, email):
        return self.call("POST", "/auth/login", body={"email": email, "password": PASSWORD})["access_token"]

    def upload(self, token, purpose, data, content_type, filename, **extra) -> int:
        p = self.call("POST", "/uploads/presign", token, {"purpose": purpose, "filename": filename,
                                                          "content_type": content_type, "file_size": len(data),
                                                          **extra})
        # Local storage links point at this API (served in-process); S3 links go to AWS.
        r = (self.c.put(p["upload_url"], content=data, headers=p["headers"]) if self.local
             else httpx.put(p["upload_url"], content=data, headers=p["headers"], timeout=60))
        if r.status_code != 200:
            raise SystemExit(f"File upload failed: {r.status_code} {r.text[:200]}")
        self.call("POST", "/uploads/confirm", token, {"upload_id": p["upload_id"]})
        return p["upload_id"]

    def request_for(self, token, report_id):
        items = self.call("GET", "/rescuers/assignments", token, params={"status": "NOTIFIED"})["items"]
        return next(a["id"] for a in items if a["emergency_report_id"] == report_id)


def seed() -> None:
    today = local_today()
    with SessionLocal() as db:
        create_user(db, UserRegister(name="Demo Admin", email=EMAILS["admin"], password=PASSWORD,
                                     phone="+919000000001"), role=UserRole.ADMIN)
    with TestClient(app) as client:
        s = Seeder(client)
        admin = s.login(EMAILS["admin"])
        user = s.call("POST", "/auth/register", body={"name": "Ravi Kumar", "email": EMAILS["user"],
                                                      "phone": "+919876543210", "password": PASSWORD})["access_token"]
        finder = s.call("POST", "/auth/register", body={"name": "Priya Sharma", "email": EMAILS["finder"],
                                                        "phone": "+919000011111", "password": PASSWORD})["access_token"]

        print("Rescuers")
        rescuers = {}
        for key, name, phone, kinds, lat, lng in (
            ("rescuer1", "Arjun Reddy", "+919111122222", ["DOG", "CAT"], 17.4450, 78.3500),
            ("rescuer2", "Meena Iyer", "+919222233333", ["DOG", "CAT", "COW"], 17.4300, 78.3400),
            ("rescuer3", "Kiran Rao", "+919333344444", ["BIRD"], 17.4500, 78.3600),
        ):
            r = s.call("POST", "/rescuers/register", body={
                "name": name, "email": EMAILS[key], "phone": phone, "password": PASSWORD,
                "experience": "Volunteer with a local street-animal rescue group", "supported_animal_types": kinds,
                "address": "Gachibowli, Hyderabad", "latitude": lat, "longitude": lng})
            rescuers[key] = (r["access_token"], r["user"]["id"], lat, lng)
        for key in ("rescuer1", "rescuer2"):  # rescuer3 stays PENDING for the admin approval screen
            tok, uid, lat, lng = rescuers[key]
            s.call("PUT", f"/admin/rescuers/{uid}/approval", admin, {"approval_status": "APPROVED"})
            s.call("PUT", "/rescuers/availability", tok, {"availability_status": "AVAILABLE"})
            s.call("PUT", "/rescuers/location", tok, {"latitude": lat, "longitude": lng})
        arjun, meena = rescuers["rescuer1"][0], rescuers["rescuer2"][0]

        print("Emergency reports")
        photo, ctype = _emergency_photo()

        def report(animal, kind, desc, address, dlat, image=None):
            pid = s.upload(user, "EMERGENCY_IMAGE", *(image or (photo, ctype)),
                           "injured_dog.png" if (image or (photo, ctype))[1] == "image/png" else "photo.jpg")
            return s.call("POST", "/emergency-reports", user, {
                "animal_type": animal, "emergency_type": kind, "description": desc,
                "latitude": GACHIBOWLI[0] + dlat, "longitude": GACHIBOWLI[1], "address": address,
                "contact_phone": "+919876543210", "image_upload_ids": [pid]})

        # 1. Finished case: rescued by Meena, closed by the admin (history and timeline).
        done = report("DOG", "ACCIDENT", "Dog hit by a bike, cannot stand", "Near Gachibowli stadium gate 2", 0.004)
        s.call("POST", f"/rescuers/assignments/{s.request_for(meena, done['id'])}/accept", meena)
        s.call("PUT", f"/rescuers/emergencies/{done['id']}/status", meena, {"status": "ON_THE_WAY"})
        proof = s.upload(meena, "RESCUE_COMPLETION_IMAGE", _dog_picture("peru"), "image/jpeg", "rescued.jpg")
        s.call("PUT", f"/rescuers/emergencies/{done['id']}/status", meena, {
            "status": "RESCUED", "note": "Taken to City Animal Hospital", "completion_image_ids": [proof]})
        s.call("POST", f"/emergency-reports/{done['id']}/close", admin, {"note": "Rescued and handed to the hospital"})

        # 2. Active rescue: Arjun accepted and is on the way.
        active = report("CAT", "TRAPPED", "Kitten stuck in a storm drain, crying", "Lane behind DLF Cyber City", 0.002,
                        (_dog_picture("dimgray", "darkslategray"), "image/jpeg"))
        s.call("POST", f"/rescuers/assignments/{s.request_for(arjun, active['id'])}/accept", arjun)
        s.call("PUT", f"/rescuers/emergencies/{active['id']}/status", arjun, {"status": "ON_THE_WAY"})

        # 3. New case: Meena has an open request (Arjun is busy with case 2).
        report("DOG", "INJURED", "Brown dog limping near the bus stop, bleeding from the front leg",
               "Gachibowli bus stop, near the flyover", 0.0)

        # 4. Needs an admin: no approved rescuer handles birds -> UNDER_REVIEW.
        report("BIRD", "INJURED", "Pigeon with an injured wing on the footpath", "Outside Inorbit Mall", -0.01,
               (_dog_picture("lightgray", "skyblue"), "image/jpeg"))

        print("Lost & Found (photo matching runs now; the first time loads the CLIP model)")
        s.call("POST", "/lost-found", user, {
            "report_type": "LOST", "animal_type": "DOG", "animal_name": "Bruno", "breed": "Indie", "colour": "Brown",
            "identifying_marks": "White patch on chest, red collar", "description": "Ran away during fireworks",
            "latitude": GACHIBOWLI[0], "longitude": GACHIBOWLI[1], "location_description": "Gachibowli stadium road",
            "incident_date": str(today - timedelta(days=2)), "contact_details": "+919876543210",
            "image_upload_ids": [s.upload(user, "LOST_FOUND_IMAGE", _dog_picture(), "image/jpeg", "bruno.jpg")]})
        s.call("POST", "/lost-found", finder, {
            "report_type": "FOUND", "animal_type": "DOG", "colour": "brown", "description": "Friendly, has a red collar",
            "latitude": GACHIBOWLI[0] + 0.015, "longitude": GACHIBOWLI[1] + 0.005,
            "location_description": "Near Kothaguda junction", "incident_date": str(today - timedelta(days=1)),
            "image_upload_ids": [s.upload(finder, "LOST_FOUND_IMAGE", _dog_picture(flip=True, shift=10), "image/jpeg",
                                          "found_dog.jpg")]})
        s.call("POST", "/lost-found", finder, {
            "report_type": "FOUND", "animal_type": "CAT", "colour": "White", "description": "Calm white cat, no collar",
            "latitude": GACHIBOWLI[0] - 0.02, "longitude": GACHIBOWLI[1], "location_description": "Apartment parking, Kondapur",
            "incident_date": str(today), "image_upload_ids": [
                s.upload(finder, "LOST_FOUND_IMAGE", _dog_picture("white", "navy"), "image/jpeg", "white_cat.jpg")]})

        print("Animal profiles, health records, reminders")
        bruno = s.call("POST", "/animals", user, {
            "animal_name": "Bruno", "animal_type": "DOG", "breed": "Indie", "gender": "MALE", "date_of_birth": "2023-04-10",
            "colour": "Brown", "identifying_marks": "White chest patch", "general_notes": "Allergic to chicken",
            "profile_photo_upload_id": s.upload(user, "ANIMAL_PHOTO", _dog_picture(), "image/jpeg", "bruno.jpg")})
        vacc = s.call("POST", f"/animals/{bruno['id']}/health-records", user, {
            "record_type": "VACCINATION", "title": "Rabies vaccine", "description": "City Pet Clinic",
            "record_date": str(today - timedelta(days=30)), "next_reminder_date": str(today + timedelta(days=335))})
        cert = s.upload(user, "ANIMAL_DOCUMENT", PDF, "application/pdf", "rabies_certificate.pdf",
                        document_type="VACCINATION_CERTIFICATE")
        s.call("POST", f"/animals/{bruno['id']}/files", user, {"upload_ids": [cert], "health_record_id": vacc["id"]})
        s.call("POST", f"/animals/{bruno['id']}/health-records", user, {
            "record_type": "DEWORMING", "title": "Deworming tablet", "record_date": str(today - timedelta(days=80)),
            "next_reminder_date": str(today + timedelta(days=10))})
        s.call("POST", f"/animals/{bruno['id']}/health-records", user, {
            "record_type": "ILLNESS", "title": "Skin infection", "description": "Treated by the vet; recovered",
            "record_date": str(today - timedelta(days=120))})
        s.call("POST", f"/animals/{bruno['id']}/reminders", user, {
            "reminder_type": "CUSTOM", "title": "Buy flea medicine", "due_date": str(today + timedelta(days=3)),
            "remind_days_before": 1})
        misty = s.call("POST", "/animals", user, {
            "animal_name": "Misty", "animal_type": "CAT", "gender": "FEMALE", "estimated_age": "about 2 years",
            "colour": "White", "profile_photo_upload_id": s.upload(user, "ANIMAL_PHOTO", _dog_picture("white", "navy"),
                                                                   "image/jpeg", "misty.jpg")})
        s.call("POST", f"/animals/{misty['id']}/health-records", user, {
            "record_type": "CHECKUP", "title": "Annual check-up", "record_date": str(today - timedelta(days=200)),
            "next_reminder_date": str(today + timedelta(days=165))})


def main() -> int:
    ap = argparse.ArgumentParser(description="Create or remove PAWRESQ demo data")
    ap.add_argument("--remove", action="store_true")
    args = ap.parse_args()
    removed = remove_demo_data()
    if removed:
        print(f"Removed {removed} existing demo accounts and their data.")
    if args.remove:
        return 0
    seed()
    print("\nDemo data created. Log in with any of these (password PawDemo123):")
    for k, e in EMAILS.items():
        print(f"  {e:28} {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
