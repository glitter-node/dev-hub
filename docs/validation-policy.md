# Validation and deployment policy

This policy applies to every Glitter DevHub version. Read [PHILOSOPHY.md](../PHILOSOPHY.md), [ROADMAP.md](../ROADMAP.md), and [AGENTS.md](../AGENTS.md) before development. Validation must protect people's work, privacy, choices, and ability to use the platform safely.

## Static Review

Developers review source, imports, routes, templates, translations, configuration, authorization, CSRF, CSP, models, migrations, and file handling without starting the application or contacting production. Record the scope and any limitations. Preserve test sources and write source coverage for new behavior where useful, but do not execute Python-based automated tests, pytest, unittest, fixtures, Python validation scripts, Playwright, Selenium, Puppeteer, headless browsers, or automated browser tests as part of development or release validation. Do not automatically install test-only packages in any environment; never install them in production. An unexecuted test is **Not Executed**, never passed or failed.

## Database Schema Validation

The administrator handles backups, migrations, and schema comparisons during an authorized deployment. Record the exact revision and comparison result as **Database Schema Validated** only when evidence is provided. Schema agreement does not demonstrate functional behavior. Source edits must not migrate or seed production, create a test database, or insert test records into production.

## Manual Browser Validation

The [v0.5.0 Communication checklist](v0.5.0-manual-browser-validation.md) remains pending until the operator migration and browser checks are complete.

The administrator uses a real browser against the intended environment and records the action, expected result, observed result, and status for each item. Begin at **Pending Manual Validation**. Only the administrator's reported observation permits **Manual Validation Passed** or **Manual Validation Failed**. See the [v0.4.0 checklist](v0.4.0-manual-browser-validation.md) and the [existing milestone procedures](manual-verification.md). Do not perform browser automation or count static review as browser validation.

## Administrator Approval

The administrator reviews static findings, database evidence, browser observations, unresolved risks, and production settings. Formal release approval is separate from implementation and from each validation stage. A blocked or failed browser item needs an explicit resolution or documented administrator decision before approval.

## Production Deployment

Only the administrator controls production environment changes, storage permissions, backups, migrations, service operations, upload enablement, and release publication. Use the existing external environment file and deployment workflow. Do not assume pytest is installed in the production virtual environment; its absence is normal and is not a deployment blocker. Keep the source version, deployed version, schema revision, browser status, and final approval distinct.

Use these status labels consistently: **Implemented**, **Static Review Passed**, **Database Schema Validated**, **Pending Manual Validation**, **Manual Validation Passed**, **Manual Validation Failed**, **Not Executed**, **Not Applicable**, and **Blocked**. Record the evidence and scope beside each label. Never infer a passed status from an unperformed action.

## Strict CSP implementation

Every version and defect fix must preserve the enforced same-origin CSP and `form-action 'self'`. Keep CSS and JavaScript in same-origin static files, use ordinary HTML forms for ordinary submissions, and keep form actions, button formactions, and POST/303 redirects on validated internal relative paths. Do not add inline CSS or JavaScript, event handlers, JavaScript URLs, dynamic script injection, `eval`, `new Function`, `unsafe-inline`, `unsafe-eval`, CDN dependencies, or ad hoc nonce or hash exceptions. Review method, target, nested forms, base elements, CSRF, route precedence, trailing slash behavior, proxy HTTPS scheme, and redirect destinations together. A browser CSP report must be classified as a blocked form submission or a blocked redirect after POST using administrator-provided Network evidence. Check for a completed mutation before repeating a failed-looking submission.
