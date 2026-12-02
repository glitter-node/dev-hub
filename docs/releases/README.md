# Release notes

This directory contains repository-managed summaries for official releases and post-release maintenance. It complements, but does not replace, Git tags, GitHub Release publication records or the detailed [CHANGELOG](../../CHANGELOG.md).

| Release | Status | Notes |
| --- | --- | --- |
| [v1.0.0](v1.0.0.md) | Official Production Release | Stable tagged source and operator-provided publication evidence |
| [Unreleased](unreleased.md) | Ongoing Maintenance | Changes after the v1.0.0 tag; not a new application version |

## Release terminology

- Development milestones describe planned or completed scope and do not create a release by themselves.
- An official Git tag identifies a source snapshot. A GitHub Release is a separate publication record.
- Maintenance commits after an official tag remain Unreleased until an operator approves a new version and publication.
- Rollback tags identify recovery or review checkpoints; they are not independent official releases.
- The official Git tags `v0.2.0` through `v0.5.0` exist locally. `v0.6.0` through `v0.9.0` are completed milestones incorporated into `v1.0.0` without separate official Git tags.
- This repository does not invent GitHub Release pages for historical tags whose publication was not established.

See [the versioning policy](../versioning-policy.md) for authority, approval and compatibility rules.
