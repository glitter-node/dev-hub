# Manual browser verification

> This file retains milestone-era procedures and historical results. The later v1.0.0 operator report states `0015_production` applied; the 0009 report below is an earlier observation, not the current live revision. DB-001 and UI-003–UI-005 retain their recorded rechecks. New Unreleased source validation is in [audit manual verification](audit/manual-verification.md).

The v0.6.0 operator record reports `0011_collaboration_finalize` applied, application startup passed and 14/14 v0.6.0 browser validation cases passed. See the [v0.6.0 checklist](v0.6.0-manual-browser-validation.md). Historical v0.5.0 checklist entries remain labeled according to their original recorded scope.

REG-001 is a historical v0.5.0 homepage recheck and remains limited to that recorded scope. The v0.6.0 checklist records the later operator-reported 14/14 browser result, including the applicable regression and Communication checks. Do not infer additional historical v0.5.0 results beyond the operator's recorded v0.6.0 scope.

DB-001: **Open**. The operator browser check returned HTTP 500 for `GET /communication/unread` because the applied `0008_communication` schema did not contain `project_comments.hidden`, while `notification_visible_filter()` correctly applied the current hidden-content policy. The source does not remove the filter. The administrator subsequently reported `0009_communication_schema_sync` as applied, and a later Production report states `0015_production` applied. Repeat the read-only schema inspection and Communication browser checks; close DB-001 only after the administrator confirms the response is no longer 500.

The [persistent validation policy](validation-policy.md) applies to all milestones. For v0.4.0, use the [status-tracked manual browser checklist](v0.4.0-manual-browser-validation.md). Existing milestone procedures below remain reference material. The v0.4.0 checklist records the administrator-reported results and distinguishes passed items from items not executed.

## v0.4.0 Release Management

The administrator reports that separate database backup and schema validation at revision `0007_release_management` are complete and has accepted v0.4.0. Release uploads remain disabled unless the administrator enables them through the normal operating procedure. The recorded browser results are limited to the checklist scope; unexecuted items remain explicitly unexecuted. This documentation change does not run Python, browser automation, live HTTP checks, migrations, or service operations.

1. As a guest, verify the registration policy, login and logout. As a member, open the developer profile, create and edit a project, change its visibility, and confirm the dashboard still works. Verify discovery, search, follows, likes, bookmarks, activity feed and existing administrator pages.
2. In the project dashboard, open Releases and create a draft with version `v1.0.0`, title only, and no assets. Expect stored/displayed `1.0.0` and a private owner detail. Edit summary and Markdown notes; preview and compare the rendered result with the final detail.
3. Try `1.0`, `01.0.0`, `1.0.0-alpha.01`, duplicate `1.0.0` and `v1.0.0`. Expect invalid formats and duplicate normalized versions to be rejected. Create `1.1.0-alpha.1`, `1.1.0-beta.1`, `1.1.0-rc.1`, and `1.1.0+build.1` with matching types. Confirm mismatched types fail.
4. Add one each of Added, Changed, Deprecated, Removed, Fixed and Security changelog entries, then delete one draft entry. Confirm order and translated category labels. Put HTML, script tags, event attributes, `javascript:` links and external HTTPS links in notes; preview and published output must escape active content and keep safe links only.
5. Add an HTTPS external destination; reject HTTP, embedded credentials, unsafe schemes and malformed addresses. Confirm the destination is identified as external, opens safely, and increments external clicks without increasing internal download counts. Do not expect DevHub to verify external file metadata.
6. With `RELEASE_UPLOAD_ENABLED=true` only after operator setup, upload an allowed file, reject a disallowed extension, mismatched media type, invalid magic bytes, oversized body and unsafe filename. Confirm file size, SHA-256 and copy control. Download through `/release-assets/{id}/download`, compare the checksum locally, and check the response is an attachment. Confirm a missing stored file returns a safe error and does not increment the counter.
7. Publish a release by typing `publish`. Confirm public history, project detail highlight, release detail, asset links and a single activity entry. Retry publication and expect no second entry. Attempt to change the version or replace/delete a published asset and expect rejection. Archive by typing `archive`; confirm it leaves latest highlights but remains in public history and can be downloaded unless restricted.
8. Create a draft release without assets and delete it by typing `delete`; confirm it disappears. Confirm release file cleanup records are reconciled after asset or project deletion, including a simulated unlink failure. A stale cleanup record referencing an active asset must not remove that file. Inspect partial `.part` files manually after a simulated filesystem failure. Back up file storage independently from the database.
9. Create stable and pre-release versions in nonlexical order, including build metadata. Verify latest stable and latest pre-release are separate, a project with only pre-releases shows no stable label, and previous versions link correctly.
10. Check guest, owner, different member and administrator access to public, private and draft releases. Try direct guessed release and asset IDs, and change the parent project from public to private. Expect immediate protection of release details, filenames, checksums, external links and download endpoints. Suspend the owner in a controlled test and verify public access stops. Test missing, restricted and archived assets.
11. Submit state-changing forms without a valid CSRF token and from a foreign Origin; expect rejection. Verify no form mutates through GET. Check the strict CSP and absence of inline scripts/styles on release pages.
12. As an administrator with `content.read`, list and inspect releases. With `release.manage` and `admin.access`, restrict and unrestrict a release and an individual asset with a recorded reason. Confirm restriction blocks public detail or download as appropriate and appears in audit records. Verify an ordinary member cannot access administration actions.
13. Check Korean, English, Japanese and Simplified Chinese on release forms, public details, dashboard, errors and administration. Review Light, Dark, System and Hue palettes, desktop/mobile widths, focus visibility, keyboard navigation, empty states and confirmation labels. Measure rendered text and essential control contrast against adjacent colors.
14. Observe download counters: an authorized GET opening an existing internal file counts once at request acceptance, not at transfer completion; a retry may count again. A GET with a Range header currently receives a full response and counts again. HEAD, denied access and missing files must not count. External redirect clicks remain separate. Do not interpret these numbers as a creator's worth.

