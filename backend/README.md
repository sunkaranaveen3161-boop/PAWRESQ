# PAWRESQ Backend (FastAPI)

Design: [../docs/BACKEND_PLAN.md](../docs/BACKEND_PLAN.md) · Scope overrides: [../docs/SCOPE_CHANGES.md](../docs/SCOPE_CHANGES.md)

**Status:** Milestone 1 (foundation and authentication) and Milestone 2 (file uploads) are done.

## 1. Prerequisites
- Python 3.12
- MySQL Server 8.0.16 or newer (needed only to run the app; the tests use SQLite)

## 2. Create the database (once)
Open the MySQL command line or MySQL Workbench as root and run:
```sql
CREATE DATABASE pawresq CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'pawresq'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON pawresq.* TO 'pawresq'@'localhost';
```

## 3. Set up the backend (Windows PowerShell, from `backend/`)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu   # CPU-only torch (smaller), for M5
pip install -r requirements.txt
Copy-Item .env.example .env      # then edit .env: DATABASE_URL password and JWT_SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste the output as JWT_SECRET_KEY
alembic upgrade head             # creates the tables
python -m scripts.create_admin --email admin@example.com --name "Admin"
```

## 4. Run
```powershell
uvicorn app.main:app --reload
```
- Swagger UI: http://127.0.0.1:8000/docs. Click **Authorize** and paste an `access_token` from login.
- Health check: http://127.0.0.1:8000/health

## 5. Test
```powershell
pytest
```

## 6. Manual API check (Milestone 1)
| Step | Request | Expected |
|---|---|---|
| Register | `POST /api/v1/auth/register` `{"name":"Asha","email":"asha@example.com","password":"Passw0rd123"}` | 201, tokens, role `USER` |
| Duplicate | Same request again | 409, `email_taken` |
| Login | `POST /api/v1/auth/login` `{"email":"asha@example.com","password":"Passw0rd123"}` | 200, tokens |
| Me | `GET /api/v1/auth/me` with Bearer token | 200, user |
| Refresh | `POST /api/v1/auth/refresh` `{"refresh_token":"..."}` | 200, new tokens |
| Admin list | `GET /api/v1/admin/users` as USER, then as ADMIN | 403, then 200 |
| Deactivate | `PUT /api/v1/admin/users/{id}/status` `{"account_status":"INACTIVE"}` | The user's tokens stop working (401) and login returns 403 |
| Logout | `POST /api/v1/auth/logout` | The old access and refresh tokens return 401 |

## 7. File uploads (Milestone 2)
Files never pass through the JSON API. The client uploads them directly to a short-lived link:

```
1. POST /api/v1/uploads/presign   {"purpose":"EMERGENCY_IMAGE","filename":"dog.jpg",
                                   "content_type":"image/jpeg","file_size":123456}
   -> {"upload_id": 5, "upload_url": "...", "method": "PUT",
       "headers": {"Content-Type": "image/jpeg"}, "expires_in": 300, "max_bytes": ...}
