# Communication design and implementation boundary

This document records the v0.5.0 source design and current implementation. Models, revisions, shared policies, discussions, comments, direct messaging, notifications, preferences, blocking, reporting and polling are written in source. The administrator historically reported revision `0009_communication_schema_sync` applied; a later Production report states `0015_production` applied. Neither report verifies the live schema or this modified source. DB-001 and UI-003 through UI-005 keep their individual browser rechecks. The existing modular monolith, authentication, signed CSRF, same-origin CSP, SQLAlchemy session factory, MariaDB-backed `rate_limits`, translation catalog, and operator-controlled Alembic workflow remain the integration points.

## User value and scope

Every active member may participate without publishing a project or developer profile. Project discussions, comments and release comments inherit resource visibility. Direct messages are private to two participants. Notifications help people find replies and messages without ranking their worth. Blocking limits direct contact without claiming to hide otherwise public content.

## Data relationships

Revision `0008_communication` follows `0007_release_management`. A development environment reached 0008 but reported DB-001 because `project_comments.hidden` was absent from the applied schema while the current model and notification visibility query expected it. Revision `0009_communication_schema_sync` is a conditional forward repair for this and the corresponding hidden columns, notification-job cursor column, indexes and checks. The administrator reports 0009 as applied. Source comparison found no additional schema requirement, so no new revision was written; the live schema and DB-001 browser recheck remain administrator-controlled. The new mapped project preference columns are deferred so ordinary project queries do not select them while Communication is disabled. Project and release deletion must be rechecked with the new dependent rows before activation. Do not rely on startup schema creation.

| Resource | Parent and key constraints | Access and lifecycle |
| --- | --- | --- |
| Project discussion | Project and author foreign keys; index `(project_id, last_activity_at, id)` | Public only while project and owner remain public and active; private owner access follows existing project policy. |
| Discussion reply | Discussion and author foreign keys; optional validated reply target in same discussion | Soft delete preserves the thread; project owner may hide but may not rewrite another author's content. |
| Project comment | Project and author foreign keys; nullable root and reply target, both checked against same project | One visible nesting level; deleted parent is a tombstone while replies remain. |
| Release comment | Release and author foreign keys; nullable root and reply target, both checked against same release | Draft unavailable; archived readable but no writes; release and project restrictions apply. |
| Direct conversation | Canonical ordered pair `(lower_user_id, higher_user_id)` unique with a check against equal IDs | No duplicate pair under concurrent creation. |
| Conversation participant | Composite unique `(conversation_id, user_id)` | Per-member archive and last-read message marker; advancing read marker is bounded by a message already fetched. |
| Direct message | Conversation and author foreign keys; index `(conversation_id, id)` | Plain text immutable after send; no attachments; participants only. |
| Notification | Recipient and actor foreign keys, event key unique per recipient, typed resource foreign keys where possible | Store event metadata, never message text; recheck current resource visibility on listing and target navigation. |
| Communication preference | User foreign key unique | Missing row means Following reception and enabled in-app events; notification opt-out does not reject a message. |
| User block | Unique `(blocker_id, blocked_id)` and unequal IDs check | Either direction stops new direct messages and direct replies; old records stay intact. |
| Content report | Reporter and typed target reference with allowed type check; unique reporter/target pair | Validate target existence and reporter access before insert; protect evidence and reporter identity. |

Project communication switches are columns on `projects` with defaults of enabled for existing and new projects. Release comments use a separate switch, never a change to the release's immutable content. Project deletion relies on `ON DELETE CASCADE` for discussions and project comments; release deletion cascades release comments and release notification jobs. Notification target IDs are polymorphic and stale rows are filtered at read time. Downgrade removes all v0.5.0 communication data and must only follow a database backup and explicit operator decision; a database rollback cannot recover deleted message content.

## Authorization and transactions

