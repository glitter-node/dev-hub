# Production operator runbook

## Recorded production state

The operator reports implementation completed, revision `0015_production` applied, 26/26 manual browser cases passed, 8/8 operational cases passed, security preflight passed and production preflight passed with the actual configuration. `APP_VERSION=1.0.0`, `PRODUCTION_ENABLED=true`, `POLICIES_READY=true`, `REGISTRATION_ENABLED=true`, `MAINTENANCE_MODE=false`, all feature gates, three approved version 1.0.0 policies, matching policy fingerprint and mode 600 environment/policy files are reported. The release sequence below remains the operational procedure for future changes and recovery; do not rerun migration or restart merely to update this record. Preflight results and operator observations are separate evidence. This request did not include the effective TLS/HSTS configuration, SMTP delivery transcript, legal review, isolated restore record, individual browser observations or production-setting startup log. Local Git HEAD is `c2b05c0` and no v1.0.0 tag was observed; Git release publication remains unconfirmed.

## Release sequence

1. Verify the source baseline and actual Git history. Keep prior commits, release and rollback tags intact. If a validated source version was not committed, do not fabricate a historical tag pointing to a different source. Protect the current tree, private configuration and secrets; exclude ZIP, live `.env`, private policy bundle, logs, databases and private files from Git.
2. Record intended revision, previous source snapshot, external configuration, package versions and storage roots. Back up MariaDB, media, release files and approved policy bundles with consistent write quiescence. Use the established Synology and MariaDB backup procedures; do not put DB credentials in shell arguments or commit them. Store backups off the serving tree, encrypted/access-restricted where required, and verify an isolated restore with real data protection. For a consistent backup, stop all application workers, background jobs and other writers; app maintenance mode alone is not enough.
3. Stop the foreground Uvicorn using Ctrl+C. Deploy the source ZIP to the project root; preserve external environment, virtualenv, private media/release directories and `.git`. Do not delete unrelated files. Apply `0015_production` using the established Alembic command and compare head/current. Do not use automatic downgrade; MariaDB DDL may commit independently.
4. Keep `PRODUCTION_ENABLED=false` and the existing `APP_VERSION` during first validation. Keep existing feature flags unchanged. Set `PRIVACY_REQUESTS_ENABLED=true` only after preparing staff and the privacy handling procedure, for validation or approved intake. Run the app using `uvi8008 --log-level debug`; the application itself remains `APP_DEBUG=false`. Verify all browser cases and inspect schema, indexes and grants using the read-only tools. No automatic tests are run by source work. Check `REGISTRATION_ENABLED`, `POLICIES_READY` and actual approved policy bytes independently; the v0.9.0 operator report did not confirm the final values of those settings.
5. Prepare actual policy files in four languages under operator ownership. Archive approved bytes, verify versions and compute `sha256sum` for the exact approved file; set `PRODUCTION_POLICY_SHA256` to that digest only after approval. Check `APP_ENV=production`, loopback, explicit allowed host, strong secret, CSP, disabled CORS and interactive docs, pre-ping, private non-overlapping storage, required email verification and SMTP STARTTLS. Review Nginx's effective TLS, HSTS, forwarded headers, request limits, error page, CSP and access-log query redaction. Confirm SMTP delivery and rate limits without exposing secrets. Review retention and privacy contact procedures. Keep public signup closed unless separately approved.
6. With approved settings present, run a preview preflight using the process-only environment override `PRODUCTION_ENABLED=true`; do not enable permanent production until all checks and operator approvals are complete. To preview a deliberately closed registration, leave `REGISTRATION_ENABLED=false`; readiness supports this. `production_preflight` returns nonzero for missing prerequisites. All reported true values establish only the listed checks, not release approval.
7. Stop all workers and apply approved environment settings with backup. Set `PRODUCTION_ENABLED=true`, `MAINTENANCE_MODE=false`, and after release approval `APP_VERSION=1.0.0`. `PUBLIC_BETA_ENABLED` can remain true or be set false without losing service policy/feedback routes in production. Restart the existing foreground command. Recheck `/healthz`, `/readyz`, `/status`, `/admin/production`, consent and registration, direct private access, all feature flags and version. The strict start guard may refuse startup; do not weaken CSP or bypass checks. For troubleshooting, return to the validated staging configuration with registration closed, or maintenance mode with an approved public notice.
8. Record actual operator validation, readiness and release approval. Stage only intended project files, inspect staged diff and secret exclusions. Commit and create annotated release/rollback tags only when authorized; use atomic push and verify remote peeled tag commits. A Git release is separate from live launch.

