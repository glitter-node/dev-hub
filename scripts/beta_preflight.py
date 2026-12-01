from sqlalchemy import inspect, text

from app.core.config import get_settings
from app.core.database import make_engine
from app.core.models import BetaFeedback, BetaOnboarding, BetaPolicyAcceptance
from app.core.public_beta import published_policies, registration_available
from scripts.security_preflight import schema_ok, storage_ok


def check_beta_schema(settings):
    engine = make_engine(settings)
    try:
        with engine.connect() as connection:
            inspector = inspect(connection)
            tables = set(inspector.get_table_names())
            checks = {}
            for model in (BetaOnboarding, BetaPolicyAcceptance, BetaFeedback):
                table = model.__table__
                exists = table.name in tables
                columns = {column['name'] for column in inspector.get_columns(table.name)} if exists else set()
                checks[f'{table.name}_columns'] = {column.name for column in table.columns}.issubset(columns)
                indexes = {index['name']: index for index in inspector.get_indexes(table.name)} if exists else {}
                for index in table.indexes:
                    row = indexes.get(index.name)
                    checks[index.name] = bool(row and tuple(row['column_names']) == tuple(column.name for column in index.columns) and not row.get('unique'))
            granted = set(connection.scalars(text("SELECT p.name FROM permissions p JOIN role_permissions rp ON rp.permission_id=p.id JOIN roles r ON r.id=rp.role_id WHERE r.name='administrator' AND p.name IN ('beta.feedback.read','beta.feedback.manage')")))
            checks['beta_administrator_grants'] = granted == {'beta.feedback.read', 'beta.feedback.manage'}
            moderator_grants = connection.scalar(text("SELECT COUNT(*) FROM permissions p JOIN role_permissions rp ON rp.permission_id=p.id JOIN roles r ON r.id=rp.role_id WHERE r.name IN ('member','moderator') AND p.name IN ('beta.feedback.read','beta.feedback.manage')"))
            checks['beta_default_role_separation'] = moderator_grants == 0
            return checks
    finally:
        engine.dispose()


def main():
    try:
        settings = get_settings()
        checks = {
            'beta_enabled': settings.public_beta_enabled,
            'policies_published': bool(published_policies(settings)),
            'verified_registration_available': registration_available(settings) and settings.public_beta_enabled,
            'feedback_intake_enabled': settings.beta_feedback_enabled,
            'communication_enabled': settings.communication_enabled,
            'collaboration_enabled': settings.collaboration_enabled,
            'moderation_enabled': settings.moderation_enabled,
            'loopback_configured': settings.app_host in ('127.0.0.1', '::1'),
            'security_headers_enabled': settings.security_headers_enabled and settings.csp_enabled,
            'debug_and_sql_echo_disabled': not settings.app_debug and not settings.db_echo,
            'media_storage_private': storage_ok(settings.media_storage_dir),
            'release_storage_private': storage_ok(settings.release_storage_dir),
        }
        checks['security_schema_matches'] = schema_ok(settings)
        checks.update(check_beta_schema(settings))
    except Exception as exc:
        print(f'beta_preflight_failed={type(exc).__name__}')
        raise SystemExit(1) from None
    for name, result in checks.items():
        print(f'{name}={result}')
    print('policy_legal_review_proxy_smtp_backup_and_browser=operator_review_required')
    raise SystemExit(0 if all(checks.values()) else 1)


if __name__ == '__main__':
    main()
