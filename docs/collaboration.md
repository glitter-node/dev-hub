# v0.6.0 Organization & Collaboration

> This design preserves the v0.6.0 implementation and operator report. It does not establish the current live revision or validate later Unreleased source. A new installation of the present migration chain has a source-level failure path at `0010_collaboration`; see [database schema review](audit/database-schema-review.md) before planning a fresh deployment.

## Scope and implementation

Organizations are voluntary associations for developers, including people without projects. Organization profiles, public/private directory, invitations with explicit acceptance, owner/admin/member roles, teams, membership management, project affiliation, organization-owned projects, ownership transfer, direct collaborators and team project grants are implemented in the source. The directory and member/collaborator lists use bounded pagination. Recent organization activities use the existing audit log and are restricted to owners and administrators. Organization membership by itself does not grant private project access.

## Ownership and access

The legacy `projects.owner_id` continues to identify the immutable URL namespace during a transfer. Existing personal projects retain their effective personal owner through the fallback to `owner_id`; `personal_owner_id` records a different personal owner. `organization_projects.owned` distinguishes actual ownership from the existing affiliation links, which remain non-owning. New organization projects can be created by an organization owner or administrator. Transfers between personal and organization ownership require the recipient's explicit acceptance, and acceptance rechecks the current source owner's authority, target organization ownership and block status. The transfer does not change project IDs, URLs or stored release/media objects. It cancels pending direct invitations and old release follower notification jobs and removes the former organization's team grants. Accepted direct grants remain valid until explicitly revoked. A former namespace owner does not retain implicit owner rights. Existing published slug restrictions remain in force; transferred and organization-owned projects cannot change the namespace or slug through the normal edit form.

| Role | Read shared private project and published public-visibility releases | Edit metadata / images | Manage releases | Manage collaboration and visibility | Delete project / transfer ownership |
| --- | --- | --- | --- | --- | --- | --- |
| Personal or organization owner | Yes | Yes | Yes | Yes | Yes |
| Organization administrator (owned projects only) | Yes | Yes | Yes | Yes | No |
| Accepted contributor or contributor team grant | Yes | No | No | No | No |
| Accepted editor or editor team grant | Yes | Metadata only, excluding slug and development status | No | No | No |
| Accepted release manager or release-manager team grant | Yes | No | Yes | No | No |
| Ordinary member without grant / outsider | Public content only | No | No | No | No |

Direct grants and team grants combine; teams are effective only for current members of the owning organization and never grant ownership. Organization administrators cannot transfer or delete projects. Direct grant acceptance rechecks the inviter's authority when the inviter is recorded; legacy pending invites have no inviter field and use legacy owner/manager rules. Private organization identity is not exposed on the project page to unrelated visitors. Public projects remain public regardless of the visibility of the owning organization. Public directory, project search, sitemap and social listing eligibility check effective ownership. Project comments, discussions and release comments reuse project access policy; drafts and restricted release comments remain inaccessible. Direct messages retain the existing participant-only policy.

## Notification and audit policy

Organization, direct project and ownership transfer invitations use the existing notification table and transaction, respect the communication/notification feature gates, bilateral blocks and notification preferences, and are visible only while the corresponding invitation is pending. Invitations can also be managed in the organization directory without Communication enabled. Existing preference bit masks are not silently expanded; new accounts default to all defined events. Organization-owned projects do not send release notices to the historical personal namespace owner's followers. Organization following is not introduced. Audit events record operations without publishing private project text or message contents.

## Migration and operation

The operator reports revision `0010_collaboration` and then `0011_collaboration_finalize` applied. Revision 0011 adds ownership and inviter columns, two grant/transfer tables, constraints and indexes. It does not rewrite legacy affiliations as ownership or alter earlier migration files. Destructive downgrade is intentionally refused; restore the matched database and source backup instead. The external environment has `COLLABORATION_ENABLED=true` for v0.6.0. Disabling it does not restore the old namespace owner's rights to transferred projects and pauses organization/delegated management. No additional external services or dependencies are required.

The existing storage ownership/accounting metadata is retained on transfer; current access is checked through the attached project. Organization-specific storage quotas, following and external identity integrations are not part of this milestone. Team/role selection and organization project display retain bounded lists (100 teams/projects, 1000 team memberships); the recent audit view shows 20 events. Large-organization UI scaling is a follow-up improvement. Concurrent authorization changes and MariaDB constraint/lock behavior remain operational considerations after the reported release validation.

## Status

The v0.6.0 implementation is complete. The operator reports static syntax validation passed, revision `0011_collaboration_finalize` applied, application startup passed, `APP_VERSION=0.6.0`, `COMMUNICATION_ENABLED=true`, `COLLABORATION_ENABLED=true`, and 14/14 manual browser validation cases passed. Git commit, tag and push remain operator-controlled actions. Known limitations remain bounded organization/team selection lists, the 20-event recent activity view and operator-controlled concurrency review. See [manual checklist](v0.6.0-manual-browser-validation.md) and [implementation report](v0.6.0-implementation-report.md).
