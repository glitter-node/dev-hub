# Version consistency audit

Current consistency note: the provided Reviewed Base for this `main` source review is `8d49459a1e4b0232548f159938c3bb988bcc8b82`; changes from this review remain Unreleased. Official `v1.0.0` remains at `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`. Operator-provided evidence confirms the stable GitHub Release publication on 2026-12-03 KST at <https://github.com/glitter-node/dev-hub/releases/tag/v1.0.0>. The approved Unreleased Source-3 baseline and isolated Bootstrap result are separate from the Git release, policy versions, installed production revision and deployment state. Earlier audit HEADs below are historical snapshots, not the current source.

## 2026-12-02 follow-up

The baseline and findings below are a prior audit snapshot. Its Reviewed Base is `a6a0bc666a0fdcbf9d15434e9ace6a8b89872d7e`; `v1.0.0` and `rollback-v1.0.0` still point to `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`. Neither is proof of the loaded process or current database revision. At that historical audit time, GitHub Release publication was Not Verified; later operator-provided evidence confirms the v1.0.0 publication. The earlier 0009 Communication operator report and later 0015 Production report are distinct historical observations; DB-001 and UI-003–UI-005 remain individually pending. `APP_VERSION=1.0.0` in the source default and `.env.example` is independent of Git source position, policy versions, Alembic revision and creator release versions. No next platform version was assigned.

## Baseline and outcome

The official release is v1.0.0 Production. The local `v1.0.0` and `rollback-v1.0.0` tags resolve to `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`; the current `main` source is maintenance source after that release. Operator-provided evidence confirms the GitHub Release publication; this local review did not query GitHub. The current working tree contains Unreleased source and documentation changes. Those files were preserved.

The external environment was read only for named non-secret flags and version values: `APP_VERSION=1.0.0`, `APP_ENV=production`, `PRODUCTION_ENABLED=true`, `PUBLIC_BETA_ENABLED=true`, `BETA_FEEDBACK_ENABLED=true`, `COMMUNICATION_ENABLED=true`, `COLLABORATION_ENABLED=true`, `MODERATION_ENABLED=true`, `PRIVACY_REQUESTS_ENABLED=true`, `POLICIES_READY=true`, `REGISTRATION_ENABLED=true`, and `MAINTENANCE_MODE=false`. `PRODUCTION_POLICY_SHA256` and `BETA_POLICY_FILE` are configured but their values are withheld. The approved external bundle metadata reports Terms, Privacy and Community versions `1.0.0`; content and approval were not changed. This is a file observation, not proof of the running process or production schema.

## Findings and changes

- `Settings.app_version` was already the shared application setting. `.env.example` still said `0.9.0` and used date strings for Terms and Privacy. Those three example values now reflect the released baseline, while operator owned configuration remains untouched.
- README, CHANGELOG, ROADMAP, validation policy and the production runbook contained stale claims that the v1.0.0 Git tag did not exist or that HEAD was `c2b05c0`. Active current-state text now records the observed release commit. Historical milestone validation reports were preserved.
- The public status page did not show the configured application version. It now uses `settings.app_version`; startup logging uses the same setting. Footer, administrator production page and FastAPI metadata already used it.
- Production overlay translations already replace the beta title, guide, notice, contact and feedback labels in all four locales. Beta route names and feature flags remain for compatibility. Developer directory labels refer to the opt-in developer profile directory; account administration labels refer to members/users. A wholesale replacement would erase a meaningful distinction.
- No platform SemVer string ordering code was found. Member release version strings are creator data and remain unrestricted. Version responsibilities and change rules are in `docs/versioning-policy.md`.

## Limits

Source static review does not establish a deployed version, effective proxy policy, browser rendering, database revision, policy fingerprint match, GitHub Release page, independent security audit or legal approval. Prior operator validation records remain historical evidence only. No Python, browser automation, HTTP request, migration, service operation, package installation or Git mutation was performed. See `source-integrity.md` and `manual-verification.md` for remaining checks.