## v0.2.0 developer and project milestone

After backing up the database and media directory, installing Pillow, setting `MEDIA_STORAGE_DIR` to a private external directory, reviewing the reverse proxy body limit and applying revision `0005_developer_project` in the normal release process, verify the following in a real browser. These steps were not executed during source development.

1. Confirm existing registration, verification, login, logout, account settings, language and theme preferences, session controls and administrator RBAC still work.
2. As a member, create a private developer profile, edit its text, website, ordered external links and technology stack, then preview it. Verify another member cannot modify it and a guest gets no private detail or avatar.
3. Upload JPEG, PNG and WebP avatars; replace and remove them. Reject malformed, animated, oversized and unsupported files. Confirm image orientation, transparency and removed metadata where relevant.
4. Publish the developer profile. Check the public directory, name and technology filters, pagination, headline, links and public project count. Confirm email, roles and internal account details are absent.
5. Create two private projects with the same slug under different owners; reject a duplicate slug under one owner. Edit name, summary, plain-text description, category, technologies, status and external links. Confirm slug stops changing after first publication.
6. Publish, unpublish and delete a project using POST forms. Confirm deletion requires the exact project name, private details return 404 to other users, and a public project remains accessible when its owner's developer profile is private.
7. Upload and replace cover images; add up to the configured gallery limit, edit alternative text, move images up and down by keyboard, remove images and verify ordering. Check cross-user modification and media ID access are denied.
8. Verify public and private media access before and after visibility changes, including direct image URLs, browser cache headers and missing-image placeholders. Review pending cleanup records separately; do not bulk-delete files from the media directory.
9. Check project, category and technology directories, status/category/technology filters, stable pagination, empty states, owner links, canonical and Open Graph metadata, and sitemap exclusion of private or suspended content.
10. As an authorized administrator, inspect developer and project lists and details. Create, edit, reorder, activate and deactivate categories and technologies; verify referenced records cannot be deleted and ordinary members cannot change the catalog.
11. Check the owner dashboard's profile completion, project counts, recent projects and stored media usage, including pending cleanup records, against actual records. Verify Light, Dark and System themes, Hue tint, focus visibility, mobile layout, all four languages, browser Console and CSP violations on every new page.

Python, Playwright, browser automation, live HTTP checks, migration execution, seed execution and service restart were not performed during this source change.

## Adaptive hue theme

After applying revision `0004_theme_hue` in a backed-up operator-controlled deployment and restarting the application through the normal release procedure, verify the following in a real browser. No checks in this section were automated by this source change.

