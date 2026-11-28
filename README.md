# Glitter DevHub v0.3.0

Public multi-user developer platform. Python 3.11+, FastAPI, Uvicorn, Jinja2, SQLAlchemy 2.x, Alembic and MariaDB. The v0.2.0 milestone adds developer profiles, projects, shared catalogs and managed images.

## Setup

```bash
python3 -m venv venv
./venv/bin/python -m pip install -r requirements.txt
./venv/bin/alembic upgrade head
./venv/bin/python -m scripts.admin USERNAME EMAIL
./venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8008 --reload --proxy-headers --forwarded-allow-ips 127.0.0.1 --env-file /path/to/external/devhub.env
```

Production uses the existing systemd unit and external environment file. Do not run both servers on port 8008. `/healthz` checks process availability; `/readyz` checks database connectivity. Use the configured Host header for local probes.

```bash
curl -H 'Host: dev-hub.glitter.kr' http://127.0.0.1:8008/healthz
curl -H 'Host: dev-hub.glitter.kr' http://127.0.0.1:8008/readyz
```

## Scope

The active `app.main:app` serves the landing page, POST based locale and theme switches, health and readiness routes, shared favicon resources, authentication, account settings, developer and project directories, owner management and basic administration routes. Database-backed routes require the Alembic migrations before use. Registration remains closed until published policies and the required settings are provided. No schema changes occur at application startup.

The external environment file must provide `SECRET_KEY`, `DATABASE_URL` and existing settings. See `.env.example` for new optional variables. Set `POLICIES_READY=true`, `TERMS_VERSION`, `PRIVACY_VERSION` and `REGISTRATION_ENABLED=true` only after publication. Set SMTP variables before enabling email verification. `BASE_URL` must be the trusted HTTPS public URL. Use MariaDB with utf8mb4 and sufficient database privileges for Alembic. Review and back up the database before applying migration. The Nginx reverse proxy should preserve the trusted host and use the existing loopback Uvicorn binding; review duplicate security headers and proxy trust configuration without changing DSM-generated files.

For Alembic and the administrator CLI, load the external environment in the shell first: `set -a; . /path/to/external/devhub.env; set +a`. Then run `./venv/bin/alembic upgrade head` and `./venv/bin/python -m scripts.admin USERNAME EMAIL`. The CLI prompts for a password when creating a user; leave it blank to grant administrator to an existing account. These commands are operator actions and are not run automatically.

Language resources are in `app/lang`; the UI offers Korean, English, Japanese and Simplified Chinese. Theme choices are light, dark and system. Signed CSRF form tokens are bound to the current session cookie. Search indexing stays disabled unless `SEARCH_INDEX_ENABLED=true`. Manual browser checks are in [docs/manual-verification.md](docs/manual-verification.md). Current limitations are recorded in [SECURITY.md](SECURITY.md).

## Developer and project platform

Revision `0005_developer_project` adds developer profiles, links, categories, technologies, projects, join tables, gallery rows and media metadata. It follows `0004_theme_hue`. Apply it through the normal operator-controlled Alembic release procedure after a database backup; the application does not create tables or run migrations at startup. Fresh databases are affected by the existing `0001_foundation` migration's live metadata behavior, so the new revision checks for tables already created by that revision. Downgrading `0005` deletes all v0.2.0 developer, project and media metadata and should be treated as destructive. No migration was executed during this source change.

The public `/developers`, `/projects`, `/categories/{slug}` and `/technologies/{slug}` routes list active users' public content with stable pagination and basic filters. Private developer profiles are 404 to visitors. Public projects remain accessible when their owner's developer profile is private; only the existing public username and display name appear. Suspended accounts are excluded from public directories, details and media. Owners manage their profiles and projects under `/dashboard`; project creation starts private, publication is a separate POST, and owner ID is always taken from the authenticated session. A project slug is unique per owner and becomes immutable after first publication. Usernames are not currently editable; introducing username changes later will require URL redirects or another stable identifier strategy. Inactive categories and technologies remain visible on existing projects but cannot be newly assigned. Administrator content views are read-only; category and technology changes require `catalog.manage` in addition to `admin.access` and are recorded in the existing audit log.

