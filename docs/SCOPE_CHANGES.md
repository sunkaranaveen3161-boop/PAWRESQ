# PAWRESQ – Scope Changes to the Master Specification

This file records decisions that override the *PAWRESQ – Master Project Context & Development
Specification* PDF. Where this file and the PDF disagree, this file wins.

---

## Change 1 – AI injury description from emergency images: KEPT AS DESCRIPTION ONLY (trial)

> **Update, 2026-12-20:** the feature is back in a reduced, experimental form.
> - A Groq free-tier vision model (currently `qwen/qwen3.8-27b`, set in configuration and
>   swappable) writes a short **description of what is visible**: the animal, its position,
>   visible blood or wounds, and the surroundings. It says so when the image is unclear.
> - **No severity, urgency, ranking or diagnosis.** The output is stored as
>   `emergency_reports.ai_description` and shown labelled "AI description, may be inaccurate".
> - It runs in the background after the report is saved. If Groq fails or hits its rate limit,
>   the report still goes through and the description is marked as unavailable.
> - Nothing else (assignment, notifications, status) depends on it.
> - **Exit criterion:** test it on 20–30 realistic emergency photos. If the descriptions are
>   often wrong, remove the feature as originally decided below.
>
> The analysis below still explains why **CLIP** is not used for this.

### Question
Can CLIP describe an animal's injuries from an uploaded emergency image?

### Finding: No
- **CLIP cannot write text.** It has an image encoder and a text encoder that turn inputs into
  vectors (embeddings). It has no text generator, so it cannot write a sentence like
  "a dog lying near a roadside with a visible wound on one leg."
- **The most CLIP can do is zero-shot classification:** it scores an image against labels we
  write in advance (for example "a photo of an injured dog" or "a photo of a healthy dog").
  That only returns a pick from our own fixed list. It does not describe what is in the image.
- **That classification is unreliable for injuries.** CLIP was trained on general web
  image–caption pairs, not on veterinary or injury images. It is known to be weak at fine-grained
  detail (small wounds, blood compared with red fur, fractures, swelling), at locating things
  (which leg), and with blurry or low-light phone photos, which are typical of emergencies.
  Results would often be wrong and would sound confident.
- **The spec never intended CLIP for this.** It assigns observations to a separate
  "vision-capable LLM" (GPT-4o, Gemini, Claude, or a self-hosted LLaVA / BLIP-2). That
  option can write descriptions, but:
  - hosted APIs are paid services, which conflicts with spec rules 16–17 (avoid paid services);
  - self-hosted models need a GPU (LLaVA-7B needs about 8–16 GB of VRAM), which is impractical
    for a college demo server;
  - even good models are not reliable at judging injuries, and the spec's own safety rules
    (no diagnosis, no claims about severity) leave little room for useful output.

### Decision
Remove the AI emergency-image observation feature entirely. Emergency photos are stored and
shown to the rescuer and admin as they are, and people look at them directly.

CLIP **stays** for Lost & Found image similarity (Module 4). That use fits it well: it compares
embeddings and does not generate text.

---

## Change 2 – Emergency priority / severity suggestion: REMOVED

### Decision
Remove the rule-based priority mechanism (LOW / MEDIUM / HIGH / CRITICAL) described in Module 2
("Emergency priority"). Emergencies are not given a suggested or confirmed priority. Rescuer
coordination works as before, based on **distance and eligibility only**.

### Note for the team
The original abstract (§2) mentions "an intelligent prioritization mechanism." If the college
evaluators hold the project to the abstract, be ready to explain why it was removed: AI-based
severity assessment from photos is not reliable enough to act on, and every emergency is sent to
the nearest rescuers right away regardless.

---

## Change 3 – No automatic assignment; in-app notifications only (2026-12-20)

- **The system never assigns a rescuer by itself.** When an emergency is reported, the backend
  sends an **in-app** request to nearby eligible rescuers. Whichever rescuer accepts first gets
  the case (the backend guarantees only one can win). Admin can assign, reassign or send the
  request again at any time.
- **No automatic radius expansion or rounds.** If nobody nearby is available, everyone rejects,
  or nobody accepts within the response window, the case goes to `UNDER_REVIEW` and the admin is
  notified. Admin decides what happens next.
- **No push notifications.** Firebase Cloud Messaging, the `device_tokens` table and
  `POST /notifications/device-token` are dropped. Notifications are rows in the `notifications`
  table that the apps fetch (polling an unread count while open).
- All nine emergency statuses from the spec are kept, including `UNDER_REVIEW` (needs the admin)
  and `ASSIGNED` (admin-assigned, waiting for the rescuer to confirm) as distinct from `ACCEPTED`
  (a rescuer has taken the case). Details are in [BACKEND_PLAN.md](BACKEND_PLAN.md) §4.

Spec sections affected: §6 Module 3 (the "Expand search radius" and "Notify next group"
fallbacks become admin actions), §11 Module 8 (in-app only), §13 Notifications (no FCM),
§15.12 `device_tokens` (dropped), §17 device-token endpoint (dropped), §20 and §21 FCM tasks
(dropped), §24 Scenario A steps 8 and 11 (in-app notifications).

---

## Spec sections affected by Changes 1 and 2

| Spec section | Original content | Now |
|---|---|---|
| §2 Abstract | AI analysis of condition, severity and urgency; intelligent prioritisation | Long-term vision only; not in the MVP |
| §4 Admin role | "View … AI observations", "Monitor emergency priority" | Priority removed. Admin sees the AI description (labelled, description only) |
| §5 Module 2 – Features | "Display AI-generated visual observations", "Suggest emergency priority" | Description kept (trial). Priority removed |
| §5 Module 2 – *AI emergency image observations* subsection | Whole subsection | Description only. The "suggest an urgency category" sentence is removed. The safety rules still apply |
| §5 Module 2 – *Emergency priority* subsection | Whole subsection | Removed |
| §12 Admin dashboard | "Critical/high-priority emergencies" | Removed. Use "Pending" and "Awaiting rescuer" instead |
| §13 AI / ML stack | "Vision-capable LLM: optional emergency image observations" | Groq free-tier vision model, description only |
| §15 `emergency_reports` table | `ai_observation`, `suggested_priority`, `confirmed_priority` | Keep `ai_description` (plus its status). Drop both priority columns |
| §18 Rule 19 | "AI observations must not replace human review" | Still applies |
| §19 Folder structure | `backend/app/ai/image_observation.py` | Create it (Groq call) |
| §20 Student 4 | "Optional emergency image observations" | Kept (trial) |
| §21 Phase 2 | "Priority calculation" | Removed |
| §24 Scenario A | Step 5 (AI observation), Step 6 (backend suggests priority) | Step 5 kept (runs in the background, never blocks). Step 6 removed |

### Optional, without AI
If the team still wants some sense of urgency, the report form could include a **reporter-chosen**
field (for example "Is the animal in immediate danger? Yes / No"). It would be shown to rescuers
and admin only, and nothing would be ranked or computed from it. This is not part of the current
scope. Add it only if the team agrees.

---

## Deferred for now (not removed, just not being worked on yet)
- **Flutter app and React web app:** later phase. Current work is the FastAPI backend only.
- §23 *Extra Technical Recommendations*: ignored for now.
- Manual location selection (Module 2 features and Module 7): ignored for now. GPS capture only.
