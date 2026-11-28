# Changelog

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

The next planned milestone is v0.4.0 Release Management.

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
