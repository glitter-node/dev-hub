# Production operator runbook

Angle-bracket values in this public copy are redacted placeholders, not executable literals. An authorized operator must substitute private environment-specific values locally and must not publish the substituted commands, output or evidence.

Current Unreleased fresh-install status: the Source-3 manifest is approved for its recorded physical profile and the operator reported one successful isolated Bootstrap and `0015_production` handoff. The pending-manifest and unexecuted-source-review paragraphs below describe earlier historical stages; do not apply them as current status. Existing installations continue with backed-up Alembic upgrades, while a new empty installation follows the guarded [README fresh-install procedure](../README.md#fresh-installation). Neither path authorizes production changes without separate operator approval. Runtime, browser and storage validation for the current source remain open.

## New installation and existing installation boundary

The Unreleased `0015_production` baseline/bootstrap is for an operator-approved, completely empty database matching the approved Source-3 profile. Do not use the historical `0001`–`0015` replay for a fresh installation: source review expects a table collision at `0010`. Do not run bootstrap against an existing installation, production database or partial schema. Existing installations retain their backed-up Alembic upgrade procedure; no bootstrap step is needed. For safeguards and recovery, see [the database audit](audit/database-schema-review.md#source-3-bootstrap-acceptance--unreleased) and [BOOT checks](audit/manual-verification.md#bootstrap-operator-validation-queue).

The [eight-stage operator execution plan](audit/database-schema-review.md#final-safety-review-and-operator-execution-plan--unreleased) records the earlier candidate-to-approval sequence. No candidate CLI bypass exists. Source-3 manifest approval and the isolated Bootstrap were recorded later; the plan's original pending statuses are historical.

The current Unreleased baseline is `glitter-mariadb-0015-source-3`, with historical constraint names restored from `0007_release_management`. Source-2 Candidate validation remains historical; Source-3 approval rests on separate delta and isolated Bootstrap evidence described in [the schema review](audit/database-schema-review.md#source-3-bootstrap-acceptance--unreleased). A new target still requires its own empty-database, grant and profile checks.

The Source-3 profile was later approved for isolated validation. The guarded Bootstrap completed on `<ISOLATED_VALIDATION_TARGET>`, and its RO evidence records 56 application tables, 375 columns, 118 exact system seed rows and `0015_production`. This does not authorize production deployment; perform application startup, browser, storage, backup and operational checks separately.

> The v1.0.0 completion and earlier Phase 4 operator evidence below are historical. At the 2026-12-03 source follow-up, `main` was reviewed at `a6a0bc666a0fdcbf9d15434e9ace6a8b89872d7e` (Reviewed Base), after the v1.0.0 tag. No service, process, DSM ACL, production setting, media root or current DB state was inspected in this follow-up. OPS-01–OPS-05 remain Operator Review Required and the current operating state is Not Verified. The detailed A/B/C/rollback blocks are operator-only procedures; the concise acceptance queue is in [audit manual verification](audit/manual-verification.md). Source selection, backup and restore evidence, explicit cutover approval, functional checks and browser revalidation must precede any release decision. No next version is assigned by this runbook.

## Recorded production state

The operator reports implementation completed, revision `0015_production` applied, 26/26 manual browser cases passed, 8/8 operational cases passed, security preflight passed and production preflight passed with the actual configuration. `APP_VERSION=1.0.0`, `PRODUCTION_ENABLED=true`, `POLICIES_READY=true`, `REGISTRATION_ENABLED=true`, `MAINTENANCE_MODE=false`, all feature gates, three approved version 1.0.0 policies, matching policy fingerprint and mode 600 environment/policy files are reported. The release sequence below records the original v1.0.0 launch procedure and is historical; future changes require a new version-specific plan. Do not rerun revision `0015_production` or restart merely to update this record. Preflight results and operator observations are separate evidence. This request did not include the effective TLS/HSTS configuration, SMTP delivery transcript, legal review, isolated restore record, individual browser observations or production-setting startup log. At the prior audit snapshot, local HEAD, `v1.0.0` and `rollback-v1.0.0` resolved to `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`; GitHub Release publication remains unverified.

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

The following commands record the original launch procedure. They are not instructions to rerun an already applied migration. From the project root with the external environment sourced (do not echo secrets):

```sh
(set -a && source <PRIVATE_CONFIG_DIR>/.env && set +a && ./venv/bin/alembic current && ./venv/bin/alembic heads && ./venv/bin/alembic upgrade 0015_production && ./venv/bin/alembic current)
```

```sh
(set -a && source <PRIVATE_CONFIG_DIR>/.env && set +a && ./venv/bin/python -m scripts.security_preflight --schema)
```

After preparing the reviewed production settings including the fingerprint, preview without persisting the launch flag:

```sh
(set -a && source <PRIVATE_CONFIG_DIR>/.env && set +a && PRODUCTION_ENABLED=true ./venv/bin/python -m scripts.production_preflight)
```

Read-only privacy retention preview:

```sh
(set -a && source <PRIVATE_CONFIG_DIR>/.env && set +a && ./venv/bin/python -m scripts.privacy_retention)
```

Apply only after approved retention, backup and hold review; the command is intentionally not part of deployment:

```sh
(set -a && source <PRIVATE_CONFIG_DIR>/.env && set +a && ./venv/bin/python -m scripts.privacy_retention --apply --confirm CLEAR_CLOSED_PRIVACY_TEXT)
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

## Proposed least-privilege service transition (operator-controlled)

The Phase 4 operator reported an inactive unit and a separately launched elevated-privilege application process with development launch flags. This historical observation is retained as an operator-review risk, but the public runbook does not identify the host session, exact process owner or launch record. The unit's declared identity and settings cannot be attributed to an unverified running process. External environment and approved policy files require restrictive permissions; effective ACLs and parent-directory traversal must be assessed separately. Keep the private environment file restricted where possible: the service manager reads it before launching the service user. `Settings` reads process environment and has no application-side dotenv loader; the application directly opens the approved policy file and therefore needs narrow read access to that file and traversal of its parents. An operator running preflight scripts through `python-dotenv` is a separate process and must not be mistaken for the service's loading path.

The operator should create a dedicated non-login service user and dedicated group using the DSM-supported account mechanism, with no supplementary administrative groups. Before changing the unit, record the current unit and ACLs and back up the unit, database and private media/release trees. Run `systemctl show <SERVICE_NAME> -p User -p Group -p WorkingDirectory -p EnvironmentFiles -p UMask` and `synoacltool -get <PROJECT_ROOT>`; inspect each external policy, shared asset, configured storage and parent directory with `stat -c '%a %U:%G %n' PATH` and `synoacltool -get PATH`. Do not publish the environment file's content.

Grant the proposed identity only directory traverse and source/venv/shared-icon read rights, policy-file read rights, and read/write/create/delete rights within the configured private media and release roots. Preserve the storage code's restrictive `0700` directory and `0600` file creation behavior and ensure new shards remain accessible to the same identity. Grant no write right to application source, migration files, environment file, policy file or shared icons. Verify DB credentials grant only required application operations and that outbound SMTP works for this identity; no database or SMTP credential change is implied. Uvicorn writes normal logs to the service journal; verify any operator-added file log path before granting write rights. Check the upload code's in-storage temporary files and any system temporary-directory use; `PrivateTmp` is optional only after a staged upload and cleanup check. DSM ACL inheritance, named-user entries and backup-account access must be checked on the exact paths before changing ownership or mode. Avoid recursive permission changes and world-write grants.

Stage a copy of the unit in an isolated service environment with the dedicated `User` and `Group`. Keep `UMask=0027` until upload, cleanup and backup access are checked. For DSM host-provided systemd version, inspect the on-host `systemd.exec(5)` and run the available unit verifier before using even conservative candidates: `NoNewPrivileges=yes`, `PrivateTmp=yes`, `ProtectSystem=full`, `ProtectHome=yes`, and an empty `CapabilityBoundingSet=`. `ProtectSystem=full` protects system directories, not the source tree under `<PRIVATE_OPERATIONS_ROOT>`; DSM ACLs must enforce its immutability. Test each candidate separately for policy, source, storage, mail, image processing and temporary-file access. Do not apply `ProtectSystem=strict`, `ReadWritePaths=`, `RestrictSUIDSGID=` or `AmbientCapabilities=` on the assumption that a newer systemd manual describes version 219. An unsupported directive, unexpected access denial or startup failure is a stop condition, not a reason to relax CSP or storage permissions.

After isolated checks, the administrator may schedule a maintenance window for the source and storage transition below. Stop accepting writes before copying media, preserve the existing manual process until the candidate service and rollback are ready, then stop only the operator-confirmed process normally. Start the unit without development reload or debug logging, verify the single loopback listener belongs to the new service cgroup and nonroot identity, and manually test login, policy display, uploads, downloads, cleanup, logs, DB and SMTP. Decide boot enablement separately. If any check fails, stop new writes, preserve any files created during the trial, restore the backed-up unit/ACL/config and original media root, and restart the previous approved launch method only after confirming port ownership and data consistency. A unit rollback does not restore database or file changes. No account, ACL, unit or service was changed during this source audit.

### Phase 4 operator transition sequence and gates

1. **Record and back up.** Capture the exact current port-8008 PID, UID/GID, cgroup, executable and start options privately. Back up the effective unit, service-specific ACL entries, approved external configuration, database and both private storage roots with a recovery manifest. Do not use a broad shared-directory ACL reset. Halt if any backup or restore rehearsal is missing.
2. **Establish identity.** Prefer a dedicated DSM local account and group named <SERVICE_USER> only after the operator confirms the DSM account tool's syntax or uses DSM's supported account UI. Give it no administrators or `http` membership and no login capability where DSM permits. Account creation and ACL changes need a separate operator approval. Existing `useradd`/`groupadd` examples from generic Linux do not apply to this host.
3. **Map exact access.** For each parent from `<PRIVATE_OPERATIONS_ROOT>` to the application, policy and storage roots, verify DSM ACL traversal. Grant read/execute on application source and `venv`, no source/Git write; read on the approved policy file, no policy write. Preserve `.env` root:root `0600` and use manager-loaded `EnvironmentFile`. Grant read/write/create/delete only within private media and release roots. Check any operator-added log destination, temporary directories, DB and SMTP connections under the candidate identity. Keep shared `<PRIVATE_OPERATIONS_ROOT>` ACL changes scoped to service-specific descendants.
4. **Move media with writes quiesced.** The source shows `MediaAsset.storage_key` is a 48-hex-character key plus `.webp`, not an absolute path; `media_path` resolves it as `<MEDIA_STORAGE_DIR>/<first two characters>/<key>`. Preserve every key and shard name. The new `<PRIVATE_STORAGE_DIR>/media` root must be a real directory outside the static tree, separate from release storage, with no symlink in any parent and no group/other write bits. Create and grant only the new root and exact shards; preserve mode `0700` on directories and `0600` on files. Compare source and destination file lists, byte counts and SHA-256 privately, then verify a DB-key-to-file sample through authorized application behavior. Do not delete or repurpose the old root during acceptance. Changing only the configured root requires no DB path rewrite, but wrong or absent keys will make media unavailable. Stop if any file, checksum, ownership or effective-access mismatch appears.
5. **Stage unit and hardening.** Keep `WorkingDirectory`, loopback bind, one worker, trusted forwarded IP and root-read `EnvironmentFile`; remove `--reload` and debug log level. Use `User=<SERVICE_USER>`, a dedicated `Group`, and only directives supported by the on-host host-provided systemd version. Verify unit parsing before an isolated candidate start. Check policy read, source read without write, media/release write, temporary files, DB, SMTP and logs under that exact identity. Recheck HTTPS redirects, CSRF origin and security headers behind Nginx.
6. **Cut over and accept.** In a scheduled window, stop writes, take a final source/destination delta and digest comparison, stop only the confirmed manually launched PID, then start the approved unit. Require one port-8008 listener on `127.0.0.1`, the intended service cgroup, nonroot UID/GID, no reload/debug flags, expected capability restrictions, passed preflights and manual browser flows. Keep boot activation disabled unless the operator separately approves it. Any failure blocks OPS-01 closure and release acceptance.
7. **Rollback.** Preserve the failed-state snapshot and writes since cutover. Stop the candidate unit, restore the exact prior unit and service-specific ACLs, restore the previous configured media root and verify its files; reconcile any new media created after cutover before resuming writes. Only then restore the previous approved process mode or unit state, confirm single loopback listener and recheck data, policy, file delivery and logs. Never use database rollback as a substitute for storage reconciliation.

The read-only, service-scoped collection command is centralized in [the operator verification checklist](audit/manual-verification.md). Actual account creation, file copy, ACL and unit edits, PID termination and service start remain unexecuted operator actions.

### Phase 4C executable operator blocks

These blocks are **operator instructions, not commands executed by this audit**. Execute B only after a separate explicit approval for an operational cutover and for loading the selected source tree. The current source tree is Unreleased; starting a new process from it may activate those changes before a next-release approval. To avoid that, use an operator-approved, separately staged source snapshot and adjust `APP`/unit paths consistently. Record the exact source hash. Complete and verify an offline DB/storage backup and restore path before B. Never paste private backup files or raw environment contents into an audit response.

**A — preflight and read-only scope check.** Run as an authorized DSM administrator. Privately record the exact reload supervisor PID, its listener child and the prior approved launch command for rollback; do not paste the command or process arguments into an audit response. The block prints only the listener PID, not process arguments. Its effective permission probes are evidence only; `NO_OR_UNVERIFIED` can also mean `sudo -n` failed.

```sh
(
set -eu
APP=<PROJECT_ROOT>
ENV=<PRIVATE_CONFIG_DIR>/.env
UNIT=<SERVICE_NAME>
OLD=<PROJECT_ROOT>/data/media
NEW=<PRIVATE_STORAGE_DIR>/media
cd "$APP"
printf 'unit and socket\n'
systemctl show "$UNIT" -p ActiveState -p UnitFileState -p FragmentPath -p User -p Group -p WorkingDirectory -p EnvironmentFiles -p UMask
netstat -lntp | awk '$4=="127.0.0.1:8008" {split($7,p,"/"); print "listener_pid=" p[1], "address=" $4}'
printf 'source and storage\n'
for P in "$APP" "$APP/app/main.py" "$APP/venv/bin/uvicorn" "$ENV" <PRIVATE_CONFIG_DIR>/beta-policy.json "$OLD" <PRIVATE_STORAGE_DIR> <PRIVATE_STORAGE_DIR>/releases; do stat -c '%A %a %U:%G %n' "$P" || exit 1; done
printf 'source_layout_ok='; find "$OLD" ! -type f ! -type d -print -quit | grep -q . && printf 'NO\n' || printf 'YES\n'
printf 'old_media_files='; find "$OLD" -type f | wc -l
printf 'account='; id <SERVICE_USER> 2>/dev/null || printf 'DSM account not yet created\n'
for P in "$ENV" "$OLD"; do printf 'http_read_%s=' "${P##*/}"; if sudo -n -u <WEB_SERVICE_USER> test -r "$P" 2>/dev/null; then printf 'YES\n'; else printf 'NO_OR_UNVERIFIED\n'; fi; done
printf 'DSM ACL review remains private: use synoacltool -get and -get-perm only on the exact service paths.\n'
)
```

**B — approved, staged security cutover.** Before running, create the `<SERVICE_USER>` local account through DSM's supported account UI with no administrative/http group and no interactive login privilege where supported. `synouser --help` on this host confirms `--add` needs a plaintext password positional argument; a CLI invocation would expose it in process arguments, so this runbook intentionally does not use it. Set `BACKUP_DIR` to a *new* private directory under `<PRIVATE_BACKUP_DIRECTORY>`, `MANUAL_PID` to the verified reload supervisor, `SOURCE_CUTOVER_APPROVED=YES`, `OFFLINE_BACKUP_VERIFIED=YES`, and `PREVIOUS_LAUNCH_RECORDED=YES` after privately saving the recovery launch command. Review the old unit and ACL entries privately first. The block stops on failed prerequisites, does not remove old media, never touches another Uvicorn PID and never enables boot startup. It changes only the named service, two environment keys, a service-specific policy copy and scoped storage ACLs. The release-root ACL entries below are applied only to the path read from the current environment, using the syntax displayed by this host's `synoacltool -h`; existing shard/file access is then checked, and a failed check stops before cutover for exact-path DSM UI correction. Do not widen the shared parent ACL or run this block with an invented release path.

```sh
(
set -Eeuo pipefail
fail() { printf 'STOP Phase4C: %s\n' "$1" >&2; exit 1; }
trap 'printf "STOP Phase4C: inspect backup and run rollback before retry if cutover began.\n" >&2' ERR
trap 'if [ -n "${ENV_TMP:-}" ] && [ -f "$ENV_TMP" ]; then rm -f -- "$ENV_TMP"; fi' EXIT
: "${BACKUP_DIR:?set a new private <PRIVATE_BACKUP_DIRECTORY> backup directory}"
: "${MANUAL_PID:?set the verified reload supervisor PID}"
[ "${SOURCE_CUTOVER_APPROVED:-}" = YES ] || fail 'selected source not approved for this operational restart'
[ "${OFFLINE_BACKUP_VERIFIED:-}" = YES ] || fail 'offline DB and storage backup not verified'
[ "${PREVIOUS_LAUNCH_RECORDED:-}" = YES ] || fail 'previous approved launch command not recorded privately'
case "$BACKUP_DIR" in <PRIVATE_BACKUP_DIRECTORY>/phase4-*) ;; *) fail 'BACKUP_DIR must be a new <PRIVATE_BACKUP_DIRECTORY>/phase4-* path';; esac
case "$MANUAL_PID" in *[!0-9]*|'') fail 'MANUAL_PID must be numeric';; esac
APP=<PROJECT_ROOT>
ENV=<PRIVATE_CONFIG_DIR>/.env
ORIGINAL_POLICY=<PRIVATE_CONFIG_DIR>/beta-policy.json
POLICY_DIR=<PRIVATE_STORAGE_DIR>/service-policy
POLICY_COPY="$POLICY_DIR/beta-policy.json"
OLD=<PROJECT_ROOT>/data/media
NEW=<PRIVATE_STORAGE_DIR>/media
UNIT=<SERVICE_NAME>
DROPIN=<SYSTEM_UNIT_DIRECTORY>/<SERVICE_NAME>.d/phase4.conf
cd "$APP"
[ ! -e "$BACKUP_DIR" ] || fail 'backup destination already exists; use rollback or a new approved attempt'
[ ! -e "$DROPIN" ] || fail 'Phase 4 drop-in already exists; inspect before retry'
[ "$(systemctl show "$UNIT" -p ActiveState)" = ActiveState=inactive ] || fail 'unit no longer inactive'
UNIT_PATH=$(systemctl show "$UNIT" -p FragmentPath | sed 's/^FragmentPath=//')
[ "$UNIT_PATH" = <SYSTEM_UNIT_DIRECTORY>/<SERVICE_NAME> ] || fail 'unit fragment changed'
systemctl show "$UNIT" -p EnvironmentFiles | grep -Fq "$ENV" || fail 'unit EnvironmentFile differs'
id <SERVICE_USER> >/dev/null 2>&1 || fail 'create dedicated account through DSM UI first'
id -nG <SERVICE_USER> | grep -Eq '(^| )(administrators|<WEB_SERVICE_USER>)( |$)' && fail '<SERVICE_USER> has forbidden group membership'
sudo -n -u <SERVICE_USER> true >/dev/null 2>&1 || fail 'cannot probe <SERVICE_USER> effective access'
sudo -n -u <WEB_SERVICE_USER> true >/dev/null 2>&1 || fail 'cannot probe <WEB_SERVICE_USER> effective access'
[ -f "$ENV" ] && [ -f "$ORIGINAL_POLICY" ] && [ -d "$OLD" ] || fail 'required source/config missing'
[ ! -e "$NEW" ] && [ ! -L "$NEW" ] || fail 'new media root already exists; inspect prior attempt before retry'
[ ! -e "$POLICY_DIR" ] && [ ! -L "$POLICY_DIR" ] || fail 'service policy copy path already exists; inspect prior attempt before retry'
[ "$(stat -c '%U:%G:%a' "$ENV")" = root:root:600 ] || fail 'root-only .env mode differs'
grep -q '^MEDIA_STORAGE_DIR=' "$ENV" && grep -q '^BETA_POLICY_FILE=' "$ENV" || fail 'required environment keys missing'
MEDIA_COUNT=$(grep -c '^MEDIA_STORAGE_DIR=' "$ENV")
POLICY_COUNT=$(grep -c '^BETA_POLICY_FILE=' "$ENV")
[ "$MEDIA_COUNT" = 1 ] && [ "$POLICY_COUNT" = 1 ] || fail 'environment keys are duplicated'
OLD_CONFIG=$(sed -n 's/^MEDIA_STORAGE_DIR=//p' "$ENV" | tr -d "\"'")
[ "$OLD_CONFIG" = "$OLD" ] || fail 'configured media root differs'
POLICY_CONFIG=$(sed -n 's/^BETA_POLICY_FILE=//p' "$ENV" | tr -d "\"'")
[ "$POLICY_CONFIG" = "$ORIGINAL_POLICY" ] || fail 'configured approved policy path differs'
RELEASE=$(sed -n 's/^RELEASE_STORAGE_DIR=//p' "$ENV" | tr -d "\"'")
[ -n "$RELEASE" ] && [ -d "$RELEASE" ] && [ ! -L "$RELEASE" ] || fail 'release storage missing or symlinked'
[ -z "$(find "$OLD" ! -type f ! -type d -print -quit)" ] || fail 'old media contains nonregular entry'
LISTENER=$(netstat -lntp | awk '$4=="127.0.0.1:8008" {split($7,p,"/"); print p[1]}')
[ -n "$LISTENER" ] && [ "$(printf '%s\n' "$LISTENER" | wc -l)" = 1 ] || fail 'single loopback listener not identified'
PARENT=$(ps -p "$LISTENER" -o ppid= | tr -d ' ')
{ [ "$LISTENER" = "$MANUAL_PID" ] || [ "$PARENT" = "$MANUAL_PID" ]; } || fail 'PID is not the verified listener or its parent'
tr '\000' ' ' < "/proc/$MANUAL_PID/cmdline" | grep -q uvicorn || fail 'selected PID is not Uvicorn'
sudo -n -u <SERVICE_USER> test -x <PRIVATE_OPERATIONS_ROOT>/storage || fail 'shared storage parent traversal must be reviewed without broad ACL changes'
synogroup --get <SERVICE_USER> >/dev/null 2>&1 || synogroup --add <SERVICE_USER> <SERVICE_USER>
id -nG <SERVICE_USER> | grep -Eq '(^| )<SERVICE_USER>( |$)' || synogroup --memberadd <SERVICE_USER> <SERVICE_USER>
id -nG <SERVICE_USER> | grep -Eq '(^| )<SERVICE_USER>( |$)' || fail 'dedicated group membership not effective'
umask 077
install -d -m 0700 -o root -g root "$BACKUP_DIR"
if sudo -n -u <WEB_SERVICE_USER> test -r "$BACKUP_DIR"; then fail '<WEB_SERVICE_USER> can read private backup'; fi
cp -p "$UNIT_PATH" "$BACKUP_DIR/unit.original"
cp -p "$ENV" "$BACKUP_DIR/env.original"
cp -p "$ORIGINAL_POLICY" "$BACKUP_DIR/policy.original"
for P in "$APP" "$OLD" "$RELEASE" <PRIVATE_CONFIG_DIR> <PRIVATE_STORAGE_DIR> "$ENV" "$ORIGINAL_POLICY"; do printf '\nPATH %s\n' "$P" >> "$BACKUP_DIR/acl.before"; synoacltool -get "$P" >> "$BACKUP_DIR/acl.before" 2>&1 || true; done
printf 'PASS backup captured privately\n'
if ! sudo -n -u <SERVICE_USER> test -r "$APP/app/main.py"; then synoacltool -add "$APP" 'user:<SERVICE_USER>:allow:r-x----------:fd--' || fail 'source ACL grant failed'; fi
sudo -n -u <SERVICE_USER> test -r "$APP/app/main.py" && sudo -n -u <SERVICE_USER> test -x "$APP/venv/bin/uvicorn" || fail 'source/venv read and execute denied; correct scoped ACL privately'
if sudo -n -u <SERVICE_USER> test -w "$APP" || sudo -n -u <SERVICE_USER> test -w "$APP/app" || sudo -n -u <SERVICE_USER> test -w "$APP/app/main.py" || sudo -n -u <SERVICE_USER> test -w "$APP/.git"; then fail '<SERVICE_USER> can write application source or Git metadata'; fi
install -d -m 0750 -o root -g <SERVICE_USER> "$POLICY_DIR"
install -m 0640 -o root -g <SERVICE_USER> "$ORIGINAL_POLICY" "$POLICY_COPY"
cmp -s "$ORIGINAL_POLICY" "$POLICY_COPY" || fail 'policy copy changed approved bytes'
sudo -n -u <SERVICE_USER> test -r "$POLICY_COPY" || fail '<SERVICE_USER> cannot read approved policy copy'
if sudo -n -u <WEB_SERVICE_USER> test -r "$POLICY_COPY"; then fail '<WEB_SERVICE_USER> can read policy copy'; fi
if ! sudo -n -u <SERVICE_USER> test -r "$RELEASE" || ! sudo -n -u <SERVICE_USER> test -w "$RELEASE"; then synoacltool -add "$RELEASE" 'user:<SERVICE_USER>:allow:rwxpdD--R-c--:fd--' || fail 'scoped release-root ACL grant failed'; fi
sudo -n -u <SERVICE_USER> test -r "$RELEASE" && sudo -n -u <SERVICE_USER> test -w "$RELEASE" || fail 'release root still inaccessible; correct exact shards through DSM UI before cutover'
RELEASE_FILES=$(find "$RELEASE" -type f | wc -l)
ACCESSIBLE_FILES=$(sudo -n -u <SERVICE_USER> find "$RELEASE" -type f -readable | wc -l)
[ "$RELEASE_FILES" = "$ACCESSIBLE_FILES" ] || fail '<SERVICE_USER> cannot read all release files'
[ -z "$(sudo -n -u <SERVICE_USER> find "$RELEASE" -type d ! -writable -print -quit)" ] || fail '<SERVICE_USER> cannot write an existing release shard'
if sudo -n -u <WEB_SERVICE_USER> test -r "$RELEASE" || sudo -n -u <WEB_SERVICE_USER> test -x "$RELEASE"; then synoacltool -add "$RELEASE" 'user:<WEB_SERVICE_USER>:deny:r-x----------:fd--' || fail 'scoped release-root http denial failed'; fi
if sudo -n -u <WEB_SERVICE_USER> test -r "$RELEASE" || sudo -n -u <WEB_SERVICE_USER> test -x "$RELEASE"; then fail '<WEB_SERVICE_USER> retains release-root access; correct exact storage ACL before cutover'; fi
cp -p "$UNIT_PATH" "$BACKUP_DIR/candidate.service"
cat >> "$BACKUP_DIR/candidate.service" <<'UNIT'
[Service]
User=<SERVICE_USER>
Group=<SERVICE_USER>
UMask=0027
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
ProtectHome=yes
CapabilityBoundingSet=
ExecStart=
ExecStart=<PROJECT_ROOT>/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8008 --workers 1 --proxy-headers --forwarded-allow-ips 127.0.0.1 --log-level info
UNIT
systemd-analyze verify "$BACKUP_DIR/candidate.service" > "$BACKUP_DIR/unit-verify.log" 2>&1 || fail 'host-provided systemd version candidate verification failed; inspect private log'
if grep -Eiq 'unknown lvalue|unknown assignment|unsupported|invalid' "$BACKUP_DIR/unit-verify.log"; then fail 'candidate uses unsupported or invalid directive'; fi
printf 'PASS candidate unit parsed; this does not prove runtime compatibility\n'
install -d -m 0700 -o <SERVICE_USER> -g <SERVICE_USER> "$NEW"
if synoacltool -get "$NEW" >/dev/null 2>&1; then synoacltool -del "$NEW" || fail 'cannot clear inherited ACL on new service-specific root'; fi
sudo -n -u <SERVICE_USER> test -r "$NEW" && sudo -n -u <SERVICE_USER> test -w "$NEW" || fail '<SERVICE_USER> cannot access new media root'
if sudo -n -u <WEB_SERVICE_USER> test -r "$NEW" || sudo -n -u <WEB_SERVICE_USER> test -x "$NEW"; then fail '<WEB_SERVICE_USER> can read or traverse new media root'; fi
printf 'STOPPING ONLY APPROVED PID %s\n' "$MANUAL_PID"
kill -TERM "$MANUAL_PID"
for I in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do if ! netstat -lntp | awk '$4 ~ /:8008$/ {found=1} END {exit !found}'; then break; fi; sleep 1; done
if netstat -lntp | awk '$4 ~ /:8008$/ {found=1} END {exit !found}'; then fail 'port remains occupied; do not kill other processes or start unit'; fi
printf 'PASS writes quiesced by stopping the verified process\n'
rsync -a --chown=<SERVICE_USER>:<SERVICE_USER> --chmod=D700,F600 --no-acls --no-xattrs "$OLD/" "$NEW/" >/dev/null || fail 'media copy failed'
(cd "$OLD" && find . -type f -print0 | sort -z | xargs -0 -r sha256sum) > "$BACKUP_DIR/media.sha256"
(cd "$NEW" && sha256sum -c "$BACKUP_DIR/media.sha256" >/dev/null) || fail 'media SHA-256 mismatch'
diff -qr "$OLD" "$NEW" >/dev/null || fail 'media file sets or bytes differ'
sudo -n -u <SERVICE_USER> test -r "$NEW" && sudo -n -u <SERVICE_USER> test -w "$NEW" || fail '<SERVICE_USER> media access denied'
if sudo -n -u <WEB_SERVICE_USER> test -r "$NEW"; then fail '<WEB_SERVICE_USER> can read new media root'; fi
if sudo -n -u <WEB_SERVICE_USER> test -r "$OLD" || sudo -n -u <WEB_SERVICE_USER> test -x "$OLD"; then synoacltool -add "$OLD" 'user:<WEB_SERVICE_USER>:deny:r-x----------:fd--' || fail 'old media http denial failed'; fi
if sudo -n -u <WEB_SERVICE_USER> test -r "$OLD" || sudo -n -u <WEB_SERVICE_USER> test -x "$OLD"; then fail 'http still reads or traverses old media root'; fi
ENV_TMP=$(mktemp <PRIVATE_CONFIG_DIR>/.env.phase4.XXXXXX)
awk -v m="$NEW" -v p="$POLICY_COPY" '/^MEDIA_STORAGE_DIR=/ {print "MEDIA_STORAGE_DIR=" m; a++; next} /^BETA_POLICY_FILE=/ {print "BETA_POLICY_FILE=" p; b++; next} {print} END {if(a!=1||b!=1) exit 2}' "$ENV" > "$ENV_TMP" || fail 'environment rewrite failed'
chown root:root "$ENV_TMP" && chmod 600 "$ENV_TMP" || fail 'temporary environment permissions failed'
if sudo -n -u <WEB_SERVICE_USER> test -r "$ENV_TMP"; then fail '<WEB_SERVICE_USER> can read temporary environment file'; fi
mv "$ENV_TMP" "$ENV" || fail 'environment replacement failed'
ENV_TMP=
[ "$(stat -c '%U:%G:%a' "$ENV")" = root:root:600 ] || fail 'environment permissions changed'
if sudo -n -u <WEB_SERVICE_USER> test -r "$ENV"; then fail '<WEB_SERVICE_USER> can read environment file'; fi
grep -Fxq "MEDIA_STORAGE_DIR=$NEW" "$ENV" && grep -Fxq "BETA_POLICY_FILE=$POLICY_COPY" "$ENV" || fail 'environment paths differ from verified copy'
install -d -m 0755 <SYSTEM_UNIT_DIRECTORY>/<SERVICE_NAME>.d
cat > "$DROPIN" <<'UNIT'
[Service]
User=<SERVICE_USER>
Group=<SERVICE_USER>
UMask=0027
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
ProtectHome=yes
CapabilityBoundingSet=
ExecStart=
ExecStart=<PROJECT_ROOT>/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8008 --workers 1 --proxy-headers --forwarded-allow-ips 127.0.0.1 --log-level info
UNIT
chmod 0644 "$DROPIN"
systemctl daemon-reload
systemctl start "$UNIT" || fail 'candidate unit failed to start; run rollback'
printf 'PASS candidate started; run C and browser acceptance before closing OPS findings\n'
)
```

Do not repeat B blindly after a partial failure. `BACKUP_DIR` and the exact stopped PID must be retained for C/rollback. The block does not install packages, query/change the database or enable the unit. `synoacltool -del` is confined to the *new* empty service-specific media root; no shared-parent ACL is reset. ACL or storage checks that fail require an operator-scoped correction and a fresh approved attempt, not a global permission change. If `systemd-analyze verify` reports a candidate directive unsupported on this DSM build, remove only that directive from both candidate and drop-in after separate architectural review; do not continue this block unchanged.

**C — post-cutover read-only acceptance.** Set `BACKUP_DIR` to the B value. This block checks identity, flags, socket, exact policy/media bytes, mode and source access. It does not perform HTTP, DB or SMTP validation. Those and the manual browser checks remain separate operator gates.

```sh
(
set -eu
: "${BACKUP_DIR:?use the backup path from B}"
UNIT=<SERVICE_NAME>
ENV=<PRIVATE_CONFIG_DIR>/.env
OLD=<PROJECT_ROOT>/data/media
NEW=<PRIVATE_STORAGE_DIR>/media
RELEASE=$(sed -n 's/^RELEASE_STORAGE_DIR=//p' "$ENV" | tr -d "\"'")
[ "$(systemctl show "$UNIT" -p ActiveState)" = ActiveState=active ] || exit 1
[ "$(systemctl show "$UNIT" -p User)" = User=<SERVICE_USER> ] || exit 1
systemctl show "$UNIT" -p ExecStart | grep -Fq -- '--workers 1' || exit 1
systemctl show "$UNIT" -p ExecStart | grep -Fq -- '--forwarded-allow-ips 127.0.0.1' || exit 1
[ "$(systemctl show "$UNIT" -p NoNewPrivileges)" = NoNewPrivileges=yes ] || exit 1
LISTENER=$(netstat -lntp | awk '$4=="127.0.0.1:8008" {split($7,p,"/"); print p[1]}')
[ -n "$LISTENER" ] && [ "$(printf '%s\n' "$LISTENER" | wc -l)" = 1 ] || exit 1
[ "$(netstat -lntp | awk '$4 ~ /:8008$/ {n++} END {print n+0}')" = 1 ] || exit 1
[ "$(ps -p "$LISTENER" -o user= | tr -d ' ')" = <SERVICE_USER> ] || exit 1
grep -Fq "$UNIT" "/proc/$LISTENER/cgroup" || exit 1
if tr '\000' ' ' < "/proc/$LISTENER/cmdline" | grep -Eq -- '--reload|--log-level[[:space:]]+debug'; then exit 1; fi
printf 'PASS service, nonroot listener, one loopback socket and production flags\n'
systemctl show "$UNIT" -p NoNewPrivileges -p PrivateTmp -p ProtectSystem -p ProtectHome -p CapabilityBoundingSet -p UMask
grep -E '^(Uid|Gid|CapEff|CapBnd|NoNewPrivs|Seccomp):' "/proc/$LISTENER/status"
grep -Eq '^NoNewPrivs:[[:space:]]*1$' "/proc/$LISTENER/status" || exit 1
grep -Eq '^CapEff:[[:space:]]*0000000000000000$' "/proc/$LISTENER/status" || exit 1
grep -Eq '^CapBnd:[[:space:]]*0000000000000000$' "/proc/$LISTENER/status" || exit 1
[ "$(stat -c '%U:%G:%a' "$ENV")" = root:root:600 ] || exit 1
if sudo -n -u <WEB_SERVICE_USER> test -r "$ENV"; then exit 1; fi
cmp -s <PRIVATE_CONFIG_DIR>/beta-policy.json <PRIVATE_STORAGE_DIR>/service-policy/beta-policy.json || exit 1
sudo -n -u <SERVICE_USER> test -r <PRIVATE_STORAGE_DIR>/service-policy/beta-policy.json || exit 1
sudo -n -u <SERVICE_USER> test -r "$NEW" && sudo -n -u <SERVICE_USER> test -w "$NEW" || exit 1
sudo -n -u <SERVICE_USER> test -r "$RELEASE" && sudo -n -u <SERVICE_USER> test -w "$RELEASE" || exit 1
if sudo -n -u <WEB_SERVICE_USER> test -r "$RELEASE" || sudo -n -u <WEB_SERVICE_USER> test -x "$RELEASE"; then exit 1; fi
if sudo -n -u <WEB_SERVICE_USER> test -r "$NEW" || sudo -n -u <WEB_SERVICE_USER> test -x "$NEW" || sudo -n -u <WEB_SERVICE_USER> test -r "$OLD" || sudo -n -u <WEB_SERVICE_USER> test -x "$OLD"; then exit 1; fi
(cd "$NEW" && sha256sum -c "$BACKUP_DIR/media.sha256" >/dev/null) || exit 1
diff -qr "$OLD" "$NEW" >/dev/null || exit 1
printf 'PASS environment mode, policy read, storage access and media integrity\n'
printf 'PENDING: service-specific preflights, DB/SMTP, private file delivery, CSRF/CSP and manual browser flows\n'
)
```

**Rollback — only after preserving trial writes.** Set `BACKUP_DIR` to B's path. This restores the original unit and `.env` and stops only the named candidate unit. It does **not** automatically restart the previous root process, delete new media, undo ACL entries or discard post-cutover data. Inspect `acl.before` and perform exact service-path ACL reversal under operator control; restore original media delivery from the retained old root, reconcile trial writes and privately verify the original launch command before resuming traffic.

```sh
(
set -Eeuo pipefail
: "${BACKUP_DIR:?use the private backup path from B}"
UNIT=<SERVICE_NAME>
ENV=<PRIVATE_CONFIG_DIR>/.env
DROPIN=<SYSTEM_UNIT_DIRECTORY>/<SERVICE_NAME>.d/phase4.conf
[ -f "$BACKUP_DIR/unit.original" ] && [ -f "$BACKUP_DIR/env.original" ] || { printf 'STOP: backup missing\n' >&2; exit 1; }
systemctl stop "$UNIT"
if [ -f "$DROPIN" ]; then mv "$DROPIN" "$BACKUP_DIR/phase4.disabled.conf"; fi
cp -p "$BACKUP_DIR/unit.original" <SYSTEM_UNIT_DIRECTORY>/<SERVICE_NAME>
cp -p "$BACKUP_DIR/env.original" "$ENV"
chown root:root "$ENV" && chmod 600 "$ENV"
systemctl daemon-reload
printf 'PASS original unit/config restored; old media retained. Reconcile new files and service-specific ACL changes before the prior approved process is restarted.\n'
)
```