2. PUT <upload_url>   with exactly those headers and the raw file bytes as the body
3. POST /api/v1/uploads/confirm   {"upload_id": 5}   -> status CONFIRMED
4. GET  /api/v1/uploads/5/download-url              -> {"url": "...", "expires_in": 300}
```

| Purpose | Allowed types | Max size | Who can upload |
|---|---|---|---|
| EMERGENCY_IMAGE, LOST_FOUND_IMAGE, ANIMAL_PHOTO | JPEG, PNG, WEBP | `MAX_IMAGE_MB` (10) | Any logged-in user |
| RESCUE_COMPLETION_IMAGE | JPEG, PNG, WEBP | `MAX_IMAGE_MB` | Rescuers only |
| ANIMAL_DOCUMENT (+ optional `document_type`) | JPEG, PNG, WEBP, PDF | `MAX_DOCUMENT_MB` (15) | Any logged-in user |

- **Confirm checks the real file.** If its actual size is over the limit, or its contents don't
  match the declared type (for example a renamed `.exe`), the file and its record are deleted
  and an error is returned.
- **Who can download:** the owner. Admin can also download emergency, lost & found and rescue
  photos, but **not** private animal photos or documents. Later milestones add rescuers (for
  emergencies they're invited to) and all users (for lost & found photos).
- **Unfinished uploads:** at most `MAX_PENDING_UPLOADS_PER_USER` (20) unconfirmed per user.
  Unconfirmed uploads older than 24 h get cleaned up (the scheduler from Milestone 4 will run
  this automatically).
- **Phone camera formats:** HEIC isn't accepted. The Flutter app should send JPEG (for example
  `image_picker` with `imageQuality` set converts to JPEG).

**Storage backends** (`STORAGE_BACKEND` in `.env`):
- `local` (default, for development): files go to `backend/local_uploads/`. Links point to this
  API (`PUBLIC_BASE_URL`), and a phone on the same Wi-Fi needs your PC's LAN IP there.
- `s3`: set `S3_BUCKET`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`. Keep the
  bucket private (Block Public Access on). For browser uploads from the React app, add a bucket
  CORS rule that allows `PUT` and `GET` from your web origin.

## 8. Emergency reports and notifications (Milestone 3)

```
1. Upload 1–5 photos (section 7, purpose EMERGENCY_IMAGE) and confirm them.
2. POST /api/v1/emergency-reports
   {"animal_type":"DOG","emergency_type":"INJURED","description":"Limping, wound on back leg",
    "latitude":17.4401,"longitude":78.3489,"address":"Near Gachibowli bus stop",
    "contact_phone":"+91 90000 00002","image_upload_ids":[5]}
   -> 201, report ER-1001 in status AWAITING_RESCUER, with photo links and the status history
3. GET  /api/v1/emergency-reports/{id}     reporter, assigned rescuer or admin
```

| Endpoint | Who | Notes |
|---|---|---|
| `POST /emergency-reports` | Any user | At most `MAX_OPEN_REPORTS_PER_USER` (5) open reports per user |
| `GET /emergency-reports/my` | Reporter | Filter `?status=` |
| `GET /emergency-reports/{id}` | Reporter, assigned rescuer, admin | Others get 404 |
| `PUT /emergency-reports/{id}` | Reporter | Only before a rescuer takes the case |
| `POST /emergency-reports/{id}/close` | Admin, or reporter | Admin: a note is required unless the case is RESCUED / UNABLE_TO_RESCUE. Reporter: withdraw only before a rescuer takes it |
| `GET /admin/emergency-reports` | Admin | Filters `status`, `animal_type`, `emergency_type`, `search` (code or address) |
| `GET /notifications`, `GET /notifications/unread-count`, `PUT /notifications/{id}/read`, `PUT /notifications/read-all` | Everyone | In-app only. Apps poll `unread-count` every 15–30 s |

- Animal types: DOG, CAT, COW, BIRD, GOAT, SHEEP, OTHER. Emergency types: INJURED, ACCIDENT,
  SICK, TRAPPED, ABANDONED, IN_DANGER, OTHER.
- Every status change is validated (see the status machine in `docs/BACKEND_PLAN.md`) and
  recorded in `emergency_status_history`, which the app shows as the report timeline.
- Right after saving, the report is sent to nearby rescuers (section 9). With nobody eligible
  nearby it goes straight to UNDER_REVIEW for the admins.

**AI photo description (trial).** Put your Groq key in `.env` (never in chat or in git):

```
GROQ_API_KEY=gsk_...
GROQ_VISION_MODEL=qwen/qwen3.8-27b     # any Groq vision model ID from console.groq.com
```

