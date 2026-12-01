# Operator manual verification for Unreleased changes

All steps begin **Pending Manual Validation**. Record date, environment, exact commit, observed result and browser Network/Console evidence. The prior v1.0.0 operator report is separate and does not validate this working tree.

1. In an approved isolated environment, compare the running process version, footer, `/status`, `/admin/production` and any enabled OpenAPI metadata. They must use one configured `APP_VERSION`. Check the startup log for the same value without secrets. Confirm the deployed source commit separately from the v1.0.0 tag.
2. In ko, en, ja and zh-CN, inspect home, guide `/beta`, policy pages, registration, member and administrator dashboards, project/release pages, status and error pages. Production should show service guide wording, while beta route compatibility remains. Check language fallback, theme modes and Hue, keyboard navigation and screen reader labels.
3. In browser Network and Console, inspect same-origin CSS/JS loading, enforced CSP, no inline script/style violations, HTTPS origin, redirect chains and no loopback URL exposure. Test representative signed-CSRF forms, authentication, ownership denials and private media/release access. For any failed-looking POST, inspect its server response and resulting data before retrying to avoid duplicates.
4. Review actual environment keys and approved policy bundle versions without publishing values. Verify the exact policy SHA-256 using approved operator procedure and compare with the configured pin. Confirm consent records and whether a future policy revision requires renewed acceptance; the current source does not automatically block all existing accounts for reacceptance.
5. Validate the actual Alembic current/head and model-to-schema differences after backups using administrator-controlled read-only procedures. Do not apply a migration for this audit. Verify role grants and feature gates. Record any mismatch separately from source review.
6. Check local and remote peeled release/rollback tags and, separately, whether a GitHub Release page was published. Verify the existing security/license/legal audit issues and retain their open status until their own evidence is supplied.
7. In an approved isolated environment, enable optional API documentation with both public and admin access settings. Verify `/docs` and `/redoc` redirect to `/openapi.json` only for authorized clients, no CDN or inline resources load, and the main CSP is present. Production documentation remains disabled.
8. With controlled test data in isolation, check ordinary member, author, project manager and moderator views of a discussion, reply, project comment and release comment under both ordinary hide and moderation restriction. Verify no body, report control, reply path or notification target leaks when `moderation_hidden` is true, including a deliberately inconsistent `hidden=false` record. Check concurrent moderator restriction and member edits for clean denial or serialization. Do not alter production records for this check.
9. With two isolated test accounts, verify a bilateral block prevents a new follow while an existing follow can still be removed through the established unfollow path. Record any pre-block follow relationship separately; this source change does not delete historical relation data.

No automated browser, Python test, HTTP request, production database operation or service restart was run by this audit. The administrator alone may mark a manual check **Manual Validation Passed** or **Manual Validation Failed** after performing it.

## Operator command set (not executed by this audit)

Run from `/volume1/glitter/dev-hub` over authorized DSM SSH. Commands that load the external environment read it only and print Boolean or nonsecret summaries. The two existing preflight scripts connect to the configured database for read-only checks; their success does not prove full schema equivalence. Do not paste the environment file or policy content into a report.

