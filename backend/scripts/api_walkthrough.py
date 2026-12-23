"""End-to-end check of the whole API against a RUNNING server, over real HTTP.

Walks through scenarios A (emergency rescue), B (lost & found), C (animal records) and D
(assistant), the admin screens, and typical errors. Every call's request and response is
recorded to docs/api/examples.json: the examples in the integration guide come from here.

Usage (from backend/, with the server running against the database in .env):
    python -m scripts.api_walkthrough --base-url http://127.0.0.1:8000

It creates its own accounts (walkthrough-*@example.com) and deletes everything it created at
the end (use --keep to look at the data first; run again to clean up). It also needs direct
database access (from .env) to create a throwaway admin and to clean up.

For the scheduler check start the server with SCHEDULER_INTERVAL_SECONDS=5 and
RESPONSE_WINDOW_SECONDS=10, and pass --check-scheduler.
"""
import argparse
import io
import json
import sys
import time
from datetime import timedelta
from pathlib import Path

import httpx
from sqlalchemy import delete, or_, select, update

from app.database.connection import SessionLocal
from app.models.animal import AnimalProfile
from app.models.emergency import EmergencyReport
from app.models.lost_found import LostFoundReport
from app.models.notification import Notification
from app.models.upload import Upload
from app.models.user import User, UserRole
from app.schemas.user import UserRegister
from app.services.auth_service import create_user
from app.utils.dates import local_today

PW = "Walkthrough123"
DOMAIN = "example.com"
EMAILS = {k: f"walkthrough-{k}@{DOMAIN}" for k in ("admin", "user", "finder", "rescuer1", "rescuer2", "temp")}
ROOT = Path(__file__).resolve().parents[2]
HYD = (17.4401, 78.3489)


# ----------------------------------------------------------------------------- recorder


def _shorten(value, depth=0):
    """Keep examples readable: at most 3 list items, long strings cut."""
    if isinstance(value, list):
        out = [_shorten(v, depth + 1) for v in value[:3]]
        if len(value) > 3:
            out.append(f"... {len(value) - 3} more")
        return out
    if isinstance(value, dict):
        return {k: _shorten(v, depth + 1) for k, v in value.items()}
    if isinstance(value, str) and len(value) > 400:
        return value[:400] + "..."
    return value


class Api:
    def __init__(self, base_url: str):
        self.http = httpx.Client(base_url=base_url, timeout=120)
        self.examples: list[dict] = []
        self.failures: list[str] = []
        self.calls = 0

    def call(self, group, name, method, path, token=None, body=None, params=None, expect=200, record=True):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        r = self.http.request(method, path if path == "/health" else f"/api/v1{path}",
                              json=body, params=params, headers=headers)
        self.calls += 1
        try:
            data = r.json() if r.content else None
        except ValueError:
            data = r.text
        ok = r.status_code == expect
        mark = "ok " if ok else "FAIL"
        print(f"  [{mark}] {method:6} {path:60} -> {r.status_code}" + ("" if ok else f" (expected {expect}): {data}"))
        if not ok:
            self.failures.append(f"{group}/{name}: {method} {path} -> {r.status_code}, expected {expect}: {data}")
        if record:
            self.examples.append({
                "group": group, "name": name, "method": method,
                "path": path if path == "/health" else "/api/v1" + path,
                "query": params, "auth": bool(token), "request": body,
                "status": r.status_code, "response": _shorten(data),
            })
        return data

    def put_file(self, presign: dict, data: bytes) -> None:
        r = httpx.put(presign["upload_url"], content=data, headers=presign["headers"], timeout=60)
        self.calls += 1
        print(f"  [{'ok ' if r.status_code == 200 else 'FAIL'}] PUT    <upload_url> ({len(data)} bytes) -> {r.status_code}")
        if r.status_code != 200:
            self.failures.append(f"file upload -> {r.status_code}: {r.text[:200]}")

    def check(self, condition: bool, what: str) -> None:
        print(f"  [{'ok ' if condition else 'FAIL'}] check: {what}")
        if not condition:
            self.failures.append(f"check failed: {what}")


# ------------------------------------------------------------------------------- images


