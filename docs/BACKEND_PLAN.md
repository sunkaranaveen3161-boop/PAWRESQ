# PAWRESQ – Backend Plan (FastAPI)

Scope: the FastAPI backend only. The Flutter and React apps come in a later phase and will use
these same APIs. Scope overrides to the master spec are in [SCOPE_CHANGES.md](SCOPE_CHANGES.md).

---

## 1. Technical decisions

| Area | Decision | Why |
|---|---|---|
| Language / framework | Python 3.12, FastAPI | As in the spec |
| ORM / validation | SQLAlchemy 2.0, Pydantic v2, pydantic-settings | As in the spec. Settings come from `.env` |
| DB driver | PyMySQL | Pure Python, no compiler needed on Windows |
| Migrations | Alembic | As in the spec |
| Password hashing | `bcrypt` | Maintained and widely used. `passlib` is no longer maintained |
| Auth | JWT access token (30 min) and refresh token (7 days), HS256 | Each user has a `token_version`. Logout, deactivation and password change increment it, which revokes all of that user's tokens without a token table |
| Background work | FastAPI `BackgroundTasks` for one-off jobs (AI description). A small scheduler thread inside the app (`app/jobs/scheduler.py`) runs every 30 s: unanswered emergencies (alerts admin), abandoned uploads, and (M6) due reminders | No Redis, Celery or APScheduler needed. Run **one** app worker in the demo |
| Rescue coordination | **No automatic assignment.** The backend sends an in-app request to nearby eligible rescuers. The first to accept gets the case. Admin can assign or reassign at any time | Per team decision (see SCOPE_CHANGES.md, Change 3) |
| Acceptance race | Every change to a case first locks the report row (`SELECT … FOR UPDATE`, READ COMMITTED isolation on MySQL) and then re-checks its status and rescuer | Only one rescuer can win, guaranteed by the database. The same lock protects reject, cancel, assign and the scheduler. Verified by `tests/test_concurrency_mysql.py` |
| Distance | A latitude/longitude bounding box (indexed) narrows the rows, then Haversine in Python | Simple and fast enough. No GIS extension needed |
| File storage | AWS S3 presigned PUT/GET. `STORAGE_BACKEND=local` stores files on disk for development and tests | The team can build and test without AWS credentials. Production uses S3 |
| Image similarity | CLIP `openai/clip-vit-base-patch32` (Hugging Face `transformers`, CPU), 512-dimension vectors | See §5 |
| Text embeddings (RAG) | `sentence-transformers/all-MiniLM-L6-v2` (local, CPU) | Free, small (80 MB), good enough for a curated knowledge base |
| Vector DB | ChromaDB, local persistent, cosine distance, two collections | As in the spec |
| LLM (RAG) and vision (injury description) | Groq API free tier. Model IDs come from `.env` (`GROQ_VISION_MODEL`, `GROQ_CHAT_MODEL` = `openai/gpt-oss-120b`) | Free with rate limits. Models are swappable without code changes |
| Notifications | **In-app only**: rows in the `notifications` table. Apps poll `GET /notifications/unread-count` (for example every 15–30 s while open) and fetch the list. No push notifications, no Firebase | Simpler, free, and the backend stays the source of truth |
| Times | Stored in UTC | — |
| Tests | pytest with FastAPI `TestClient`. SQLite for fast unit tests. The assignment-concurrency test runs against MySQL | — |

### External services and cost
| Service | Cost for this project |
|---|---|
| MySQL 8 (local) | Free |
| AWS S3 | Needs an AWS account. New accounts get free-tier credits, and demo volumes (a few hundred MB) cost cents after that. Optional during development (`STORAGE_BACKEND=local`) |
| Groq | Free tier, rate-limited (the vision model is about 10 requests a minute and 100 a day; check your console) |
| CLIP, MiniLM, ChromaDB | Free, run locally |

---

## 2. Folder structure

