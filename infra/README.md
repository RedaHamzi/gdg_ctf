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

## Notes

- `COOKIE_SECURE=true` must be set for both backends when serving over ngrok
  HTTPS, otherwise browsers will drop the session cookie on `https://`.
- Caddy listens on plain HTTP `:8080`; ngrok terminates TLS. Do not expose
  `:5000`/`:5001` publicly.
- Caddy adds baseline security headers. CSP is deliberately left to the hard
  XSS challenge phase.
- If ngrok shows 502, one of the backends is down or not listening on
  `127.0.0.1`. Check `/healthz` on the backend port first.
- `admin off` disables the Caddy admin API; use `caddy validate --config
  infra\Caddyfile` (or `caddy fmt`) instead of the live API.
