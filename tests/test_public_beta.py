import json
from types import SimpleNamespace

from app.core.public_beta import matching_policy_form, published_policies, registration_available


def bundle():
    return {"approved": True, **{kind: {"version": "test-1", "texts": {locale: "Test policy" for locale in ("ko", "en", "ja", "zh-CN")}} for kind in ("terms", "privacy", "community")}}


def settings(path, **overrides):
    return SimpleNamespace(**{"public_beta_enabled": True, "registration_enabled": True, "policies_ready": True, "terms_version": "test-1", "privacy_version": "test-1", "beta_policy_file": str(path), "auth_email_verification_required": True, "smtp_host": "smtp.example.org", "smtp_from_address": "test@example.org", **overrides})


def test_beta_registration_requires_approved_versioned_policies(tmp_path):
    path = tmp_path / "approved.json"
    path.write_text(json.dumps(bundle()), encoding="utf-8")
    config = settings(path)
    published = published_policies(config)
    assert published and registration_available(config)
    assert not registration_available(settings(path, terms_version="other"))
    assert not registration_available(settings(path, policies_ready=False))
    assert not registration_available(settings(path, auth_email_verification_required=False))
    assert not registration_available(settings(path, smtp_host=""))
    assert registration_available(settings(path, public_beta_enabled=False, auth_email_verification_required=False))
    form = {"terms_version": "test-1", "privacy_version": "test-1", "policy_fingerprint": published[1], "terms": "on", "privacy": "on"}
    assert matching_policy_form(form, published)
    assert not matching_policy_form({**form, "policy_fingerprint": "stale"}, published)
    assert not matching_policy_form({**form, "privacy": "off"}, published)


def test_missing_unapproved_and_incomplete_policies_fail_closed(tmp_path):
    missing = tmp_path / "missing.json"
    assert not registration_available(settings(missing))
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps({**bundle(), "approved": False}), encoding="utf-8")
    assert not published_policies(settings(draft))
    incomplete = tmp_path / "incomplete.json"
    data = bundle()
    del data["privacy"]["texts"]["ko"]
    incomplete.write_text(json.dumps(data), encoding="utf-8")
    assert not published_policies(settings(incomplete))


def test_beta_route_methods():
    from starlette.routing import Match
    from app.modules.public_beta import setup

    router = setup(None, None, None)
    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)
    assert match("/beta", "GET") == "beta_home"
    assert match("/policies/privacy", "GET") == "policy"
    assert match("/dashboard/onboarding/accept", "POST") == "accept_policies"
    assert match("/dashboard/onboarding/accept", "GET") is None
    assert match("/dashboard/feedback/3/withdraw", "POST") == "withdraw_feedback"
    assert match("/dashboard/feedback/3/withdraw", "GET") is None
    assert match("/admin/beta/3", "GET") == "admin_detail"
    assert match("/admin/beta/3", "POST") == "admin_update"