```
backend/
├── app/
│   ├── main.py                 # app factory, routers, scheduler startup
│   ├── core/                   # config.py, security.py, dependencies.py, exceptions.py
│   ├── database/               # connection.py (engine/session), base.py
│   ├── models/                 # SQLAlchemy models, one file per area
│   ├── schemas/                # Pydantic request/response models
│   ├── api/v1/                 # routers only: thin, call services
│   ├── services/               # business logic (emergency, assignment, lost_found, animal, notification, upload)
│   ├── ai/                     # image_matching.py (CLIP+Chroma), image_observation.py (Groq), animal_care_rag.py
│   ├── integrations/           # s3_service.py, groq_client.py
│   ├── jobs/                   # scheduler.py (unanswered-emergency alerts, reminders)
│   └── utils/                  # geo.py (haversine), codes.py (report codes)
├── alembic/                    # migrations
├── knowledge_base/             # source documents for the RAG assistant
├── scripts/                    # create_admin.py, ingest_knowledge_base.py
├── tests/
├── requirements.txt
└── .env.example
```

---

## 3. Database schema (MySQL 8)

Every table has `id BIGINT PK AUTO_INCREMENT`. Timestamps are UTC `DATETIME`.

**users**: `name`, `email` (unique), `phone`, `password_hash`, `role` (USER/RESCUER/ADMIN),
`account_status` (ACTIVE/INACTIVE), `token_version`, `created_at`, `updated_at`.

**rescuer_profiles**: `user_id` (FK, unique), `experience`, `supported_animal_types` (JSON
list), `address`, `latitude`, `longitude`, `last_location_updated_at`, `availability_status`
(AVAILABLE/UNAVAILABLE), `approval_status` (PENDING/APPROVED/REJECTED), `rejection_note`.
Index on (`approval_status`, `availability_status`) and on (`latitude`, `longitude`).
*No separate `rescuer_locations` table: the spec only needs one if location history is kept.*

**emergency_reports**: `report_code` (unique, e.g. `ER-1001`), `user_id` (FK), `animal_type`,
`emergency_type`, `description`, `latitude`, `longitude`, `address`, `contact_phone`,
`ai_description` (TEXT, nullable), `ai_description_status` (PENDING/DONE/UNCLEAR/FAILED/DISABLED),
`status`, `assigned_rescuer_id` (FK users, nullable), `notify_round`, `last_notified_at`,
`admin_alerted_at`, `created_at`, `updated_at`, `closed_at`. Indexes on `status` and `user_id`.

**emergency_status_history**: `emergency_report_id`, `from_status`, `to_status`,
`changed_by_user_id` (nullable for system changes), `note`, `created_at`. Required by spec rule 20.

**emergency_assignments**: one row per rescuer request or admin assignment (full history).
`emergency_report_id`, `rescuer_id` (FK users), `assignment_status` (the spec's list:
PENDING = admin-assigned and waiting for the rescuer to confirm, NOTIFIED = nearby request sent,
ACCEPTED, REJECTED, EXPIRED = closed because someone else took the case or admin assigned
it, CANCELLED = rescuer withdrew after accepting, COMPLETED), `distance_km`, `assignment_round`,
`assigned_by_admin_id` (nullable), `notified_at`, `responded_at`, `accepted_at`,
`rejection_reason`, `created_at`. Unique (`emergency_report_id`, `rescuer_id`,
`assignment_round`).

**lost_found_reports**: `report_code` (`LF-1001`), `user_id`, `report_type` (LOST/FOUND),
`animal_type`, `animal_name`, `breed`, `colour`, `identifying_marks`, `description`,
`latitude`, `longitude`, `location_description`, `incident_date`, `contact_details`, `status`
(ACTIVE/REUNITED/RESOLVED), `created_at`, `updated_at`. Indexes on (`report_type`, `status`,
`animal_type`).

**lost_found_matches**: `lost_report_id`, `found_report_id`, `image_score`, `final_score`,
`distance_km`, `notified_at`, `created_at`. Unique (`lost_report_id`, `found_report_id`).
Stores computed candidates so users aren't notified twice about the same pair.