Profile biography and website reuse `user_profiles`; `developer_profiles` stores only developer-specific fields and visibility. External links are stored separately and accept only validated HTTP or HTTPS URLs; the server does not fetch them. Project descriptions are plain text and rendered with HTML escaping. Initial categories and technologies are inserted by the migration only when their slugs are absent, so rerunning the logic does not overwrite administrator edits. Translated names for initial categories are in `app/lang/developer_project`; custom category names display as entered.

The pre-existing free-text `user_profiles.avatar` field is retained for data compatibility but is not trusted as a managed image reference. Public developer avatars use `developer_profiles.avatar_media_id`; any old avatar value requires an owner-controlled re-upload before it appears publicly. The source review did not identify a safe automatic migration for arbitrary legacy avatar URLs.

Set `MEDIA_STORAGE_DIR` to an operator-owned absolute directory outside the source tree and public static root. The application creates private subdirectories when uploading. The application process needs read/write access; other users must not be able to write to the storage directory. Configure the reverse proxy request body limit above the largest allowed upload plus multipart overhead. Application defaults are 5 MiB avatar, 10 MiB cover/gallery, 25 megapixels decoded, 10 gallery images, and 100 MiB stored media per user, including pending cleanup files. Uploaded JPEG, PNG and WebP files are size checked, decoded, oriented and re-encoded as WebP without metadata. Encoded files use random keys and are delivered through `/media/{id}` only after checking the owning resource's current visibility. All media responses use `private, no-store`, including public images, so a later visibility change is not held by a shared cache. Previously downloaded copies cannot be recalled.

Replacement stores the new file before changing the database reference. Removed files remain marked `pending_delete` until unlink succeeds. `./venv/bin/python -m scripts.media_cleanup` lists pending cleanup records; after review, `--apply` retries those records only. Run this as a separate operator action, never against production during a source update. Before deleting any unreferenced file found on disk, compare its random key with `media_assets.storage_key` in a backed-up database and inspect recent failed transactions; no bulk orphan deletion is automated. Database and filesystem updates are not atomic, so a failed database commit followed by a failed compensating unlink can leave an untracked file for manual review.
Because replacements temporarily keep both files, an upload may be refused near the user quota until old or pending media is cleaned up. Multipart parsing happens before application image validation; the reverse proxy request body limit is required to bound that earlier stage.

The v0.2.0 deployment required installing Pillow, setting the external media path and permissions, checking the proxy body limit, backing up the database and media directory, and applying revision `0005_developer_project`. The v0.3.0 source changes require revision `0006_discovery_social` before the social routes are used. The application default and `.env.example` are `0.3.0`; an existing external `APP_VERSION=0.2.0` overrides that default and must be updated by the operator during deployment. The footer and FastAPI metadata use the same setting. These commands and browser checks were not run by this source change. See [docs/manual-verification.md](docs/manual-verification.md) for the manual checklist.

## Adaptive Hue Theme System

Theme mode (`light`, `dark`, `system`) and hue are independent. The header palette popover and profile settings use the same 0–360 native range control. Changes preview immediately without navigation and save after the control changes; Reset to default removes the custom hue and restores the original brand palette across every layer. The initial slider position is 221°, derived from the existing light-theme accent `#245bd6`. An account or browser without a saved hue keeps the original brand colors.

Guests store normalized hue 0–359 in the existing style of year-long, HttpOnly, SameSite=Lax preference cookie (`devhub_hue`). Signed-in users store an optional integer in `user_profiles.theme_hue`; the account value takes priority over the cookie and is synchronized to it. Login restores the account value on another device. Profile Save does not write hue, so it cannot overwrite a newer slider change. Logout leaves the preference cookie, consistent with language and theme mode. Reset stores SQL `NULL` for members and removes the guest cookie. `POST /theme/hue` extends the existing theme route, requires CSRF, rejects invalid values, and responds with 204 to the same-origin JavaScript request.

