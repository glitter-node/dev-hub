# Version reference matrix

> Historical audit matrix. Its HEAD=tag rows describe an earlier baseline, not the current maintenance source. See [version consistency](version-consistency.md) for the current source/release distinction. Runtime and policy state require fresh operator evidence.

Source review at the v1.0.0 Git baseline plus the current working tree. Runtime observations are limited to read-only external configuration fields and the policy bundle metadata; no application or database request was made.

Current publication note: operator-provided evidence confirms the stable GitHub Release for `v1.0.0` at <https://github.com/glitter-node/dev-hub/releases/tag/v1.0.0>, published 2026-12-03 KST. The earlier matrix observations that publication was Not Verified are historical and remain preserved as historical evidence.

| Version type | Authoritative source | Reference location | Expected value | Observed value | Consistency status | Remediation | Verification status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Released platform | Git `v1.0.0` peeled commit | HEAD, both v1.0.0 tags, README, CHANGELOG, ROADMAP | `cf4fdaef5271216d8ce7864d87668b2a7c30ea77` | Both tags and HEAD match; active docs had stale Git state | Remediated | Updated active docs; preserved historical reports | Static Review Passed |
| GitHub Release publication | GitHub Release record, separately from the tag | Operator-provided publication evidence and active release documents | Stable `v1.0.0`, published 2026-12-03 KST | Publication confirmed by supplied evidence; this local review did not query GitHub | Documented | Linked official release and separated tag/source/maintenance states | Operator Evidence; Local Endpoint Not Queried |
| Application | External `APP_VERSION` via `Settings.app_version` | `.env`, `app/core/config.py`, FastAPI, footer, status, admin, startup log | `1.0.0` | Environment and source default `1.0.0`; `.env.example` had `0.9.0` | Remediated | Corrected example; connected status and log | Static Review Passed; runtime display Pending Manual Validation |
| Schema | Alembic chain | `migrations/versions`, `app/core/production.py` | `0015_production` | Source head and readiness constant match | Passed for source | None | Runtime Schema Verification Not Verified in this audit; prior operator report recorded separately |
| API | Application OpenAPI metadata | `app/main.py` | Application setting until a separate API scheme exists | `settings.app_version`; no independent API version | Passed | None | Static Review Passed |
| Terms | Approved policy bundle and `TERMS_VERSION` | External bundle, `.env`, `app/core/public_beta.py` | `1.0.0` | Both metadata values `1.0.0`; example used date | Remediated | Corrected example only | File fingerprint/runtime acceptance Not Verified here |
| Privacy | Approved policy bundle and `PRIVACY_VERSION` | Same as Terms | `1.0.0` | Both metadata values `1.0.0`; example used date | Remediated | Corrected example only | File fingerprint/runtime acceptance Not Verified here |
| Community | Approved policy bundle | External bundle, policy rendering | `1.0.0` | Bundle metadata `1.0.0` | Passed for metadata | None | Policy legal adequacy Operator Review Required |
| Policy fingerprint | Approved exact bytes and `PRODUCTION_POLICY_SHA256` | `.env`, `app/core/public_beta.py` | Match | Environment pin configured; exact comparison not rerun | Not Verified | Preserve approved bytes and pin | Operator Review Required |
| Member project/release | Member records | `app/core/models.py`, release routes | Creator supplied | Independent of platform version | Passed for design | None | Runtime records Not Verified |
| Dependency | `requirements.txt` | Installation/deployment | Separate constraints | No separate application package version | Passed for source | None | Vulnerability audit Not Verified |
| Static cache | `RevalidatingStaticFiles` | `app/main.py`, layout assets | Cache policy, no duplicate version | CSS/JS revalidate; no asset version constant | Passed for source | None | Browser caching Pending Manual Validation |
| Beta milestone | Roadmap and Git history | ROADMAP, old reports, feature gates | Historical v0.9.0 retained | No v0.6.0–v0.9.0 tags; gates remain useful | Passed | Clarified active docs | Static Review Passed |