**animal_profiles**: as in the spec (§15.7). `animal_code` (`AN-1001`), `owner_user_id`, and
`profile_photo_upload_id` instead of `profile_image_key` (it points to one of the animal's
ANIMAL_PHOTO uploads; SET NULL when that file is deleted).

**animal_health_records**: as in the spec (§15.8), with `record_type` one of VACCINATION,
DEWORMING, ILLNESS, TREATMENT, MEDICATION, VETERINARY_VISIT, CHECKUP, OTHER.

**health_reminders**: `animal_profile_id`, `health_record_id` (nullable, unique), `reminder_type`
(VACCINATION/DEWORMING/CHECKUP/FOLLOW_UP/CUSTOM), `title`, `notes`, `due_date`,
`remind_days_before`, `remind_at` (UTC, computed), `status` (SCHEDULED/SENT/DONE),
`notified_at`, `completed_at`. A separate table because the spec allows custom reminders that
aren't tied to a health record. A record's `next_reminder_date` keeps one linked reminder in step.

**uploads** *(built in M2; the link columns are added by later migrations)*: this one table
replaces both `report_images` and `animal_documents`. Storage keys are random:
`<area>/<yyyy>/<mm>/<uuid>.<ext>`, rather than the spec's `ER-1001/image_01.jpg`, because the
file is uploaded before its report exists, and random keys can't be guessed (spec §16).
`owner_user_id`, `purpose` (EMERGENCY_IMAGE/LOST_FOUND_IMAGE/RESCUE_COMPLETION_IMAGE/
ANIMAL_PHOTO/ANIMAL_DOCUMENT), `storage_key`, `original_filename`, `content_type`,
`file_size`, `status` (PENDING/CONFIRMED), and at most one of `emergency_report_id`,
`lost_found_report_id`, `animal_profile_id` (none until attached), plus an optional
`health_record_id` for animal documents. The services enforce the at-most-one rule: each
purpose can only be attached to its own kind of record, and only while unattached. It is not a
CHECK constraint because MySQL forbids CHECK on columns with ON DELETE actions.
`document_type` is set for documents.

**notifications**: as in the spec (§15.11). Index on (`user_id`, `is_read`, `created_at`).
*No `device_tokens` table: there are no push notifications.*

---

## 4. API contracts (`/api/v1`)

Most endpoints come from spec §17. Changes from the spec are marked with ✱.

- **Auth**: `POST /auth/register` (USER), `POST /auth/login`, `POST /auth/refresh`,
  `GET /auth/me`, `POST /auth/logout`.
- **Users**: `GET/PUT /users/me`, ✱`PUT /users/me/password`, `GET /admin/users`
  (filters: role, status), `PUT /admin/users/{id}/status`.
- **Rescuers**: `POST /rescuers/register` (creates a RESCUER account and a profile with
  approval PENDING), `GET/PUT /rescuers/profile`, `PUT /rescuers/availability`,
  `PUT /rescuers/location`, `GET /rescuers/assignments?status=`,
  `POST /rescuers/assignments/{id}/accept`, `POST /rescuers/assignments/{id}/reject`,
  ✱`POST /rescuers/assignments/{id}/cancel`, `PUT /rescuers/emergencies/{id}/status`
  (ON_THE_WAY/RESCUED/UNABLE_TO_RESCUE, with a note).
- **Admin, rescuers**: ✱`GET /admin/rescuers?approval_status=`,
  ✱`PUT /admin/rescuers/{user_id}/approval`.
- **Emergencies**: `POST /emergency-reports`, `GET /emergency-reports/my`,
  `GET /emergency-reports/{id}` (reporter, assigned/invited rescuer, or admin),
  `PUT /emergency-reports/{id}` (reporter, only before assignment),
  `POST /emergency-reports/{id}/close` (admin). ✱ `GET /emergency-reports` (list all) moves to
  `GET /admin/emergency-reports` to avoid a duplicate endpoint.
