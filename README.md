# GDG Algiers CTF

Internal CTF platform for a GDG Algiers club event. One repository, two
independently deployed applications (panel + lab), a Playwright admin bot, and
a Caddy edge proxy exposing a single public origin through ngrok.

> **Phase 3 — Social app shell + nav parity.** The lab now has an
> authenticated community feed, post detail with comments, reporting, profiles,
> and a hardened avatar upload with per-user credits. Panel and lab share a
> consistent top navigation. The vulnerable challenges and admin bot remain for
> later phases.

## Architecture

```
                        ngrok (HTTPS)
                             │
                       Caddy :8080
                        ┌────┴───────────────┐
             /          │                    │ /lab/*
                  panel :5000           lab :5001
             (Flask + React dist)    (Flask + React dist)
```

- `panel/` — participant-facing app (Flask API on `:5000`, React/Vite on `:5173`).
- `lab/` — challenge lab (Flask API on `:5001`, React/Vite on `:5174`, Vite base `/lab/`).
- `bot/` — Playwright admin bot stub (implemented in a later phase).
- `infra/` — Caddy config, ngrok launcher, operational notes.

Both frontends are React + Vite + TypeScript + Tailwind CSS + Zustand.
Both backends are Flask + SQLAlchemy (SQLite). The panel issues an HS256 JWT in
an HttpOnly cookie; the lab verifies it locally with the shared `JWT_SECRET`.

## Ports

| Service              | Port | Notes                                  |
| -------------------- | ---- | -------------------------------------- |
| Panel frontend (dev) | 5173 | Vite dev server, base `/`              |
| Lab frontend (dev)   | 5174 | Vite dev server, base `/lab/`          |
| Panel backend        | 5000 | Flask                                  |
| Lab backend          | 5001 | Flask                                  |
| Caddy edge           | 8080 | Single public entrypoint via ngrok     |

## Local development

### Backends

Each backend has its own virtual environment and `requirements.txt`.

```powershell
cd panel\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then edit secrets
flask --app app run --port 5000
```

```powershell
cd lab\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
flask --app app run --port 5001
```

Health check: `GET http://localhost:5000/healthz` and
`GET http://localhost:5001/healthz` return `{"status":"ok"}`.

### Frontends

```powershell
cd panel\frontend
npm install
npm run dev      # http://localhost:5173/
```

```powershell
cd lab\frontend
npm install
npm run dev      # http://localhost:5174/lab/
```

Vite proxies the app's API base to its Flask backend, so cookies remain
same-origin during development.

### Edge proxy

Install Caddy, then:

```powershell
caddy run --config infra\Caddyfile
```

- `http://localhost:8080/` → panel
- `http://localhost:8080/lab/` → lab

Expose it publicly with:

```powershell
powershell -ExecutionPolicy Bypass -File infra\start-ngrok.ps1
```

### Production build

```powershell
cd panel\frontend; npm run build
cd lab\frontend; npm run build
```

Then run each Flask app with `FLASK_ENV=production` and `COOKIE_SECURE=true`;
the catch-all route serves `frontend/dist` and falls back to `index.html`.

## Environment

Copy `backend/.env.example` to `.env` in each backend and
`frontend/.env.example` to `.env` in each frontend. Never commit `.env`.

| Variable             | Scope    | Purpose                                        |
| -------------------- | -------- | ---------------------------------------------- |
| `FLASK_ENV`          | Backend  | `development` or `production`                  |
| `FLASK_SECRET_KEY`   | Backend  | Flask session signing key                      |
| `JWT_SECRET`         | Backend  | JWT signing key (shared by panel + lab)        |
| `JWT_EXPIRES_DAYS`   | Backend  | JWT lifetime in days (default `7`)             |
| `FLAG_SECRET`        | Backend  | HMAC key for generated flags                   |
| `DATABASE_URL`       | Backend  | SQLAlchemy URL (SQLite by default)             |
| `COOKIE_SECURE`      | Backend  | `true` behind HTTPS (ngrok / production)       |
| `SESSION_COOKIE_NAME`| Backend  | Cookie name (`gdg_ctf`)                        |
| `VITE_API_BASE`      | Frontend | API prefix (`/api` or `/lab/api`)              |
| `VITE_PANEL_ORIGIN`  | Frontend (lab only) | Panel origin for split-port dev redirects; empty = same origin |

Generate strong secrets, for example:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Security baseline

- No CORS middleware: both apps are same-origin behind Caddy.
- `gdg_ctf` JWT cookie: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` when
  `COOKIE_SECURE=true`, 7-day expiry, HS256 with pinned algorithms.
- Session-bound CSRF: readable `csrf_token` cookie + `X-CSRF-Token` header on
  every mutation. The token is an HMAC of the JWT `jti` under `JWT_SECRET`, so
  it is useless with another session; signup/signin are exempt but rate-limited.
- Passwords: bcrypt (default work factor), 8–72 bytes, never logged.
- Rate limits: signin 10/min per IP and per identifier; signup 5/min per IP.
- Auth/API responses send `Cache-Control: no-store`.
- Production refuses to start without real secrets or with `COOKIE_SECURE=false`.
- CSP is intentionally not set yet; the hard challenge requires a deliberate
  policy (and bypass) in a later phase.
- No secrets or `.env` files are committed.

## Phase status

See `../code_description.md` for the full project description and phase plan.
Phases 1–3 are complete; the vulnerable lab challenges (easy/medium/hard) and
the admin bot are pending.

After pulling Phase 3, initialise the panel database with migrations and seed
the challenge catalogue:

```powershell
cd panel\backend
.\venv\Scripts\flask.exe db upgrade
.\venv\Scripts\flask.exe seed-challenges
```

The lab schema has no migration history yet: its tables are created on boot in
development. Reset lab data by stopping the lab, deleting `lab/backend/app.db`,
and restarting; uploaded files live in the gitignored `lab/backend/uploads/`.
