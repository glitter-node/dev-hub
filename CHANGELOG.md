# Changelog

The ten planned development milestones from v0.1.0 through v1.0.0 are complete. Future development focuses on production operation, maintenance, security updates and continuous improvement. The operator reports v1.0.0 browser validation 26/26 and operational validation 8/8 passed, revision `0015_production` applied, both security and production preflights passed, and approved three-policy version 1.0.0 publication configuration with matching SHA-256. External TLS/HSTS, SMTP delivery, legal review and backup restore require their own operator evidence; a passing preflight does not certify them. Production-setting startup logs were not provided. At the prior audit snapshot, local HEAD, `v1.0.0` and `rollback-v1.0.0` resolved to `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`; operator-provided evidence later confirmed the GitHub Release publication.

## Unreleased

- Confirmed the published GitHub Release for `v1.0.0` using operator-provided publication evidence and aligned active release documentation with the official production release.
- Corrected dependency documentation to reflect 14 exact direct dependency pins without claiming a complete transitive lock or deployed inventory.
- Distinguished the current API documentation security design from historical audit records and documented the unverified private vulnerability reporting configuration.
- Added repository-managed release notes and sustainable release management references for the official release and Unreleased maintenance source.
- Clarified responsible security disclosure and public-information redaction boundaries.
- Added the historical MIT license scope for project-owned source in public release tags without changing historical Git contents.
- Preserved third-party notices, member-content rights, historical audit evidence and unresolved operator-review statuses.

The source HEAD at the start of the original remediation was `4a3bfd0265a4b0126e9d06a433d7cad470da9136`, after the v1.0.0 tag. The prior consistency review used `473cf76557514cf8bfe2745d2a9b69b29c357585`; the current consistency review starts from `a6a0bc666a0fdcbf9d15434e9ace6a8b89872d7e` as its Reviewed Base. Earlier HEAD and pending-approval statements below retain their historical sequence; Source-3 approval and isolated Bootstrap acceptance are recorded in the Changed section.

### Added

- Added fresh-install-only SQLAlchemy/PyMySQL constraints for the approved Source-3 physical profile; existing `requirements.txt` changes present before this review were preserved.
- Added an immutable-candidate `0015_production` schema and seed snapshot, a dedicated empty-database bootstrap entry point and an injected-connection Alembic handoff. Manifest approval and isolated execution were recorded later in this Unreleased history.
- Added source-only bootstrap regression cases and BOOT-001–017 operator validation procedures; none were executed.
- Added an operator-invoked, read-only schema comparison source that requires an explicit private MariaDB URL file; execution remains pending.
- Added unexecuted pagination regression test source and operator browser recheck cases.
- Added Glitter.kr's standard MIT `LICENSE`, third-party license guidance, contribution guidance and a local dependency license inventory.

### Changed