- **Admin coordination**: `GET /admin/emergency-reports?status=`,
  `GET /admin/available-rescuers?emergency_id=` (includes distances),
  `POST /admin/emergency-reports/{id}/assign`, `POST /admin/emergency-reports/{id}/reassign`,
  ✱`POST /admin/emergency-reports/{id}/notify-rescuers` (send the request again, optionally with
  a larger radius),
  `GET /admin/emergency-reports/{id}/assignment-history`, ✱`GET /admin/stats`.
- **Lost & Found**: `POST /lost-found`, `GET /lost-found` (filters: type, animal_type, breed,
  colour, near lat/lng/radius), `GET /lost-found/my`, `GET /lost-found/{id}`,
  `PUT /lost-found/{id}`, `PUT /lost-found/{id}/resolve`,
  `GET /lost-found/{id}/potential-matches`.
- **Animals**: CRUD at `/animals` and `/animals/{id}`.
  `POST/GET /animals/{id}/health-records`, `PUT/DELETE /health-records/{id}`.
  ✱`POST/GET /animals/{id}/reminders`, ✱`PUT/DELETE /reminders/{id}`,
  ✱`GET /animals/{id}/files`.
- **Assistant**: `POST /assistant/chat` returns `{answer, sources[], disclaimer}`.
- **Uploads**: `POST /uploads/presign`, `POST /uploads/confirm`,
  `GET /uploads/{id}/download-url`, ✱`DELETE /uploads/{id}`.
- **Notifications (in-app only)**: `GET /notifications`, ✱`GET /notifications/unread-count`,
  `PUT /notifications/{id}/read`, ✱`PUT /notifications/read-all`. The spec's
  `POST /notifications/device-token` is dropped because there are no push notifications.

Errors always use the same shape: `{"detail": "...", "code": "..."}` with the correct HTTP status.

### Emergency status machine (validated on the server)
All nine statuses from the spec are used:

