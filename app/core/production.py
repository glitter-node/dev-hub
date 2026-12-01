import json
import logging
from contextlib import nullcontext
import stat
from pathlib import Path
from sqlalchemy import inspect, text
from fastapi.responses import JSONResponse

from app.core.public_beta import published_policies, registration_available

EXPECTED_REVISION = "0015_production"
LOCALES = ("ko", "en", "ja", "zh-CN")
PRIVACY_PERMISSIONS = ("privacy.requests.read", "privacy.requests.manage")


class AccessQueryRedaction(logging.Filter):
    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) == 5 and isinstance(record.args[2], str):
            client, method, path, protocol, status = record.args
            record.args = (client, method, path.split("?", 1)[0], protocol, status)
        return True


def load_notice(path):
    if not path:
        return None
    target = Path(path)
    if not target.is_absolute() or not target.is_file():
        raise ValueError("Service notice requires an absolute file path")
    with target.open("rb") as source:
        raw = source.read(32769)
    if len(raw) > 32768:
        raise ValueError("Service notice is too large")
    try:
        data = json.loads(raw)
        if not isinstance(data, dict) or set(data) != set(LOCALES) or any(not isinstance(data[locale], str) or not 1 <= len(data[locale].strip()) <= 2000 for locale in LOCALES):
            raise ValueError("Invalid service notice")
    except (ValueError, TypeError):
        raise ValueError("Invalid service notice") from None
    return {locale: data[locale].strip() for locale in LOCALES}


def private_storage(root):
    try:
        static = Path(__file__).resolve().parents[1] / "static"
        return root.is_absolute() and root.is_dir() and not root.resolve().is_relative_to(static.resolve()) and not any(part.is_symlink() for part in (root, *root.parents)) and not root.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH)
    except (OSError, RuntimeError):
        return False


def schema_revision_matches(engine):
    with engine.connect() as connection:
        return set(connection.scalars(text("SELECT version_num FROM alembic_version"))) == {EXPECTED_REVISION}


def production_schema_checks(engine, connection=None):
    from app.core.models import PrivacyRequest
    with (nullcontext(connection) if connection is not None else engine.connect()) as connection:
        inspector = inspect(connection)
        table = PrivacyRequest.__table__
        exists = inspector.has_table(table.name)
        columns = {column["name"] for column in inspector.get_columns(table.name)} if exists else set()
        indexes = {row["name"]: row for row in inspector.get_indexes(table.name)} if exists else {}
        grants = set(connection.scalars(text("SELECT p.name FROM permissions p JOIN role_permissions rp ON rp.permission_id=p.id JOIN roles r ON r.id=rp.role_id WHERE r.name='administrator' AND p.name IN ('privacy.requests.read','privacy.requests.manage')")))
        broad_grants = connection.scalar(text("SELECT COUNT(*) FROM permissions p JOIN role_permissions rp ON rp.permission_id=p.id JOIN roles r ON r.id=rp.role_id WHERE r.name IN ('member','moderator') AND p.name IN ('privacy.requests.read','privacy.requests.manage')"))
        return {
            "schema_revision_matches": set(connection.scalars(text("SELECT version_num FROM alembic_version"))) == {EXPECTED_REVISION},
            "privacy_request_columns": {column.name for column in table.columns}.issubset(columns),
            "privacy_request_indexes": all(index.name in indexes and tuple(indexes[index.name]["column_names"]) == tuple(column.name for column in index.columns) and not indexes[index.name].get("unique") for index in table.indexes),
            "privacy_administrator_grants": grants == set(PRIVACY_PERMISSIONS),
            "privacy_default_role_separation": broad_grants == 0,
        }


def production_checks(settings, engine, connection=None):
    policies = published_policies(settings)
    media = settings.media_storage_dir.resolve()
    releases = settings.release_storage_dir.resolve()
    checks = {
        "production_enabled": settings.production_enabled,
        "production_environment": settings.app_env == "production",
        "loopback_binding": settings.app_host in ("127.0.0.1", "::1"),
        "strict_headers": settings.security_headers_enabled and settings.csp_enabled,
        "debug_disabled": not settings.app_debug and not settings.db_echo,
        "docs_and_cors_disabled": not (settings.api_docs_enabled or settings.api_redoc_enabled or settings.api_openapi_enabled or settings.cors_enabled),
        "db_pre_ping": settings.db_pool_pre_ping,
        "feature_gates": settings.communication_enabled and settings.collaboration_enabled and settings.moderation_enabled,
        "approved_policy_fingerprint": bool(policies and settings.production_policy_sha256 == policies[1]),
        "registration_safe_or_closed": not settings.registration_enabled or registration_available(settings),
        "smtp_verified_email_configured": bool(settings.auth_email_verification_required and settings.smtp_starttls and settings.smtp_host and settings.smtp_from_address),
        "media_storage_private": private_storage(settings.media_storage_dir),
        "release_storage_private": private_storage(settings.release_storage_dir),
        "storage_paths_separate": not media.is_relative_to(releases) and not releases.is_relative_to(media),
    }
    checks.update(production_schema_checks(engine, connection))
    return checks


def maintenance_response(request, settings, templates):
    from app.core.web import CATALOG, locale_for
    headers = {"Cache-Control": "no-store", "Retry-After": str(settings.maintenance_retry_seconds), "X-Robots-Tag": "noindex, nofollow"}
    if request.method not in ("GET", "HEAD") or "text/html" not in request.headers.get("accept", "").lower():
        return JSONResponse({"status": "maintenance"}, status_code=503, headers=headers)
    locale = locale_for(request, settings)
    return templates.TemplateResponse(request=request, name="service_status.html", context={"locale": locale, "words": CATALOG[locale], "settings": settings, "service_state": "maintenance", "service_notice": getattr(request.app.state, "service_notice", None)}, status_code=503, headers=headers)