1. Check the palette icon in the header and open and close its popover.
2. Confirm that the spectrum and slider are one control, with a visible thumb and hue number.
3. Drag, tap and use arrow keys on the slider; confirm immediate preview without navigation.
4. Check red, yellow, green, cyan, blue and magenta positions in light, dark and system modes.
5. Check 0 and 360 at both ends without the thumb jumping while dragging.
6. Change theme mode and language after changing hue; confirm hue remains selected.
7. Navigate and reload, then check guest cookie persistence and signed-in account persistence.
8. Log out and back in, and sign in from a second browser; compare account hue restoration.
9. Change hue in the profile form, then save display name; confirm the latest hue remains.
10. Reset hue from both header and profile; confirm original brand colors return without changing mode, language or profile data.
11. Check rapid repeated changes and the final stored value; inspect Network for one request per settled change rather than one per `input` event.
12. Simulate a failed save in browser developer tools; confirm the preview reverts and an error appears.
13. Check outside click, Escape, focus return, keyboard focus, and popover placement on desktop and mobile.
14. Check contrast for text, buttons, links, focus indicators and selected controls in all three modes, including yellow and cyan.
15. Confirm status badges and danger actions retain their fixed semantic colors.
16. Inspect Console and Network for CSP violations and unexpected requests.
17. Confirm the palette icon reflects the selected accent and that language, mode, palette and account controls fit the header.
18. Confirm the header and profile sliders show the same hue number after either control changes.
19. Verify that a theme mode change does not reset hue, and a hue change does not change mode.
20. In system mode, switch the operating system appearance and check both accent palettes.
21. Confirm a guest choice remains after closing and reopening the browser within the cookie lifetime.
22. Inspect the guest `devhub_hue` cookie attributes without exposing session or CSRF cookie values.
23. Confirm an account choice is restored after signing in from a browser with a different guest hue.
24. Confirm profile Save does not overwrite a newer hue saved from the header.
25. Confirm reset removes the custom hue on both controls and keeps display name and account state.
26. Inspect the final persisted value after quickly selecting several hues and then navigating away.
27. Check that an invalid or failed response does not show a successful save message.
28. Check active navigation, sidebar, pagination, links, form focus, checkboxes and radio buttons for accent inheritance.
29. Check the administrator dashboard, users, roles and audit pages without extra page-wide horizontal scrolling.
30. Check authentication, registration, account settings and error pages for the same accent behavior.
31. Check that keyboard focus stays visible on the slider and returns to the palette trigger after Escape.
32. Confirm normal login, logout, profile Save, language switching and theme mode switching still work.

For each hue `0`, `20`, `75`, `95`, `135`, `175`, `200`, `250`, `275`, `280`, `350` and `360`, inspect both Light and Dark modes on public, account and administrator pages. Check the canvas tint; header and sidebar tint; card, nested panel and input separation; input border; dropdown, popover and dialog contrast; table header and row states; text, icon and button foreground readability; hover, selected and keyboard focus states; fixed success, warning and danger meanings; and original image and logo colors. Use a contrast tool on rendered colors for normal text (target 4.5:1), large text (3:1), and essential control boundaries or state indicators (3:1). Inspect translucent overlays after composition. Confirm persistence and full palette Reset after reload, then check Console and CSP violations. In System mode, change the operating system appearance and confirm the same hue persists across both palettes. These checks must be performed manually in a real browser.

Account and administration UI: as an administrator, confirm sidebar permission visibility, active route highlighting, mobile expand/collapse, live dashboard counts, recent users and audit events, user filters and pagination, translated role details, audit search/date filters, and existing status/role changes with audit entries. As a member, confirm dashboard cards, account settings navigation, success notices, and UTC fallback when browser timezone conversion is unavailable. Check language and theme choices across login, logout, profile changes, and reload. These checks are manual; no Python, Playwright, or browser automation was run.

For the v0.1.0 design system, check the primary navigation, preference dropdowns and user menu on desktop, tablet and mobile. Confirm the current page highlight, keyboard Tab/Arrow/Escape behavior, outside-click closing, and focus return to the trigger. Switch each language on a page with a query string and partially filled form; the URL and non-password fields should remain, while password fields should be blank. Switch light, dark and system without a page reload and then reload to confirm persistence. Verify the local SVG icons, checked option, consent checkbox alignment, link colors and CSP console. These checks are manual; no browser automation was run.

