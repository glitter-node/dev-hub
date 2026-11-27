# Manual browser verification

The active `app.main:app` mounts account and read-only administrator routes. Apply the foundation migration and configure the external environment before manually verifying them. Registration is closed until published policies are ready.

Use the configured public HTTPS URL after dependency installation and migration. Prepare published terms and privacy documents, SMTP, one administrator and one test member. Do not use production customer accounts for testing.

| URL | Prerequisite and action | Expected result |
| --- | --- | --- |
| `/`, `/static/css/app.css`, `/static/js/app.js`, `/static/favicon.svg` | Open on desktop and mobile | Page and assets load; navigation and focus remain usable |
| `/locale/ko`, `/locale/en`, `/locale/ja`, `/locale/zh-CN` | Visit each, reload | Selected language persists; `html lang` matches |
| `/theme/light`, `/theme/dark`, `/theme/system` | Visit each, reload; change OS theme in system mode | Theme persists and system mode follows OS |
| `/register` | Register, then try invalid and duplicate inputs | Valid account is pending; invalid and duplicate inputs are rejected |
| `/verify-email` | Open emailed link, inspect page, submit once, submit again | GET makes no state change; POST activates once |
| `/login`, `/logout` | Try correct and wrong password; submit logout | Login succeeds or fails generically; logout revokes server session |
| `/forgot-password`, `/reset-password` | Request reset and use emailed link twice | GET makes no change; first POST changes password, second fails |
| `/dashboard`, `/settings/profile`, `/settings/security`, `/settings/sessions` | Visit signed in and signed out; change profile and password; revoke sessions | Member can manage own account; guest is denied; revoked sessions stop working |
| `/admin`, `/admin/users`, `/admin/roles`, `/admin/audit-logs` | Visit as member and administrator | Member is denied; administrator sees overview |
| Any POST form | Remove or alter CSRF token | Request is rejected |
| `/missing`, `/robots.txt`, `/sitemap.xml`, `/favicon.ico`, `/healthz`, `/readyz` | Open each | Error and public assets respond without internal secrets; readiness reflects DB |

In browser developer tools, inspect console errors, CSP violations, session cookie flags and HTTP response codes. Admin state changes are not implemented in this release and cannot be verified.

## CSP and HTTP headers

Use the Network and Console tabs on the public HTTPS domain. Inspect `/`, `/projects`, `/developers`, `/login`, `/register`, `/dashboard`, `/settings`, `/admin`, and a normal 403 or 404 response. Check that CSS, JavaScript, favicon, language switching, theme switching, mobile navigation, forms, authentication, and error pages still work. Each application response should have one CSP header beginning `default-src 'none'`, with no `unsafe-inline`, `unsafe-eval`, or external source on ordinary pages. Check `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, and the restricted `Permissions-Policy`. Sensitive pages should show `Referrer-Policy: no-referrer` and `Cache-Control: no-store`; token URLs must not appear in outgoing Referer headers. Check 422 and 429 only through normal invalid form and rate limit scenarios; do not induce a service outage to check 500/503.

With documentation disabled, visit `/docs`, `/redoc`, `/openapi.json`, and `/docs/oauth2-redirect`; all should return 404. If the operator explicitly enables admin documentation, visit `/docs` and `/openapi.json` as guest, member, and administrator; only the administrator should receive the HTML and schema. If public documentation is explicitly enabled, all visitors may open them. `/redoc` should open only when its additional setting is enabled. `/docs/oauth2-redirect` should remain 404 in all modes.

Keep `/docs`, `/redoc` and `/openapi.json` disabled on the public service until their access policy and CSP are reviewed separately. If enabled in an isolated environment, verify that the administrator access policy and documentation-specific CSP work in the browser. Compare Nginx and upstream headers for duplicate CSP, X-Frame-Options, Referrer-Policy and HSTS. No Nginx configuration was changed here.

## Restricted shared assets

From a client whose **observed** IP is in the configured internal range, open `/`, `/static/css/app.css`, `/static/js/app.js`, `/favicon.ico`, `/favicon.svg`, `/static/gimg/favicon/favicon-32.png`, `/static/gimg/favicon/devhub-site.webmanifest`, `/robots.txt`, and `/sitemap.xml`. Existing readable resources should return 200. The manifest should have an `application/manifest+json` content type. Restricted successful responses should carry `Cache-Control: private, no-store`. Check the Network tab for a single same-origin response without a redirect to an external error page.

From an ordinary external browser that is not a configured bot or blocked IP, `/`, CSS, and JavaScript should remain available. The favicon, manifest, robots, sitemap and shared favicon paths should return direct 404 responses with `Cache-Control: no-store`. An unknown `/static/...` path should also return a direct 404. A missing ordinary page should retain the existing external 303 redirect. The Console may show missing favicon or manifest errors; it should not show a CSP violation involving an external error page. For a blocked IP, expect 403 even if it is internal; do not edit the operational blocklist merely to test this.

Inspect `request.client.host` through existing operational logs or trusted diagnostics when comparing internal and NAT loopback access. Browser checks alone cannot prove resistance to header spoofing, every encoded-path variant, or upstream cache bypass. No automated HTTP request or browser test was run for this change.