`app/static/css/theme-hue.css` contains 360 precomputed sRGB palettes and is loaded after `app.css`. `node scripts/generate_theme_hues.mjs` regenerates it using Node built-ins only. The generator uses OKLCH lightness, chroma and hue with sRGB gamut fitting for canvas, surfaces, inputs, borders and state backgrounds. It computes relative luminance and checks selected accent text, neutral text and essential input borders against adjacent colors. Accent colors retain the existing hue-dependent contrast calculation. The generated hex colors are also the fallback for browsers without CSS OKLCH support; no runtime CSS color calculation is required.

Light mode keeps cards, header and overlays near white while tinting the canvas, inputs, borders and hover states. Dark mode tints canvas, header, sidebar, cards, raised panels, inputs and borders at different lightness levels. Shared tokens include `--color-bg`, `--color-surface`, `--color-surface-raised`, `--color-surface-sunken`, `--color-surface-overlay`, `--color-header`, `--color-sidebar`, `--color-footer`, `--color-input-bg`, `--color-input-border`, `--color-border`, `--color-border-strong`, `--color-divider`, `--color-text`, `--color-text-secondary`, `--color-text-muted`, `--color-primary`, `--color-primary-foreground`, `--color-primary-hover`, `--color-primary-active`, `--color-accent`, `--color-selected-bg`, `--color-selected-foreground`, `--color-focus`, `--color-table-header` and hover and selected row tokens. New UI components should consume these roles rather than calculate colors per page. The existing fixed status badge palettes and danger actions remain independent of hue, as do neutral text and media content. State cues also use text, icons or borders where present. Decorative surface separation is intentionally subtle; input borders and interactive outlines use stronger tokens. Browser review is still needed for all rendered text and non-text contrast, including composited overlays and disabled controls.

The stylesheet is a same-origin static asset. JavaScript changes only a validated `data-theme-hue` attribute; there are no inline styles, scripts, injected elements, CDN dependencies or CSP changes. Rendered HTML is marked `private, no-store` because it contains a CSRF token and may contain account preferences.

The client previews on `input`, waits 350 ms after `change`, then serializes writes so a later choice cannot be overwritten by an earlier response. A failed final write restores the last confirmed value and shows a translated error. Language navigation and profile submission wait for pending hue saves. No runtime palette calculation or CSS injection is used.

Revision `0004_theme_hue` adds a nullable integer to `user_profiles`; the hue enhancement itself added no further fields. v0.2.0 adds revision `0005_developer_project` for developer and project data. For an installation that has not applied the existing revisions, back up the database and apply them as a separate operator deployment action. No migration or service restart was run by this source change. Check palette, persistence, contrast and CSP manually using [docs/manual-verification.md](docs/manual-verification.md).

## Account and administration

Registration records policy version and consent time, uses Argon2id password hashes, and issues email verification tokens. Login uses database sessions shared by Uvicorn workers. Members can update their profile and password, request an email change, and revoke sessions. Administrators can search users, change account status and roles, and inspect audit events. The last active administrator and an administrator's own role are protected. The `developer` role is added by revision `0002_developer_role`; `0003_email_change` adds email change tokens. Run `./venv/bin/python -m scripts.cleanup` on an operator controlled schedule to remove old session, token and rate limit records. The cleanup command has not been run by this change.

The original `0001_foundation` revision uses live SQLAlchemy metadata rather than a frozen table definition. On a fresh database it may create tables introduced in later revisions; `0003_email_change` detects this case. Review the resulting schema and back up existing data before applying migrations. Do not downgrade revision 0002 on a database with developer assignments, because its downgrade removes those assignments.

## Deployment and security

Production configuration requires a random secret of at least 32 characters, HTTPS `BASE_URL`, disabled debug mode, MariaDB `DATABASE_URL`, and SMTP when verified registration is enabled. Use the existing Nginx and systemd configuration; keep Uvicorn on the established loopback port 8008 and configure trusted proxy IPs explicitly. Run multiple Uvicorn workers only after migration and manual browser verification. Serve static assets through the existing reverse proxy and keep the same host policy. Application shutdown disposes its database pool. Back up the database before migrations; test restore with an operator controlled copy. Source code and external environment files must be backed up separately.

