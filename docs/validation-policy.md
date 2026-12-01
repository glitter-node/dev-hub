# Validation and deployment policy

This policy applies to every Glitter DevHub version. Read [PHILOSOPHY.md](../PHILOSOPHY.md), [ROADMAP.md](../ROADMAP.md), and [AGENTS.md](../AGENTS.md) before development. Validation must protect people's work, privacy, choices, and ability to use the platform safely.

## Static Review

Developers review source, imports, routes, templates, translations, configuration, authorization, CSRF, CSP, models, migrations, and file handling without starting the application or contacting production. Record the scope and any limitations. Preserve test sources and write source coverage for new behavior where useful, but do not execute Python-based automated tests, pytest, unittest, fixtures, Python validation scripts, Playwright, Selenium, Puppeteer, headless browsers, or automated browser tests as part of development or release validation. Do not automatically install test-only packages in any environment; never install them in production. An unexecuted test is **Not Executed**, never passed or failed.

## Database Schema Validation

The administrator handles backups, migrations, and schema comparisons during an authorized deployment. Record the exact revision and comparison result as **Database Schema Validated** only when evidence is provided. Schema agreement does not demonstrate functional behavior. Source edits must not migrate or seed production, create a test database, or insert test records into production.

## Manual Browser Validation

The v0.6.0 operator record reports revision `0011_collaboration_finalize` applied and 14/14 manual browser validation cases passed. The [v0.6.0 checklist](v0.6.0-manual-browser-validation.md) records that result. Historical checklists retain their original scope and status labels; no status is inferred from static review.

The v0.7.0 operator record reports revision `0012_administration_moderation` applied, application startup passed, `VAL-001` through `VAL-020` passed 20/20, and regression validation passed. `APP_VERSION=0.7.0` application and restart success were not included in the supplied confirmation and remain unconfirmed. See the [v0.7.0 checklist](v0.7.0-manual-browser-validation.md).

The v0.8.0 operator record reports revision `0013_security_performance` applied, application startup passed, `VAL-001` through `VAL-024` passed 24/24, `OPS-001` through `OPS-005` passed 5/5, and total validation 29/29 passed. Security, performance, backup/recovery and regression validation also passed. `APP_VERSION=0.8.0` application and restart success were not included in the supplied confirmation and remain unconfirmed. No measurement values, independent audit result or automated test result is inferred.

The v0.9.0 operator record reports revision `0014_public_beta` applied, application startup passed, `VAL-001` through `VAL-022` passed 22/22, `OPS-001` through `OPS-005` passed 5/5, and total validation 27/27 passed. Service policy publication, policy integrity, registration/email verification, privacy/access control, backup/recovery and regression validation also passed. `PUBLIC_BETA_ENABLED=true` and `BETA_FEEDBACK_ENABLED=true` are reported enabled; `POLICIES_READY`, `REGISTRATION_ENABLED`, `APP_VERSION=0.9.0` application and restart success were not included in the confirmation. No legal review, accessibility certification, independent audit or automated test result is inferred.

The administrator uses a real browser against the intended environment and records the action, expected result, observed result, and status for each item. Begin at **Pending Manual Validation**. Only the administrator's reported observation permits **Manual Validation Passed** or **Manual Validation Failed**. See the [v0.4.0 checklist](v0.4.0-manual-browser-validation.md) and the [existing milestone procedures](manual-verification.md). Do not perform browser automation or count static review as browser validation.

## Administrator Approval

The administrator reviews static findings, database evidence, browser observations, unresolved risks, and production settings. Formal release approval is separate from implementation and from each validation stage. A blocked or failed browser item needs an explicit resolution or documented administrator decision before approval.

## Production Deployment

Only the administrator controls production environment changes, storage permissions, backups, migrations, service operations, upload enablement, and release publication. Use the existing external environment file and deployment workflow. Do not assume pytest is installed in the production virtual environment; its absence is normal and is not a deployment blocker. Keep the source version, deployed version, schema revision, browser status, and final approval distinct.

Use these status labels consistently: **Implemented**, **Static Review Passed**, **Database Schema Validated**, **Pending Manual Validation**, **Manual Validation Passed**, **Manual Validation Failed**, **Not Executed**, **Not Applicable**, and **Blocked**. Record the evidence and scope beside each label. Never infer a passed status from an unperformed action.

## Strict CSP implementation

Every version and defect fix must preserve the enforced same-origin CSP and `form-action 'self'`. Keep CSS and JavaScript in same-origin static files, use ordinary HTML forms for ordinary submissions, and keep form actions, button formactions, and POST/303 redirects on validated internal relative paths. Do not add inline CSS or JavaScript, event handlers, JavaScript URLs, dynamic script injection, `eval`, `new Function`, `unsafe-inline`, `unsafe-eval`, CDN dependencies, or ad hoc nonce or hash exceptions. Review method, target, nested forms, base elements, CSRF, route precedence, trailing slash behavior, proxy HTTPS scheme, and redirect destinations together. A browser CSP report must be classified as a blocked form submission or a blocked redirect after POST using administrator-provided Network evidence. Check for a completed mutation before repeating a failed-looking submission.

## v0.8.0 operational evidence

Source implementation and file integrity do not establish security or performance. Record the actual revision and index definitions, effective proxy policy, query plans and measured resource use, restore rehearsal, dependency review and operator browser observations before release approval. See [v0.8.0 manual and operational checklist](v0.8.0-manual-browser-validation.md).

## v0.9.0 public beta evidence

Source implementation is not public launch approval. Validate revision 0014 and beta permissions, approved policy bytes and exact versions, verified registration, owner-scoped feedback and staff authorization, browser accessibility and regression, operational backup/recovery and support readiness. Record operator evidence in [the beta checklist](v0.9.0-manual-browser-validation.md). Do not infer legal approval or accessibility certification.

## v1.0.0 production evidence

The operator now reports revision `0015_production` applied, 26/26 manual browser cases passed, 8/8 operational cases passed, security and actual-configuration production preflights passed, approved version 1.0.0 policies with matching fingerprint, and production flags active. Record these as operator-provided results. Item-level browser/network logs, effective TLS/HSTS, SMTP delivery, legal review, isolated restore and production-setting startup log were not attached to this documentation request; do not infer them from preflight. The local `v1.0.0` and `rollback-v1.0.0` Git tags resolve to release commit `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`; GitHub Release publication was not verified.

Use [the Production checklist](v1.0.0-manual-browser-validation.md). A successful source package or preflight is not launch approval. Record the exact revision, effective configuration and policy fingerprint, browser and privacy authorization observations, maintenance behavior, actual proxy and mail evidence, backup integrity and isolated restore, incident readiness, and explicit release approval. Do not infer independent audits, legal approvals, accessibility certification or measured service guarantees.