After a report is saved, the backend sends the first photo to Groq **in the background** and
stores a 1–3 sentence description of what is visible (no diagnosis, no severity). Fetch the
report again to see it. `ai_description_status` tells you what happened:
`PENDING` → `DONE`, `UNCLEAR` (photo too dark/blurry), `FAILED` (Groq error, rate limit, or
photo over 3 MB with local storage) or `DISABLED` (no key, or `AI_DESCRIPTION_ENABLED=false`).
The report itself never depends on it.

## 9. Rescuers and rescue coordination (Milestone 4)

**No automatic assignment.** Nearby rescuers get an in-app request, and the first to accept gets
the case. Admins can assign, reassign or send the request again at any time.

**Rescuer setup:**
1. `POST /rescuers/register` (public; phone and at least one supported animal type required).
   The account can log in at once, but its approval is PENDING.
2. Admin: `GET /admin/rescuers?approval_status=PENDING`, then
   `PUT /admin/rescuers/{user_id}/approval` `{"approval_status": "APPROVED"}`.
3. Rescuer: `PUT /rescuers/availability` `{"availability_status": "AVAILABLE"}` and
   `PUT /rescuers/location` `{"latitude": ..., "longitude": ...}`. The app should send the
   location again every few minutes while available.

**Who gets a request** (`NOTIFY_RADIUS_KM`=5, nearest `NOTIFY_MAX_RESCUERS`=5): approved,
available, active rescuers whose location is newer than `LOCATION_STALE_MINUTES` (60), who
support the animal type and aren't busy with another case.

| Endpoint | Who | What |
|---|---|---|
| `GET /rescuers/assignments?status=NOTIFIED` | Rescuer | New requests, each with the report summary and distance |
| `POST /rescuers/assignments/{id}/accept` | Rescuer | First to accept wins; others get 409 `case_already_taken`. Also confirms an admin assignment |
| `POST /rescuers/assignments/{id}/reject` | Rescuer | `{"reason": "..."}`. When everyone declines, the case goes to UNDER_REVIEW |
| `POST /rescuers/assignments/{id}/cancel` | Rescuer | Withdraw after accepting; the request goes out again |
| `PUT /rescuers/emergencies/{id}/status` | Assigned rescuer | `ON_THE_WAY`, `RESCUED` (optional `completion_image_ids`), `UNABLE_TO_RESCUE` (note required) |
| `GET /admin/available-rescuers?emergency_id=` | Admin | Every approved rescuer with distance, availability, busy and `eligible` |
| `POST /admin/emergency-reports/{id}/assign` | Admin | `{"rescuer_id": ...}` for a case without a rescuer. The case becomes ASSIGNED and the rescuer accepts or rejects |
| `POST /admin/emergency-reports/{id}/reassign` | Admin | Move a case that has a rescuer to another one |
| `POST /admin/emergency-reports/{id}/notify-rescuers` | Admin | `{"radius_km": 10}`: send the request to rescuers who haven't got it yet |
| `GET /admin/emergency-reports/{id}/assignment-history` | Admin | Every request and assignment for the case |

- **Privacy:** a rescuer who has only been sent a request sees the case and its photos, but not the
  reporter's phone. The phone becomes visible once they accept.
- **Unanswered cases:** a background job inside the API checks every
  `SCHEDULER_INTERVAL_SECONDS` (30). A case still waiting `RESPONSE_WINDOW_SECONDS` (120) after
  the last request goes to UNDER_REVIEW and the admins are notified once. The requests stay
  open, so a rescuer can still accept late. Run uvicorn with a **single worker** (the default).
- **Only one rescuer can win:** every change to a case locks the report row first
  (`SELECT … FOR UPDATE`, READ COMMITTED). `tests/test_concurrency_mysql.py` checks this
  against MySQL with two rescuers accepting at the same instant:
  `$env:PAWRESQ_TEST_MYSQL_URL = "<your DATABASE_URL>"; pytest tests/test_concurrency_mysql.py`.
  It only adds throwaway rows and deletes them afterwards.

## 10. Lost & Found with photo matching (Milestone 5)

