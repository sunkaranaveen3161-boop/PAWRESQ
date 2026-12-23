# PAWRESQ backend: integration guide for the Flutter app and the React web app

This guide is for the developers building the **Flutter mobile app** (users and rescuers) and the
**React web app** (admin dashboard). It explains how to connect to the backend, the rules every
screen must follow, and which endpoint each screen uses.

| You need | Where |
|---|---|
| Interactive API docs (try every call) | `http://<backend>/docs` (Swagger) or `/redoc` |
| OpenAPI file (Postman, Insomnia, code generators) | [`docs/api/openapi.json`](api/openapi.json) |
| Postman collection (all 72 endpoints, sample bodies) | [`docs/api/PAWRESQ.postman_collection.json`](api/PAWRESQ.postman_collection.json) |
| Real request/response examples | [`docs/api/API_EXAMPLES.md`](api/API_EXAMPLES.md) (90 examples) |
| Every enum value | [`docs/api/enums.json`](api/enums.json) |
| Demo accounts and sample data | `python -m scripts.seed_demo_data` (section 2) |

---

## 1. Run the backend locally

From `backend/` on the machine that runs the API (full setup in `backend/README.md`):

```powershell
.\.venv\Scripts\Activate.ps1
alembic upgrade head                         # create/upgrade tables
python -m scripts.ingest_knowledge_base      # once: assistant knowledge index
python -m scripts.seed_demo_data             # demo accounts + sample data (section 2)
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Base URL:** every endpoint is under `http://<host>:8000/api/v1`.

