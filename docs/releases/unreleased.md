# Unreleased maintenance notes

This document summarizes maintenance source after the official `v1.0.0` tag. It is not an application release, does not assign `v1.0.1`, and does not imply deployment or release approval.

## Official release baseline

- Official release: `v1.0.0`
- Baseline commit: `cf4fdaef5271216d8ce7864d87668b2a7c30ea77`
- Current maintenance source: `main`, after the official tag
- Current review base supplied by the operator: `8d49459a1e4b0232548f159938c3bb988bcc8b82`
- Database revision and application version remain independently managed; no new application version is assigned.

## Maintenance areas

- **Application security:** request-boundary, authorization, privacy, CSP and safe rendering refinements recorded in the existing change history.
- **Pagination and source consistency:** input validation and repository-reference corrections.
- **Database and installation:** frozen baseline documentation, isolated fresh-install bootstrap and schema reconciliation records. No migration is created by this documentation update.
- **Internationalization:** four-locale resource and terminology improvements.
- **User interface and accessibility:** Dynamic Accent and Hue refinements, shared Custom Select behavior and keyboard-accessibility improvements.
- **Repository consistency:** missing-resource, documentation, template, static-resource and release-reference corrections.
- **Public security disclosure:** public-information classification, responsible disclosure boundaries and operator configuration requirements.
- **MIT license scope:** historical project-source coverage documented without changing historical tags or the canonical MIT text.
- **Dependency documentation:** 14 exact direct dependency pins are distinguished from the historical 39-package local observation, transitive dependencies, deployed inventories and vulnerability assessment.
- **Release management:** repository-managed release notes now separate the tagged v1.0.0 source from Unreleased maintenance.

## Compatibility considerations

Application routes, database models, migration history, API contracts, locale resources, Custom Select, Dynamic Accent, theme behavior, CSP/CSRF implementation and the canonical `LICENSE` were not changed by this documentation update. Existing rollback tags and release contents remain unchanged.

## Pending operator verification

The following remain outside source-only documentation verification: GitHub Private Vulnerability Reporting configuration, an actual private security contact channel, browser validation, runtime security and proxy behavior, deployed dependency vulnerability assessment, database/runtime state, backup restoration, independent security review, qualified legal review and production deployment.

## Release approval status

Unreleased maintenance documentation is updated. No new version, tag, GitHub Release, deployment or release approval is created by this change. The operator must separately approve any future version, validation, commit, tag and publication.

See the [CHANGELOG](../../CHANGELOG.md), [security policy](../../SECURITY.md), [versioning policy](../versioning-policy.md) and [v1.0.0 release note](v1.0.0.md).