The active `app.main:app` mounts account, developer, project and administrator routes. Apply migrations through `0005_developer_project` and configure the external environment before manually verifying them. Registration is closed until published policies are ready. Python, Playwright, automated HTTP and browser tests were not run for this change.

Use the configured public HTTPS URL after dependency installation and migration. Prepare published terms and privacy documents, SMTP, one administrator and one test member. Do not use production customer accounts for testing.

| URL | Prerequisite and action | Expected result |
| --- | --- | --- |
| `/`, `/static/css/app.css`, `/static/js/app.js`, `/static/favicon.svg` | Open on desktop and mobile | Page and assets load; navigation and focus remain usable |
| Language selector | Submit each of ko, en, ja and zh-CN, then reload | Selected language persists; `html lang` matches |
| Theme selector | Submit light, dark and system, then reload; change OS theme in system mode | Theme persists and system mode follows OS |
| `/register` | Register, then try invalid and duplicate inputs | Valid account is pending; invalid and duplicate inputs are rejected |
| `/verify-email` | Open emailed link, inspect page, submit once, submit again | GET makes no state change; POST activates once |
| `/login`, `/logout` | Try correct and wrong password; submit logout | Login succeeds or fails generically; logout revokes server session |
| `/forgot-password`, `/reset-password` | Request reset and use emailed link twice | GET makes no change; first POST changes password, second fails |
| `/dashboard`, `/settings/profile`, `/settings/security`, `/settings/email`, `/settings/sessions` | Visit signed in and signed out; change profile, password and email; revoke sessions | Member can manage own account; guest is denied; revoked sessions stop working |
| `/verify-new-email` | Open emailed link and submit twice | New address is saved once; previous sessions are revoked |
| `/admin`, `/admin/users`, `/admin/roles`, `/admin/audit-logs` | Visit as member and administrator; search, filter, change status and roles | Member is denied; administrator sees real data and changes are audited |
| `/admin/users/{id}` | Try to suspend the only active administrator or revoke your own administrator role | Request is rejected |
| Any POST form | Remove or alter CSRF token | Request is rejected |
| `/missing`, `/robots.txt`, `/sitemap.xml`, `/favicon.ico`, `/healthz`, `/readyz` | Open each | Error and public assets respond without internal secrets; readiness reflects DB |

In browser developer tools, inspect console errors, CSP violations, session cookie flags and HTTP response codes. Check both desktop and mobile navigation. Confirm an altered CSRF token, a cross-origin form request, and a GET request to a theme change URL do not change state.

## CSP and HTTP headers

