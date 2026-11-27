# Changelog

## 0.1.0

- Connected existing authentication and new account and read-only administration routes, with registration gated by published policy settings.
- Added `child-src 'none'` and HTTPS-only insecure-request upgrades to the centralized service and documentation CSP; handled outer 500 responses with the same configured headers.
- Centralized the restrictive same-origin service CSP and HTTP security headers, including COOP, CORP and payment restrictions.
- Separated enabled Swagger/ReDoc responses from the main CSP and removed FastAPI's automatic documentation routes.
- Restricted shared favicon and machine-readable resources using the existing IP policy; static 404 responses remain local and uncached.
- Added an internal fallback web manifest without modifying the shared asset directory.
- Centralized strict service CSP and scoped API documentation CSP, with shared HTTP security headers.
- Added guarded Swagger UI, optional ReDoc, and OpenAPI routes; OAuth2 redirect remains unavailable.
- Added account, session, token, RBAC, audit and rate limit schema.
- Added authentication and basic account routes, common layout, and migration setup.
- Kept public project and developer discovery in a coming soon state.
