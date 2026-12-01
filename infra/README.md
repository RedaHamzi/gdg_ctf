# Infrastructure

Everything needed to expose the two local apps through one public origin.

```
ngrok (HTTPS) -> Caddy :8080 -> panel :5000
                              -> lab   :5001   (/lab/*)
                              -> lab   :5001   (cdn.* /_cdn/*)
```

## Prerequisites

- [Caddy 2](https://caddyserver.com/docs/install) on `PATH`.
- [ngrok](https://ngrok.com/download) on `PATH`, with an authtoken:
  `ngrok config add-authtoken <token>`.

## Run

Start both backends (see the root README), then:

```powershell
caddy run --config infra\Caddyfile
```

Verify locally:

- <http://localhost:8080/> → panel
- <http://localhost:8080/lab/> → lab
- <http://localhost:8080/healthz> → `{"status":"ok"}`
- <http://cdn.localhost:8080/_cdn/widget.js> → widget bootstrap
- <http://localhost:8080/_cdn/widget.js> → 404 from the panel (the widget
  host is a separate origin on purpose)

Expose it:

```powershell
powershell -ExecutionPolicy Bypass -File infra\start-ngrok.ps1
```

Use a reserved domain if available:

```powershell
.\infra\start-ngrok.ps1 -Domain your-domain.ngrok.app
```

## Routing

- `/lab/*` is proxied **without** stripping the prefix. The lab Flask app owns
  `/lab/`, `/lab/assets/*`, and future `/lab/api/*` routes, matching the Vite
  `base: '/lab/'` build.
- Everything else goes to the panel, which owns `/`, `/assets/*`, `/healthz`,
  and future `/api/*` routes.
- No CORS middleware exists. Both frontends call their own origin, so cookies
  remain first-party.
- `cdn.localhost:8080` is a second site block that serves only `/_cdn/*` from
  the lab. It exists so widget code has a distinct origin from the app; do not
  proxy the rest of the lab there.

## Pre-event database reset (Phase 2 schema)

Phase 1 data is throwaway development data. Before the event, rebuild the
panel database from the committed migration history:

```powershell
cd panel\backend
Remove-Item app.db -Force
.\venv\Scripts\flask.exe db upgrade
.\venv\Scripts\flask.exe seed-challenges
```

`flask db upgrade` is idempotent (a second run is a no-op), and
`flask seed-challenges` upserts by `slug`, so re-running it never creates
duplicates. Production must always run `flask db upgrade`; `db.create_all()` is
a development bootstrap only and is skipped as soon as `migrations/` exists.
The lab backend now has its own SQLite schema (posts, comments, reports,
avatar uploads, upload credits). It has **no migration history** yet: in
development the tables are created with `db.create_all()` on boot. Delete
`lab\backend\app.db` and restart to reset the lab. See below.

## Lab app data and uploads (Phase 3)

The lab deliberately has **no users table**: identity comes from JWT claims only,
and every query stays inside `lab\backend\app.db`.

- Tables are created with `db.create_all()` in development only. There is no
  migration history for the lab yet, so a schema change means deleting the
  database.
- **Pre-event lab reset:** stop the lab backend, delete `lab\backend\app.db`,
  then restart. Tables are recreated on boot and all posts/comments/reports/
  uploads metadata are gone.
- Avatars are stored in `lab\backend\uploads/` (gitignored, created on boot).
  Names are random (`secrets.token_urlsafe(24)` + a sniffed extension); the
  client filename is kept only as display metadata.
- Accepted uploads: PNG, JPEG, GIF, WebP, and UTF-8 text, capped at 2 MB.
  Acceptance and serving use magic-byte sniffing, never the submitted
  `Content-Type` or extension. Only images are served `inline`; everything else
  is an `attachment`, always with `X-Content-Type-Options: nosniff`.
- Each user starts with 5 upload credits (`upload_credits`). Phase 3 decrements
  the row atomically; the full reset/race behaviour lands in Phase 5.
- `/lab/uploads/<filename>` requires a valid JWT, like the rest of the lab.

## Widget host (Phase 7)

`cdn.localhost` resolves to loopback in Chromium and Firefox by design, so no
hosts entry is normally needed. If <http://cdn.localhost:8080/_cdn/widget.js>
does not load, add this line to `C:\Windows\System32\drivers\etc\hosts` as
Administrator:

```
127.0.0.1 cdn.localhost
```

The lab puts its configured origin in the response policy (`CDN_ORIGIN`, default
`http://cdn.localhost:8080`), and the lab SPA bakes `VITE_CDN_ORIGIN` into a
`<meta name="cdn-origin">` tag at build time. Both must name the same origin, or
the browser will refuse to load the widget.

### Public hostnames (event day)

A public deployment needs **two** browser-facing origins. Add the public CDN
name to the second site block, for example:

```caddyfile
http://cdn.localhost:8080, http://cdn.example.com:8080 {
	...
}
```

The explicit `http://` scheme is required: a hostname-only site address makes
Caddy infer TLS, which breaks the plain-HTTP reverse proxy behind the tunnel.

Then set, in the lab and at the lab frontend build:

```dotenv
CDN_ORIGIN=https://cdn.example.com
VITE_CDN_ORIGIN=https://cdn.example.com
```

Use the exact browser-facing scheme/host/port; no trailing slash or path. A
Cloudflare Tunnel can publish several hostnames for one tunnel — point both
`app.example.com` and `cdn.example.com` at `http://localhost:8080`. ngrok's free
plan allows a single endpoint, so two hostnames normally require a paid plan.
Without a separate public widget origin the widget cannot be loaded by remote
players.

## Admin review bot (Phase 7)

`bot/main.py` is a separate polling worker. It claims one queued report at a
time from `GET /lab/api/bot/next-visit` using the shared `X-Bot-Secret`, opens
the URL in a fresh headless Chromium context, installs the synthetic admin
session, waits three seconds, and posts the terminal status back. It never opens
a URL outside the loopback/lab host allowlist, enforces the configured lab
scheme and port, rejects dot segments, installs the admin cookie for the
visit URL's own origin (so `localhost` and `127.0.0.1` both work), never reuses
a browser context between visits, and never logs the session payload.

```powershell
cd bot
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
# edit .env, then:
python main.py
```

Run it from `bot/` so `python-dotenv` finds `bot/.env`. Environment:

| Variable | Purpose |
| --- | --- |
| `LAB_BASE_URL` | Origin the worker browses (`http://localhost:8080` behind Caddy). |
| `BOT_SECRET` | **Must equal** the lab's `BOT_SECRET` (32+ chars). Missing/wrong secret makes `/lab/api/bot/*` answer 404. |
| `JWT_SECRET` | **Must equal** the panel/lab `JWT_SECRET`; the worker mints its own short-lived admin JWT. |
| `ADMIN_USER_ID` | Positive panel user id placed in the JWT `sub` (use the dedicated admin account). |
| `ADMIN_USERNAME` | JWT `username` claim; must match `[a-z0-9_]{3,20}` (default `admin`). |
| `SESSION_COOKIE_NAME` | Must match the lab's cookie name (default `gdg_ctf`). |
| `BOT_POLL_INTERVAL` | Idle poll interval in seconds (default 2). |
| `BOT_VISIT_TIMEOUT_MS` | Navigation timeout per visit (default 15000). |

Operational notes:

- The worker is the only component that knows `BOT_SECRET`; it is never sent to
  a browser.
- One worker is enough. Several may run: the queue claim is an atomic
  conditional `UPDATE`, so no report is visited twice.
- If the process is killed after claiming a visit, that row stays
  `in_progress`. Reset it with
  `UPDATE bot_visits SET status='pending' WHERE status='in_progress';` (SQLite)
  before restarting, or submit a new report.
- The bot uses the same `CDN_ORIGIN` as the lab: for public deployments it must
  be able to resolve and reach the public widget hostname.
- Logs contain visit ids and terminal statuses only; the session payload and URL
  query string are never printed.

## Notes

- `COOKIE_SECURE=true` must be set for both backends when serving over ngrok
  HTTPS, otherwise browsers will drop the session cookie on `https://`.
  Production now **refuses to boot** with `COOKIE_SECURE=false`.
- Caddy listens on plain HTTP `:8080`; ngrok terminates TLS. Do not expose
  `:5000`/`:5001` publicly.
- Caddy adds baseline security headers. The lab also sets its own source policy
  on every response (`lab/backend/csp.py`); the panel deliberately does not.
- If ngrok shows 502, one of the backends is down or not listening on
  `127.0.0.1`. Check `/healthz` on the backend port first.
- `admin off` disables the Caddy admin API; use `caddy validate --config
  infra\Caddyfile` (or `caddy fmt`) instead of the live API.

## Production WSGI (Waitress)

`flask run` is development-only. Both backends ship Waitress:

```powershell
# panel (from panel\backend)
.\venv\Scripts\waitress-serve.exe --listen=127.0.0.1:5000 app:app

# lab (from lab\backend)
.\venv\Scripts\waitress-serve.exe --listen=127.0.0.1:5001 app:app
```

`python -m waitress --listen=127.0.0.1:5000 app:app` is equivalent.

Production environment (both apps):

- `FLASK_ENV=production`
- `COOKIE_SECURE=true` (required; the app refuses to start otherwise)
- `FLASK_SECRET_KEY`, `JWT_SECRET`, `FLAG_SECRET` set to strong random values
- `JWT_SECRET` **must be identical** on panel and lab: the lab verifies
  panel-issued JWTs locally and never queries the panel database
- `JWT_EXPIRES_DAYS=7` (panel issues, lab honours `exp`)
- `CDN_ORIGIN=https://<public-widget-host>` (exact browser-facing origin)
- `BOT_SECRET` (32+ chars, **must equal** the bot's `BOT_SECRET`; the lab
  refuses to boot in production without it)
- `DATABASE_URL=sqlite:///./app.db` (relative SQLite paths are anchored to each
  backend directory, so the files are `panel/backend/app.db` and
  `lab/backend/app.db`)

Each app loads `backend/.env` when present; real process environment variables
take precedence. Never commit `.env` — only `.env.example`.

## Secrets

| Variable | Requirement | Purpose |
| --- | --- | --- |
| `JWT_SECRET` | **Must be identical** across panel and lab. | Signs panel-issued JWTs; the lab verifies them locally. Also keys the session-bound CSRF token. |
| `FLAG_SECRET` | **Must be identical** across panel and lab. | HMAC key for per-user flag derivation. If it differs, the two apps compute different flags. |
| `FLASK_SECRET_KEY` | Per-app; **may differ** between panel and lab. | Flask session signing key. |
| `BOT_SECRET` | **Must be identical** across lab and bot; 32+ chars, required in production. | Authenticates the out-of-process review worker. |

Common failure mode: swapping `FLAG_SECRET` and `FLASK_SECRET_KEY` between the
two apps. Both boot successfully, but flags diverge silently. Run
`flask flag-selfcheck` on both apps before the event (see below).

Every app fails closed at startup if `FLAG_SECRET` is missing or shorter than
24 characters, and logs `FLAG_SECRET loaded (len=NN)` without printing the
value.

## Verifying flag parity

The diagnostic command prints, for each challenge slug, the user id and the
first six hex characters of the derived flag body — never the full flag or the
secret. The panel uses the first user in its database; the lab takes an explicit
user id because it has no users table.

```powershell
# panel (from panel\backend)
.\venv\Scripts\flask.exe flag-selfcheck

# lab (from lab\backend)
.\venv\Scripts\flask.exe flag-selfcheck --user-id 1
```

Run the lab command with the same user id the panel printed. When both apps
share `FLAG_SECRET`, the six prefixes match exactly.

## Split-port frontend development

The lab has no signin page: `RequireAuth` sends anonymous visitors to the
panel's `/signin`. Behind Caddy both apps share one origin, so the redirect is
same-origin. Each frontend also needs to know the other app's origin when the
two Vite dev servers run on separate ports:

| Mode | panel `.env` | lab `.env` |
| --- | --- | --- |
| Caddy same-origin (production & normal dev) | leave both empty | leave both empty |
| Split-port dev (Vite :5173 + :5174) | `VITE_LAB_ORIGIN=http://localhost:5174` | `VITE_PANEL_ORIGIN=http://localhost:5173` |

The split-port row points at the **Vite** servers (:5174 / :5173), because the
dev workflow opens the Vite origins. If you serve built `dist` bundles through
Flask instead of Vite, use `:5001` / `:5000` as the origins.

```dotenv
# panel/frontend/.env (split-port)
VITE_LAB_ORIGIN=http://localhost:5174

# lab/frontend/.env (split-port)
VITE_PANEL_ORIGIN=http://localhost:5173
```

The link code is origin-agnostic; the only requirement is that each browser
session can reach the origin named in the variable.

Leave both variables empty for Caddy/preview/production. Vite inlines the
values at dev-server start/build time, so restart Vite after changing them.
`VITE_LAB_ORIGIN` controls the panel nav's `Go to Lab →` link;
`VITE_PANEL_ORIGIN` controls the lab's anonymous signin redirect, its sign-out
redirect, and the lab nav's `Go to Submit →` link. Cookies still require the
panel and lab to share one origin in production.

## Auth cookie scope

- The panel is the only auth authority (signup/signin/signout).
- `gdg_ctf` is an HttpOnly HS256 JWT cookie with `Path=/`, `SameSite=Lax`, and
  `Secure` when `COOKIE_SECURE=true`. Because it is scoped to `/`, the browser
  sends it to `/lab/api/*` on the same origin.
- `csrf_token` is a readable (non-HttpOnly) cookie, also `Path=/`. Its value is
  `hex(hmac_sha256(JWT_SECRET, "csrf:" + jti))[:32]`, bound to the `jti` of the
  current JWT. Every mutating request must send `X-CSRF-Token`; the app rejects
  a missing/invalid session with 401 and a missing/mismatched token (header or
  cookie) with 403.
- Rate limits are in-memory and therefore per Waitress process. Run a single
  process per app (as above) for the event, or introduce shared storage before
  scaling out.
- Both backends apply `ProxyFix` for exactly one trusted hop (Caddy), so
  `X-Forwarded-For` supplies the real client IP for rate limiting. Keep
  `:5000`/`:5001` bound to loopback; if they become directly reachable, clients
  could spoof their IP.
