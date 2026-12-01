# Database schema static review — Phase 2

The source has 56 SQLAlchemy mapped classes and 15 Alembic revisions in one chain from `0001_foundation` to `0015_production`. `app/core/production.py` expects `0015_production`. The released operator record reports that revision applied; this audit did not connect to the database, run Alembic or compare the live schema. No existing revision was edited.

| Area | Source evidence | Static finding | Runtime status |
| --- | --- | --- | --- |
| Foundation and RBAC | `0001_foundation` creates `Base.metadata.sorted_tables` from live models and seeds member, moderator and administrator permissions | Historical revision is not a frozen schema snapshot; a fresh install can see later mapped tables. `0002_developer_role` uses legacy numeric permission IDs that depend on the foundation seed. Preserve applied files; review fresh-install results separately. | Not Verified |
| Developer, project, social | `0005`–`0007` add profile, project, media, social and release tables; models declare owner, visibility, foreign keys and uniqueness | Source chain and named constraints reviewed. Media and release storage remain outside DB transactions. | Not Verified |
| Communication | `0008` and reconciliation revision `0009` add discussion, comment, direct message, report, notification and preference structures | Reconciliation checks table/column/index/constraint existence; model-to-physical parity still needs actual schema comparison. | Not Verified |
| Collaboration and moderation | `0010`–`0012` add organization/team grants, transfers, moderation records and permissions | Role grants and ownership require data-level review; static migration chain alone does not establish effective grants. | Not Verified |
| Security and beta | `0013` adds indexes; `0014` adds onboarding, policy acceptance and feedback | Existing read-only preflights inspect selected indexes, columns and grants, not every model field. | Not Verified |
| Production | `0015` adds privacy requests and administrator permissions; downgrade deliberately raises | Model fields, status/kind checks, named indexes and revision constant were inspected in source. The downgrade needs operator-managed backup/rollback. | Prior operator applied report; current runtime Not Verified |

The migration files contain guarded creation and historical downgrade paths. No source-only finding justifies an additive repair migration without live schema evidence. The operator should compare the backed-up database's `alembic_version`, tables, columns, types, nullability, defaults, foreign keys, unique constraints, indexes and grants to the current model metadata in an isolated, read-only procedure. Do not treat `alembic current` or selected preflight checks as complete equivalence proof.