## Operator-only commands

From the project root with the external environment sourced (do not echo secrets):

```sh
(set -a && source /volume1/hwi/config/env/dev-hub/.env && set +a && ./venv/bin/alembic current && ./venv/bin/alembic heads && ./venv/bin/alembic upgrade 0015_production && ./venv/bin/alembic current)
```

```sh
(set -a && source /volume1/hwi/config/env/dev-hub/.env && set +a && ./venv/bin/python -m scripts.security_preflight --schema)
```

After preparing the reviewed production settings including the fingerprint, preview without persisting the launch flag:

```sh
(set -a && source /volume1/hwi/config/env/dev-hub/.env && set +a && PRODUCTION_ENABLED=true ./venv/bin/python -m scripts.production_preflight)
```

Read-only privacy retention preview:

```sh
(set -a && source /volume1/hwi/config/env/dev-hub/.env && set +a && ./venv/bin/python -m scripts.privacy_retention)
```

Apply only after approved retention, backup and hold review; the command is intentionally not part of deployment:

```sh
(set -a && source /volume1/hwi/config/env/dev-hub/.env && set +a && ./venv/bin/python -m scripts.privacy_retention --apply --confirm CLEAR_CLOSED_PRIVACY_TEXT)
```

## Backup manifest and restore rehearsal

On a completed, quiescent offline backup directory containing DB dump, media/release snapshots and approved external configuration backup, create a restricted manifest outside that directory. Use real operator paths in place of the examples; never point this at live storage. The tool rejects symlinks, nonregular files, changed files and empty backup trees. It hashes file contents in chunks and compares the exact file set, sizes and SHA-256 values. The manifest is created exclusively, mode 0600, and includes relative filenames; keep it private and protect it against substitution. It does not encrypt, sign or copy backups, or verify DB transaction consistency. Very large file trees need proportionate memory for the manifest.

```sh
./venv/bin/python -m scripts.backup_manifest create /path/to/offline/backup /path/to/private/manifest.json
./venv/bin/python -m scripts.backup_manifest verify /path/to/offline/backup /path/to/private/manifest.json
```

Restore to a separate MariaDB instance/database, isolated service config and private storage paths. Prevent outgoing mail, scheduled jobs and public ingress in the recovery environment. Check revision and row/asset relationships, known authorized downloads and SHA-256, no unauthorized access, login with test operator account, policy/consent history, privacy requests, and representative previous functionality. Record actual restore duration, recovery point and missing data; set RPO/RTO targets only after operator review. Do not send private backup contents to external services.

## Incident, maintenance and rollback

For a security or service incident, identify the impact and stop new writes when necessary; use external `MAINTENANCE_MODE=true` and a localized operator notice after stopping/draining workers. If the application is unavailable, serve a static maintenance response at Nginx. Preserve forensic evidence, restrict access to logs and backups, follow approved incident/contact procedures, rotate compromised credentials with a planned session/token revocation strategy, and avoid logging secrets. Do not announce recovery before verifying application readiness, permissions and data consistency.

Rollback is an operator decision. Preserve the new DB/storage snapshot first. A source rollback may be possible with additive schema only after reviewing compatibility; do not assume downgrade is safe. Use the pre-migration DB/storage snapshot and matching source/config only after considering writes since the snapshot and recovery point. Test in isolation before returning service. Never run destructive downgrade of revision 0015. Document the actual recovery evidence, root cause and remaining risks.

Maintenance after release includes dependency and vulnerability review, effective Nginx configuration, bounded cleanup, backup manifest/restore rehearsals, disk/pool capacity, SMTP and certificate health, privacy/support handling, accessibility and localization feedback. No automatic schedule or external monitoring is installed by this release. Assign real owners and frequency according to service scale and policy.