Any logged-in user can post a **LOST** or **FOUND** animal and browse all posts. Photo
matching suggests possible pairs. It covers dogs and cats (`MATCH_ANIMAL_TYPES`).

1. Upload photos (`POST /uploads/presign` with purpose `LOST_FOUND_IMAGE`, PUT the file,
   `POST /uploads/confirm`).
2. `POST /lost-found` with `report_type`, `animal_type`, location, `location_description`,
   `incident_date`, optional name, breed, colour, marks and description, and
   `image_upload_ids` (1–5). `contact_details` defaults to your phone.
3. In the background, CLIP turns each photo into a vector and stores it in ChromaDB, then looks
   for similar photos among ACTIVE reports of the opposite type and the same animal.
   `matching_status` goes from PENDING to DONE. It can also end as NOT_SUPPORTED (other
   animals), DISABLED (`IMAGE_MATCHING_ENABLED=false`) or FAILED (retry with
   `refresh-matches`).
4. Both people get a `LOST_FOUND_MATCH` notification, once per pair.

| Endpoint | Who | What |
|---|---|---|
| `GET /lost-found` | Anyone logged in | Filters `report_type`, `animal_type`, `breed`, `colour`, `status` (default ACTIVE). With `lat`, `lng` and `radius_km`: nearest first, with `distance_km` |
| `GET /lost-found/my` | Owner | Your own posts |
| `GET /lost-found/{id}` | Anyone logged in | Full post with photo links |
| `PUT /lost-found/{id}` | Owner/admin | Edit name, breed, colour, marks, description or contact while ACTIVE |
| `GET /lost-found/{id}/potential-matches` | Owner/admin | Suggested pairs, best first, with scores, distance and the other post |
| `POST /lost-found/matches/{id}/dismiss` | Either owner | "Not a match": hidden and never suggested again |
| `PUT /lost-found/{id}/resolve` | Owner/admin | `{"status": "REUNITED", "match_id": ...}` closes both posts and tells the other person. `{"status": "RESOLVED"}` closes only this one |
| `POST /lost-found/{id}/refresh-matches` | Owner/admin | Run matching again |

**How a pair is scored.** A pair must be at most `MATCH_MAX_DISTANCE_KM` (25) apart and at most
`MATCH_MAX_DAYS_APART` (60) days apart. The found date may be at most 2 days before the lost
date. Then:
`final = 0.70 × photo similarity + 0.15 × colour/breed agreement + 0.15 × closeness`.
A pair is suggested when photo similarity ≥ `MATCH_MIN_IMAGE_SCORE` (0.80) and
final ≥ `MATCH_MIN_FINAL_SCORE` (0.65). Each post keeps at most `MATCH_MAX_RESULTS` (5).
- **Scores are hints, not proof.** CLIP gives fairly high similarity even to different animals
  with a similar pose and background, so the owner always compares the photos and marks. Tune
  the thresholds in `.env` after trying real photos.
- **First use** downloads the CLIP model (~600 MB) into the HuggingFace cache, and loading it
  takes a few seconds. The API itself starts at once. Posts are saved even if matching is off or
  fails.
- **ChromaDB is only a search index**, in `CHROMA_PATH` (`chroma_data/`, git-ignored). MySQL is the
  source of truth. Rebuild the index with `python -m scripts.reindex_lost_found` after deleting
  the folder or changing `CLIP_MODEL_NAME`.
- Tests use a fake embedder. To also run the real CLIP test:
  `$env:PAWRESQ_TEST_CLIP = "1"; pytest tests/test_lost_found.py -k clip`.

## 11. Animal profiles, health records and reminders (Milestone 6)

A user keeps private records for their own animals. **Only the owner** can see them; other
users and admins get 404. Health records are entered by the owner. They are not diagnoses or
verified veterinary records.

**Scenario C:**
1. Upload a photo (`/uploads`, purpose `ANIMAL_PHOTO`), then `POST /animals` with
   `animal_name`, `animal_type`, optional breed, `date_of_birth` or `estimated_age`, gender,
   colour, marks, notes and `profile_photo_upload_id`.
