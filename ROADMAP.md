# Glitter DevHub Roadmap

The milestones follow [PHILOSOPHY.md](PHILOSOPHY.md). Each feature should help people create, learn, connect, and retain agency. Version names describe planned scope, not a guarantee that future features are already implemented.

`v1.0.0 — Production` is the official stable release at `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`. Operator-provided evidence confirms its GitHub Release publication on 2026-12-03 KST. The current `main` branch is Unreleased maintenance source after that tag; see the [release notes index](docs/releases/README.md), [versioning policy](docs/versioning-policy.md) and [CHANGELOG](CHANGELOG.md). No future application version is assigned by this documentation update.

| Version | Release Name | Human-centered Goal | Status |
| --- | --- | --- | --- |
| v0.1.0 | Platform Foundation | A place for everyone | Completed |
| v0.2.0 | Developer & Project | Express yourself and create | Completed |
| v0.3.0 | Discovery & Social | Discover and connect | Completed |
| v0.4.0 | Release Management | Create and share | Completed |
| v0.5.0 | Communication | Connect and learn | Completed |
| v0.6.0 | Organization & Collaboration | Build together | Release readiness completed; operator validation passed |
| v0.7.0 | Administration & Moderation | Respect each other | Release readiness completed; operator validation passed |
| v0.8.0 | Security & Performance | Develop with confidence | Release readiness completed; operator validation passed |
| v0.9.0 | Public Beta | Open to everyone | Release readiness completed; operator validation passed |
| v1.0.0 | Production | Develop with passion and grow together | Released; operator validation reported passed |

All ten planned development milestones, v0.1.0 through v1.0.0, are complete. The `v1.0.0` and `rollback-v1.0.0` Git tags both resolve to `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`. Milestones v0.6.0 through v0.9.0 were incorporated into v1.0.0 without separate Git release tags. Further work moves to production service operation, maintenance, security updates, accessibility and continuous improvement.

Unreleased maintenance after that tag includes an approved Source-3 fresh-install baseline and an operator-validated isolated Bootstrap at `0015_production`. This does not change the official release or establish that the current source is deployed. Application startup, browser, storage, recovery and current production operations remain separate operator validations.

Before scoping a later version, read the philosophy, validate value for creators and visitors, protect privacy and independent participation, and document the operational cost. Keep basic safety and authorization in each milestone rather than deferring them to a later security release.

## v0.6.0 Organization & Collaboration

The milestone provides organizations, consent-based ownership transfer, teams, direct and team project grants, private collaboration access, invitation notifications, organization activity and member pagination while preserving project URLs, ownership boundaries and private storage controls. The operator reports revision `0011_collaboration_finalize` applied, `COMMUNICATION_ENABLED=true`, `COLLABORATION_ENABLED=true`, `APP_VERSION=0.6.0`, application startup passed, and all 14 manual browser validation cases passed.

See [implementation scope](docs/collaboration.md), [implementation report](docs/v0.6.0-implementation-report.md) and [manual validation](docs/v0.6.0-manual-browser-validation.md). The next development milestone is **v0.7.0 — Administration & Moderation**.


## v0.7.0 Administration & Moderation

Human-reviewed reporting, separate moderator and administrator permissions, reversible content restrictions, account actions, audit history, member-facing report status and bounded reporting policy are implemented. The operator reports revision `0012_administration_moderation` applied, application startup passed, `VAL-001` through `VAL-020` passed 20/20, regression validation passed, and Communication, Collaboration and Moderation enabled. `APP_VERSION=0.7.0` application and restart success were not included in the operator confirmation and remain unconfirmed. See [scope](docs/moderation.md), [implementation report](docs/v0.7.0-implementation-report.md) and [manual validation](docs/v0.7.0-manual-browser-validation.md). The next development milestone is **v0.8.0 — Security & Performance**.

## v0.8.0 Security & Performance

Authentication, sessions, token replay controls, request/file limits, safe redirects and Markdown, DB indexes and pool behavior, polling, worker-local metrics and maintenance tools are implemented. The operator reports revision `0013_security_performance` applied, application startup passed, total validation 29/29 passed, security/performance/backup-recovery/regression validation passed, and the three prior feature gates enabled. `APP_VERSION=0.8.0` application and restart success were not included in the operator confirmation and remain unconfirmed. See [scope](docs/security-performance.md), [implementation report](docs/v0.8.0-implementation-report.md) and [manual validation](docs/v0.8.0-manual-browser-validation.md). The next development milestone is **v0.9.0 — Public Beta**.

## v0.9.0 Public Beta

Optional onboarding, public guidance, operator-approved versioned policies and consent history, private feedback, dedicated staff review permissions, and readiness checks are implemented. The operator reports revision `0014_public_beta` applied, application startup passed, total validation 27/27 passed, service policy publication, policy integrity, registration/email verification, privacy/access control, backup/recovery and regression validation passed, and the four current feature gates enabled. `POLICIES_READY` and `REGISTRATION_ENABLED` were not included in the operator confirmation and remain unconfirmed. `APP_VERSION=0.9.0` application and restart success were not included in the confirmation. See [scope](docs/public-beta.md), [implementation report](docs/v0.9.0-implementation-report.md) and [validation](docs/v0.9.0-manual-browser-validation.md). The next and final development milestone is **v1.0.0 — Production**.

## v1.0.0 Production

The final planned milestone adds explicit production readiness, pinned approved policy bytes, localized service notices/status and maintenance, privacy request workflow, operator-controlled retention and backup verification, and operational runbooks without expanding external dependencies. The operator reports revision `0015_production` applied, 26/26 browser checks passed, 8/8 operational checks passed, security and production preflights passed, and the approved production configuration active. The production startup log was not supplied with this confirmation. See [design](docs/production.md), [runbook](docs/production-operations.md), [report](docs/v1.0.0-implementation-report.md) and [checklist](docs/v1.0.0-manual-browser-validation.md). Continuing maintenance, accessibility, security and service improvements remain necessary after 1.0.0; no next numbered milestone is presumed.