| Check | One-line command | Scope |
| --- | --- | --- |
| Git working tree | `git status --short && git rev-parse HEAD && git tag --points-at cf4fdaef5271216d8ce7864d87668b2a7c30ea77` | Local only; check remote tags separately |
| Git diff integrity | `git diff --check && git diff --stat` | Tracked changes; inspect untracked files separately |
| Security preflight | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from scripts.security_preflight import main; main()'` | Configuration and storage, no DB option |
| Security schema preflight | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); import sys; sys.argv=["security_preflight","--schema"]; from scripts.security_preflight import main; main()'` | Read-only revision and selected indexes |
| Production preflight | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from scripts.production_preflight import main; main()'` | Read-only application checks and selected schema checks |
| Alembic revision | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from alembic.config import main; main(argv=["current","-v"])'` | Read-only revision query; do not run `upgrade` |
| Schema comparison | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from sqlalchemy import inspect; from app.core.config import get_settings; from app.core.database import make_engine, Base; import app.core.models; e=make_engine(get_settings()); i=inspect(e); expected=set(Base.metadata.tables); actual=set(i.get_table_names()); print("missing_tables",sorted(expected-actual)); print("extra_tables",sorted(actual-expected)); print("column_name_differences",[(t,sorted(set(Base.metadata.tables[t].columns.keys())-{c["name"] for c in i.get_columns(t)}),sorted({c["name"] for c in i.get_columns(t)}-set(Base.metadata.tables[t].columns.keys()))) for t in sorted(expected&actual) if set(Base.metadata.tables[t].columns.keys())!={c["name"] for c in i.get_columns(t)}]); e.dispose()'` | Read-only table and column names only; types, constraints and grants require separate operator comparison |
| Schema detail reflection | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from sqlalchemy import inspect; from app.core.config import get_settings; from app.core.database import make_engine; e=make_engine(get_settings()); i=inspect(e); print([(t,[(c["name"],str(c["type"]),c["nullable"],str(c["default"])) for c in i.get_columns(t)],[(x["name"],x["column_names"]) for x in i.get_indexes(t)],[(x["name"],x["column_names"]) for x in i.get_unique_constraints(t)],[(x["constrained_columns"],x["referred_table"],x["referred_columns"]) for x in i.get_foreign_keys(t)]) for t in sorted(i.get_table_names())]); e.dispose()'` | Optional read-only physical schema detail for private comparison with model/migration source; no automatic parity conclusion |
| Policy fingerprint | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from app.core.config import get_settings; from app.core.public_beta import read_policy_file; s=get_settings(); p=read_policy_file(s.beta_policy_file); print("policy_fingerprint_matches",bool(p and p[1]==s.production_policy_sha256))'` | No policy bytes or digest printed |
| Environment permissions | `stat -c '%a %U:%G %n' /volume1/hwi/config/env/dev-hub/.env` | Inspect permissions without content |
| Private storage permissions | `venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv("/volume1/hwi/config/env/dev-hub/.env"); from app.core.config import get_settings; import os,stat; s=get_settings(); print([(label,oct(stat.S_IMODE(os.stat(path).st_mode))) for label,path in (("media",s.media_storage_dir),("releases",s.release_storage_dir))])'` | Effective configured roots; inspect DSM ACLs separately |
| Service status | `systemctl show uvi.dev-hub.service -p ActiveState -p UnitFileState -p User -p Group` | Read-only service state without journal lines; C checks the live process after cutover |
| Service identity | `systemctl show uvi.dev-hub.service -p User -p Group -p EnvironmentFiles -p UMask -p NoNewPrivileges -p ProtectSystem` | Read-only; no unit change |
| Loopback binding | `netstat -tlnp | rg ':8008\b'` | Installed `netstat` and `rg`; verify 127.0.0.1 and process |
| Reverse proxy | Phase 4B operator collection already reported the DevHub upstream and TLS profile; no full `nginx -T` dump is requested here | Recheck only the target server privately after a proxy change; do not print unrelated virtual hosts |
| MIT text | `cat LICENSE` | Compare to [OSI](https://opensource.org/license/mit) and [SPDX](https://spdx.org/licenses/MIT.html) |
| Third-party notices | `cat THIRD_PARTY_LICENSES.md` | Review source and distributed artifact against inventory |
| Installed packages | `venv/bin/python -m pip list --format=freeze` | Runtime version inventory, no license conclusion |
| Optional vulnerability audit | `venv/bin/pip-audit -r requirements.txt` | Only if approved and already installed; may contact advisory service |
| Optional OSV Scanner check | `command -v osv-scanner && osv-scanner --help` | Not installed in the inspected environment; inspect version/options before an approved scan |
| Optional Bandit check | `test -x venv/bin/bandit && venv/bin/bandit --help` | Not installed; use an approved isolated tool environment |
| Optional Gitleaks check | `command -v gitleaks && gitleaks --help` | Not installed; do not publish raw scan findings |
| Optional license metadata | `venv/bin/python -c 'from importlib.metadata import distributions; print("\n".join(sorted("{}=={}: {}".format(d.metadata.get("Name"),d.version,d.metadata.get("License-Expression") or d.metadata.get("License") or "inspect license files") for d in distributions())))'` | Metadata alone is insufficient where a package bundles native code |
| Optional SBOM tool check | `test -x venv/bin/cyclonedx-py && venv/bin/cyclonedx-py --help` | Not installed here. Generate an SPDX or CycloneDX artifact only after confirming the installed CLI and reviewing its output for paths/secrets |

For an approved Windows smoke check, verify that `C:\file-toolkit-tests\.venv\Scripts\python.exe` has Playwright installed, then run the following direct Playwright one-liner in PowerShell. It only reads public pages and prints status and console errors; it does not save reports or artifacts. Do not use this production smoke check for authentication, mutation or attack scenarios. Perform those in a separately approved isolated environment.

```powershell
& 'C:\file-toolkit-tests\.venv\Scripts\python.exe' -c 'from playwright.sync_api import sync_playwright; p=sync_playwright().start(); b=p.chromium.launch(); page=b.new_page(); errors=[]; page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None); [(lambda r: print(path,r.status))(page.goto("https://dev-hub.glitter.kr"+path,wait_until="domcontentloaded")) for path in ("/","/status")]; print("console_errors",errors); b.close(); p.stop()'
```

The optional security, license and SBOM tools were not installed or run here. If the installed CLI differs, inspect its `--help` before using the command. GitHub license detection, live proxy/TLS behavior, systemd privilege, package vulnerabilities, policy acceptance records, full database parity, browser CSRF/CSP behavior and third-party redistribution obligations remain separate operator checks.

## Phase 4 operator evidence and scoped follow-up

The operator reports Phase 4A **7/7 Passed**: main/HEAD and both peeled v1.0.0 tags at `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`, 47 modified tracked files, 15 untracked files, clean diff/untracked integrity, application and three policy versions 1.0.0, and the 15-revision source chain. This is operator-provided evidence for the Unreleased working tree, not evidence that the active process runs that tree. Phase 4B information collection reports database current/head `0015_production`, passing security/production preflights, approved policy/fingerprint and production gates. The operational security findings below keep Phase 4B final acceptance **Open**. The active unit is inactive/disabled while a root-owned SSH-session Uvicorn process holds `127.0.0.1:8008` with reload and debug logging. Do not infer service-unit hardening from the inactive unit definition.

The following is **one optional, read-only, service-scoped follow-up collection** for the remaining 4C access questions. It does not display environment values, process arguments, Nginx configuration or contents of private files. Run as the authorized DSM administrator only when collecting the next operator evidence. The `sudo -n` probes report `NO_OR_UNVERIFIED` on either access denial or sudo failure; do not treat that result as proof of denial. Keep raw ACL records private and report only the relevant effective conclusions. This command is provided, not executed by the audit.

```sh
cd /volume1/glitter/dev-hub && ( SERVICE=uvi.dev-hub.service; ENV=/volume1/hwi/config/env/dev-hub/.env; POLICY=/volume1/hwi/config/env/dev-hub/beta-policy.json; MEDIA=/volume1/glitter/dev-hub/data/media; NEW_MEDIA=/volume1/hwi/storage/dev-hub/media; RELEASE=/volume1/hwi/storage/dev-hub/releases; printf 'unit\n'; systemctl show "$SERVICE" -p ActiveState -p UnitFileState -p User -p Group -p WorkingDirectory -p UMask -p NoNewPrivileges -p PrivateTmp -p ProtectSystem -p ProtectHome -p CapabilityBoundingSet; printf 'socket\n'; if command -v ss >/dev/null 2>&1; then ss -lntp | awk '$4 ~ /127[.]0[.]0[.]1:8008$/ {print $4,$NF}'; else netstat -lntp | awk '$4 ~ /127[.]0[.]0[.]1:8008$/ {print $4,$NF}'; fi; printf 'identity\n'; for ACCOUNT in devhub http; do if id "$ACCOUNT" >/dev/null 2>&1; then printf '%s exists\n' "$ACCOUNT"; else printf '%s absent\n' "$ACCOUNT"; fi; done; printf 'paths\n'; for TARGET in /volume1/glitter/dev-hub /volume1/glitter/dev-hub/app /volume1/glitter/dev-hub/venv /volume1/hwi/config/env/dev-hub "$ENV" "$POLICY" "$MEDIA" "$NEW_MEDIA" "$RELEASE"; do if [ -e "$TARGET" ]; then stat -c '%A %a %U:%G %n' "$TARGET"; else printf 'ABSENT %s\n' "$TARGET"; fi; done; printf 'effective access probes\n'; for ACCOUNT in http devhub; do if id "$ACCOUNT" >/dev/null 2>&1; then for PAIR in "env:$ENV" "policy:$POLICY" "old_media:$MEDIA" "new_media:$NEW_MEDIA" "release:$RELEASE"; do LABEL=${PAIR%%:*}; TARGET=${PAIR#*:}; if [ -e "$TARGET" ]; then if sudo -n -u "$ACCOUNT" test -r "$TARGET" 2>/dev/null; then printf '%s %s read=YES\n' "$ACCOUNT" "$LABEL"; else printf '%s %s read=NO_OR_UNVERIFIED\n' "$ACCOUNT" "$LABEL"; fi; fi; done; fi; done )
```

Review the service-specific DSM ACL entries privately with `synoacltool -get` on the exact parent, policy, media and release paths before any change; Linux mode alone is insufficient. The target `RELEASE` path in the command is a **candidate** and must be compared privately with the configured `RELEASE_STORAGE_DIR` before it is used for a permission decision. No new account, ACL, file, unit or service change is authorized by this read-only collection.

### Phase 4D–4I acceptance order

| Stage | Evidence required | Status and stop condition |
| --- | --- | --- |
| 4C service identity | Dedicated nonroot UID/GID, no reload/debug, exact ACL access, policy/storage/DB/SMTP/temp/log functionality, single loopback listener, rollback rehearsal | Pending; OPS-01 through OPS-05 remain open until operational proof. Stop on any effective-access or media checksum mismatch. |
| 4D isolated security | Existing test sources and controlled accounts/data for SEC-03, SEC-04, old follows, horizontal/vertical roles, CSRF, request framing, private files, gates and concurrent mutations | Not Executed. Use an approved isolated environment; no production attack or real member data. Failed authorization blocks progression. |
| 4E browser/UI | Operator's four-language/four-theme manual checklist, CSP/headers, signed forms, private content, 303 docs-to-schema behavior and production docs disabled state | Pending Manual Validation. Record browser Network/Console evidence; operator must accept the loss of the old interactive docs viewer. |
| 4F dependencies | Exact deployed versions, advisory results and applicability for direct, transitive and native packages; check tool availability before optional pip-audit, OSV, Bandit or Gitleaks scans | Not Verified. No claim of zero known vulnerabilities without advisory evidence. Synology-patched Nginx 1.23.1 needs vendor advisory/build review, not a version-only verdict. |
| 4G distribution | Confirm source-only, installer instructions, wheelhouse/venv or container scope; exact asset origin, notices, Pillow native obligations and matching SPDX/CycloneDX SBOM only for shipped artifacts | MIT decision Confirmed by Operator; external rights/distribution Not Verified. Source-only publication does not imply binary redistribution. |
| 4H privacy/legal | Actual operator/contact, retention, deletion/backups, processors/transfers, rights and copyright workflow; qualified review of applicable law | Operator facts and Qualified Legal Review Required; approved policy bytes unchanged. |
| 4I release | Close required Critical/High risks and applicable licensing gaps, receive isolated/runtime/browser evidence, independent security and qualified legal review, record residual-risk decision and explicit approval | **Blocked** while OPS-01 High remains. v1.0.1 remains an Unreleased PATCH candidate; no version/tag/deployment action. |

## Phase 4 final acceptance checks — operator execution only

The A/B/C/rollback command blocks for OPS-01 through OPS-05 are maintained in [the production runbook](../production-operations.md#phase-4c-executable-operator-blocks). B is a production change and requires separate approval; this checklist does not execute it. A passing C output is only a local process/storage check. Run the existing security and production preflights **after** the cutover under an operator-controlled environment, then verify actual login, DB/SMTP, upload, release delivery and browser behavior. Do not use the old v1.0.0 browser result as evidence for the restarted Unreleased source.

### 4D: isolated security acceptance

Use a separately approved isolated service, database and storage with synthetic anonymous/member/owner/collaborator/organization/staff identities. The existing tests in `tests/` are source references; their presence is not a passed test. Record actual HTTP status, authorized data visibility, audit rows and resulting state privately. Any unauthorized read/write, CSRF bypass, unexpected private file response, duplicate mutation or sensitive error output fails acceptance. No attack case goes to the public production origin.

| Area | Required observed result |
| --- | --- |
| SEC-03 restriction | Hidden or moderation-restricted discussion/comment/reply is absent from unauthorized lists, details, report targets, notifications, edits and replies; owner and moderator actions respect the independent restriction flag. Concurrent restriction and member edit cannot leave an unauthorized visible change. |
| SEC-04 and historical follows | Either-direction block rejects a new follow; existing relationship can be removed. Operator separately decides whether pre-block follows should persist. No automatic data deletion. |
| Horizontal/vertical grants | Unrelated member cannot read or mutate another member's private resources; moderator, administrator and privacy-staff permissions remain separate. Owner/collaborator/organization grants allow only their recorded scope. |
| Private media/releases | Public and authorized owners obtain only permitted assets; anonymous, blocked or unrelated identities get no private bytes or path disclosure. Storage-key traversal, symlink and malformed-key attempts fail without opening outside the configured root. Download count semantics are preserved. |
| CSRF, framing and body limits | Unsigned/invalid tokens, unsafe cross-site origins, duplicate or unsupported transfer framing and oversized uploads are rejected before mutation; ordinary approved requests still work through the Nginx/Uvicorn chain. |
| Feature gate, concurrency and errors | Disabled gates prevent operations; concurrent role/restriction changes serialize or deny safely; error responses and logs expose no secrets, private messages or internal file paths. |
| Proxy, CSP and headers | Only the trusted loopback proxy affects client IP and HTTPS scheme; HSTS and enforced same-origin CSP appear on representative responses, with no CDN/inline exception. Any conflicting effective Nginx policy is investigated. |

### 4E: integrated manual browser checklist

Record the source revision actually loaded by the tested process, environment, browser, identity, action, expected result and observed result. Perform state-changing cases only with approved test accounts and a recoverable environment. For a failed-looking POST, inspect Network response and resulting state before retrying.

| Flow group | Manual acceptance evidence |
| --- | --- |
| Public and account | Home, status, registration, email verification, login/logout, account settings and privacy request; public version 1.0.0 remains distinct from Unreleased source. |
| Member creation | Project create/edit, unfinished and fileless projects, avatar/cover/gallery upload and authorized media view; private project remains private. |
| Releases and communication | Release notes without files, internal file upload/download and local SHA-256 match against the recorded value, discussion/comment restriction, direct message and notification visibility. |
| Relationships and roles | Follow/block, existing-follow decision, organization/collaboration, moderator, administrator and privacy-staff boundaries. |
| Presentation/security | ko/en/ja/zh-CN, Light/Dark/System/Hue, keyboard flow, same-origin resources, no console errors or CSP violations, HTTPS-only redirects, secure cookies, CSRF and no duplicate POST side effect. |
| Optional docs | In a separate nonproduction configuration, `/docs` and `/redoc` authorize then 303 to `/openapi.json` under main CSP; unauthorized access denies. In production all three routes stay disabled. Operator explicitly accepts or rejects loss of the old interactive HTML viewer. |

### 4F: one operator-run dependency collection block

This block is **not executed by the audit**. It does not install or update anything. It prints local package/build identifiers and availability of optional tools, then runs `pip-audit` only if it is already installed **and** the operator sets `ADVISORY_NETWORK_APPROVED=YES`; that scan may contact an advisory service. Keep raw findings private. An unavailable tool yields `Not Verified`, never a clean security result. Inspect actual options with each tool's `--help` before any later OSV, Bandit or Gitleaks scan. Synology DSM/Nginx advisories require a vendor build/patch comparison outside this offline command.

```sh
(
set -eu
cd /volume1/glitter/dev-hub
printf 'runtime and DSM build\n'
venv/bin/python -V
nginx -v 2>&1
grep -E '^(majorversion|minorversion|buildnumber|smallfixnumber)=' /etc.defaults/VERSION || true
printf 'declared and installed dependencies\n'
cat requirements.txt
venv/bin/python -m pip list --format=freeze
venv/bin/python -m pip check
printf 'Pillow native filenames\n'
if [ -d venv/lib/python3.11/site-packages/pillow.libs ]; then find venv/lib/python3.11/site-packages/pillow.libs -maxdepth 1 -type f -printf '%f\n'; else printf 'not present in this environment\n'; fi
printf 'optional tool availability\n'
for TOOL in venv/bin/pip-audit venv/bin/bandit venv/bin/cyclonedx-py; do if [ -x "$TOOL" ]; then printf '%s available\n' "$TOOL"; else printf '%s unavailable\n' "$TOOL"; fi; done
for TOOL in osv-scanner gitleaks; do if command -v "$TOOL" >/dev/null 2>&1; then printf '%s available\n' "$TOOL"; else printf '%s unavailable\n' "$TOOL"; fi; done
printf 'source-pattern filenames only\n'
rg -l 'unsafe-inline|unsafe-eval|cdn[.]jsdelivr|javascript:|new Function\(' app || true
if [ "${ADVISORY_NETWORK_APPROVED:-NO}" = YES ] && [ -x venv/bin/pip-audit ]; then venv/bin/pip-audit; else printf 'pip-audit=not_executed\n'; fi
)
```

Compare the installed package set with declared constraints and the 39-record prior *local* inventory. Investigate actual CVE/GHSA/OSV applicability, patched builds, native linkage and compatible upgrades before changing a requirement. No advisory result or runtime SBOM has yet been supplied.

### 4G: distribution and license acceptance

Glitter.kr's MIT decision, standard `LICENSE` and `Copyright (c) 2026 Glitter.kr` are settled. Confirm the *actual shipped artifact*: source repository and dependency instructions only, or an archive containing wheelhouse, virtual environment, binary or container. For source-only publication, preserve the project's MIT notice and verified bundled-asset notices; separately installed packages retain their own licenses. For any bundled runtime, inventory exact wheels/native libraries, include required notices/source or relinking material where applicable, and generate a reviewed SPDX or CycloneDX SBOM for that artifact. Do not call the local Pillow package SBOM a Glitter DevHub runtime SBOM. Record `app/static/icons.svg`, repository favicon and shared favicon creator/license/permission evidence before claiming they fall under Glitter.kr's MIT grant. Member projects and uploads retain their own rights. Exact obligations and compatibility for Pillow's optional native components remain **Qualified Legal Review Required** until the distributed build is known. See [the existing license audit](license-audit.md) and [distribution notices](../../THIRD_PARTY_LICENSES.md).

### 4H: one operator fact confirmation record

Provide the facts privately, or mark each `Unknown`. The qualified reviewer then maps confirmed facts to applicable Korean law and any proven additional jurisdiction. This is separate from the confirmed MIT source license. No approved policy bytes, version, fingerprint or acceptance record is changed by this checklist.

| Fact group | Operator confirmation | Qualified review boundary |
| --- | --- | --- |
| Operator and contact | Legal service operator, privacy contact and incident/copyright complaint contact | Verify required public identification and response duties. |
| Processing | Exact collected categories, purpose, access roles and account withdrawal/deletion flow | Compare implementation and approved Terms/Privacy notice. |
| Retention | Database, log, media, release and backup periods; backup expiry/deletion and restore behavior | Assess actual retention and data-subject rights. |
| External parties | Processors, external providers, SMTP/hosting arrangements and any cross-border transfer | Confirm contractual and notice requirements where applicable. |
| Member content | Ownership, limited hosting/use grant, takedown and copyright complaint workflow | Distinguish member rights from Glitter.kr's MIT source license. |
| Community and minors | Community enforcement rules, intended age range and any minors policy | Assess actual audience and applicable protections. |
| Approved policy | Scope, effective text, acceptance/reacceptance and four-language consistency | A proposed revision needs separate approval, new fingerprint and consent treatment. |

### 4I: release decision gate

Require: no open Critical/High finding, OPS-01–05 operational acceptance, SEC-03/04 isolated proof, live service/private-storage function, manual browser evidence, dependency advisory result, applicable external license obligations, operator privacy facts and qualified review, independent security review where required, final Git diff/status and explicit release approval. Record any accepted residual risk separately; acceptance does not transform an unperformed independent or legal review into Passed. Until then `v1.0.1` is an **Unreleased PATCH candidate** and Phase 4I is **Blocked**. Do not change APP_VERSION, policy versions, commit, tag, push or deploy from this checklist.