- Connected primary actions and selected interaction states to the existing Hue palette while retaining neutral surfaces, soft elevation, semantic status colors and native form controls; browser validation remains pending.
- Aligned equal discovery and participation links on the home and service guide, localized optional participation messaging in four languages, and improved service guide spacing and policy readability without changing approved policy text.
- Added a common progressive Select interface for labeled single-select form controls, preserving native form values and fallback; multi-select and option groups remain native pending a separate accessible implementation.
- Aligned the policy panel with its reading width and allowed pagination, administrator role rows, and search action groups to wrap on narrow screens; existing policy text and form behavior remain unchanged.
- Refined the shared Hue dropdown with token-based Primary, Selected and Focus previews, a default-color swatch, and a separated reset action; preserved the existing Hue preference route, palette and cache policy.
- Localized both official slogans and Hue preview labels, removed duplicate catalog keys, preserved registration language for new profiles, localized authentication and account emails, temporary service errors, browser-facing 404 responses and unread counts, and formatted live message timestamps with the document locale.
- Separated the README's existing-installation Alembic upgrade path from the approved frozen-baseline fresh-install procedure and reconciled current versus historical approval language in installation, security, roadmap and audit documents. No production setting or database was changed.
- Recorded the approved Source-3 isolated Bootstrap and final RO verification (`0015_production`, 56 application tables, 375 columns, 118 exact system seeds); preserved separate production and browser validation gates.
- Aligned `social_activities` unique and foreign-key constraint names with the historical `0007` migration and issued unapproved baseline candidate `glitter-mariadb-0015-source-3`; retained Candidate v2 evidence as historical and kept bootstrap and release approval blocked.
- Reconciled 11 Model and Frozen Baseline physical column orders and eight MariaDB server defaults with SHA-256-verified installed-schema evidence; issued unapproved source-2 baseline identity and hashes. Prior Candidate checks remain historical, and fresh isolated validation is required before bootstrap or release approval.
- Separated structurally verified MariaDB FK supporting-index checks from informational historical index creation findings, while retaining strict missing/altered-index and cross-schema failures. Documented operator-reported 95/95 Candidate FK support and the pending independent existing-installation comparison; manifest approval and release remain blocked.
- Refined the Unreleased schema comparator's resolved auto-increment check, MariaDB 10.11 integer display-width and FK supporting-index structural rules; added candidate native-object and exact-seed reporting with separate release verification domains. Physical approval and release remain blocked pending operator rerun and independent evidence.
- Corrected the Unreleased MariaDB comparator's Boolean, default, CHECK, UNIQUE and index classification; added explicit read-only Candidate revision-table handling and shared fail-closed Bootstrap schema verification. The operator's original 81 difference groups remain pending rerun and physical approval.
- Tightened the Unreleased bootstrap's metadata-grant admission, session-lock ownership checks and post-stamp failure message; kept the canonical 0015 physical manifest unapproved.
- Distinguished comparator mismatch, incomplete coverage and execution failure exit states, and added an eight-stage isolated operator validation plan without running it.
- Extended the read-only schema comparator with baseline/model selection, required seed inventory and MariaDB native table reporting while retaining the existing model-mode command.
- Centralized page and page-size query validation while preserving each route's default-or-422 response policy, legacy six/eight-digit fallbacks on selected routes, and existing last-value behavior for duplicate parameters; rejected Unicode and oversized numeric input before conversion.
- Documented the current-metadata foundation migration's fresh-install failure risk and operator-controlled schema comparison gate without modifying applied revisions.
- Reviewed all 15 revisions for source-level bootstrap collisions and compared frozen-baseline and migration-handoff designs; new installation remains blocked pending operator approval and isolated proof.
- Hardened the unexecuted schema comparison source with an absolute owner-only URL file, symlink/descriptor checks, restricted MariaDB URL options, a read-only transaction and deterministic revision/schema reporting.
- Distinguished the released tag, committed Unreleased source, historical operator reports and unverified live deployment across current documentation.
- Unified member-facing account and public profile wording across Korean, English, Japanese and Simplified Chinese while retaining internal role and URL compatibility.
- Retained optional `/docs` and `/redoc` URLs as redirects to the access-controlled OpenAPI JSON; interactive viewers and their CDN resources are no longer served.
- Expanded source, route, schema, license and operator verification audit records without changing production data or applied migrations.
- Documented separate platform, schema, policy, API, user release and asset cache version responsibilities.
- Logged the configured application version after successful startup checks.

### Fixed

- Corrected the example application and policy versions and current release references in active documentation.
- Displayed the configured application version on the service status page.

### Security

- Preserved the earlier request-framing correction and recorded remaining proxy, privilege, authorization and supply-chain review requirements.
- Removed the separate documentation CSP exception and enforced the same-origin application policy on optional documentation responses.
- Checked moderation restrictions independently of ordinary hidden state in discussion, comment, report and notification paths; locked comment/discussion rows during state-changing operations that recheck those restrictions.
- Prevented a new follow relationship when either member has blocked the other, while retaining unfollow and existing relationship data.

## [1.0.0] - Production (development complete; operator validation reported passed)

- Explicit production launch gate, approved policy SHA-256 binding and fail-closed registration. Preserve policy, onboarding and feedback routes after beta.
- Localized service status and notice, maintenance 503/Retry-After and readiness revision check; read-only administrator production screen.
- Owner-scoped privacy requests, dedicated staff permissions, bounded intake, audited revision-checked processing and withdrawal.
- Explicit closed-request text retention tool (disabled by default), offline backup manifest verification, standard Uvicorn access query redaction and production preflight.
- Additive revision `0015_production`, four-language UI, operational runbook and manual validation checklist.
- The operator reports migration `0015_production` applied, browser checks 26/26 and operational checks 8/8 passed, both preflights passed, production configuration active, and policies approved. Production-setting server startup logs were not evidenced by this documentation update. The Git release tags were confirmed in a later audit; automated tests were not run for this update.

## [0.9.0] - Public Beta (release readiness completed)

- Optional onboarding, localized public beta guide, notice, policy links and keyboard skip link.
- Operator-approved four-language external policy publication and version/fingerprint-bound registration and member acceptance history.
- Private member feedback, withdrawal, bounded intake and cursor pagination; administrator review, response, dedicated permissions and stale edit protection.
- Additive revision `0014_public_beta`, read-only beta readiness checks and updated security preflight, implementation and operator validation documents.
- The operator reports DB Migration `0014_public_beta` applied and application startup passed. No new dependency or automatic telemetry was introduced.

