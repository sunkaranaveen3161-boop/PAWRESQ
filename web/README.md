# PAWRESQ Web (React)

The PAWRESQ website for all three roles, using the same FastAPI backend as the Flutter app:

| Role | What they get |
|---|---|
| **Admin** | Dashboard (stats, map, status chart), emergencies (filters, map, assign / reassign / notify rescuers / close), rescuer approvals, user management |
| **Rescuer** | Availability switch with automatic location sharing, rescue requests (first to accept wins), active case (on the way → rescued with photos / unable to rescue / give up), history, capabilities |
| **Public user** | Report an emergency (GPS + photos), my reports with live status and timeline, Lost & Found (search, near me, map, photo matches, reunite), my animals (health records, documents, reminders), care assistant |

Everyone also has notifications (in-app, polled every 30 s) and a profile page.

Stack: React 19 + TypeScript + Vite, React Router, Leaflet / OpenStreetMap. No UI framework; styles are in `src/index.css`.

## Run locally

Needs Node.js 20+ and the backend running on port 8000 (see `../backend/README.md`).

```powershell
cd web
copy .env.example .env      # once; the default points at http://127.0.0.1:8000/api/v1
npm install                 # once
npm run dev                 # http://localhost:5173
```

Demo logins (after `python -m scripts.seed_demo_data` in `backend/`), password `PawDemo123`:
`demo.admin@example.com`, `demo.user@example.com`, `demo.rescuer1@example.com`, `demo.rescuer2@example.com`,
`demo.rescuer3@example.com` (pending approval).

The backend must allow this site's address in `CORS_ORIGINS` (`backend/.env`). The default already includes
`http://localhost:5173` and `http://127.0.0.1:5173`. If the login page says it can't reach the server, check this first.

## Changing the backend URL (deployment)

The API address is read in this order (see `src/config.ts`):

1. **`config.js` at runtime.** After a build it is `dist/config.js`. Edit `API_BASE_URL` on the server and reload the
   page. No rebuild is needed:
   ```js
   window.PAWRESQ_CONFIG = { API_BASE_URL: "https://api.your-domain.com/api/v1" };
   ```
2. **`VITE_API_BASE_URL` at build time**, from `web/.env` (or your host's environment variables).
3. The default, `http://127.0.0.1:8000/api/v1`.

So, after deploying the backend:

1. Set `VITE_API_BASE_URL` to the deployed API (ending in `/api/v1`) and run `npm run build`, **or** just edit
   `dist/config.js` on the web host.
2. In the backend's `.env`, add the website's address to `CORS_ORIGINS` (e.g. `https://pawresq-web.vercel.app`) and set
   `PUBLIC_BASE_URL` to the backend's public URL (with local file storage), then restart the backend.
3. Serve the site over **HTTPS**. Browsers only share GPS location with HTTPS sites (and `localhost`).

No other URLs are hard-coded. Photo upload and download links come from the backend.

## Build and host

```powershell
npm run build      # type-checks, then writes dist/
npm run preview    # serves dist/ on http://localhost:4173 to check the build
```

`dist/` is a static site. Any page route (e.g. `/admin/emergencies`) must fall back to `index.html`:

- **Vercel**: `vercel.json` is included (it also stops `config.js` being cached).
- **Netlify**: `public/_redirects` is included.
- **Nginx**: `location / { try_files $uri /index.html; }`, plus `location = /config.js { add_header Cache-Control no-cache; }`.
- **S3 + CloudFront**: set the error document / 403 and 404 responses to `/index.html` with status 200.

## Project layout

```
src/
  config.ts            backend URL + polling intervals (the only place URLs come from)
  api/                 client.ts (tokens, refresh, errors), endpoints.ts (every API call), types.ts, upload.ts
  auth/                login state and role-based home page
  components/          layout, map, file picker, location field, shared UI
  hooks/               data loading, polling, browser geolocation
  pages/
    auth/              login, register, register as rescuer
    user/              home, report emergency, my reports, case detail, assistant
    rescuer/           dashboard, case actions, profile
    admin/             dashboard, emergencies, case actions, rescuers, users
    lostfound/         browse, post, detail + matches, my posts
    animals/           list, add/edit, detail (records, files, reminders)
    common/            notifications, profile
```

## Notes

- Login tokens are kept in `localStorage`. An expired access token is refreshed once automatically. Changing the
  password or being deactivated logs the user out.
- Times from the API are UTC and are shown in the browser's local time. Calendar dates (birthdays, due dates) are
  shown as they are.
- Location uses the browser's GPS (`navigator.geolocation`). Choosing a location on the map by hand is out of scope.
- Notifications are in-app only (no push).