Every write begins with current active user lookup, parent resource resolution and access check, signed CSRF, bounded input validation and the existing MariaDB rate limiter in the same transaction. Discussion announcements, pinning and locking are owner actions; question resolution is available to the author and project owner. Editing is author-only. Hiding another author's content records a separate owner action. Comments and messages are plain text. Discussion bodies reuse the release-note renderer's limited Markdown subset: text is escaped before headings, bold text, bullet lines and HTTPS links are emitted. Raw HTML, executable scripts, unsafe schemes and remote images are not rendered.

Conversation creation sorts member IDs before insert and relies on the unique database constraint to resolve concurrent attempts. Sending locks or rechecks the recipient preference and both block directions in the write transaction. The Following policy means the recipient follows the sender. New messages never alter another participant's archived or read state. A read update can advance only to the highest message ID actually delivered to that participant, so a concurrent newer message remains unread.

Notification creation belongs in the event's transaction. A unique recipient/event key, preferences, no self-notification and block checks apply. Follow and release publication use their existing write transactions. Release publication snapshots the highest existing follower ID, creates a persistent cursor job and processes at most 100 followers in the transaction. An authorized administrator continues remaining batches through `/admin/communication/release-notifications`; this is an operational requirement until the job is complete. Store internal route identifiers, not client-supplied URLs; resolve and authorize targets at read time and before changing read state. Suppress stale or newly private targets without exposing their title or existence.

## Polling and rate limits

Use same-origin authenticated GET polling with no-store responses. Fetch aggregate unread counts every 30 seconds, active conversation deltas every 10 seconds, and enforce a five-second minimum. Pause when hidden, abort obsolete requests, avoid overlaps, stop on 401, back off on transient errors and honor 429 `Retry-After`. Read markers and all other mutations use signed-CSRF POSTs with local 303 responses for normal forms.

Use `limit_request` and the existing `rate_limits` retention procedure for atomic multi-worker limits. Source policies are 10 comments/minute, 5 discussions/10 minutes, 10 discussion replies/minute, 20 messages/minute, 10 new conversations/hour, 10 reports/hour and 60 polls/minute, each scoped to the authenticated user. The existing `scripts.cleanup` removes rate rows older than two days. Runtime enforcement remains unverified until operator validation.

## Privacy, operations and deferrals

Direct messages are stored as ordinary database text, not end-to-end encrypted. Do not put message bodies in logs, notifications, feeds, public search or general administrator lists. A report of a message preserves only the reported message as evidence, not the entire conversation. The receipt list requires `admin.access` and selects only receipt metadata. The `admin.access`-protected detail route displays one report's description and its single-message snapshot when present. Responses use `private, no-store`; no administrator route exposes the full conversation. Report transitions and content restrictions were implemented in v0.7.0 Moderation; this report evidence boundary remains in force.

The feature gate defaults to false in source; `.env.example` is a deployment example, not runtime evidence. Existing production `.env` and the database are unchanged by this source work. The source version is a development target and is not release approval. WebSocket, SSE, external queues, email or push notifications, group chats, attachments, voice/video, online presence, timed sanctions and analytics remain deferred.

## Operator sequence

The administrator first makes and verifies a database backup and independent media and release storage backups using the established production backup procedure. Revision 0009 was historically reported applied, while a later report states 0015 applied; the current live revision is Not Verified here. The administrator still verifies the live schema and DB-001 behavior before changing the Communication gate. A new installation must pass the independent fresh-install review in [database schema review](audit/database-schema-review.md) before any operator-controlled migration attempt. The historical upgrade command for an approved, backed-up environment was:

```bash
cd /volume1/glitter/dev-hub
set -a
. /volume1/hwi/config/env/dev-hub/.env
set +a
./venv/bin/alembic upgrade head
```

The administrator then sets `COMMUNICATION_ENABLED=true` in the external environment, reviews any existing `APP_VERSION` override for the development deployment, uses the existing service restart procedure, and follows [the browser checklist](v0.5.0-manual-browser-validation.md). This source task does not perform any of those operations. The 0008 downgrade drops all Communication rows, including private messages and report evidence; 0009 is forward-only. Restoring a database backup is the recovery path. Database rollback alone does not restore media or release storage.
