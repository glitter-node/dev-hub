# Development Rules

## 1. Project Philosophy

Read PHILOSOPHY.md and ROADMAP.md before proposing, designing, reviewing, or implementing features.

Glitter DevHub is **For Everyone Who Develops**.

**Develop with Passion. Grow Together.**

## Public repository disclosure and licensing

Keep public documentation free of credentials, private keys, tokens, cookies, member data, unredacted private logs, private backups and unnecessary environment identifiers. Use the public-information rules in [docs/public-disclosure-policy.md](docs/public-disclosure-policy.md) and keep security reporting guidance in [SECURITY.md](SECURITY.md). Preserve the standard MIT text in [LICENSE](LICENSE); use [LICENSE_SCOPE.md](LICENSE_SCOPE.md) to explain project-owned historical source scope without relicensing third-party material, member content or branding.

Center people, including newcomers, professionals, hobbyists, visitors, independent developers, organizations, and creators of unfinished, experimental, open-source, or commercial work.

Respect privacy, ownership, creative freedom, autonomy, accessibility, and independence.

Do not use popularity, follower counts, engagement metrics, or download counts as a measure of developer worth.

Evaluate every feature not only by its technical functionality but also by the value it provides to the people who access and use Glitter DevHub.

Preserve these principles in every version, feature proposal, development instruction, architecture review, UI and UX design, maintenance task, and defect resolution.

## 2. Architecture and Development Principles

Preserve the modular monolith, existing routes, migration history, user data, established application behavior, and backward compatibility.

Use Python 3.11+, FastAPI, Jinja2, SQLAlchemy, Alembic, and MariaDB within the existing application architecture.

Retain external configuration, loopback-bound Uvicorn, the Synology DSM Nginx reverse proxy, HTTPS, HSTS, and the existing trusted proxy configuration.

Use external environment variables for deployment-specific configuration and credentials.

Shared application state must support multiple workers.

Reuse existing modules, services, components, templates, and static resources before introducing new abstractions or dependencies.

Avoid unnecessary external services, infrastructure dependencies, frameworks, and packages.

Do not introduce architectural changes outside the approved version scope.

Do not claim unimplemented or unverified security features are active.

Document implementation limitations, architectural decisions, deployment requirements, and deferred functionality.

## 3. Source Implementation Rules

Keep source comments out of newly written or modified code, except required legal notices, license notices, and metadata.

Keep source messages, system messages, exception messages, and log messages in English.

Use translation resources in app/lang for all user-visible application messages.

Keep HTML markup, CSS, and JavaScript separated.

Use semantic HTML and preserve the existing shared layout and component architecture.

Do not introduce inline styles, inline scripts, or inline event handlers.

Load CSS and JavaScript from separate same-origin static files.

Use shared semantic CSS classes and design tokens.

Preserve existing source organization, naming conventions, and established implementation patterns where they comply with the development and security policies.

Do not commit credentials, private keys, access tokens, environment secrets, or deployment-specific sensitive information.

Keep credentials and sensitive information out of source files, logs, error responses, and generated documentation.

## 4. Content Security Policy and Source Restrictions

### 4.1. Mandatory CSP Compliance

Content Security Policy (CSP) is a mandatory architectural and security requirement of Glitter DevHub.

CSP is not an obstacle to feature implementation.

Every feature, template, component, script, stylesheet, form submission, redirect, and resource-loading mechanism must comply with the existing enforced same-origin CSP.

Security policy takes precedence over implementation convenience.

Do not weaken, disable, remove, replace, or bypass existing CSP directives to resolve application defects or implement new functionality.

Preserve all existing CSP restrictions, including `form-action 'self'`.

Do not introduce additional CSP exceptions without explicit administrator approval and architectural security review.

### 4.2. Prohibited Source Patterns

The following implementation patterns are prohibited in newly written or modified application code:

- Inline JavaScript.
- Inline executable script blocks.
- Inline CSS.
- Embedded style blocks.
- HTML style attributes.
- Dynamically assigned inline styles.
- Inline event handlers, including onclick, onchange, onsubmit, onload, and onerror.
- JavaScript URLs using the javascript: scheme.
- Dynamic script injection.
- Dynamically generated executable scripts.
- Dynamic code execution using eval(), new Function(), or equivalent mechanisms.
- Unsafe insertion of untrusted HTML into the DOM.
- Unauthorized external JavaScript resources.
- Unauthorized external CSS resources.
- Unauthorized external fonts and executable resources.
- External CDN dependencies.
- Unnecessary third-party resource-loading mechanisms.
- Untrusted form submission destinations.
- Untrusted redirect destinations.
- CSP bypass mechanisms.

