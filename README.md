# GDG CTF

A self-hosted capture-the-flag platform built for a GDG Algiers club event: a participant panel, an intentionally vulnerable social lab, a Playwright admin review bot, and a Caddy edge that exposes both applications through one public origin.

> **Status:** implementation through Phase 7. The platform includes authentication, challenge submission and scoring, a leaderboard, a social lab with six seeded challenges, a report queue with an admin review bot, and a separate widget/CDN origin.

## Overview

The project is split into two independently deployed Flask + React applications that share an authentication cookie behind one origin:

- **Panel** - participant-facing app for sign-up, sign-in, viewing challenges and progress, submitting flags, and checking the leaderboard.
- **Lab** - the challenge environment: a small social network with posts, comments, profiles, reports, avatar uploads, and intentionally vulnerable surfaces used by the CTF challenges.
- **Admin bot** - an out-of-process Playwright worker that claims reported URLs and visits them in a fresh headless Chromium context with a synthetic admin session.
- **Edge** - Caddy proxies `/` to the panel, `/lab/*` to the lab, and serves the lab's widget script on a separate `cdn.*` origin. ngrok exposes the edge publicly.

The content in `lab/` is vulnerable by design. See [Security](#security) and [Disclaimer](#disclaimer).

## Architecture

```text
                         ngrok (HTTPS)
                              |
                         Caddy :8080
                    /                     \ /lab/*
              panel :5000              lab :5001
         (Flask API + React dist)  (Flask API + React dist)

         cdn.localhost:8080 / _cdn/*  ->  lab widget host
```

Both frontends are React 18 + Vite + TypeScript + Tailwind CSS + Zustand. Both backends are Flask + SQLAlchemy (SQLite). The panel is the only authentication authority: it issues an HS256 JWT in an HttpOnly cookie, and the lab verifies that JWT locally using the shared `JWT_SECRET`. There is no CORS middleware; cookies remain same-origin behind Caddy.

## Tech stack

- **Backend:** Python, Flask 3, Flask-SQLAlchemy, Flask-Migrate (panel), Flask-Limiter, PyJWT, bcrypt, Waitress, SQLite
- **Frontend:** React 18, TypeScript, Vite 5, React Router 6, Tailwind CSS 3, Zustand, DOMPurify (lab)
- **Bot:** Playwright (Chromium), requests, PyJWT, python-dotenv
- **Edge / ops:** Caddy 2, ngrok

## Features

### Panel

- Account sign-up, sign-in, and sign-out using the shared JWT cookie
- Challenge dashboard with category grouping, per-user progress, and solved state
- Flag submission with idempotent scoring, audit records, and a per-user rate limit
- Leaderboard ordered by total score, then earliest last solve, then username
- Migrations plus an idempotent `seed-challenges` command for the challenge catalogue

### Lab

- Social feed, post detail pages with comments, user profiles, and report submission
- Avatar uploads with magic-byte sniffing, a 2 MB size cap, randomized storage names, per-user upload credits, and authenticated serving
- Experimental upload surface, CDN widget host, and lab logs used by the challenge set
- Response Content-Security-Policy built from the configured `CDN_ORIGIN`
- Six seeded challenges across easy, medium, and hard categories:

| Challenge | Category | Points |
| --- | --- | --- |
| Cookie Monster | easy | 5 |
| Hidden in Plain Sight | easy | 5 |
| Local Storage Hunter | easy | 5 |
| Clobber Time | medium | 15 |
| Race the Upload | medium | 15 |
| The CSP Puzzle | hard | 40 |

Challenge copy and scoring live in `panel/backend/seed.py`.

### Admin review bot

- Polls the lab for queued reports using the shared `BOT_SECRET`
- Visits one URL at a time in a new browser context with a short-lived synthetic admin session
- Restricts visits to the configured lab host and scheme, rejects dot segments, enforces timeouts, and never logs session payloads or query strings
- Reports a terminal status back to the lab; a report can be claimed once

### Edge proxy

- `/` and `/assets/*` -> panel
- `/lab/*` -> lab, without stripping the `/lab` prefix
- `cdn.localhost:8080` -> only `/_cdn/*` from the lab, so widget code has a distinct origin
- `infra/start-ngrok.ps1` refreshes and starts an ngrok tunnel for the edge

## Repository structure

```text
gdg_ctf/
|-- panel/
|   |-- backend/          Flask API, auth, challenges, migrations, seed data
|   `-- frontend/         React/Vite participant app (port 5173)
|-- lab/
|   |-- backend/          Flask API, social feed, uploads, CSP, bot queue
|   `-- frontend/         React/Vite social lab (port 5174, base /lab/)
|-- bot/                  Playwright review worker
|-- infra/                Caddyfile, ngrok launcher, operational notes
`-- README.md
```

Each backend and frontend also has its own `.env.example`, `requirements.txt`, or `package.json`. Operational detail for the edge, public CDN hostname, Waitress, flag parity, and split-port development is in [`infra/README.md`](infra/README.md).

## Getting started

Prerequisites: Python 3, Node.js with npm, Caddy 2 on `PATH`, ngrok on `PATH`, and Playwright Chromium for the bot. Commands below use PowerShell.

### 1. Panel backend

```powershell
cd panel\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then edit secrets
.\venv\Scripts\flask.exe db upgrade
.\venv\Scripts\flask.exe seed-challenges
flask --app app run --port 5000
```

### 2. Lab backend

```powershell
cd lab\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then edit secrets
flask --app app run --port 5001
```

Health checks: `GET http://localhost:5000/healthz` and `GET http://localhost:5001/healthz` return `{"status":"ok"}`.

The lab schema has no migration history yet; its tables are created on boot in development. Reset lab data by stopping the lab, deleting `lab/backend/app.db`, and restarting. Uploaded files live in the gitignored `lab/backend/uploads/`.

### 3. Frontends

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

Vite proxies each app's API base to its Flask backend. The lab has no sign-in page; it redirects anonymous visitors to the panel's `/signin`.

### 4. Admin bot

```powershell
cd bot
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env   # edit .env, then:
python main.py
```

Run the bot from `bot/` so `python-dotenv` finds `bot/.env`. Configure `LAB_BASE_URL`, `BOT_SECRET`, `JWT_SECRET`, `ADMIN_USER_ID`, `ADMIN_USERNAME`, and `SESSION_COOKIE_NAME` as documented in [`infra/README.md`](infra/README.md).

### 5. Caddy edge and optional public tunnel

Start both backends and both frontends first, then:

```powershell
caddy run --config infra\Caddyfile
```

- `http://localhost:8080/` -> panel
- `http://localhost:8080/lab/` -> lab
- `http://localhost:8080/healthz` -> `{"status":"ok"}`

Expose the edge publicly with:

```powershell
powershell -ExecutionPolicy Bypass -File infra\start-ngrok.ps1
```

### Production build

```powershell
cd panel\frontend; npm run build
cd lab\frontend; npm run build
```

Run each Flask app with `FLASK_ENV=production` and `COOKIE_SECURE=true`; the catch-all route serves `frontend/dist` and falls back to `index.html`. Waitress commands and the full production environment checklist are in [`infra/README.md`](infra/README.md).

## Configuration

Copy the relevant `.env.example` files and replace every placeholder. Real `.env` files, databases, and uploads are gitignored.

| Variable | Scope | Purpose |
| --- | --- | --- |
| `FLASK_ENV` | panel + lab backend | `development` or `production` |
| `FLASK_SECRET_KEY` | panel + lab backend | Flask session signing key (may differ per app) |
| `JWT_SECRET` | panel + lab backend + bot | Shared HS256 signing key; must be identical everywhere it is used |
| `FLAG_SECRET` | panel + lab backend | HMAC key for per-user flag derivation; must be identical in both apps |
| `BOT_SECRET` | lab backend + bot | Shared worker secret (32+ characters); required in production |
| `JWT_EXPIRES_DAYS` | panel + lab backend | JWT lifetime in days (default `7`) |
| `DATABASE_URL` | panel + lab backend | SQLAlchemy URL; relative SQLite paths are anchored to each backend directory |
| `COOKIE_SECURE` | panel + lab backend | `true` behind HTTPS; production refuses to boot with `false` |
| `SESSION_COOKIE_NAME` | panel + lab backend + bot | Auth cookie name (default `gdg_ctf`) |
| `CDN_ORIGIN` | lab backend | Public origin for the widget host; must not have a path or trailing slash |
| `VITE_API_BASE` | each frontend | API prefix (`/api` for panel, `/lab/api` for lab) |
| `VITE_PANEL_ORIGIN` | lab frontend | Panel origin for split-port development; leave empty behind Caddy |
| `VITE_LAB_ORIGIN` | panel frontend | Lab origin for split-port development; leave empty behind Caddy |
| `VITE_CDN_ORIGIN` | lab frontend | Widget origin baked into the lab build; must match `CDN_ORIGIN` |

Generate strong secrets with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The panel and lab `JWT_SECRET` and `FLAG_SECRET` values must match. A mismatch in `FLAG_SECRET` lets both apps boot but makes derived flags diverge. Verify parity before an event:

```powershell
# from panel\backend
.\venv\Scripts\flask.exe flag-selfcheck

# from lab\backend, using the same user id printed by the panel command
.\venv\Scripts\flask.exe flag-selfcheck --user-id 1
```

Never commit `.env` files or real secrets.

## Security

The platform baseline and the deliberately vulnerable lab are separate concerns.

- **Authentication:** the panel issues an HS256 JWT in an HttpOnly, `SameSite=Lax`, `Path=/` cookie. The cookie is `Secure` when `COOKIE_SECURE=true`. Sign-out clears it. The lab verifies the token locally and does not query the panel database.
- **CSRF:** mutations require a session-bound CSRF token. A readable `csrf_token` cookie holds an HMAC of the JWT `jti` under `JWT_SECRET`, and every mutating request must send the matching `X-CSRF-Token` header. Sign-up and sign-in are exempt but rate-limited.
- **Passwords:** hashed with bcrypt; 8-72 bytes accepted; passwords and submitted flags are not logged in plaintext.
- **Rate limits:** sign-in is limited per IP and per identifier, sign-up is limited per IP, and flag submission is limited per user. Rate-limit counters are in-memory and therefore per Waitress process.
- **Responses:** authenticated and API responses send `Cache-Control: no-store`. Hidden non-production secrets are rejected at startup, and production refuses to boot with weak/missing secrets or `COOKIE_SECURE=false`.
- **Proxy handling:** both backends apply `ProxyFix` for exactly one trusted hop (Caddy), so the backends must stay bound to loopback.
- **Lab uploads:** acceptance and serving use magic-byte sniffing, randomized stored filenames, a 2 MB cap, authenticated access, `X-Content-Type-Options: nosniff`, and non-images served as attachments.
- **Lab CSP:** the lab attaches a policy based on `CDN_ORIGIN`, allowing scripts only from the lab origin and the configured widget origin. The panel does not set the same policy because the challenge design depends on the lab policy.
- **Admin bot:** runs out of process, is the only component that knows `BOT_SECRET`, uses a fresh browser context per visit, and only opens URLs on the configured lab host. It is not a sandbox for arbitrary untrusted software; run it in a disposable environment during events.

If you find a real vulnerability in the platform itself, report it privately to the maintainer rather than posting challenge solutions or exploitable details in a public issue.

## Disclaimer

This repository is an educational CTF event project. The `lab/` application intentionally contains vulnerable challenge surfaces, including client-side and browser-based weaknesses, so it must not be treated as a hardened social network or deployed as a general-purpose public service. Use it only in a controlled event environment with non-sensitive data and accounts. The author is not responsible for misuse, damage, or legal consequences resulting from deployment outside that context.

## License

Licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial use requires a separate license from the copyright holder. Bundled third-party dependencies remain under their respective licenses.