2. `POST /animals/{id}/health-records`
   `{"record_type": "VACCINATION", "title": "Rabies vaccine", "record_date": "...", "next_reminder_date": "..."}`.
   A `next_reminder_date` of today or later creates a reminder automatically.
3. Upload the certificate (purpose `ANIMAL_DOCUMENT`, `document_type` `VACCINATION_CERTIFICATE`,
   PDF or image), then `POST /animals/{id}/files`
   `{"upload_ids": [...], "health_record_id": ...}`.
4. Optional: `POST /animals/{id}/reminders` for a custom reminder.
5. When it is time, the scheduler sends a `HEALTH_REMINDER` in-app notification, once.

| Endpoint | What |
|---|---|
| `GET/POST /animals`, `GET/PUT/DELETE /animals/{id}` | Profiles. Each comes with its next open reminder. Deleting a profile removes its records, reminders, photos and documents (including the stored files) |
| `POST /animals/{id}/files`, `GET /animals/{id}/files?purpose=&health_record_id=` | Add or list photos and documents. Sending a file again moves it to another record. Delete one with `DELETE /uploads/{id}` |
| `POST/GET /animals/{id}/health-records`, `GET/PUT/DELETE /health-records/{id}` | Health history, newest first, with filter `record_type`. Types: VACCINATION, DEWORMING, ILLNESS, TREATMENT, MEDICATION, VETERINARY_VISIT, CHECKUP, OTHER. Deleting a record keeps its documents on the profile |
| `POST/GET /animals/{id}/reminders`, `GET /reminders/upcoming?days=30` | Reminders for one animal, or open ones for all your animals (overdue first) |
| `PUT /reminders/{id}`, `PUT /reminders/{id}/done`, `DELETE /reminders/{id}` | Edit (a new date schedules it again), mark done, delete |

- **When a reminder is sent:** at `REMINDER_HOUR_LOCAL` (9 am) on the due date minus
  `remind_days_before` (default 1). Local time is UTC + `APP_UTC_OFFSET_MINUTES` (330, India).
  The scheduler checks every minute. A reminder whose time has already passed is sent at the
  next check.
- **A record's reminder follows the record.** Change the record's `next_reminder_date` to move
  it, or set it to null to remove it. Editing that reminder's date or deleting it gives 409
  `reminder_linked`. Marking it done is allowed. A past `next_reminder_date`, as when typing
  in old history, creates no reminder.

## 12. Animal-care assistant (Milestone 7)

A RAG assistant answers general animal-care questions from the documents in
`../knowledge_base/` and cites them.

1. **Build the index**, once and after changing documents:
   `python -m scripts.ingest_knowledge_base`. The first run downloads all-MiniLM-L6-v2 (about 90 MB).
2. **Ask:** `POST /assistant/chat`
   `{"question": "What should I do if I find a baby bird?", "animal_type": "bird"}`
   (`animal_type` is optional).
3. **What comes back:**
   - `answer`, with references like `[1]` that match `sources[].ref` (title, document, section,
     excerpt, score);
   - `urgent`: the question mentions emergency signs, so show a "report an emergency or call a
     vet" prompt;
   - `safety_notes`: show these prominently;
   - `disclaimer`;
   - `mode`, which is one of:
     - `generated`: Groq wrote the answer from the sources;
     - `retrieval_only`: no Groq key, or Groq failed, so the passages are returned;
     - `no_information`: nothing relevant was found, and the assistant says so.
4. `GET /assistant/sources` lists the documents in the knowledge base.

The chat model is `GROQ_CHAT_MODEL` (default `openai/gpt-oss-120b`, Groq's replacement for
`llama-3.3-70b-versatile`, which was shut down for free keys in August 2026), with
`GROQ_CHAT_REASONING_EFFORT=low`. To check which models your key can use:
`GET https://api.groq.com/openai/v1/models` with your key.