Do not introduce the following CSP exceptions to work around implementation defects:

- unsafe-inline.
- unsafe-eval.
- Wildcard source permissions.
- Unnecessary external origins.
- Unauthorized nonce exceptions.
- Unauthorized hash exceptions.
- Unnecessary data: or blob: source permissions.

Do not use JavaScript, CSS, HTML, browser APIs, or alternative resource-loading mechanisms to circumvent the existing CSP.

Do not introduce CSP report-only behavior as a replacement for enforced security policies.

### 4.3. JavaScript Implementation

Place executable JavaScript in existing or dedicated same-origin static JavaScript files.

Load JavaScript through external script references in the appropriate shared layout or page template.

Use addEventListener() instead of inline event handlers.

Use semantic HTML attributes, validated data attributes, and existing application interfaces to communicate configuration and state to external JavaScript.

Do not embed executable JavaScript through template expressions or dynamically generated markup.

Treat user-controlled data as untrusted.

Use safe DOM APIs and textContent for untrusted textual content.

Do not insert untrusted content through innerHTML, outerHTML, insertAdjacentHTML(), document.write(), or equivalent HTML insertion mechanisms.

Use native browser functionality whenever JavaScript is unnecessary.

Do not require JavaScript for ordinary form submissions unless the feature has an established functional requirement for it.

Preserve accessibility and keyboard interaction when implementing JavaScript behavior.

### 4.4. CSS Implementation

Place CSS in existing or dedicated same-origin static stylesheets.

Use semantic CSS classes, shared design tokens, predefined state classes, and approved theme resources.

Do not use inline style attributes, embedded style blocks, JavaScript-generated style elements, or dynamically assigned inline styles.

Use class changes and semantic attributes for dynamic visual states.

Preserve compatibility with Light, Dark, System, and Adaptive Hue.

Do not introduce external stylesheets, external font dependencies, or CDN resources without explicit architectural approval.

### 4.5. Form Submission Security

Preserve the existing `form-action 'self'` directive.

Use standard semantic HTML forms for ordinary submissions.

All internal form action and button formaction destinations must resolve to trusted same-origin application routes.

Prefer validated root-relative application paths for internal form submissions.

Preserve signed CSRF tokens and server-side CSRF validation for state-changing operations.

Preserve authentication, resource ownership, visibility restrictions, and server-side permission checks.

Review the following when implementing or modifying forms:

- Form action.
- Form method.
- Form target.
- Button type.
- Button formaction.
- Button formmethod.
- Nested or invalid HTML forms.
- HTML base elements.
- CSRF token generation and validation.
- Route registration and precedence.
- Route parameter validation.
- Trailing-slash behavior.
- Middleware execution order.
- Reverse proxy compatibility.
- Redirect destinations.

Do not submit sensitive or state-changing application forms to external origins.

Do not use client-side validation as a replacement for server-side validation.

Do not bypass form submission restrictions by replacing ordinary HTML submissions with JavaScript requests.

### 4.6. Redirect Security

Prefer validated internal root-relative paths for application redirects.

Use the Post/Redirect/Get pattern with HTTP 303 See Other where appropriate after successful state-changing POST requests.

Do not construct redirect destinations from untrusted user input or untrusted request headers.

Validate redirect destinations before use.

Reject unauthorized external origins, protocol-relative URLs, unsafe schemes, and malformed internal paths.

Do not redirect failed POST requests to external error destinations.

Use appropriate same-origin error responses or validated internal destinations.

Prevent unintended HTTP and HTTPS scheme mismatches, cross-origin redirects, trailing-slash redirect conflicts, and exposure of internal loopback addresses.

Preserve submitted data where appropriate when returning validation errors.

Review redirect chains and their compatibility with the enforced CSP.

### 4.7. Reverse Proxy Compatibility

Preserve compatibility with the existing Synology DSM Nginx reverse proxy and loopback-bound Uvicorn architecture.

Respect the public HTTPS origin and the existing trusted proxy configuration.

Do not expose internal application ports or internal loopback addresses to public clients.

Do not expand trusted proxy addresses or forwarded-header trust boundaries to resolve application defects.

Review absolute URL generation, request scheme handling, forwarded headers, route generation, and redirect responses when investigating proxy-related issues.

Do not modify DSM-generated configuration.

Do not modify production environment files, Nginx configuration, TLS configuration, HSTS configuration, or system service configuration without explicit administrator approval.

### 4.8. CSP Defect Investigation and Resolution

When a CSP violation occurs, investigate and correct the underlying implementation rather than weakening the security policy.