The project is a modular monolith: `app/core` holds settings, models, media handling and security utilities; `app/modules` holds account, authentication, developer/project and discovery/social routes; `app/templates` and `app/static` hold the Jinja2 UI; `app/lang` holds translations. Releases and collaboration remain planned for later versions. The repository's existing license terms remain applicable; no new license is introduced here.

## Discovery and social deployment

Revision `0006_discovery_social` follows `0005_developer_project`. Back up MariaDB and apply `./venv/bin/alembic upgrade 0006_discovery_social` only in an operator-controlled deployment after loading the external environment. Do not downgrade this revision on a live service: downgrade deletes follow, like, bookmark and activity data. No migration, browser test, Python test or service restart was performed as part of this source update.

`/discover` searches public projects and developer profiles. `/projects` and `/developers` accept `q`, category or technology filters as applicable, `sort`, `page` and `size` (20 by default, at most 50). Technology selections use OR within the group; filter groups use AND. Search is SQL LIKE based, not a full-text index. Public relationship counts exclude inactive accounts and private profiles where applicable. Bookmarks are visible only to their owner. Project activity records are generated for publication and meaningful edits while public; project creation starts private in the existing workflow, so `project.created` is reserved for a future public creation path. The feed is server rendered and includes current public activity from followed public developers, including activity before the follow date. Counts are calculated from relationship tables without cached counters. The home page shows up to six latest public projects, six projects ordered by likes and six public developers. The shared back-to-top control appears after scrolling 200px and respects reduced-motion preferences.

The personal dashboard links to the activity feed, following and follower lists, liked projects and private bookmarks. Administrators with `social.read` can inspect relationship counts and activity, follow and like records; `social.manage` is required to remove follow or like records. Administrative removals are recorded in the audit log. No administrator bookmark record listing is provided. The interface is translated into Korean, English, Japanese and Simplified Chinese and retains the existing responsive layout and strict CSP.

The next planned milestone is v0.4.0 Release Management.

Release documentation records version numbers, release names and changes without release dates.

API documentation is disabled by default. Existing `API_DOCS_ENABLED`, `API_OPENAPI_ENABLED` and `API_REDOC_ENABLED` settings control custom documentation routes. Enabled Swagger and ReDoc HTML responses receive a separate generated documentation CSP; ordinary pages and documentation errors use the restrictive same-origin main CSP. HTTPS responses add `upgrade-insecure-requests`; local HTTP responses do not. OAuth2 Redirect is not registered. Do not enable documentation on the public service without an access-control review. Inspect the effective Nginx virtual host before launch: if the proxy adds another CSP, both policies apply and documentation assets may be blocked; duplicate HSTS values can also conflict.

Shared favicon files and machine-readable resources use the configured internal network and bot access policy. A blocked IP is denied first. An ordinary external browser receives a direct 404 for `/favicon.ico`, `/favicon.svg`, `/robots.txt`, `/sitemap.xml`, `/sitemap-content.xml`, and `/static/gimg/favicon/*`; the public HTML, CSS and JavaScript remain accessible. Missing static files also receive a direct 404. The shared favicon directory is mounted before `/static`. A project-owned manifest is served at the existing shared manifest URL only when the shared manifest does not exist. These restricted responses are never stored in shared caches. The dynamic `/sitemap-content.xml` contains only active public profiles and projects and active category and technology URLs; it is included in `/sitemap.xml` when that file is an index, or merged into its URL set. The existing sitemap access policy applies to both routes. External crawler discovery requires a separate operator review of that policy. See [SECURITY.md](SECURITY.md) and [docs/manual-verification.md](docs/manual-verification.md).

## Tests

```bash
./venv/bin/python -m pip install -r requirements-dev.txt
./venv/bin/python -m pytest -q
```
