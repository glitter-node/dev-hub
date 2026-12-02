# Administration & Moderation (v0.7.0)

> This design preserves the v0.7.0 milestone and its operator-reported results. Moderation is implemented in source; the current live service and later Unreleased changes are Not Verified here. Fresh installations require the separate [migration reproducibility review](audit/database-schema-review.md).

**Respect each other.** Glitter DevHub is For Everyone Who Develops. A report is a request for human review, not evidence of guilt or a popularity ranking. Decisions are explicit, reasoned, reversible where applicable and auditable. Owners retain ownership and legitimate private access; moderation does not silently change visibility preferences or team grants.

## Roles and boundaries

| Permission | Default roles | Purpose |
| --- | --- | --- |
| moderation.read | moderator, administrator | View the queue and limited report evidence |
| moderation.manage | moderator, administrator | Move a report through the review workflow |
| moderation.enforce | administrator | Issue warnings, restrict or restore content, inspect enforcement history |
| moderation.settings | administrator | Inspect non-secret external flags and manage the database reporting policy |

Moderators do not acquire `admin.access`, `users.manage`, `content.read`, `release.manage`, or `audit.read` through revision 0012. The legacy administrator report interface still requires explicit moderation read permission when the new interface is disabled. Release notification jobs require administrator access and `release.manage`. Account enforcement additionally requires `admin.access` and `users.manage`. Existing role, catalog, social, release and audit paths remain in place. Administrator home data is filtered by its existing read permissions.

## Report handling

An active signed-in user may report an accessible discussion, reply, comment or direct message through existing Communication routes. When Moderation is enabled, public developer profiles, projects, organizations and published/archived public releases are also reportable. Public targets must pass their current visibility policy; private communication reports require existing access or conversation participation. Self-reports, duplicate reports, invalid target types and invalid input are rejected. There is a bounded, MariaDB-backed per-member report quota. The review queue can be filtered by status and target and is paginated.

A report has states `received`, `in_review`, `resolved`, `dismissed`. The initial state can enter review. Review can be returned to received, resolved or dismissed. A resolved or dismissed case may be reopened into review. A reason is required for every transition; the last reviewer and time are stored. Report changes acquire a row lock. A reviewer cannot change a case they reported or a case about their own content when the subject is known. Administrators can enforce a decision in an open review, including warnings and content restrictions; direct messages cannot be hidden or deleted by a report action.

Only the submitted report and a bounded snapshot of the selected content are visible to authorized reviewers. Message evidence is the existing single reported message snapshot, not a conversation, and is not duplicated into the new snapshot field. Existing report records are preserved; older reports may lack a non-message snapshot or stored subject. No staff conversation browser, export or unrelated private content access is added. Review history does not expose the reporter to the affected user. The submit form explains the evidence boundary.

## Enforcement

- Developer profile, project and organization holds are separate from creator-selected visibility. They are applied to public queries, direct access and related media/notification paths. Existing owners and authorized collaborators retain their permitted private management access. An organization hold hides its public profile and public organization label, not independently public projects; project holds are separate decisions.
- Release restrictions reuse the existing release flag and download/external-link authorization. Existing asset restriction paths remain available to release administrators. Existing administrative release and asset restriction changes are also recorded in the moderation history when the feature is enabled.
- Discussion and comment restrictions preserve the previous owner-hidden state. Owners cannot undo an administrator hold using the existing hide/show endpoints. A restore reinstates the previous hidden state, not necessarily public visibility. A restricted discussion is not readable through its direct thread page and cannot receive replies. Restricted comments/replies display the existing hidden placeholder.
- Account warnings and suspension/reinstatement are explicit actions. Suspension revokes sessions; the last active administrator and self-suspension protections remain. The older account status route requires a reason when Moderation is enabled and records changes in the same history.
- Actions are recorded in `moderation_actions` and a corresponding `audit_logs` entry. The user-facing history exposes only actions whose subject is the current member and never the reporter or internal case notes. Enforcement reasons are user-facing and must not contain reporter identities, unrelated private information or credentials. Internal workflow reasons remain staff-only.

## Operational settings

`MODERATION_ENABLED=false` is the default. External `COMMUNICATION_ENABLED` and `CONTENT_REPORTING_ENABLED` gates remain authoritative for submissions. External operational flags are displayed read-only, without environment values that contain secrets. An administrator with `moderation.settings` may pause new report intake or lower the existing maximum of 10 reports per member per hour to 1–10. This DB policy is shared by all workers and is audited; it cannot override external disabled gates. Existing cases remain reviewable while intake is paused. In-flight submissions may finish using the policy snapshot read before the update.

Turning off the Moderation UI does not undo existing public-content holds or remove action history. Restore actions must be performed explicitly with the feature enabled. Account and release restrictions remain effective through the existing enforcement policies.

## Schema and deployment

`0012_administration_moderation` follows `0011_collaboration_finalize`. It adds restriction flags, report metadata and evidence, `moderation_actions`, `moderation_policy`, the expanded report-target check constraint and the four RBAC permissions. The initial policy allows intake at the previous limit of ten. Existing data, IDs, original user visibility, migration files and storage locations remain unchanged. The operator reports the migration applied and the application started successfully; backups remain required for rollback. For future deployments, MariaDB DDL must not be assumed atomic: stop the development server through the operator procedure, back up the database and existing source/storage, apply the migration, and inspect the resulting schema before enabling the new feature. Do not use automatic downgrade to discard action history; rollback requires an operator-managed source and database backup.

No new packages, queues, network services, browser scripts or storage directories are introduced. Existing CSP, signed CSRF, same-origin forms, private storage and loopback deployment remain.

## Boundaries and release record

This milestone does not add automated censorship, an appeal adjudication portal, scheduled/expiring sanctions, full conversation inspection, secret environment editing, automated evidence retention or bulk deletion. Suspended members cannot log in to inspect their history until reinstated; an external operator support process is needed for suspended-member disputes. Evidence retention and formal appeal policy need an operator decision before public beta. Existing private access authorized before a hold and already-downloaded content cannot be retroactively revoked. The operator reports revision `0012_administration_moderation` applied, application startup passed, `VAL-001` through `VAL-020` passed 20/20, regression validation passed and `MODERATION_ENABLED=true`. `APP_VERSION=0.7.0` application and restart success were not included in the operator confirmation. No automated tests or runtime operations were executed during this documentation update.
