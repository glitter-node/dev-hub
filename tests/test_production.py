import hashlib
import json
from types import SimpleNamespace

import pytest
from starlette.routing import Match

from app.core.production import load_notice, EXPECTED_REVISION
from app.core.public_beta import published_policies, registration_available
from app.modules.production import setup, TRANSITIONS


def test_production_policy_fingerprint(tmp_path):
    path = tmp_path / "policies.json"
    path.write_text(json.dumps({"approved": True, **{kind: {"version": "test-1", "texts": {locale: "Test policy" for locale in ("ko", "en", "ja", "zh-CN")}} for kind in ("terms", "privacy", "community")}}), encoding="utf-8")
    settings = SimpleNamespace(public_beta_enabled=False, production_enabled=True, policies_ready=True, registration_enabled=True, terms_version="test-1", privacy_version="test-1", beta_policy_file=str(path), production_policy_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), auth_email_verification_required=True, smtp_host="smtp.example.org", smtp_from_address="test@example.org", app_env="production")
    assert published_policies(settings)
    assert registration_available(settings)
    settings.production_policy_sha256 = "0" * 64
    assert published_policies(settings) is None
    assert not registration_available(settings)
    settings.production_enabled = False
    assert not registration_available(settings)


def test_service_notice_requires_four_languages(tmp_path):
    path = tmp_path / "notice.json"
    path.write_text(json.dumps({locale: "Test notice" for locale in ("ko", "en", "ja", "zh-CN")}), encoding="utf-8")
    assert load_notice(str(path))["en"] == "Test notice"
    path.write_text('{"en":"Only English"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_notice(str(path))
    assert load_notice("") is None


def test_production_routes_and_privacy_transitions():
    router = setup(None, None, None)
    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)
    assert match("/status", "GET") == "service_status"
    assert match("/admin/production", "GET") == "admin_production"
    assert match("/dashboard/privacy", "GET") == "privacy_list"
    assert match("/dashboard/privacy", "POST") == "privacy_submit"
    assert match("/dashboard/privacy/1/withdraw", "GET") is None
    assert match("/dashboard/privacy/1/withdraw", "POST") == "privacy_withdraw"
    assert match("/admin/privacy/1", "POST") == "privacy_admin_update"
    assert TRANSITIONS["withdrawn"] == ()
    assert EXPECTED_REVISION == "0015_production"


def test_uvicorn_access_query_redaction():
    import logging
    from app.core.production import AccessQueryRedaction
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, "%s - %s %s HTTP/%s %s", ("127.0.0.1", "GET", "/verify-email?token=private", "1.1", 200), None)
    assert AccessQueryRedaction().filter(record)
    assert record.args[2] == "/verify-email"