def _dog_picture(fg="saddlebrown", bg="green", flip=False, shift=0) -> bytes:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (320, 320), bg)
    d = ImageDraw.Draw(img)
    d.ellipse((60 + shift, 100, 230 + shift, 220), fill=fg)
    d.ellipse((190 + shift, 50, 260 + shift, 125), fill=fg)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    b = io.BytesIO()
    img.save(b, "JPEG")
    return b.getvalue()


def _emergency_photo() -> tuple[bytes, str]:
    real = ROOT / "Images" / "Injured Dog 1.png"
    if real.is_file() and real.stat().st_size < 9 * 1024 * 1024:
        return real.read_bytes(), "image/png"
    return _dog_picture(), "image/jpeg"


PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n" + b" " * 200


def upload(api: Api, token: str, purpose: str, data: bytes, content_type: str, filename: str, group="uploads",
           record=False, **extra) -> int:
    p = api.call(group, f"presign {purpose}", "POST", "/uploads/presign", token, {
        "purpose": purpose, "filename": filename, "content_type": content_type, "file_size": len(data), **extra},
        expect=201, record=record)
    api.put_file(p, data)
    api.call(group, f"confirm {purpose}", "POST", "/uploads/confirm", token, {"upload_id": p["upload_id"]},
             record=record)
    return p["upload_id"]


# -------------------------------------------------------------------------------- setup


def cleanup() -> None:
    with SessionLocal() as db:
        uids = list(db.scalars(select(User.id).where(User.email.in_(EMAILS.values()))))
        if not uids:
            return
        er = list(db.scalars(select(EmergencyReport.id).where(EmergencyReport.user_id.in_(uids))))
        lf = list(db.scalars(select(LostFoundReport.id).where(LostFoundReport.user_id.in_(uids))))
        conds = [Notification.user_id.in_(uids),
                 (Notification.related_entity_type == "RESCUER") & Notification.related_entity_id.in_(uids)]
        if er:
            conds.append((Notification.related_entity_type == "EMERGENCY_REPORT") & Notification.related_entity_id.in_(er))
        if lf:
            conds.append((Notification.related_entity_type == "LOST_FOUND_REPORT")
                         & Notification.related_entity_id.in_(lf))
        db.execute(delete(Notification).where(or_(*conds)))
        db.execute(update(AnimalProfile).where(AnimalProfile.owner_user_id.in_(uids)).values(profile_photo_upload_id=None))
        db.execute(delete(AnimalProfile).where(AnimalProfile.owner_user_id.in_(uids)))
        db.execute(delete(EmergencyReport).where(EmergencyReport.user_id.in_(uids)))
        db.execute(delete(LostFoundReport).where(LostFoundReport.user_id.in_(uids)))
        db.execute(delete(Upload).where(Upload.owner_user_id.in_(uids)))
        db.execute(delete(User).where(User.id.in_(uids)))
        db.commit()
    print(f"Cleaned up {len(uids)} walkthrough accounts and their data.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "api" / "examples.json")
    ap.add_argument("--keep", action="store_true", help="don't delete the data at the end")
    ap.add_argument("--check-scheduler", action="store_true")
    args = ap.parse_args()

    cleanup()
    with SessionLocal() as db:
        create_user(db, UserRegister(name="Walkthrough Admin", email=EMAILS["admin"], password=PW), role=UserRole.ADMIN)
    api = Api(args.base_url)
    try:
        run(api, args.check_scheduler)
    finally:
        if not args.keep:
            cleanup()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"base_url": args.base_url, "examples": api.examples}, indent=2, default=str),
                        encoding="utf-8")
    print(f"\n{api.calls} HTTP calls, {len(api.examples)} recorded examples -> {args.out}")
    if api.failures:
        print(f"\n{len(api.failures)} FAILURE(S):")
        for f in api.failures:
            print("  -", f)
        return 1
    print("All checks passed.")
    return 0


# ------------------------------------------------------------------------------ the tour


