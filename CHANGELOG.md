# Changelog

## [0.5.0] - Communication (development, not released)

### Added

- Communication models and revisions `0008_communication` and `0009_communication_schema_sync`; project discussions and comments, release comments, direct messaging, notification center, preferences, blocking, reporting, and same-origin polling source.
- Bounded release follower notification jobs and manual administrator batch continuation.
- Project communication controls, limited administrator report detail, and four-locale Communication interfaces.

### Changed

- Development-target configuration for Communication, disabled by default.
- Existing follow and release publication transactions create eligible notifications while Communication is enabled.
- Communication Settings now displays translated save, block, unblock, and report feedback. Administrator report and release notification job lists have pagination; discussion bodies use the existing escaped limited Markdown renderer.

### Verification

- REG-001 homepage recovery was reported as passed by the administrator in a real browser for that recheck only. The current Communication source changes have not been browser validated.

### Validation

- Python tests and browser validation: Not Executed. The administrator reports revision 0009 applied; this source task did not inspect the live schema or run a migration. Release finalization: pending.
- DB-001 remains open after the earlier operator-observed HTTP 500 on `/communication/unread`; a real-browser recheck is required. UI-005 has a source correction and remains pending manual validation. UI-003 and UI-004 also remain pending manual validation.

## [0.4.0] - Release Management

### Added

- Project-scoped releases with semantic versions, draft, published and archived states, notes, changelog entries, hosted files and optional HTTPS links.
- Owner release dashboard, public release history, project detail highlights, administrator release restrictions, and release publication activity.
- Private release storage with SHA-256 metadata, approved download request and external click counters, and revision `0007_release_management`.
- Korean, English, Japanese and Simplified Chinese release interface resources and human-centered project philosophy documents.

### Changed

- Release documentation and roadmap now record v0.4.0 as completed and v0.5.0 Communication as the next planned milestone.

### Fixed

- Explicit release state-transition routes prevent the changelog POST from being intercepted; failed POST requests remain on a local 404 response.

### Security

- SEC-001 was corrected by using explicit same-origin release transition routes and keeping failed POST 404 responses local, without weakening CSRF or CSP protections.

### Validation

- Static source review completed for the v0.4.0 release scope. Operator-reported browser results are recorded in the v0.4.0 checklist. The overall release status is **Release Accepted by Operator**; items not executed are not recorded as passed.

## [0.3.0] - Discovery & Social

### Added

- Public discovery search and expanded project and developer filters, sorting and pagination.
- Developer follows, project likes and private bookmarks with personal lists and a public activity feed.
- Social relationship administration, dedicated permissions and revision `0006_discovery_social`.
- Home discovery sections and a shared back-to-top control.

### Changed

- Public project and developer pages show social counts and relationship controls.
- Project publication and meaningful public edits record activity in the same transaction.
- Expanded localization and responsive discovery, dashboard and administration layouts.

The next planned milestone after v0.4.0 is v0.5.0 Communication.

## [0.2.0]

### Added

- Public and private developer profiles, external links, technology assignments, public directories and owner previews.
- Owner-scoped project CRUD, visibility and development status, categories, technologies, public details and dashboard counts.
- Managed WebP avatars, covers and galleries with authorization, quotas, reordering and pending deletion cleanup.
- Administrator read-only content views and RBAC-protected category and technology management.
- Revision `0005_developer_project`, initial catalogs and translated v0.2.0 interface resources.

### Verification

- Source review only. Python, Playwright, browser and live endpoint tests, migration execution and deployment remain pending.

### Fixed

- Stabilized authenticated user profile loading across login, shared rendering and administrator views to prevent detached ORM relationship access after session boundaries.

## [0.1.0]

### Added

- Developer role migration and one-time email change token migration.
- Administrator user search, status changes, role assignment and revocation, database counts, and audit entries.
- Email change verification and expired authentication record cleanup command.
- Account dashboard details, About page, and translated form labels.
- Administrator CLI input and duplicate account validation.

### Changed

- Refined account and administration pages with a shared administrator sidebar, real data tables, role details, account cards, and browser timezone display.
- Unified the shared header, navigation, preference menus, local SVG icons, component styles, and light/dark/system design tokens.
- Unified the landing page with the shared account layout and locale selection.
- Changed language and theme controls to CSRF protected POST requests and persisted signed-in preferences.
- Validated production settings for debug mode, HTTPS, secret strength and SMTP requirements.

### Fixed

- Rotated the browser session on login and protected the last active administrator.

### Security

- Signed CSRF tokens with the application secret and bound them to the current session cookie.
- Added Origin and Fetch Metadata checks to state changing forms.
- Limited email header input and removed exception details from mail delivery logs.
