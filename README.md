# Glitter DevHub v0.1.0

Public multi-user developer platform foundation. Python 3.11+, FastAPI, Uvicorn, Jinja2, SQLAlchemy 2.x, Alembic and MariaDB. Project and developer discovery remain planned for v0.2.0.

## Setup

```bash
python3 -m venv venv
./venv/bin/python -m pip install -r requirements.txt
./venv/bin/alembic upgrade head
./venv/bin/python -m scripts.admin USERNAME EMAIL
./venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8008 --reload --proxy-headers --forwarded-allow-ips 127.0.0.1 --env-file /volume1/hwi/config/env/dev-hub/.env
```

Production uses the existing systemd unit and external environment file. Do not run both servers on port 8008. `/healthz` checks process availability; `/readyz` checks database connectivity. Use the configured Host header for local probes.

```bash
curl -H 'Host: dev-hub.glitter.kr' http://127.0.0.1:8008/healthz
curl -H 'Host: dev-hub.glitter.kr' http://127.0.0.1:8008/readyz
```

## Scope

The active `app.main:app` serves the landing page, locale and theme switches, health and readiness routes, shared favicon resources, authentication, account settings and read-only administration routes. Account routes require the foundation Alembic migration before use. Registration remains closed until published policies and the required settings are provided. No schema changes occur at application startup.

The external environment file must provide `SECRET_KEY`, `DATABASE_URL` and existing settings. See `.env.example` for new optional variables. Set `POLICIES_READY=true`, `TERMS_VERSION`, `PRIVACY_VERSION` and `REGISTRATION_ENABLED=true` only after publication. Set SMTP variables before enabling email verification. `BASE_URL` must be the trusted HTTPS public URL. Use MariaDB with utf8mb4 and sufficient database privileges for Alembic. Review and back up the database before applying migration. The Nginx reverse proxy should preserve the trusted host and use the existing loopback Uvicorn binding; review duplicate security headers and proxy trust configuration without changing DSM-generated files.

For Alembic and the administrator CLI, load the external environment in the shell first: `set -a; . /volume1/hwi/config/env/dev-hub/.env; set +a`. Then run `./venv/bin/alembic upgrade head` and `./venv/bin/python -m scripts.admin USERNAME EMAIL`. The CLI prompts for a password when creating a user; leave it blank to grant administrator to an existing account. These commands are operator actions and are not run automatically.

Language resources are in `app/lang`; the UI offers Korean, English, Japanese and Simplified Chinese. Theme choices are light, dark and system. Search indexing stays disabled unless `SEARCH_INDEX_ENABLED=true`. Manual browser checks are in [docs/manual-verification.md](docs/manual-verification.md). Current limitations are recorded in [SECURITY.md](SECURITY.md).

API documentation is disabled by default. Existing `API_DOCS_ENABLED`, `API_OPENAPI_ENABLED` and `API_REDOC_ENABLED` settings control custom documentation routes. Enabled Swagger and ReDoc HTML responses receive a separate generated documentation CSP; ordinary pages and documentation errors use the restrictive same-origin main CSP. HTTPS responses add `upgrade-insecure-requests`; local HTTP responses do not. OAuth2 Redirect is not registered. Do not enable documentation on the public service without an access-control review. Inspect the effective Nginx virtual host before launch: if the proxy adds another CSP, both policies apply and documentation assets may be blocked; duplicate HSTS values can also conflict.

Shared favicon files and machine-readable resources use the configured internal network and bot access policy. A blocked IP is denied first. An ordinary external browser receives a direct 404 for `/favicon.ico`, `/favicon.svg`, `/robots.txt`, `/sitemap.xml`, and `/static/gimg/favicon/*`; the public HTML, CSS and JavaScript remain accessible. Missing static files also receive a direct 404. The shared favicon directory is mounted before `/static`. A project-owned manifest is served at the existing shared manifest URL only when the shared manifest does not exist. These restricted responses are never stored in shared caches. See [SECURITY.md](SECURITY.md) and [docs/manual-verification.md](docs/manual-verification.md).

## Tests

```bash
./venv/bin/python -m pip install -r requirements-dev.txt
./venv/bin/python -m pytest -q
```