Distinguish between script execution violations, style violations, resource-loading violations, form submission violations, and redirect-related violations.

Do not assume that a form-action violation is caused by inline JavaScript.

Determine whether the browser blocked the initial form request or a redirect after server-side POST processing.

Review relevant templates, routes, response headers, redirect chains, middleware, static resources, proxy behavior, and potentially overlapping CSP policies.

Use actual source evidence and administrator-provided browser observations when determining the root cause.

Do not claim a root cause has been confirmed when the available evidence is insufficient.

Do not assume that a browser CSP error means that no server-side operation occurred.

Consider duplicate submissions, duplicate records, unintended state changes, and repeated transactions when a POST request may have succeeded before a redirect was blocked.

Review related routes and shared components for the same defective implementation pattern.

Do not introduce JavaScript workarounds, external resource dependencies, or CSP exceptions to conceal the underlying defect.

### 4.9. CSP Validation

Perform static source review for prohibited source patterns, same-origin resource loading, form destinations, redirect behavior, and CSP compatibility.

Review newly written and modified HTML, Jinja2 templates, CSS, JavaScript, Python routes, middleware, and response generation.

Review existing shared components and related routes for regressions when modifying common implementation patterns.

Provide administrator-controlled manual browser validation procedures covering:

- Browser console errors.
- CSP violations.
- Static resource loading.
- Form submissions.
- POST response behavior.
- Redirect chains.
- HTTP and HTTPS origin consistency.
- CSRF validation.
- Authentication and authorization.
- Duplicate submission risks.
- Affected application functionality.

Follow docs/validation-policy.md for all validation activities.

Do not execute automated browser tests, Python validation scripts, or HTTP requests as part of source-only development.

Do not report runtime CSP compliance as confirmed solely from static source review.

These CSP requirements apply to every current and future version of Glitter DevHub.

## 5. Authentication, Authorization, and Application Security

Preserve existing authentication, session management, account security, and administrative authorization policies.

Use authenticated user IDs for ownership and authorization decisions.

Perform server-side permission checks on every protected read and write operation.

Do not rely on hidden interface elements, disabled buttons, client-side validation, or JavaScript restrictions as authorization mechanisms.

Preserve signed CSRF validation for state-changing operations.

Use parameterized SQL and existing SQLAlchemy query mechanisms.

Validate and normalize untrusted input at appropriate application boundaries.

Keep private content out of public queries, public responses, search results, activity feeds, and unauthorized media delivery.

Preserve safe Markdown rendering and prevent unsafe HTML output.

Preserve existing resource visibility and ownership restrictions.

Do not expose credentials, private paths, internal configuration, sensitive exception details, or unauthorized resource information.

Preserve administrative permission checks and existing audit mechanisms.

Do not claim malware scanning, digital signature verification, or other security capabilities are active unless they have been implemented and appropriately verified.

## 6. Database and Migration Rules

Preserve existing routes, user data, database constraints, and migration history.

Keep database schema changes in Alembic.

Do not create or modify database schemas at application startup.

Do not run migrations against production as part of source changes.

Do not seed production databases as part of development.

Do not create test databases or insert test data into production.

Review migration dependencies, model relationships, indexes, foreign keys, uniqueness constraints, and downgrade behavior.

Preserve data integrity and backward compatibility wherever possible.

Document destructive migration behavior, rollback limitations, and required recovery procedures.

Apply new or pending revisions only during an operator-controlled deployment after appropriate database and file storage backups.

Database schema validation and production migration execution are controlled by the administrator.

Do not treat a successful schema comparison as proof of application or browser behavior.

## 7. Localization Rules

Use translation resources in app/lang for all visible application UI.

Preserve support for:

- Korean (ko).
- English (en).
- Japanese (ja).
- Simplified Chinese (zh-CN).

Keep source messages, system messages, and log messages in English.

Do not hardcode untranslated user-visible interface messages in templates, JavaScript, routes, or services.

Preserve existing locale selection, locale persistence, fallback behavior, and translation-loading mechanisms.

Review translation completeness when adding or modifying interface elements.

Preserve consistent terminology across pages, components, languages, and application features.

Distinguish release publication from resource visibility in all supported languages.

## 8. UI, UX, Accessibility, and Theme Rules

Design interfaces around the people who access and use Glitter DevHub.

Support newcomers, experienced developers, hobbyists, professionals, visitors, and creators at every stage of development.

Use shared layouts, semantic HTML, reusable components, and shared semantic design tokens.

Preserve responsive layouts and keyboard accessibility.

Provide clear labels, instructions, validation messages, empty states, and meaningful action feedback.