Use the Network and Console tabs on the public HTTPS domain. Inspect `/`, `/projects`, `/developers`, `/login`, `/register`, `/dashboard`, `/settings`, `/admin`, and a normal 403 or 404 response. Check that CSS, JavaScript, favicon, language switching, theme switching, mobile navigation, forms, authentication, and error pages still work. Each application response should have one CSP header beginning `default-src 'none'`, with no `unsafe-inline`, `unsafe-eval`, or external source on ordinary pages. Check `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, and the restricted `Permissions-Policy`. Sensitive pages should show `Referrer-Policy: no-referrer` and `Cache-Control: no-store`; token URLs must not appear in outgoing Referer headers. Check 422 and 429 only through normal invalid form and rate limit scenarios; do not induce a service outage to check 500/503.

With documentation disabled, visit `/docs`, `/redoc`, `/openapi.json`, and `/docs/oauth2-redirect`; all should return 404. If the operator explicitly enables admin documentation in an isolated environment, visit `/docs` and `/openapi.json` as guest, member, and administrator; only the administrator should reach the schema. Authorized `/docs` and, when enabled, `/redoc` should redirect within the same origin to `/openapi.json`. If public documentation is explicitly enabled, visitors may read the schema. `/docs/oauth2-redirect` should remain 404 in all modes.

Keep `/docs`, `/redoc` and `/openapi.json` disabled on the public service. If enabled in an isolated environment, verify that the access policy and same-origin CSP work in the browser; no Swagger UI, ReDoc script, external CDN or inline initialization should load. Compare Nginx and upstream headers for duplicate CSP, X-Frame-Options, Referrer-Policy and HSTS. No Nginx configuration was changed here.

## Restricted shared assets

From a client whose **observed** IP is in the configured internal range, open `/`, `/static/css/app.css`, `/static/js/app.js`, `/favicon.ico`, `/favicon.svg`, `/static/gimg/favicon/favicon-32.png`, `/static/gimg/favicon/devhub-site.webmanifest`, `/robots.txt`, and `/sitemap.xml`. Existing readable resources should return 200. The manifest should have an `application/manifest+json` content type. Restricted successful responses should carry `Cache-Control: private, no-store`. Check the Network tab for a single same-origin response without a redirect to an external error page.

From an ordinary external browser that is not a configured bot or blocked IP, `/`, CSS, and JavaScript should remain available. The favicon, manifest, robots, sitemap and shared favicon paths should return direct 404 responses with `Cache-Control: no-store`. An unknown `/static/...` path should also return a direct 404. A missing ordinary page should retain the existing external 303 redirect. The Console may show missing favicon or manifest errors; it should not show a CSP violation involving an external error page. For a blocked IP, expect 403 even if it is internal; do not edit the operational blocklist merely to test this.

Inspect `request.client.host` through existing operational logs or trusted diagnostics when comparing internal and NAT loopback access. Browser checks alone cannot prove resistance to header spoofing, every encoded-path variant, or upstream cache bypass. No automated HTTP request or browser test was run for this change.

# v0.3.0 manual checks

After backing up the database, load the external environment and run `./venv/bin/alembic upgrade 0006_discovery_social` as an operator action. Check `/discover` in all four languages with normal terms, `%`, `_`, empty input and terms over 100 characters. Check project and developer filters, OR technology selection, sort modes, result counts, page links, 20 and 50 item sizes, and language switching with query strings. Check layouts at 320, 360, 375, 390 and 414 pixels, including the two-row mobile header.

With two active accounts and one public developer, verify follow, repeated follow, unfollow and repeated unfollow; verify self-follow is rejected. Verify likes and bookmarks, repeat requests, owner-like rejection and owner-bookmark allowance. Change a project to private and confirm it disappears from discovery, personal lists and feed. Suspend an owner and repeat the checks. Publish and meaningfully edit a project, then verify activity appears in a follower's feed; save without changes and verify no new activity. Confirm private edits create no feed item. Verify admin social read and manage permissions separately, typed removal, audit translation and bookmark aggregate-only display. Review focus and contrast in light, dark and several hue settings. These are manual checks; they were not performed during source editing.

For the UI stabilization pass, verify the home page shows only public latest and popular projects and public active developer profiles, with empty states when those lists are empty. Verify both home CTAs and section links. Verify Discover remains active with a query string, its scope label reads correctly in each locale, and project and developer result headers keep their counts and independent view-all links. On `/projects` and `/developers`, verify the search fields expand on wide screens, technology filters start collapsed and reopen when selections exist, selected counts are visible, and the page-size label is distinct from pagination. Verify dashboard social navigation icons and active states on all five sections, with the page title above the navigation. Repeat at 320, 360, 375, 390 and 414 pixels and check that no horizontal page overflow appears.

Before announcing v0.3.0, verify the deployed external `APP_VERSION` is `0.3.0` and the footer and FastAPI metadata agree. On each of the three administrator social tabs, verify the translated table headers with both empty and populated data, the permission-dependent remove column, search reset, pagination, and audit entries after removal. Verify the shared circular back-to-top control on public, member and administrator pages: it stays hidden near the top, appears after 200px of scrolling, returns to the top, and respects reduced motion. Check keyboard focus, touch behavior, Safe Area, all four languages, light/dark/system modes and several Hue values. Confirm deployment assets and translations are refreshed by the normal operator-controlled rollout.


## v0.7.0 Administration & Moderation

The operator reports `0012_administration_moderation` applied, Application Startup Passed, `VAL-001` through `VAL-020` passed 20/20 and Regression Validation Passed. See [the v0.7.0 manual browser validation checklist](v0.7.0-manual-browser-validation.md). `APP_VERSION=0.7.0` application and restart success were not included in the supplied confirmation and remain unconfirmed.

## v0.8.0 Security & Performance

The operator reports `0013_security_performance` applied, Application Startup Passed, `VAL-001` through `VAL-024` passed 24/24, `OPS-001` through `OPS-005` passed 5/5, Total Validation 29/29 Passed, and Security, Performance, Backup & Recovery and Regression Validation Passed. See [the v0.8.0 manual browser validation checklist](v0.8.0-manual-browser-validation.md). `APP_VERSION=0.8.0` application and restart success were not included in the supplied confirmation and remain unconfirmed.

## v0.9.0 Public Beta

The operator reports `0014_public_beta` applied, Application Startup Passed, `VAL-001` through `VAL-022` passed 22/22, `OPS-001` through `OPS-005` passed 5/5, Total Validation 27/27 Passed, and policy publication/integrity, registration/email, privacy/access, backup/recovery and regression validation passed. See [the v0.9.0 Public Beta checklist](v0.9.0-manual-browser-validation.md). `PUBLIC_BETA_ENABLED=true` and `BETA_FEEDBACK_ENABLED=true` are reported enabled; `POLICIES_READY`, `REGISTRATION_ENABLED`, `APP_VERSION=0.9.0` application and restart success were not included in the supplied confirmation.

## v1.0.0 Production

Use [the Production browser and operational checklist](v1.0.0-manual-browser-validation.md). Begin all cases as Pending Manual Validation. Apply revision `0015_production` with a verified backup before enabling production. Test maintenance in isolation, privacy ownership and staff grants, policy fingerprint and registration gates, retention preview, backup manifest and isolated recovery; confirm public launch separately.
# Equal Choice and Dynamic Theme UI review

All items below are Pending Manual Validation until the operator records actual browser observations. Check each item in Light, Dark, System and representative Hue values where applicable.

| ID | Operator browser check |
| --- | --- |
| UI-001 | Home project and member profile links have equal default emphasis. |
| UI-002 | No participation path appears selected before interaction. |
| UI-003 | Service guide navigation, projects and registration links have equal emphasis. |
| UI-004 | Header sign-in and sign-up links have equal default emphasis. |
| UI-005 | Sign-in and sign-up form submissions remain functional. |
| UI-006 | Only the current navigation item has selected styling. |
| UI-007 | Dropdown default and selected states remain distinct. |
| UI-008 | Dropdown keyboard controls remain functional. |
| UI-009 | Select values submit unchanged through GET and POST forms. |
| UI-010 | Filters reset and preserve submitted values as before. |
| UI-011 | Technology checkboxes toggle and remain aligned. |
| UI-012 | Light surfaces and interactions remain legible. |
| UI-013 | Dark surfaces and interactions remain legible. |
| UI-014 | System theme follows the operating system preference. |
| UI-015 | Accent states update across representative Hue values. |
| UI-016 | Reset restores the configured default Hue. |
| UI-017 | Theme and Hue persist across navigation and reload. |
| UI-018 | Hover, focus, active and selected states remain distinct. |
| UI-019 | Korean text and layout remain readable. |
| UI-020 | English text and layout remain readable. |
| UI-021 | Japanese text and layout remain readable. |
| UI-022 | Simplified Chinese text and layout remain readable. |
| UI-023 | Tablet and mobile layouts avoid unintended horizontal scrolling. |
| UI-024 | Zoom and long translations remain usable. |
| UI-025 | Service guide cards have consistent spacing. |
| UI-026 | Policy text remains unchanged and readable. |
| UI-027 | Member and admin action hierarchy remains appropriate. |
| UI-028 | Destructive actions retain danger meaning and confirmation. |
| UI-029 | Browser console has no related errors. |
| UI-030 | No related CSP violations appear. |
| UI-031 | Native select forms work without JavaScript. |
| UI-032 | Authentication and form submission regressions are absent. |
| UI-033 | Updated static resources revalidate as expected. |
| UI-034 | Text and essential UI contrast meet the intended criteria. |
| UI-035 | Native select menus and custom dropdowns remain usable near viewport edges and with long lists. |

Select follow-up checks, all Pending Manual Validation:

| ID | Operator browser check |
| --- | --- |
| UI-036 | Single Select values, disabled options and required validation work in GET and POST forms. |
| UI-037 | Keyboard arrows, Home, End, Enter, Space, Escape, Tab and character search work. |
| UI-038 | Escape cancels navigation; focus returns to the trigger after selection. |
| UI-039 | Existing input/change listeners and automatic submissions run once. |
| UI-040 | Form reset, restored and programmatically changed values, and dynamically inserted Select options remain synchronized. |
| UI-041 | JavaScript disabled or failed initialization leaves native Select usable. |
| UI-042 | Open menus remain legible across Light, Dark, System and changing Hue. |
| UI-043 | Mobile touch, zoom, viewport edges and long option lists remain usable. |
| UI-044 | Long labels in all four languages remain accessible. |
| UI-045 | Keyboard focus, forced colors, CSP, console and Network remain clear. |
| UI-046 | Multi-select and optgroup controls, if introduced later or added dynamically, remain native. |

Layout follow-up checks, all Pending Manual Validation. Recheck UI-001 through UI-046 where shared page spacing, filters, pagination, themes or Select menus are involved; retain all historical results.

| ID | Operator browser check |
| --- | --- |
| UI-047 | Terms, privacy and community policy panels keep headings, versions, body text and return links aligned without excess side space; approved text and versions remain unchanged. |
| UI-048 | Home, service guide, authentication, project and member pages retain their intended full, focused or card layouts and equal-choice actions. |
| UI-049 | Search, technology filters, Custom Select, form actions and reset work at 320, 360, 390, 480, 768, 1024 and 1280 CSS px. |
| UI-050 | Pagination and administrator role and audit action rows wrap without losing controls or causing page-wide horizontal scrolling. |
| UI-051 | Project, release, discussion, message and organization content handles long names, links and empty states without clipping. |
| UI-052 | Administrator tables retain all columns with scrolling confined to their table region on narrow screens. |
| UI-053 | Header, footer, menus, popovers and modal stay usable at 1440 and 2560 CSS px, under zoom and near viewport edges. |
| UI-054 | Light, Dark, System, Hue changes and Hue reset preserve layout, readable text, focus and interaction states in all four locales. |
| UI-055 | Keyboard navigation, form submission and reset, console errors and CSP violations show no related regressions. |

Theme color dropdown follow-up checks. The operator performs these in a real browser; none have been executed in this source review.

| ID | Operator browser check | Status |
| --- | --- | --- |
| THEME-001 | Dropdown opens and closes | Pending Operator Verification |
| THEME-002 | Card heading and internal spacing | Pending Operator Verification |
| THEME-003 | Accent label and current Hue align | Pending Operator Verification |
| THEME-004 | Hue slider pointer input | Pending Operator Verification |
| THEME-005 | Hue value updates during input | Pending Operator Verification |
| THEME-006 | Primary preview updates | Pending Operator Verification |
| THEME-007 | Selected preview updates | Pending Operator Verification |
| THEME-008 | Focus preview updates | Pending Operator Verification |
| THEME-009 | Previews match live interface tokens | Pending Operator Verification |
| THEME-010 | Default swatch and Hue value | Pending Operator Verification |
| THEME-011 | Reset button action | Pending Operator Verification |
| THEME-012 | Reset synchronizes all theme states | Pending Operator Verification |
| THEME-013 | Reset leaves other preferences unchanged | Pending Operator Verification |
| THEME-014 | Light mode | Pending Operator Verification |
| THEME-015 | Dark mode | Pending Operator Verification |
| THEME-016 | System mode | Pending Operator Verification |
| THEME-017 | Operating system theme change | Pending Operator Verification |
| THEME-018 | Hue survives reload | Pending Operator Verification |
| THEME-019 | Hue survives navigation | Pending Operator Verification |
| THEME-020 | Guest theme preference | Pending Operator Verification |
| THEME-021 | Signed-in theme preference | Pending Operator Verification |
| THEME-022 | Korean labels and layout | Pending Operator Verification |
| THEME-023 | English labels and layout | Pending Operator Verification |
| THEME-024 | Japanese labels and layout | Pending Operator Verification |
| THEME-025 | Simplified Chinese labels and layout | Pending Operator Verification |
| THEME-026 | Mobile overflow | Pending Operator Verification |
| THEME-027 | Zoom and narrow layout | Pending Operator Verification |
| THEME-028 | Keyboard slider input | Pending Operator Verification |
| THEME-029 | Escape closes dropdown | Pending Operator Verification |
| THEME-030 | Outside pointer closes dropdown | Pending Operator Verification |
| THEME-031 | Focus returns after closing | Pending Operator Verification |
| THEME-032 | Neutral secondary and navigation buttons | Pending Operator Verification |
| THEME-033 | Active navigation accent | Pending Operator Verification |
| THEME-034 | Semantic status colors stay independent | Pending Operator Verification |
| THEME-035 | Browser console errors | Pending Operator Verification |
| THEME-036 | CSP violations | Pending Operator Verification |
| THEME-037 | No request during slider input before commit | Pending Operator Verification |
| THEME-038 | Other header controls | Pending Operator Verification |
| THEME-039 | Existing page behavior | Pending Operator Verification |
| THEME-040 | Updated assets appear in the live service | Pending Operator Verification |

Internationalization follow-up checks. The operator records actual observations in the Result column; all cases remain Pending Operator Verification.

| ID | Procedure | Expected result | Actual result | Status |
| --- | --- | --- | --- | --- |
| I18N-001 | Open the home page in ko, en, ja and zh-CN | Core slogan and home text match the selected language | — | Pending Operator Verification |
| I18N-002 | Open /status in each language | The core slogan and status text match the document language | — | Pending Operator Verification |
| I18N-003 | Review the Hue control in all four languages | Primary, Selected and Focus sample labels are translated | — | Pending Operator Verification |
| I18N-004 | Switch Light, Dark and System in each language | Labels stay translated and settings remain usable | — | Pending Operator Verification |
| I18N-005 | Change language with a custom Hue selected | Hue remains unchanged | — | Pending Operator Verification |
| I18N-006 | Change theme after selecting a language | Language remains unchanged | — | Pending Operator Verification |
| I18N-007 | Reload, open a new tab and reopen the browser | Selected language persists under the existing preference policy | — | Pending Operator Verification |
| I18N-008 | Log in and out with a selected language | The stored member language and guest cookie behave as expected | — | Pending Operator Verification |
| I18N-009 | Register in each language and inspect the verification email | New profile and email use the chosen language | — | Pending Operator Verification |
| I18N-010 | Resend verification and reset a password | Email subjects and bodies use the recipient language | — | Pending Operator Verification |
| I18N-011 | Request an email address change | Confirmation email uses the account language | — | Pending Operator Verification |
| I18N-012 | Inspect project, member and discovery pages | Labels, filters, empty states and navigation are translated | — | Pending Operator Verification |
| I18N-013 | Inspect release and authorized file pages | Actions and status labels are translated while technical identifiers remain stable | — | Pending Operator Verification |
| I18N-014 | Inspect discussions and comments | UI messages are translated and member content is untouched | — | Pending Operator Verification |
| I18N-015 | Inspect messages and notifications, including a newly polled message | Labels and live timestamp use the document locale and browser time zone | — | Pending Operator Verification |
| I18N-016 | Inspect organization and collaboration pages | Actions, roles and invitations use the selected language | — | Pending Operator Verification |
| I18N-017 | Inspect administrator pages with appropriate access | Menus, forms, audit controls and pagination are translated | — | Pending Operator Verification |
| I18N-018 | Trigger ordinary form validation errors | Visible errors match the selected language | — | Pending Operator Verification |
| I18N-019 | Open 403, 404 and 500 pages where safely available | User-facing error pages and html lang match the selected language | — | Pending Operator Verification |
| I18N-020 | Inspect success and failure notices | Visible notices are translated and no internal key is shown | — | Pending Operator Verification |
| I18N-021 | Inspect dates, counts, percentages and byte sizes | Display conventions remain readable without changing stored data | — | Pending Operator Verification |
| I18N-022 | Inspect mobile and zoomed layouts in all languages | Long labels wrap without clipping or lost controls | — | Pending Operator Verification |
| I18N-023 | Navigate with keyboard and screen reader | Accessible names and document lang match the selected language | — | Pending Operator Verification |
| I18N-024 | Open browser Console and Network panels | No related JavaScript, resource or CSP errors appear | — | Pending Operator Verification |
| I18N-025 | Inspect approved policy pages in all languages | Approved policy bytes and versions remain unchanged | — | Pending Operator Verification |
| I18N-026 | Confirm the operator-controlled reload after source update | New catalog entries appear in the running service | — | Pending Operator Verification |
