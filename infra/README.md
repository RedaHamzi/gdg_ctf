# Infrastructure

Everything needed to expose the two local apps through one public origin.

```
ngrok (HTTPS) -> Caddy :8080 -> panel :5000
                              -> lab   :5001   (/lab/*)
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
The lab backend has no tables or migrations in this phase.

## Notes

- `COOKIE_SECURE=true` must be set for both backends when serving over ngrok
  HTTPS, otherwise browsers will drop the session cookie on `https://`.
  Production now **refuses to boot** with `COOKIE_SECURE=false`.
- Caddy listens on plain HTTP `:8080`; ngrok terminates TLS. Do not expose
  `:5000`/`:5001` publicly.
- Caddy adds baseline security headers. CSP is deliberately left to the hard
  XSS challenge phase.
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
- `DATABASE_URL=sqlite:///./app.db` (relative SQLite paths are anchored to each
  backend directory, so the files are `panel/backend/app.db` and
  `lab/backend/app.db`)

Each app loads `backend/.env` when present; real process environment variables
take precedence. Never commit `.env` — only `.env.example`.

## Split-port frontend development

The lab has no signin page: `RequireAuth` sends anonymous visitors to the
panel's `/signin`. Behind Caddy both apps share one origin, so the redirect is
same-origin. When running the two Vite dev servers on separate ports, set the
panel origin in `lab/frontend/.env`:

```dotenv
VITE_PANEL_ORIGIN=http://localhost:5000
```

Leave `VITE_PANEL_ORIGIN` empty for Caddy/preview/production. Vite inlines the
value at dev-server start/build time, so restart Vite after changing it. The
variable controls both the anonymous signin redirect and the lab nav's
`Go to Submit →` link; cookies still require the panel and lab to share one
origin in production.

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
