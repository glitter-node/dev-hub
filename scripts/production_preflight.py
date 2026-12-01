from app.core.config import get_settings
from app.core.database import make_engine
from app.core.production import load_notice, production_checks
from scripts.beta_preflight import check_beta_schema
from scripts.security_preflight import schema_ok


def main():
    engine = None
    try:
        settings = get_settings()
        load_notice(settings.service_notice_file)
        engine = make_engine(settings)
        checks = production_checks(settings, engine)
        checks["maintenance_disabled"] = not settings.maintenance_mode
        checks["security_schema_matches"] = schema_ok(settings)
        checks.update(check_beta_schema(settings))
    except Exception as exc:
        print(f"production_preflight_failed={type(exc).__name__}")
        raise SystemExit(1) from None
    finally:
        if engine is not None:
            engine.dispose()
    for name, result in checks.items():
        print(f"{name}={result}")
    print("proxy_tls_hsts_smtp_policy_review_backup_restore_browser_and_release_approval=operator_review_required")
    raise SystemExit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