def run(api: Api, check_scheduler: bool) -> None:
    today = local_today()

    print("\n== Health and auth")
    api.call("health", "health check", "GET", "/health")
    reg = api.call("auth", "register", "POST", "/auth/register", body={
        "name": "Ravi Kumar", "email": EMAILS["user"], "phone": "+919876543210", "password": PW}, expect=201)
    user = reg["access_token"]
    api.call("auth", "register (email taken)", "POST", "/auth/register", body={
        "name": "Ravi", "email": EMAILS["user"], "password": PW}, expect=409)
    api.call("auth", "register (invalid data)", "POST", "/auth/register", body={
        "name": "R", "email": "not-an-email", "password": "short"}, expect=422)
    api.call("auth", "login (wrong password)", "POST", "/auth/login", body={"email": EMAILS["user"], "password": "Wrong1234"},
             expect=401)
    login = api.call("auth", "login", "POST", "/auth/login", body={"email": EMAILS["user"], "password": PW})
    user = login["access_token"]
    api.call("auth", "me", "GET", "/auth/me", user)
    refreshed = api.call("auth", "refresh tokens", "POST", "/auth/refresh", body={"refresh_token": login["refresh_token"]})
    user = refreshed["access_token"]
    api.call("auth", "no token", "GET", "/users/me", expect=401)
    api.call("users", "my profile", "GET", "/users/me", user)
    api.call("users", "update my profile", "PUT", "/users/me", user, {"name": "Ravi Kumar", "phone": "+919876500000"})
    api.call("users", "change password", "PUT", "/users/me/password", user,
             {"current_password": PW, "new_password": PW + "x"})
    user = api.call("auth", "login (new password)", "POST", "/auth/login",
                    body={"email": EMAILS["user"], "password": PW + "x"}, record=False)["access_token"]
    admin = api.call("auth", "login (admin)", "POST", "/auth/login",
                     body={"email": EMAILS["admin"], "password": PW}, record=False)["access_token"]
    finder = api.call("auth", "register finder", "POST", "/auth/register", body={
        "name": "Priya Sharma", "email": EMAILS["finder"], "phone": "+919000011111", "password": PW},
        expect=201, record=False)["access_token"]

    print("\n== Rescuers (registration, approval, availability)")
    r1 = api.call("rescuers", "register as rescuer", "POST", "/rescuers/register", body={
        "name": "Arjun Rescue", "email": EMAILS["rescuer1"], "phone": "+919111122222", "password": PW,
        "experience": "3 years with a street-dog rescue group", "supported_animal_types": ["DOG", "CAT"],
        "address": "Gachibowli, Hyderabad", "latitude": 17.445, "longitude": 78.35}, expect=201)
    r2 = api.call("rescuers", "register rescuer 2", "POST", "/rescuers/register", body={
        "name": "Meena Rescue", "email": EMAILS["rescuer2"], "phone": "+919222233333", "password": PW,
        "supported_animal_types": ["DOG"], "latitude": 17.43, "longitude": 78.34}, expect=201, record=False)
    resc1, resc2 = r1["access_token"], r2["access_token"]
    rid1, rid2 = r1["user"]["id"], r2["user"]["id"]
    api.call("admin_rescuers", "pending applications", "GET", "/admin/rescuers", admin,
             params={"approval_status": "PENDING"})
    api.call("admin_rescuers", "approve rescuer", "PUT", f"/admin/rescuers/{rid1}/approval", admin,
             {"approval_status": "APPROVED"})
    api.call("admin_rescuers", "approve rescuer 2", "PUT", f"/admin/rescuers/{rid2}/approval", admin,
             {"approval_status": "APPROVED"}, record=False)
    api.call("rescuers", "my rescuer profile", "GET", "/rescuers/profile", resc1)
    api.call("rescuers", "update rescuer profile", "PUT", "/rescuers/profile", resc1,
             {"experience": "3 years; trained in safe handling", "address": "Gachibowli"})
    for tok, lat, record in ((resc1, 17.445, True), (resc2, 17.43, False)):
        api.call("rescuers", "go available", "PUT", "/rescuers/availability", tok,
                 {"availability_status": "AVAILABLE"}, record=record)
        api.call("rescuers", "update location", "PUT", "/rescuers/location", tok,
                 {"latitude": lat, "longitude": 78.35}, record=record)

    print("\n== Scenario A: emergency report -> first accept wins -> rescued -> closed")
    photo, ctype = _emergency_photo()
    p = api.call("uploads", "presign (emergency photo)", "POST", "/uploads/presign", user, {
        "purpose": "EMERGENCY_IMAGE", "filename": "injured_dog.png" if ctype == "image/png" else "dog.jpg",
        "content_type": ctype, "file_size": len(photo)}, expect=201)
    api.put_file(p, photo)
    api.call("uploads", "confirm upload", "POST", "/uploads/confirm", user, {"upload_id": p["upload_id"]})
    api.call("uploads", "download URL", "GET", f"/uploads/{p['upload_id']}/download-url", user)
    er = api.call("emergency", "create report", "POST", "/emergency-reports", user, {
        "animal_type": "DOG", "emergency_type": "INJURED",
        "description": "Brown dog limping near the bus stop, bleeding from the front leg",
        "latitude": HYD[0], "longitude": HYD[1], "address": "Gachibowli bus stop, near the flyover",
        "contact_phone": "+919876500000", "image_upload_ids": [p["upload_id"]]}, expect=201)
    api.check(er["status"] == "AWAITING_RESCUER", "report is AWAITING_RESCUER (nearby rescuers were notified)")
    api.call("emergency", "my reports", "GET", "/emergency-reports/my", user)
    api.call("emergency", "update report (before a rescuer accepts)", "PUT", f"/emergency-reports/{er['id']}", user,
             {"description": "Brown dog limping, bleeding from the front left leg"})
    reqs = api.call("rescuers", "my requests (NOTIFIED)", "GET", "/rescuers/assignments", resc1,
                    params={"status": "NOTIFIED"})
    a1 = next(a for a in reqs["items"] if a["emergency_report_id"] == er["id"])
    a2 = next(a for a in api.call("rescuers", "rescuer 2 requests", "GET", "/rescuers/assignments", resc2,
                                  params={"status": "NOTIFIED"}, record=False)["items"]
              if a["emergency_report_id"] == er["id"])
    api.call("emergency", "rescuer views the case", "GET", f"/emergency-reports/{er['id']}", resc1)
    api.call("rescuers", "accept request", "POST", f"/rescuers/assignments/{a1['id']}/accept", resc1)
    api.call("rescuers", "accept (someone else was first)", "POST", f"/rescuers/assignments/{a2['id']}/accept", resc2,
             expect=409)
    api.call("rescuers", "status ON_THE_WAY", "PUT", f"/rescuers/emergencies/{er['id']}/status", resc1,
             {"status": "ON_THE_WAY"})
    done_photo = upload(api, resc1, "RESCUE_COMPLETION_IMAGE", _dog_picture(), "image/jpeg", "rescued.jpg")
    api.call("rescuers", "status RESCUED (with photo)", "PUT", f"/rescuers/emergencies/{er['id']}/status", resc1,
             {"status": "RESCUED", "note": "Taken to City Animal Hospital", "completion_image_ids": [done_photo]})
    detail = api.call("emergency", "report detail (reporter)", "GET", f"/emergency-reports/{er['id']}", user)
    api.check(detail["status"] == "RESCUED" and detail["assigned_rescuer"] is not None, "reporter sees RESCUED + rescuer")
    api.call("emergency", "admin closes the case", "POST", f"/emergency-reports/{er['id']}/close", admin,
             {"note": "Rescued and treated"})

    print("\n== Notifications")
    notes = api.call("notifications", "list", "GET", "/notifications", user, params={"page_size": 5})
    api.call("notifications", "unread count", "GET", "/notifications/unread-count", user)
    if notes["items"]:
        api.call("notifications", "mark one read", "PUT", f"/notifications/{notes['items'][0]['id']}/read", user)
    api.call("notifications", "mark all read", "PUT", "/notifications/read-all", user)

    print("\n== Admin coordination: rejections -> UNDER_REVIEW -> admin assign / reassign / re-notify")
    pid = upload(api, user, "EMERGENCY_IMAGE", _dog_picture("black"), "image/jpeg", "cat.jpg")
    er2 = api.call("emergency", "create report 2", "POST", "/emergency-reports", user, {
        "animal_type": "DOG", "emergency_type": "TRAPPED", "description": "Puppy stuck in a drain",
        "latitude": HYD[0] + 0.002, "longitude": HYD[1], "address": "Lane behind DLF building",
        "image_upload_ids": [pid]}, expect=201, record=False)
    for tok, record in ((resc1, True), (resc2, False)):
        a = next(a for a in api.call("rescuers", "requests", "GET", "/rescuers/assignments", tok,
                                     params={"status": "NOTIFIED"}, record=False)["items"]
                 if a["emergency_report_id"] == er2["id"])
        api.call("rescuers", "reject request", "POST", f"/rescuers/assignments/{a['id']}/reject", tok,
                 {"reason": "Too far from my current location"}, record=record)
    api.call("admin_emergencies", "list UNDER_REVIEW", "GET", "/admin/emergency-reports", admin,
             params={"status": "UNDER_REVIEW"})
    api.call("admin_emergencies", "available rescuers for a case", "GET", "/admin/available-rescuers", admin,
             params={"emergency_id": er2["id"]})
    api.call("admin_emergencies", "assign a rescuer", "POST", f"/admin/emergency-reports/{er2['id']}/assign", admin,
             {"rescuer_id": rid1, "note": "Closest rescuer, please take this"})
    api.call("admin_emergencies", "reassign to another rescuer", "POST",
             f"/admin/emergency-reports/{er2['id']}/reassign", admin, {"rescuer_id": rid2})
    a = next(a for a in api.call("rescuers", "assigned", "GET", "/rescuers/assignments", resc2, record=False)["items"]
             if a["emergency_report_id"] == er2["id"] and a["assignment_status"] in ("PENDING", "NOTIFIED"))
    api.call("rescuers", "accept an admin assignment", "POST", f"/rescuers/assignments/{a['id']}/accept", resc2,
             record=False)
    api.call("rescuers", "cancel after accepting", "POST", f"/rescuers/assignments/{a['id']}/cancel", resc2,
             {"reason": "Vehicle broke down"})
    api.call("admin_emergencies", "send the request again (nobody new to ask)", "POST",
             f"/admin/emergency-reports/{er2['id']}/notify-rescuers", admin, {"radius_km": 15}, expect=409)
    api.call("admin_emergencies", "assignment history", "GET",
             f"/admin/emergency-reports/{er2['id']}/assignment-history", admin)

    if check_scheduler:
        print("\n== Scheduler: unanswered case goes to UNDER_REVIEW")
        api.call("rescuers", "rescuer 2 unavailable", "PUT", "/rescuers/availability", resc2,
                 {"availability_status": "UNAVAILABLE"}, record=False)
        pid = upload(api, user, "EMERGENCY_IMAGE", _dog_picture("gray"), "image/jpeg", "dog.jpg")
        er3 = api.call("emergency", "create report 3", "POST", "/emergency-reports", user, {
            "animal_type": "DOG", "emergency_type": "SICK", "latitude": HYD[0], "longitude": HYD[1],
            "address": "Near the park gate", "image_upload_ids": [pid]}, expect=201, record=False)
        status = er3["status"]
        for _ in range(40):
            if status == "UNDER_REVIEW":
                break
            time.sleep(1)
            status = api.call("emergency", "poll", "GET", f"/emergency-reports/{er3['id']}", user, record=False)["status"]
        api.check(status == "UNDER_REVIEW", f"unanswered report escalated by the scheduler (status {status})")
        api.call("rescuers", "rescuer 2 available again", "PUT", "/rescuers/availability", resc2,
                 {"availability_status": "AVAILABLE"}, record=False)
        res = api.call("admin_emergencies", "send the request again (wider radius)", "POST",
                       f"/admin/emergency-reports/{er3['id']}/notify-rescuers", admin, {"radius_km": 15})
        api.check(res["notified"] >= 1, "admin re-sent the request to the rescuer who came back")

    print("\n== Admin users and stats")
    temp = api.call("auth", "register temp", "POST", "/auth/register", body={
        "name": "Temp User", "email": EMAILS["temp"], "password": PW}, expect=201, record=False)
    api.call("admin_users", "list users", "GET", "/admin/users", admin, params={"role": "RESCUER"})
    api.call("admin_users", "deactivate a user", "PUT", f"/admin/users/{temp['user']['id']}/status", admin,
             {"account_status": "INACTIVE"})
    api.call("auth", "login (deactivated account)", "POST", "/auth/login", body={"email": EMAILS["temp"], "password": PW},
             expect=403)
    api.call("admin_users", "stats", "GET", "/admin/stats", admin)
    api.call("admin_users", "stats (not an admin)", "GET", "/admin/stats", user, expect=403)

    print("\n== Scenario B: lost & found with photo matching")
    lost = api.call("lost_found", "post LOST", "POST", "/lost-found", user, {
        "report_type": "LOST", "animal_type": "DOG", "animal_name": "Bruno", "breed": "Indie", "colour": "Brown",
        "identifying_marks": "White patch on chest, red collar", "description": "Ran away during fireworks",
        "latitude": HYD[0], "longitude": HYD[1], "location_description": "Gachibowli stadium road",
        "incident_date": str(today), "contact_details": "+919876500000",
        "image_upload_ids": [upload(api, user, "LOST_FOUND_IMAGE", _dog_picture(), "image/jpeg", "bruno.jpg")]},
        expect=201)
    found = api.call("lost_found", "post FOUND", "POST", "/lost-found", finder, {
        "report_type": "FOUND", "animal_type": "DOG", "colour": "brown", "latitude": HYD[0] + 0.015,
        "longitude": HYD[1] + 0.005, "location_description": "Near Kothaguda junction", "incident_date": str(today),
        "image_upload_ids": [upload(api, finder, "LOST_FOUND_IMAGE", _dog_picture(flip=True, shift=10), "image/jpeg",
                                    "found.jpg")]}, expect=201, record=False)
    for _ in range(120):  # the first CLIP use loads the model
        d = api.call("lost_found", "detail", "GET", f"/lost-found/{found['id']}", finder, record=False)
        if d["matching_status"] != "PENDING":
            break
        time.sleep(1)
    api.check(d["matching_status"] in ("DONE", "DISABLED", "FAILED"), f"matching finished ({d['matching_status']})")
    api.call("lost_found", "report detail", "GET", f"/lost-found/{lost['id']}", finder)
    api.call("lost_found", "browse active posts", "GET", "/lost-found", user, params={"report_type": "FOUND"})
    api.call("lost_found", "nearby search", "GET", "/lost-found", user,
             params={"lat": HYD[0], "lng": HYD[1], "radius_km": 5})
    api.call("lost_found", "my posts", "GET", "/lost-found/my", user)
    api.call("lost_found", "update post", "PUT", f"/lost-found/{lost['id']}", user, {"identifying_marks": "White chest patch"})
    matches = api.call("lost_found", "potential matches", "GET", f"/lost-found/{lost['id']}/potential-matches", user)
    api.call("lost_found", "run matching again", "POST", f"/lost-found/{lost['id']}/refresh-matches", user, expect=202)
    if d["matching_status"] == "DONE":
        api.check(len(matches) == 1, "the FOUND post was suggested as a match")
    if matches:
        api.call("lost_found", "reunited (closes both posts)", "PUT", f"/lost-found/{lost['id']}/resolve", user,
                 {"status": "REUNITED", "match_id": matches[0]["id"]})
        api.check(api.call("lost_found", "x", "GET", f"/lost-found/{found['id']}", finder, record=False)["status"]
                  == "REUNITED", "finder's post is REUNITED too")
    else:
        api.call("lost_found", "resolve", "PUT", f"/lost-found/{lost['id']}/resolve", user, {"status": "RESOLVED"})
    other = api.call("lost_found", "post FOUND 2", "POST", "/lost-found", finder, {
        "report_type": "FOUND", "animal_type": "CAT", "latitude": HYD[0], "longitude": HYD[1],
        "location_description": "Apartment parking", "incident_date": str(today),
        "image_upload_ids": [upload(api, finder, "LOST_FOUND_IMAGE", _dog_picture("white", "navy"), "image/jpeg",
                                    "cat.jpg")]}, expect=201, record=False)
    api.call("lost_found", "close a post", "PUT", f"/lost-found/{other['id']}/resolve", finder, {"status": "RESOLVED"},
             record=False)

    print("\n== Scenario C: animal profile, health records, documents, reminders")
    photo_id = upload(api, user, "ANIMAL_PHOTO", _dog_picture(), "image/jpeg", "bruno.jpg", group="animals", record=True)
    animal = api.call("animals", "create profile", "POST", "/animals", user, {
        "animal_name": "Bruno", "animal_type": "DOG", "breed": "Indie", "gender": "MALE", "date_of_birth": "2023-04-10",
        "colour": "Brown", "identifying_marks": "White chest patch", "general_notes": "Allergic to chicken",
        "profile_photo_upload_id": photo_id}, expect=201)
    aid = animal["id"]
    api.call("animals", "list my animals", "GET", "/animals", user)
    api.call("animals", "update profile", "PUT", f"/animals/{aid}", user, {"general_notes": "Allergic to chicken; shy"})
    rec = api.call("animals", "add vaccination record", "POST", f"/animals/{aid}/health-records", user, {
        "record_type": "VACCINATION", "title": "Rabies vaccine", "description": "Dr. Rao, City Pet Clinic",
        "record_date": str(today), "next_reminder_date": str(today + timedelta(days=365))}, expect=201)
    cert = upload(api, user, "ANIMAL_DOCUMENT", PDF, "application/pdf", "rabies_certificate.pdf", group="animals",
                  record=True, document_type="VACCINATION_CERTIFICATE")
    api.call("animals", "attach certificate to the record", "POST", f"/animals/{aid}/files", user,
             {"upload_ids": [cert], "health_record_id": rec["id"]})
    api.call("animals", "list files", "GET", f"/animals/{aid}/files", user, params={"purpose": "ANIMAL_DOCUMENT"})
    api.call("animals", "health history", "GET", f"/animals/{aid}/health-records", user)
    api.call("animals", "one health record", "GET", f"/health-records/{rec['id']}", user)
    api.call("animals", "update health record", "PUT", f"/health-records/{rec['id']}", user,
             {"description": "Dr. Rao, City Pet Clinic. Batch no. on certificate."})
    rem = api.call("animals", "add custom reminder", "POST", f"/animals/{aid}/reminders", user, {
        "reminder_type": "DEWORMING", "title": "Deworming due", "notes": "Ask the vet",
        "due_date": str(today + timedelta(days=14)), "remind_days_before": 2}, expect=201)
    api.call("animals", "reminders of an animal", "GET", f"/animals/{aid}/reminders", user)
    api.call("animals", "upcoming reminders (all animals)", "GET", "/reminders/upcoming", user, params={"days": 30})
    api.call("animals", "edit reminder", "PUT", f"/reminders/{rem['id']}", user,
             {"due_date": str(today + timedelta(days=21))})
    api.call("animals", "mark reminder done", "PUT", f"/reminders/{rem['id']}/done", user)
    api.call("animals", "delete reminder", "DELETE", f"/reminders/{rem['id']}", user, expect=204)
    api.call("animals", "animal detail", "GET", f"/animals/{aid}", user)
    api.call("animals", "someone else's animal", "GET", f"/animals/{aid}", admin, expect=404)
    api.call("animals", "delete health record", "DELETE", f"/health-records/{rec['id']}", user, expect=204)
    api.call("uploads", "delete a file", "DELETE", f"/uploads/{photo_id}", user, expect=204)
    api.call("animals", "delete profile", "DELETE", f"/animals/{aid}", user, expect=204)

    print("\n== Scenario D: animal-care assistant")
    api.call("assistant", "knowledge sources", "GET", "/assistant/sources", user)
    a = api.call("assistant", "ask (general)", "POST", "/assistant/chat", user,
                 {"question": "What should I do if I find a baby bird?", "animal_type": "bird"})
    api.check(a["mode"] != "no_information" and bool(a["sources"]), f"assistant answered from sources ({a['mode']})")
    u = api.call("assistant", "ask (urgent + medicine)", "POST", "/assistant/chat", user,
                 {"question": "A dog was hit by a car and is bleeding. What painkiller dose can I give?"})
    api.check(u["urgent"] and len(u["safety_notes"]) == 2, "urgent and medicine safety notes present")
    api.call("assistant", "ask (outside the knowledge base)", "POST", "/assistant/chat", user,
             {"question": "How do I repair a motorcycle gearbox?"})

    print("\n== Logout")
    api.call("auth", "logout (all devices)", "POST", "/auth/logout", user)
    api.call("auth", "old token after logout", "GET", "/auth/me", user, expect=401)


if __name__ == "__main__":
    sys.exit(main())