**Safety:**
- The prompt forbids diagnosis, naming medicines and doses, and answers not taken from the
  sources.
- Questions that mention urgent signs (bleeding, poisoning, not breathing, hit by a vehicle and
  so on) or ask for medicines or doses get fixed safety notes, whatever the LLM writes.
- Each user can ask `ASSISTANT_MAX_QUESTIONS_PER_HOUR` (30) questions an hour.

**The knowledge base:** the 10 starter documents cover the spec's 10 categories. The team should
check them against veterinary sources before the demo; see `knowledge_base/README.md`. PDFs
can be added to the folder.

Tests use a fake embedding model. To run the real model test:
`$env:PAWRESQ_TEST_RAG = "1"; pytest tests/test_assistant.py -k real`.

## 13. Hardening and admin dashboard (Milestone 8)

- **Login protection:** after 10 wrong passwords for one email from one address within 15
  minutes, login returns 429 `too_many_attempts` (`LOGIN_MAX_FAILED_ATTEMPTS` and
  `LOGIN_LOCKOUT_MINUTES`). The counters are in memory and reset on restart.
- **`GET /admin/stats`:** dashboard counts for users, rescuers, emergencies by status (including
  how many need an admin) and Lost & Found. It contains no personal animal records.
- **API docs:** `/docs` (Swagger) and `/redoc` show the real error bodies: `ErrorResponse`
  `{detail, code}`, and `ValidationErrorResponse` `{detail, code, errors}` for 422.
- **Frontend and app integration:** see `docs/API_INTEGRATION_GUIDE.md`, `docs/api/`
  (OpenAPI file, Postman collection, recorded examples) and `scripts/seed_demo_data.py`.

### Deployment notes
- **One worker process:** run `uvicorn app.main:app --host 0.0.0.0 --port 8000` with one
  worker. The scheduler and the rate-limit counters live in the process.
- **Production `.env`:**
  - `STORAGE_BACKEND=s3`, with a private bucket and an IAM user limited to that bucket;
  - a long random `JWT_SECRET_KEY`;
  - `CORS_ORIGINS` set to the web app's address;
  - `PUBLIC_BASE_URL` set to the public API address;
  - HTTPS in front, for example nginx or a cloud load balancer.
- **Persistent folder:** keep `chroma_data/` on persistent disk. It can always be rebuilt with
  `scripts.reindex_lost_found` and `scripts.ingest_knowledge_base`.
- **Database:** run `alembic upgrade head` on every deploy.

## Troubleshooting
- **`Access denied for user 'pawresq'@'localhost'`**: check these in order.
  1. **Another MySQL is running on port 3306**, for example XAMPP. The app may then connect to
     that server instead of MySQL 8. Check with
     `Get-NetTCPConnection -LocalPort 3306 -State Listen | % { (Get-Process -Id $_.OwningProcess).Path }`.
     Only `MySQL Server 8.0\bin\mysqld.exe` should be listed. Stop XAMPP's MySQL from the XAMPP
     panel, or with `Stop-Service mysql` in an Administrator PowerShell.
  2. **The password in `.env` doesn't match MySQL.** Fix it as root with
     `ALTER USER 'pawresq'@'localhost' IDENTIFIED BY '...';`.
  3. **The password contains `@ : / # % ?`.** Write `%` as `%25`, `@` as `%40` and `#` as `%23`
     inside `DATABASE_URL`, or use a password with only letters and numbers.
- **CLIP download times out** (`Read timed out` from `hf.co`): run again; the download resumes.
  On a slow connection set `$env:HF_HUB_DOWNLOAD_TIMEOUT = "120"` first.
- **The app reads a different URL than `.env`**: an environment variable `DATABASE_URL` set in the
  terminal overrides `.env`. Check with `echo $env:DATABASE_URL`.

## Error format
Every error has the shape `{"detail": "<message>", "code": "<machine_code>"}`. Validation
errors (422) also include an `errors` list.
