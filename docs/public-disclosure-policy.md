# Public disclosure policy

This policy describes how Glitter DevHub documents security and licensing information in its public repository. It supports the platform principles in [PHILOSOPHY.md](../PHILOSOPHY.md) by protecting people, their privacy and their creative work while keeping security design understandable.

## Public information

The repository may describe project philosophy, architecture, routes, data models, migrations, security design principles, safe configuration examples, release history, source-level remediations, known limitations and verification boundaries.

Security design is not hidden as a substitute for security. Source review, operator validation, runtime verification, dependency assessment and independent security review are described separately.

## Public with redaction

Audit and operations documents may retain general findings, risk levels, remediation status and operator procedures while replacing environment-specific identifiers with placeholders such as `<PROJECT_ROOT>`, `<PRIVATE_CONFIG_DIR>`, `<PRIVATE_STORAGE_DIR>`, `<SERVICE_NAME>`, `<SERVICE_USER>` and `<BACKUP_DIRECTORY>`.

Public documents must not unnecessarily identify private filesystem layouts, internal account names, process identifiers, private storage locations, backup locations, policy-file locations or detailed host configuration. The official public service URL and ordinary technical details such as loopback binding may remain when they are needed to explain the architecture.

## Restricted operational information

Never publish credentials, API tokens, private keys, session tokens, authentication cookies, database connection values, member personal data, private logs, private backups, unredacted environment files or detailed instructions for exploiting an unresolved operational weakness.

Example configuration files must contain placeholders only. Do not copy private evidence, raw logs or external environment contents into this repository.

## Security reporting

Do not publish credentials, private data or immediately actionable exploit details in a public issue. Follow [SECURITY.md](../SECURITY.md) and request a private maintainer contact channel before sharing sensitive evidence. GitHub Private Vulnerability Reporting is not claimed to be enabled unless the maintainers confirm it.

Good-faith security research and coordinated reporting are welcome. This policy does not create legal safe harbor or waive applicable law, service terms or authorization requirements.

## Licensing and rights

The project-owned source and technical documentation are addressed by the MIT License and [LICENSE_SCOPE.md](../LICENSE_SCOPE.md). Third-party material retains its own terms. Member content, personal data, branding and hosted-service rights are separate and are not relicensed by publishing the project source.

## Review before publication

Before adding or updating a public document, maintainers should check:

1. No credential, token, private key, personal data or raw private evidence is present.
2. Environment-specific paths, account names, service identifiers and backup locations are generalized when not needed.
3. Security findings retain their actual status and verification scope.
4. Historical commits and tags are described accurately and are not rewritten.
5. Copyright, third-party notices and member-content rights remain distinct.
6. Static review is not presented as runtime, browser, legal or independent security validation.

If a historical commit contains sensitive information, current-file edits do not remove copies from Git history, forks or clones. Notify the operator privately so credentials can be revoked or replaced and any history remediation can be separately authorized.
