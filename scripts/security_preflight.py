import argparse
import stat
from pathlib import Path

from sqlalchemy import inspect, text

from app.core.config import get_settings
from app.core.database import make_engine
from app.core.models import RateLimit, EmailVerificationToken, PasswordResetToken, EmailChangeToken, UserSession, Notification, ContentReport, Project, DeveloperProfile


MODELS = (RateLimit, EmailVerificationToken, PasswordResetToken, EmailChangeToken, UserSession, Notification, ContentReport, Project, DeveloperProfile)
EXPECTED_INDEXES = {
    "ix_rate_limits_window_key", "ix_email_verify_expiry", "ix_password_reset_expiry",
    "ix_email_change_expiry", "ix_sessions_user_active", "ix_notifications_recipient_id",
    "ix_reports_reporter_id", "ix_projects_public_moderation_date", "ix_developers_public_moderation_date",
}
from app.core.production import EXPECTED_REVISION


def storage_ok(root):
    try:
        static = Path(__file__).resolve().parents[1] / "app" / "static"
        return root.is_absolute() and not root.resolve().is_relative_to(static.resolve()) and not any(part.is_symlink() for part in (root, *root.parents)) and stat.S_ISDIR(root.stat().st_mode) and not root.stat().st_mode & 0o022
    except (OSError, RuntimeError):
        return False


def schema_ok(settings):
    engine = make_engine(settings)
    try:
        with engine.connect() as connection:
            revisions = set(connection.scalars(text("SELECT version_num FROM alembic_version")))
            ready = revisions == {EXPECTED_REVISION}
            print(f"schema_revision_matches={ready}")
            inspector = inspect(connection)
            for model in MODELS:
                actual = {row["name"]: row for row in inspector.get_indexes(model.__tablename__)}
                for index in sorted(model.__table__.indexes, key=lambda item: item.name):
                    if index.name not in EXPECTED_INDEXES:
                        continue
                    row = actual.get(index.name)
                    matches = bool(row and tuple(row["column_names"]) == tuple(column.name for column in index.columns) and not row.get("unique"))
                    print(f"{index.name}={matches}")
                    ready = ready and matches
            return ready
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="Read-only operator security preflight")
    parser.add_argument("--schema", action="store_true", help="Inspect the configured database revision and new indexes")
    args = parser.parse_args()
    try:
        settings = get_settings()
    except Exception:
        print("configuration_valid=False")
        raise SystemExit(1) from None
    checks = {
        "configuration_valid": True,
        "loopback_binding_configured": settings.app_host in ("127.0.0.1", "::1"),
        "application_csp_enabled": settings.security_headers_enabled and settings.csp_enabled,
        "application_debug_disabled": not settings.app_debug,
        "database_echo_disabled": not settings.db_echo,
        "media_storage_private": storage_ok(settings.media_storage_dir),
        "release_storage_private": storage_ok(settings.release_storage_dir),
    }
    for name, value in checks.items():
        print(f"{name}={value}")
    print(f"database_connections_per_worker={settings.db_pool_size + settings.db_max_overflow}")
    print(f"ordinary_request_body_limit={settings.request_body_max_bytes}")
    ready = all(checks.values())
    if args.schema:
        try:
            ready = schema_ok(settings) and ready
        except Exception as exc:
            print(f"schema_check_failed={type(exc).__name__}")
            ready = False
    else:
        print("schema_check=not_requested")
    print("proxy_tls_hsts_csp_and_backup=operator_review_required")
    raise SystemExit(0 if ready else 1)


if __name__ == "__main__":
    main()