| Client | `<host>` to use |
|---|---|
| React on the same PC | `127.0.0.1` |
| Android emulator | `10.0.2.2` (the emulator's name for the PC) |
| Physical phone on the same Wi-Fi | The PC's LAN IP, e.g. `192.168.1.20` (find it with `ipconfig`) |

**Backend `.env` settings the frontend depends on:**

- `CORS_ORIGINS` must list the React dev server's address, for example
  `CORS_ORIGINS=http://localhost:5173`. Without it the browser blocks the calls. Flutter is not
  affected.
- With `STORAGE_BACKEND=local` (development), photo upload and download links are built from
  `PUBLIC_BASE_URL`. When testing on a phone or emulator, set it to an address the device can
  reach, for example `PUBLIC_BASE_URL=http://192.168.1.20:8000`, and restart. With S3 the
  links point to AWS and this doesn't matter.
- Android blocks plain `http://` by default. For development, add
  `android:usesCleartextTraffic="true"` to `<application>` in `AndroidManifest.xml`. Production
  uses HTTPS.

## 2. Demo accounts and sample data

`python -m scripts.seed_demo_data` creates the following through the real API. Every password is
**`PawDemo123`**. Run it again at any time to reset the demo data. `--remove` deletes it.

| Login | Role | What they see |
|---|---|---|
| `demo.admin@example.com` | ADMIN | Dashboard; 4 emergency cases (CLOSED, ON_THE_WAY, AWAITING_RESCUER, UNDER_REVIEW); 1 pending rescuer application |
| `demo.user@example.com` | USER | Ravi: reporter of the 4 cases, notifications, a LOST dog "Bruno" with a suggested match, 2 pets with health records, a certificate and reminders |
| `demo.finder@example.com` | USER | Priya: posted a FOUND dog (matched with Bruno) and a FOUND cat |
| `demo.rescuer1@example.com` | RESCUER | Arjun: approved and available, ON_THE_WAY to the cat case |
| `demo.rescuer2@example.com` | RESCUER | Meena: approved; one finished rescue; a new request (NOTIFIED) for the dog case |
| `demo.rescuer3@example.com` | RESCUER | Kiran: application PENDING (shows the "waiting for approval" state) |

The scheduler moves unanswered cases to UNDER_REVIEW after 2 minutes, so the AWAITING_RESCUER
case changes soon after seeding. Meena's request stays open, and she can still accept it.

---

## 3. Conventions used by every endpoint

### Requests and responses
- **Format:** JSON in and out (`Content-Type: application/json`). Field names are
  `snake_case`.
- **IDs:** numeric `id`s are used in URLs. The human-readable codes are for display only:
  `report_code` (ER-1001 for emergencies, LF-1001 for Lost & Found) and `animal_code`
  (AN-1001).
- **Timestamps** (`created_at` and other `*_at` fields) are **UTC without a timezone suffix**,
  e.g. `"2026-12-21T14:24:54"`. Parse them as UTC and show them in local time:
  - Dart: `DateTime.parse(s + 'Z').toLocal()`
  - JavaScript: `new Date(s + 'Z')`
- **Dates** (`incident_date`, `record_date`, `due_date`, `date_of_birth`) are calendar dates,
  `"2026-12-21"`, in India time. Send them in the same format.
- **Coordinates:** `latitude` is -90 to 90 and `longitude` is -180 to 180, in decimal degrees.
  Distances are in km.
- **Text:** leading and trailing spaces are trimmed. An optional text field that is sent empty is
  stored as `null`.
- **Partial updates:** in `PUT` edit endpoints, only the fields you send change. Sending `null`
  clears an optional field. Required fields can't be cleared (422).

### Lists (pagination)
List endpoints take `?page=1&page_size=20` (`page_size` can be at most 100) and return:
```json
{ "items": [ ... ], "total": 42, "page": 1, "page_size": 20 }
```
Show more pages while `page * page_size < total`. A few short lists return a plain array instead:
reminders, files, matches, assignment history, and available rescuers.

### Errors
Every error has the same shape. **Branch on `code`, not on `detail`.** `detail` is a readable
English sentence you can show to the user.
```json
{ "detail": "Another rescuer has already accepted this case", "code": "case_already_taken" }
```
Validation errors (422) also list each problem field:
```json
{ "detail": "Request validation failed", "code": "validation_error",
  "errors": [ { "loc": ["body", "email"], "msg": "value is not a valid email address", "type": "value_error" } ] }
```
`errors[].loc[-1]` is the field name. Use it to show the message under that input.

| HTTP | Common `code`s | What the app should do |
|---|---|---|
| 400 | `invalid_image`, `invalid_file`, `file_too_large`, `unsupported_file_type`, `invalid_file_content`, `upload_not_confirmed`, `invalid_location`, `invalid_dates`, `note_required`, `match_needs_reunited`, `wrong_password`, `same_password` | Show `detail` and let the user fix the input |
| 401 | `not_authenticated`, `invalid_credentials`, `token_expired`, `invalid_token`, `token_revoked` | On `token_expired`, refresh once (section 4). Otherwise send the user to login |
| 403 | `forbidden` (wrong role, deactivated account, not your record), `not_approved` (rescuer not yet approved) | Show `detail`. Hide actions the role can't use |
| 404 | `not_found` | The record doesn't exist **or isn't yours**. Private records return 404, not 403 |
| 409 | `case_already_taken`, `already_on_a_case`, `request_not_open`, `invalid_status_transition`, `report_locked`, `already_closed`, `report_not_active`, `upload_in_use`, `email_taken`, `reminder_linked`, `no_eligible_rescuers`, `rescuer_busy`, … | Someone else changed it, or it isn't allowed in this state. Show `detail` and **reload the record** |
| 422 | `validation_error` | Show the field errors |
| 429 | `too_many_attempts` (login), `too_many_questions` (assistant), `too_many_open_reports`, `too_many_active_reports`, `too_many_pending_uploads`, `too_many_animals`, `too_many_files` | Show `detail`, which says when to try again |

The complete list of codes is in `openapi.json`. Every operation documents `ErrorResponse` and
`ValidationErrorResponse`.

---

## 4. Authentication

| Step | Endpoint | Notes |
|---|---|---|
| Sign up (public user) | `POST /auth/register` `{name, email, password, phone?}` | Returns tokens and the user (logged in at once). Password: 8–64 characters with at least one letter and one number |
| Sign up (rescuer) | `POST /rescuers/register` | Section 6.2 |
| Log in | `POST /auth/login` `{email, password}` | → `{access_token, refresh_token, token_type: "bearer", expires_in: 1800, user}` |
| Refresh | `POST /auth/refresh` `{refresh_token}` | → a new token pair |
| Current user | `GET /auth/me` | Call on app start to check the saved token |
| Log out | `POST /auth/logout` | Revokes **all** of this user's tokens on every device |

- **Calling the API:** send `Authorization: Bearer <access_token>` on every call except
  register, login, refresh and `/health`.
- **Lifetimes:** the access token lasts 30 minutes and the refresh token 7 days. When a call
  returns 401 `token_expired`:
  1. call `/auth/refresh` once;
  2. save both new tokens;
  3. retry the original call.
  If the refresh itself fails, go to the login screen.
- **Where to keep tokens:**
  - Flutter: `flutter_secure_storage`.
  - React: keep the access token in memory. For the refresh token, `localStorage` is acceptable
    for this project.
- **Choosing the screens:** route on `user.role`: `USER` → user app, `RESCUER` → rescuer app,
  `ADMIN` → web dashboard.
- **Other auth errors:**
  - A deactivated account gets 403 `forbidden` at login.
  - After 10 wrong passwords in 15 minutes, login returns 429 `too_many_attempts`.
- **Profile:** `GET/PUT /users/me` `{name?, phone?}`, and `PUT /users/me/password`
  `{current_password, new_password}`. Changing the password logs out
  every session, this one included, so send the user to the login screen afterwards.

**Flutter example (dio) with automatic refresh:**
```dart
final dio = Dio(BaseOptions(baseUrl: 'http://10.0.2.2:8000/api/v1'));
dio.interceptors.add(InterceptorsWrapper(
  onRequest: (o, h) async { final t = await storage.read(key: 'access'); if (t != null) o.headers['Authorization'] = 'Bearer $t'; h.next(o); },
  onError: (e, h) async {
    if (e.response?.statusCode == 401 && e.response?.data['code'] == 'token_expired' && e.requestOptions.extra['retried'] != true) {
      final r = await Dio(BaseOptions(baseUrl: dio.options.baseUrl)).post('/auth/refresh', data: {'refresh_token': await storage.read(key: 'refresh')});
      await storage.write(key: 'access', value: r.data['access_token']);
      await storage.write(key: 'refresh', value: r.data['refresh_token']);
      final o = e.requestOptions..extra['retried'] = true..headers['Authorization'] = 'Bearer ${r.data['access_token']}';
      return h.resolve(await dio.fetch(o));
    }
    h.next(e);
  },
));
```

**React example (fetch wrapper):**
```js
const BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000/api/v1';
let access = null;
export async function api(path, { method = 'GET', body, retried } = {}) {
  const res = await fetch(BASE + path, { method, headers: { 'Content-Type': 'application/json',
    ...(access && { Authorization: `Bearer ${access}` }) }, body: body && JSON.stringify(body) });
  if (res.status === 204) return null;
  const data = await res.json();
  if (res.status === 401 && data.code === 'token_expired' && !retried) {
    const r = await fetch(BASE + '/auth/refresh', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: localStorage.getItem('refresh') }) });
    if (r.ok) { const t = await r.json(); access = t.access_token; localStorage.setItem('refresh', t.refresh_token);
      return api(path, { method, body, retried: true }); }
  }
  if (!res.ok) throw Object.assign(new Error(data.detail), data);   // err.code, err.errors
  return data;
}
```

---

## 5. Uploading photos and documents (all modules)

Files never go through the API in JSON. Upload each file directly to storage with a short-lived
link (S3 in production), **before** creating the report or record that uses it:

```
1. POST /uploads/presign   {purpose, filename, content_type, file_size, document_type?}
                           → {upload_id, upload_url, method: "PUT", headers, expires_in: 300, max_bytes}
2. PUT  <upload_url>       raw file bytes as the body, with exactly the `headers` returned (Content-Type)
                           → 200   (no Authorization header on this call)
3. POST /uploads/confirm   {upload_id}   → the server checks size and real file type → status CONFIRMED
4. Use upload_id in the report or record (image_upload_ids, profile_photo_upload_id, upload_ids, ...)
```

| `purpose` | Used by | Allowed types | Max size |
|---|---|---|---|
| `EMERGENCY_IMAGE` | Emergency report (1–5 photos) | image/jpeg, image/png, image/webp | 10 MB |
| `RESCUE_COMPLETION_IMAGE` | Rescuer marks RESCUED (rescuers only) | images | 10 MB |
| `LOST_FOUND_IMAGE` | Lost & Found post (1–5 photos) | images | 10 MB |
| `ANIMAL_PHOTO` | Pet profile photo and gallery (private) | images | 10 MB |
| `ANIMAL_DOCUMENT` | Certificates, prescriptions, reports (private). Optional `document_type`: VACCINATION_CERTIFICATE, PRESCRIPTION, MEDICAL_REPORT, VET_VISIT_DOCUMENT, OTHER | images or application/pdf | 15 MB |

**Rules for uploads:**
- The **real** file content must match `content_type`. A renamed `.txt` file is rejected with
  400 `invalid_file_content`.
- Upload links expire in 5 minutes.
- Files that are never confirmed are deleted after 24 hours.
- A user can have at most 20 unconfirmed uploads at a time.
- In responses, images come as `{upload_id, url, expires_in, ...}`. **The `url` expires after 5
  minutes.** Show it directly in `Image.network` or `<img>`, but don't store it. Reload the
  record, or call `GET /uploads/{id}/download-url`, for a fresh one.
- `DELETE /uploads/{id}` deletes a file that isn't attached yet, or a private animal file.
  Photos that belong to a report can't be deleted (409 `upload_in_use`).

**Flutter example:**
```dart
Future<int> uploadFile(File f, String purpose, String contentType) async {
  final bytes = await f.readAsBytes();
  final p = (await dio.post('/uploads/presign', data: {'purpose': purpose, 'filename': f.path.split('/').last,
      'content_type': contentType, 'file_size': bytes.length})).data;
  await Dio().put(p['upload_url'], data: Stream.fromIterable([bytes]),
      options: Options(headers: {...p['headers'], Headers.contentLengthHeader: bytes.length}));
  await dio.post('/uploads/confirm', data: {'upload_id': p['upload_id']});
  return p['upload_id'];
}
```
**React example:**
```js
async function uploadFile(file, purpose) {
  const p = await api('/uploads/presign', { method: 'POST', body: { purpose, filename: file.name,
    content_type: file.type, file_size: file.size } });
  const put = await fetch(p.upload_url, { method: 'PUT', headers: p.headers, body: file });
  if (!put.ok) throw new Error('Upload failed');
  await api('/uploads/confirm', { method: 'POST', body: { upload_id: p.upload_id } });
  return p.upload_id;
}
```
Compress phone photos before upload (for example to 1600 px, JPEG quality 80). Uploads are
faster, and the AI features work just as well.

---

## 6. Screens and endpoints

### 6.1 User app: emergency reporting (Scenario A)

| Screen | Calls |
|---|---|
| **Report an emergency** | GPS position (`geolocator`); upload 1–5 photos (`EMERGENCY_IMAGE`); `POST /emergency-reports` `{animal_type, emergency_type, description?, latitude, longitude, address, contact_phone?, image_upload_ids}` → 201 with the case |
| **My reports** | `GET /emergency-reports/my?status=` (paged) |
| **Case detail and timeline** | `GET /emergency-reports/{id}`: `status`, `images`, `history[]` (each status change with its time and note), `assigned_rescuer` `{name, phone}`, `ai_description` |
| **Edit** (only before a rescuer takes it) | `PUT /emergency-reports/{id}` `{emergency_type?, description?, address?, contact_phone?}`. Once a rescuer has it: 409 `report_locked` |
| **Withdraw** (only before a rescuer takes it) | `POST /emergency-reports/{id}/close` `{note?}` |

- `animal_type`: DOG, CAT, COW, BIRD, GOAT, SHEEP, OTHER. `emergency_type`: INJURED, ACCIDENT,
  SICK, TRAPPED, ABANDONED, IN_DANGER, OTHER. There is no severity or priority field.
- **`ai_description`** is an optional, AI-generated description of the photo (trial feature).
  Label it "AI photo description – may be inaccurate". Its `ai_description_status`: PENDING,
  then DONE, or UNCLEAR, FAILED or DISABLED. Show nothing unless it is DONE or UNCLEAR.
  It usually arrives within a few seconds. On Groq's free tier (about 3 photos a minute across
  the whole system) it can take up to a minute, so reload the case to pick it up.