### Validation

- Final implementation completed.
- Manual browser validation `VAL-001` through `VAL-022`: **22/22 Passed**.
- Operational validation `OPS-001` through `OPS-005`: **5/5 Passed**.
- Total validation: **27/27 Passed**.
- Service Policy Approval and Publication, Policy Integrity, Registration and Email Verification, Privacy and Access Control, Backup and Recovery, and Regression Validation passed.
- `COMMUNICATION_ENABLED=true`, `COLLABORATION_ENABLED=true`, `MODERATION_ENABLED=true`, `PUBLIC_BETA_ENABLED=true` and `BETA_FEEDBACK_ENABLED=true` are reported enabled.
- `APP_VERSION=0.9.0` application and restart success were not included in the operator confirmation and are not claimed here.
- `POLICIES_READY` and `REGISTRATION_ENABLED` were not included in the operator confirmation and are not claimed enabled. No independent legal review, security audit, accessibility certification or automated test result is inferred. Git commit, tag and push remain operator-controlled actions.

## [0.8.0] - Security & Performance (release readiness completed)

- Hardened authentication, session and token lifecycle, signed CSRF and local redirects; safe HTTPS Markdown links.
- Bounded HTTP bodies, password and image processing, file upload attempts, private stream delivery and static caching.
- Nine additive indexes in revision `0013_security_performance`, reduced repeated lookups, bounded DB pool settings and uncached pool-timeout response.
- Jittered resilient polling; read-only administrator security and worker metrics page in four locales.
- Read-only preflight, bounded expired-authentication cleanup and deployment/recovery documentation.
- The operator reports DB Migration `0013_security_performance` applied and application startup passed. No new external dependency or runtime service was introduced.

### Validation

- Final implementation completed.
- Manual browser validation `VAL-001` through `VAL-024`: **24/24 Passed**.
- Operational validation `OPS-001` through `OPS-005`: **5/5 Passed**.
- Total validation: **29/29 Passed**.
- Security validation, performance validation, backup and recovery validation, and regression validation passed.
- `COMMUNICATION_ENABLED=true`, `COLLABORATION_ENABLED=true` and `MODERATION_ENABLED=true` are reported enabled.
- `APP_VERSION=0.8.0` application and restart success were not included in the operator confirmation and are not claimed here.
- No performance measurement values, independent security audit result or automated test result is inferred. Git commit, tag and push remain operator-controlled actions.

## [0.7.0] - Administration & Moderation (release readiness completed)

- Human-reviewed reports for public developer profiles, projects, organizations and releases, plus existing Communication content; bounded selected evidence and a four-state case workflow.
- Explicit moderation RBAC, reversible public-content restrictions, protected owner-hidden state, warnings and account suspension/reinstatement, audit and personal history.
- Staff dashboard, search/filter/pagination, read-only external flags and audited database intake settings with a maximum of ten reports per member per hour.
- Additive revision `0012_administration_moderation`; four locales; test sources and manual browser validation procedures.
- Revision `0012_administration_moderation` is reported applied by the operator; no new dependencies or runtime services were introduced.

### Validation

- Final implementation completed and static syntax validation passed.
- Application startup passed.
- Manual browser validation `VAL-001` through `VAL-020`: **20/20 Passed**.
- Regression validation passed.
- `COMMUNICATION_ENABLED=true`, `COLLABORATION_ENABLED=true` and `MODERATION_ENABLED=true` are reported enabled.
- `APP_VERSION=0.7.0` application and restart success were not included in the operator confirmation and are not claimed here.
- Git commit, tag and push remain operator-controlled actions.

## [0.6.0] - Organization & Collaboration (release readiness completed)

- Organization profiles, invitations, member roles and teams; explicit organization-owned projects distinct from affiliation.
- Consent-based project ownership transfers preserve project IDs and URL namespaces; direct collaborator and team roles use shared server-side access checks across project, media, release and Communication paths.
- Invitation notifications, preferences, directory and member pagination, administrator-only organization audit history, and four-locale interfaces.
- Additive revision `0011_collaboration_finalize` extends the already-applied 0010 schema; existing revisions are unchanged. The operator reports the revision applied and application startup passed.

### Validation

- Final implementation completed and static syntax validation passed.
- Operator-reported manual browser validation passed for 14/14 cases.
- `APP_VERSION=0.6.0`, `COMMUNICATION_ENABLED=true` and `COLLABORATION_ENABLED=true` are applied in the operator environment.
- Release readiness is complete. Git commit, tag and push remain operator-controlled actions.

## [0.5.0] - Communication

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