| Status | Meaning | Set by |
|---|---|---|
| SUBMITTED | Report saved | System |
| AWAITING_RESCUER | In-app request sent to nearby rescuers; waiting for one to accept | System, right after save |
| UNDER_REVIEW | Needs the admin: no eligible rescuer nearby, all notified rescuers rejected, or nobody accepted within the response window | System (rescuers can still accept late) |
| ASSIGNED | Admin picked a rescuer; waiting for that rescuer to confirm | Admin |
| ACCEPTED | A rescuer has taken the case (accepted a nearby request, or confirmed the admin's assignment) | Rescuer |
| ON_THE_WAY | Rescuer is travelling | Assigned rescuer |
| RESCUED | Animal rescued | Assigned rescuer |
| UNABLE_TO_RESCUE | Rescue not possible (reason required) | Assigned rescuer |
| CLOSED | Case finished | Admin (or the reporter, before any rescuer accepts) |

```
SUBMITTED        → AWAITING_RESCUER                       (system)
AWAITING_RESCUER → UNDER_REVIEW                           (system: no one available / all rejected / window passed)
AWAITING_RESCUER | UNDER_REVIEW → ACCEPTED                (first rescuer to accept: atomic)
AWAITING_RESCUER | UNDER_REVIEW → ASSIGNED                (admin assigns a rescuer)
UNDER_REVIEW     → AWAITING_RESCUER                       (admin sends the request again)
ASSIGNED         → ACCEPTED                               (assigned rescuer confirms)
ASSIGNED         → UNDER_REVIEW                           (assigned rescuer declines)
ACCEPTED         → ON_THE_WAY → RESCUED                   (assigned rescuer)
ACCEPTED | ON_THE_WAY → UNABLE_TO_RESCUE                  (assigned rescuer, with a reason)
ACCEPTED | ON_THE_WAY → AWAITING_RESCUER                  (rescuer cancels: others get the request again)
ASSIGNED | ACCEPTED | ON_THE_WAY → ASSIGNED               (admin reassigns to another rescuer)
RESCUED | UNABLE_TO_RESCUE → CLOSED                       (admin)
any open status  → CLOSED                                 (admin, with a note)
```

### How rescuers are reached (no automatic assignment)
1. After a report is saved, the backend finds **eligible** rescuers within `NOTIFY_RADIUS_KM`
   (default 5 km) and sends an in-app request to the nearest `NOTIFY_MAX_RESCUERS` (default 5).
   An eligible rescuer is APPROVED, AVAILABLE, ACTIVE, has a location fresher than
   `LOCATION_STALE_MINUTES`, supports the animal type, and isn't busy with another open case.
2. Each request is an `emergency_assignments` row (NOTIFIED) that the rescuer sees in their app.
   The rescuer **accepts** or **rejects** (with a reason).
3. **The first acceptance wins.** The database makes sure only one can succeed. The other
   requests become EXPIRED, and those rescuers get a "case taken" notification. The reporter
   and admin are told who accepted.
4. The case moves to **UNDER_REVIEW** and admin gets a notification when no eligible rescuer is
   found, when every notified rescuer rejects, or when nobody accepts within
   `RESPONSE_WINDOW_SECONDS` (default 120; the scheduler checks this). Requests stay open, so a
   rescuer can still accept late.
5. **Admin can step in at any time.** Admin can assign a specific rescuer (ASSIGNED, and that
   rescuer confirms or declines), reassign, or send the request again with a larger radius.
   The backend never widens the radius or picks a rescuer by itself.
6. If a rescuer cancels after accepting, the case returns to AWAITING_RESCUER and the request goes
   out again to nearby rescuers who haven't rejected it.

All the numbers above come from `.env`.

---

## 5. Milestones (backend)

| # | Milestone | Done when |
|---|---|---|
| **M1** ✅ | Foundation: config, database, Alembic, users, auth (register/login/refresh/me/logout), RBAC, admin user status, admin seed script, tests | Can register and log in, and role checks work, all through Swagger |
| **M2** ✅ | Uploads: storage service (S3 and local), presign, confirm, download URL, ownership checks | A file can be uploaded and downloaded through a presigned URL |
| **M3** ✅ | Emergency reporting, status machine and history, in-app notifications, Groq injury description (background) | Scenario A steps 1–5 work |
| **M4** ✅ | Rescuers: registration, approval, availability, location. Nearby-rescuer in-app requests, atomic first-accept, reject and cancel, unanswered-case scheduler (UNDER_REVIEW and admin alert), admin assign, reassign and re-notify | Scenario A works end to end, including a concurrency test |
| **M5** ✅ | Lost & Found: posts, search (filters and nearby), CLIP + ChromaDB photo matching in the background, scored matches with distance and date checks, match notifications, dismiss, reunite (closes both) | Scenario B works end to end on MySQL with real CLIP and ChromaDB |
| **M6** ✅ | Animal profiles (photo, AN-codes), user-entered health records, photos and documents (S3, linked to records), custom and record-linked reminders sent in-app by the scheduler; owner-only privacy | Scenario C works end to end on MySQL |
| **M7** ✅ | RAG assistant: knowledge base (10 categories), ingestion script (.md/.txt/.pdf), MiniLM + ChromaDB retrieval, Groq answer with numbered sources, safety prompt plus fixed urgent/medicine notes, fallback to passages without Groq | Scenario D works end to end |
| **M8** ✅ | Admin stats, login lockout, per-user assistant limit, real error schemas in OpenAPI, integration guide, demo data, deployment notes | All scenarios pass on MySQL |

---

## 6. What you need to set up

| When | What |
|---|---|
| Before M1 runs on MySQL | Install **MySQL Server 8** and create a database `pawresq` and a user. Tests don't need it, because they use SQLite |
| M3 | A **Groq API key** (free) from console.groq.com |
| M2 (optional until deployment) | An **AWS account** with a private S3 bucket and an IAM user limited to that bucket |