- A user can have at most 5 open reports at a time (429 `too_many_open_reports`).
- **Refreshing the screen:** reload the case when a notification about it arrives (section 7), or
  poll every 15–30 s while the screen is open.

**Status values and suggested labels:**

| `status` | Label for the reporter | Meaning |
|---|---|---|
| SUBMITTED | Submitted | Being saved (very short) |
| AWAITING_RESCUER | Looking for a rescuer | Nearby rescuers were asked. The first to accept gets the case |
| UNDER_REVIEW | Admin is arranging help | No rescuer accepted in time, or none nearby. An admin is handling it |
| ASSIGNED | Rescuer assigned | An admin assigned a rescuer, who is confirming |
| ACCEPTED | Rescuer accepted | Show the rescuer's name and phone |
| ON_THE_WAY | Rescuer on the way | |
| RESCUED | Rescued | Completion photos may be attached |
| UNABLE_TO_RESCUE | Couldn't be rescued | A note explains why |
| CLOSED | Closed | Finished (see the last `history` note) |

### 6.2 Rescuer app

| Screen | Calls |
|---|---|
| **Sign up as a rescuer** | `POST /rescuers/register` `{name, email, phone, password, supported_animal_types[], experience?, address?, latitude?, longitude?}`. Returns tokens. The approval is PENDING |
| **Waiting for approval** | `GET /rescuers/profile`, then check `approval_status`: PENDING, APPROVED or REJECTED (`rejection_note`). A `RESCUER_APPROVAL` notification arrives when an admin decides |
| **Availability switch** | `PUT /rescuers/availability` `{availability_status: AVAILABLE or UNAVAILABLE}`. Only allowed when APPROVED (403 `not_approved`) |
| **Location** | `PUT /rescuers/location` `{latitude, longitude}` when going available, **then every 2–5 minutes while available and the app is open**. A location older than 60 minutes is ignored. There is no continuous live tracking |
| **Requests** | `GET /rescuers/assignments?status=NOTIFIED`: each item has `distance_km` and a `report` summary. Open the full case with `GET /emergency-reports/{report_id}` (photos, but not the reporter's phone until you accept) |
| **Accept** | `POST /rescuers/assignments/{assignment_id}/accept`. **The first rescuer to accept gets the case.** The others get 409 `case_already_taken` (show "Another rescuer took this case") |
| **Decline** | `POST /rescuers/assignments/{id}/reject` `{reason}` |
| **Active case** | `GET /rescuers/assignments?status=ACCEPTED`, then the case detail (now including the reporter's phone, for calling and directions) |
| **Update status** | `PUT /rescuers/emergencies/{report_id}/status` `{status: ON_THE_WAY}`, then `{status: RESCUED, note?, completion_image_ids?}` or `{status: UNABLE_TO_RESCUE, note}` (note required) |
| **Give up the case** | `POST /rescuers/assignments/{id}/cancel` `{reason}`. The case goes back to other rescuers |
| **Profile** | `GET/PUT /rescuers/profile` `{experience?, supported_animal_types?, address?}` |

- A rescuer handles one case at a time. Accepting another gives 409 `already_on_a_case`.
- **Admin assignments:** when an admin assigns a case, the rescuer gets a `RESCUE_ASSIGNED`
  notification and a PENDING assignment. The rescuer confirms it with the same `accept` call,
  or declines with `reject`.
- **Assignment status values:** PENDING (admin-assigned, waiting for the rescuer), NOTIFIED
  (request sent), ACCEPTED, REJECTED, EXPIRED (someone else took it, or the case closed),
  CANCELLED, COMPLETED.

### 6.3 Admin web app (React)

| Screen | Calls |
|---|---|
| **Dashboard** | `GET /admin/stats`: user counts by role; rescuers by approval and `available_now`; emergencies by status, `open`, `needs_admin` (UNDER_REVIEW), last 24 h and 7 days; Lost & Found counts |
| **Emergency list and map** | `GET /admin/emergency-reports?status=UNDER_REVIEW&page=` (no filter means all cases). Each item has latitude and longitude for the map |
| **Case detail** | `GET /emergency-reports/{id}` (admins see everything) |
| **Find a rescuer** | `GET /admin/available-rescuers?emergency_id={id}`: every approved rescuer with `distance_km`, `availability_status`, `busy`, `location_fresh`, `supports_animal_type` and `eligible` |
| **Assign** (case with no rescuer) | `POST /admin/emergency-reports/{id}/assign` `{rescuer_id, note?}` |
| **Reassign** (case with a rescuer) | `POST /admin/emergency-reports/{id}/reassign` `{rescuer_id, note?}` |
| **Ask nearby rescuers again** | `POST /admin/emergency-reports/{id}/notify-rescuers` `{radius_km?}` → `{notified, radius_km, status}`. 409 `no_eligible_rescuers` if nobody new is in range |
| **Assignment history** | `GET /admin/emergency-reports/{id}/assignment-history` |
| **Close a case** | `POST /emergency-reports/{id}/close` `{note}` (the note is optional after RESCUED or UNABLE_TO_RESCUE) |
| **Rescuer applications** | `GET /admin/rescuers?approval_status=PENDING`, then `PUT /admin/rescuers/{user_id}/approval` `{approval_status: APPROVED or REJECTED, note?}` |
| **Users** | `GET /admin/users?role=&status=&search=`, `PUT /admin/users/{id}/status` `{account_status: ACTIVE or INACTIVE}` (deactivating signs the user out everywhere) |

Admins also receive in-app notifications: `NEW_EMERGENCY`, `EMERGENCY_UNDER_REVIEW` (act on
these), `EMERGENCY_ACCEPTED`, `RESCUER_APPLICATION` and others. On the dashboard, poll
`/notifications/unread-count` every 30 s and highlight UNDER_REVIEW cases.

### 6.4 Lost & Found (Scenario B)

| Screen | Calls |
|---|---|
| **Browse and map** | `GET /lost-found?report_type=LOST or FOUND&animal_type=&breed=&colour=&status=ACTIVE` (newest first). **Nearby:** add `lat`, `lng` and `radius_km` (default 10). The results are then nearest first, each with `distance_km` and a `thumbnail` |
| **Post lost or found** | Upload photos (`LOST_FOUND_IMAGE`), then `POST /lost-found` `{report_type, animal_type, animal_name?, breed?, colour?, identifying_marks?, description?, latitude, longitude, location_description, incident_date, contact_details?, image_upload_ids}`. `contact_details` defaults to the user's phone |
| **Detail** | `GET /lost-found/{id}` (any logged-in user) |
| **My posts** | `GET /lost-found/my` |
| **Edit** (owner, while ACTIVE) | `PUT /lost-found/{id}` |
| **Possible matches** (owner) | `GET /lost-found/{id}/potential-matches` → `[{id, image_score, final_score, distance_km, other_report, note}]` |
| **Not a match** | `POST /lost-found/matches/{match_id}/dismiss` |
| **Reunited or close** | `PUT /lost-found/{id}/resolve` `{status: "REUNITED", match_id}` closes both posts and tells the finder. `{status: "RESOLVED"}` closes only this post |
| **Matching failed: retry** | `POST /lost-found/{id}/refresh-matches` |

- **Photo matching** (dogs and cats) runs in the background after posting. Watch the post's
  `matching_status`:
  - PENDING, then DONE;
  - NOT_SUPPORTED (other animals);
  - DISABLED or FAILED.
- Both people get a `LOST_FOUND_MATCH` notification for each new match.
- **Show scores as hints**, for example "Similar photo (94%)", and always show the `note`: a
  score is never proof. People compare the photos and marks, then call each other using
  `contact_details`.

### 6.5 My animals: profiles, health records, reminders (Scenario C)

These records are **private**. Only the owner can see them. Admins and other users get 404.

| Screen | Calls |
|---|---|
| **My animals** | `GET /animals?animal_type=` → each item has `profile_photo` and `next_reminder` |
| **Add or edit an animal** | Upload a photo (`ANIMAL_PHOTO`), then `POST /animals` `{animal_name, animal_type, breed?, date_of_birth? or estimated_age?, gender (MALE, FEMALE or UNKNOWN), colour?, identifying_marks?, general_notes?, profile_photo_upload_id?}`. Edit with `PUT /animals/{id}`. Delete with `DELETE /animals/{id}`, which removes everything including files |
| **Animal detail** | `GET /animals/{id}`: profile, counts and next reminder |
| **Health history** | `GET /animals/{id}/health-records?record_type=` (newest first, paged). Each record has `documents[]` and its `reminder` |
| **Add a record** | `POST /animals/{id}/health-records` `{record_type, title, description?, record_date, next_reminder_date?}`. Types: VACCINATION, DEWORMING, ILLNESS, TREATMENT, MEDICATION, VETERINARY_VISIT, CHECKUP, OTHER. A `next_reminder_date` of today or later **creates the reminder automatically** |
| **Edit or delete a record** | `PUT` or `DELETE /health-records/{id}`. Clearing `next_reminder_date` removes its reminder |
| **Documents and photos** | Upload (`ANIMAL_DOCUMENT` with `document_type`, or `ANIMAL_PHOTO`), then `POST /animals/{id}/files` `{upload_ids, health_record_id?}`. List with `GET /animals/{id}/files?purpose=&health_record_id=`. Delete with `DELETE /uploads/{upload_id}` |
| **Reminders** | `POST /animals/{id}/reminders` `{reminder_type (VACCINATION, DEWORMING, CHECKUP, FOLLOW_UP or CUSTOM), title, notes?, due_date, remind_days_before? (default 1)}`. List with `GET /animals/{id}/reminders?status=`. Home widget: `GET /reminders/upcoming?days=30` |
| **Reminder actions** | `PUT /reminders/{id}` (edit), `PUT /reminders/{id}/done`, `DELETE /reminders/{id}` |

- Show "Entered by you – not a veterinary record" on health records. The API returns a `note`
  field with this text.
- **Delivery:** a reminder arrives as a `HEALTH_REMINDER` in-app notification at 9 am India time,
  `remind_days_before` days before `due_date`. Reminder `status`: SCHEDULED, then SENT, then
  DONE.
- **Reminders created from a health record** (`health_record_id` is set) follow the record's
  date. Changing their date or deleting them gives 409 `reminder_linked`: edit the record
  instead, or mark the reminder done.

### 6.6 Animal-care assistant (Scenario D)

`POST /assistant/chat` `{question, animal_type?: "dog" | "cat" | "bird"}` returns:
```json
{ "answer": "...text with [1], [2] references...",
  "mode": "generated | retrieval_only | no_information",
  "urgent": false,
  "safety_notes": [],
  "sources": [ { "ref": 1, "title": "Bird care and baby birds", "source": "bird_care.md",
                 "section": "What should I do if I find a baby bird?", "category": "bird_care",
                 "animal_type": "bird", "excerpt": "...", "score": 0.71 } ],
  "disclaimer": "General animal-care information ... not veterinary advice ..." }
```

**How to show the answer:**
- Render `answer` as text (it may contain short lists).
- Turn `[n]` into a tappable link to `sources[n-1]`, showing its title, section and excerpt.
- Show the `disclaimer` under every answer.
- Show `safety_notes` in a highlighted box **above** the answer.
- When `urgent` is true, add a button "Report an emergency", which opens the report screen.
- `mode: retrieval_only` means the AI model was unavailable, so the answer lists the relevant
  passages instead. It still works.
- `no_information`: the question is outside the knowledge base.

**Other assistant rules:**
- There is no chat history on the server. Each question stands alone, so keep the conversation
  on the device if you want to display it.
- Each user can ask 30 questions an hour (429 `too_many_questions`).
- The assistant never diagnoses and never suggests medicines or doses.

`GET /assistant/sources` lists the knowledge-base documents, for an "About the assistant" screen.

---

## 7. Notifications (in-app only; there are no push notifications)

| Call | Use |
|---|---|
| `GET /notifications/unread-count` → `{unread}` | Badge. Poll every 30 s while the app is open, and when the app comes to the foreground |
| `GET /notifications?unread_only=false&page=` | Notification list, newest first |
| `PUT /notifications/{id}/read` | When the user opens one |
| `PUT /notifications/read-all` | "Mark all read" |

A notification only tells you that something changed. **Always reload the record from the API**
before showing its state. Use `related_entity_type` and `related_entity_id` to decide where a tap
goes:

| `related_entity_type` | Types | Open |
|---|---|---|
| `EMERGENCY_REPORT` | EMERGENCY_SUBMITTED, NEW_EMERGENCY, EMERGENCY_UPDATED, EMERGENCY_STATUS_CHANGED, EMERGENCY_ACCEPTED, EMERGENCY_UNDER_REVIEW, EMERGENCY_CLOSED, RESCUE_REQUEST, REQUEST_CLOSED, RESCUE_ASSIGNED, ASSIGNMENT_CANCELLED | Case detail `GET /emergency-reports/{id}`. For a rescuer with RESCUE_REQUEST or RESCUE_ASSIGNED, open the Requests tab |
| `RESCUER` | RESCUER_APPLICATION (admin), RESCUER_APPROVAL (rescuer) | Admin: rescuer applications. Rescuer: their profile |
| `LOST_FOUND_REPORT` | LOST_FOUND_MATCH, LOST_FOUND_REUNITED | `GET /lost-found/{id}`, then potential matches |
| `HEALTH_REMINDER` | HEALTH_REMINDER | The reminder's animal (`GET /reminders/upcoming`, or the animal's reminders) |

The app may show a local notification (`flutter_local_notifications`) when the unread count goes
up while it is open. Background push (FCM) is not part of this version.

---

## 8. Maps and location

- Use OpenStreetMap tiles: `flutter_map` in Flutter, `react-leaflet` in React. Follow the OSM
  tile usage policy: show the attribution, cache tiles, and don't bulk-download. A free tile
  provider key (MapTiler, Stadia) is advisable for heavier use.
- Send GPS coordinates with every report.
- Rescuers send their location as in section 6.2. There is no live tracking.
- **Directions:** open the device's maps app with
  `https://www.google.com/maps/dir/?api=1&destination=<lat>,<lng>`, or a `geo:<lat>,<lng>` URI
  on Android.
- Distances (`distance_km`) are straight-line distances calculated by the backend.

## 9. Testing the integration

1. Import `docs/api/PAWRESQ.postman_collection.json` into Postman and set the `baseUrl` variable.
2. Run **Auth → Login** with a demo account. The token is saved for every other request.
3. Compare your screens with the real responses in `docs/api/API_EXAMPLES.md`.
4. If something behaves differently from this guide, the backend team runs
   `python -m scripts.api_walkthrough --base-url http://127.0.0.1:8000`. It exercises the whole
   API over HTTP and reports any failure.

## 10. Not in this version

- Push notifications (FCM) and device tokens: notifications are in-app only.
- Automatic assignment: rescuers accept requests, and admins assign.
- Severity or priority scores.
- Chat between users: people contact each other by phone.
- Admin access to personal animal records.