Do not display untouched required input fields as errors before appropriate user interaction or submission.

Distinguish ordinary actions, state-changing actions, destructive actions, and security-sensitive actions.

Use consistent terminology for resource ownership, visibility, lifecycle states, publication, archival, and deletion.

Support Light, Dark, System, and Adaptive Hue without inline styles or scripts.

Adaptive Hue changes low-chroma canvas, surface, border, and interactive layers in light and dark modes.

Keep neutral text and fixed success, warning, danger, and security colors independent of the user's hue.

Check text contrast and essential non-text contrast against rendered adjacent colors during administrator-controlled browser validation.

Generate sRGB hue palettes from OKLCH coordinates as static CSS.

Retain the existing strict CSP when implementing theme behavior.

Reuse the existing theme preference route, cookie, and database field.

Do not introduce inline CSS or JavaScript-generated style attributes for theme customization.

Preserve accessibility, readability, and consistent visual hierarchy across supported themes and languages.

## 9. Developer and Project Management Rules

Use authenticated user IDs for ownership.

Preserve developer profile visibility, project visibility, and resource access restrictions.

Keep private content out of public queries and unauthorized media delivery.

Use the existing shared category and technology tables.

Support personal, experimental, unfinished, open-source, and commercial projects without imposing unnecessary participation requirements.

Do not require external repository hosting or third-party services for ordinary project participation.

Store uploads outside the static tree.

Re-encode supported images using existing approved processing mechanisms.

Preserve upload validation, storage limits, ownership checks, and authorized media delivery.

Retain pending media cleanup records when unlink operations fail.

New pages must inherit the shared layout, translation resources, semantic theme tokens, and existing security architecture.

Apply pending database revisions through Alembic only during operator-controlled deployment.

Never migrate or seed production as part of source edits.

## 10. Release Management Rules

For every official release, update the repository-managed notes under `docs/releases/` and keep them consistent with the tagged source, `CHANGELOG.md`, `README.md` and `docs/versioning-policy.md`. Distinguish the official Git tag, GitHub Release publication, maintenance source and rollback checkpoints. Record operator-provided publication evidence without claiming that this source review queried GitHub. Keep post-release changes Unreleased until an operator approves the version, validation, commit, tag and publication.

When documenting dependencies, distinguish exact direct pins, fresh-install constraints, transitive dependencies, historical environment observations, deployed packages, vulnerability assessments and SBOMs. Do not describe exact `requirements.txt` pins as a complete dependency lock.

Keep `SECURITY.md` aligned with the current source implementation and label older audit descriptions as historical. Do not invent a private vulnerability reporting channel; if GitHub configuration is unverified, record that operator configuration and channel verification are pending.

Use project ownership and visibility restrictions on every release-related read and write operation.

Preserve the distinction between release lifecycle states, release types, and resource visibility.

Support release notes and development milestones without requiring downloadable files or external distribution links.

Treat unfinished and experimental releases as valid creative work.

Keep published version identifiers and published assets immutable.

Preserve safe Markdown rendering and structured changelog functionality.

Preserve private file storage, authorized file delivery, upload restrictions, and SHA-256 integrity information.

Do not expose private release files through static resource paths.

Record approved download requests separately from external distribution link clicks.

Do not represent approved download requests as completed file transfers.

Do not use download statistics as a measure of developer worth.

Preserve pending release file cleanup records when unlink operations fail.

Document storage consistency limitations and file cleanup procedures.

Preserve administrator authorization and audit requirements for release restrictions and operational actions.

Apply new revisions only during an operator-controlled deployment after database and release storage backups.

Provide administrator-controlled manual browser validation procedures.

Do not report unexecuted release validation checks as passed.

## 11. Manual Validation Policy

For every current and future version, follow [docs/validation-policy.md](docs/validation-policy.md).

Preserve existing test sources.

Add test source coverage for new or modified behavior where useful.

Test source creation does not authorize automated test execution.

Do not execute the following as part of development or release validation:

- Python-based automated tests.
- pytest.
- unittest.
- Automated test fixtures.
- Python validation scripts.
- Playwright.
- Selenium.
- Puppeteer.
- Headless browsers.
- Automated browser tests.
- Automated browser interaction.
- HTTP validation requests during source-only tasks.

Do not automatically install pytest, browsers, or other test-only packages in any environment.

Never install test-only packages into production.

Do not create a test database or insert test data into production.

Perform static source review and prepare procedures for an administrator to validate the application in a real browser.

The administrator controls:

- Database schema validation.
- Production deployment.
- Service operation.
- Manual browser validation.
- Security validation.
- Final approval.

Keep the following validation statuses distinct:

- Implemented.
- Static Review Passed.
- Database Schema Validated.
- Pending Manual Validation.
- Manual Validation Passed.
- Manual Validation Failed.
- Not Executed.
- Not Applicable.
- Blocked.

Only mark manual validation passed or failed after the administrator provides actual validation results.

Never treat static source review, successful source modification, application startup, or database schema comparison as proof of browser behavior.

Do not claim complete security validation, deployment readiness, or release approval while required administrator validation remains incomplete.

Document observed defects, affected functionality, reproduction procedures, expected behavior, actual behavior, and remaining limitations.

After a defect is corrected through source changes, retain Pending Manual Validation until the administrator performs the required browser revalidation.

## 12. Production Safety Rules

Preserve the existing production infrastructure and deployment architecture.

Do not modify production resources as part of source-only development.

Do not perform the following without explicit administrator authorization:

- Start or restart application services.
- Stop application services.
- Apply database migrations.
- Modify production database contents.
- Create or seed database schemas.
- Edit production environment files.
- Modify production storage.
- Change file ownership or permissions.
- Delete production files.
- Modify Nginx configuration.
- Modify DSM-generated configuration.
- Modify TLS or HSTS configuration.
- Expand trusted proxy settings.
- Change public network exposure.
- Install or upgrade production packages.

Document required administrator operations separately from source implementation work.

Preserve database and file storage backup requirements.

Do not assume that database rollback automatically restores uploaded files or release storage.

Do not execute operational commands merely because they are included in documentation or deployment instructions.

## 13. Git and Release Management Rules

Preserve the existing Git repository, branches, tags, commit history, and working tree changes.

Review existing changes before modifying source files.

Do not overwrite or discard unrelated administrator changes.

Do not commit credentials or sensitive deployment configuration.

During source-only tasks, do not perform:

- Git commit.
- Git push.
- Git tag creation.
- Git reset.
- Git clean.
- Destructive checkout or restore operations.
- History rewriting.
- Force pushes.

Read-only Git inspection and git diff --check are permitted.

Git commits, pushes, release tags, rollback tags, and final release publication require explicit administrator authorization.

Do not create release tags before the required validation and final approval are complete.

Preserve version-specific implementation scope and release history.

Do not treat a source version change as evidence of production deployment, successful manual validation, or final release approval.

## 14. Implementation and Reporting Requirements

Before implementation, review the project philosophy, roadmap, development rules, existing architecture, relevant source files, and current working tree.

Evaluate the intended user value, implementation scope, security implications, compatibility requirements, and operational impact.

Implement only the approved feature or defect resolution scope.

Preserve existing functionality and security requirements.

Perform static source review of newly written and modified files.

Review affected shared components and related routes for regressions.

Run git diff --check where appropriate.

Document the following in implementation reports:

- Implementation summary.
- User value and philosophy alignment.
- Architecture changes.
- Created and modified files.
- Database changes.
- Configuration changes.
- Storage changes.
- Security and CSP review.
- Static validation results.
- Required administrator operations.
- Manual browser validation procedures.
- Known limitations.
- Deferred functionality.
- Remaining defects.
- Git status.
- Release readiness.

Clearly distinguish implemented functionality, static review results, administrator-provided validation results, unexecuted checks, unresolved defects, and final approval.

Do not claim work has been executed, validated, deployed, or approved when it has not.

Implementation reports should be written in Korean unless the administrator requests another language.

Project source code, system messages, log messages, and development policy documents remain in English.

## 15. Permanent Development Principles

For v0.5.0 Communication, keep the feature gate disabled until the administrator verifies the live schema and browser behavior. Report detail access may show only the submitted report and a single reported message snapshot; administrator access must never expose an entire private conversation. Revision `0009_communication_schema_sync` is reported as applied, but DB-001 and UI-003 through UI-005 retain their recorded operator browser rechecks. Source review and unexecuted tests do not establish runtime acceptance.

All development decisions must remain consistent with PHILOSOPHY.md, ROADMAP.md, AGENTS.md, and docs/validation-policy.md.

Security requirements must not be weakened for implementation convenience.

Existing user data, privacy, ownership, creative freedom, accessibility, autonomy, and independence must be respected.

Technical functionality is not the sole measure of development success.

Every feature must provide meaningful value to the people who access and use Glitter DevHub.

These development rules apply to every current and future version, including feature proposals, architecture reviews, implementation tasks, UI and UX design, maintenance, security reviews, defect resolution, validation, and release preparation.

**Security by Design.**

**Security Policy First, Implementation Second.**

**For Everyone Who Develops.**

**Develop with Passion. Grow Together.**
